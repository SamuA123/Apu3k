"""Kernel ridge (KRR) de Apu3k: ajuste, predicción y guardado en un solo .npz.

Para predecir solo hace falta numpy y el archivo models/<nombre>.npz:
    mod = cargar("models/krr_rbf_hora.npz")
    Y = predecir(mod, Xw, times)    # Xw: (N, 3, 17, 13, 4) ventanas [t-2, t-1, t] del GFS, unidades físicas
                                    # Y : (N, 70, 35, 4) RH %, T K, U, V m/s, fila 0 = sur
Ajustar usa además pandas (ventanas y cortes internos). Solo data oficial.

Cómo funciona:
- Entrada: las 221x12 celdas-variables estandarizadas, proyectadas a 80 componentes PCA (pot=0.5 las blanquea a medias).
- Objetivo: anomalía frente a la climatología horaria del train, normalizada por variable y proyectada a
  sus R_EOF componentes principales (EOF). Así los coeficientes ocupan pocos MB.
- Kernel: lineal o RBF, multiplicado por un kernel periódico en la hora UTC, más una constante.
- Hiperparámetros (kernel, pot, lambda), por variable, con dos cortes internos de 14 días al final del train.
"""
import json
import numpy as np

VARS = ["RH", "T", "U", "V"]
LAMBDAS = 10.0 ** np.arange(-4, 2.01, 0.5)    # relativo a la media de la diagonal de K
N_PCA = 80
R_EOF = 400
CONFIGS = {
    "krr_lin_hora": ([dict(tipo="lin", hora=a, ell=e) for a in (0.5, 0.9) for e in (0.7, 1.4)], (0.0, 0.5)),
    "krr_rbf_hora": ([dict(tipo="rbf", ls=l, hora=a, ell=1.0) for l in (0.7, 1.4, 2.8) for a in (0.5, 0.9)], (0.0, 0.5)),
}


# ---------- utilidades ----------
def horas(t):
    return np.array([int(str(k)[-2:]) for k in t])


def climatologia(Y, t):
    return np.stack([Y[horas(t) == k].mean(0) for k in range(24)])


def ventanas(X, t, lags=(2, 1, 0)):
    """Igual que train/validacion.py: si falta una hora previa, usa la más cercana disponible hacia t."""
    import pandas as pd
    ts = pd.to_datetime(np.asarray(t).astype(str), format="%Y%m%d%H")
    pos = {k: i for i, k in enumerate(ts)}
    out = np.empty((len(X), len(lags)) + X.shape[1:], np.float32)
    for i, k in enumerate(ts):
        for j, lag in enumerate(lags):
            out[i, j] = X[next(pos[k - pd.Timedelta(hours=q)] for q in range(lag, -1, -1)
                               if k - pd.Timedelta(hours=q) in pos)]
    return out


def internos(t, dias=14):
    import pandas as pd
    ts = pd.to_datetime(np.asarray(t).astype(str), format="%Y%m%d%H")
    for k in (1, 2):
        a = ts[-1] - pd.Timedelta(days=dias * k)
        b = a + pd.Timedelta(days=dias)
        tr = np.asarray(ts < a - pd.Timedelta(hours=24))
        va = np.asarray((ts > a) & (ts <= b))
        if tr.sum() > 300:
            yield np.where(tr)[0], np.where(va)[0]


def objetivo(Y, t):
    C = climatologia(Y, t)
    A = Y - C[horas(t)]
    sd = A.std((0, 1, 2))
    return (A / sd).reshape(len(Y), -1).astype(np.float32), C, sd


def por_var(E):
    return E.reshape(E.shape[:-1] + (2450, 4)).mean(-2)


# ---------- representación y kernel ----------
def rep_ajustar(X, pot, n=N_PCA):
    F = X.reshape(len(X), -1).astype(np.float64)
    mu, sd = F.mean(0), F.std(0) + 1e-6
    F = (F - mu) / sd
    w, U = np.linalg.eigh(F @ F.T / len(F))
    o = np.argsort(w)[::-1][:n]
    w, U = w[o], U[:, o]
    V = F.T @ U / np.sqrt(w * len(F)) * w ** (-pot / 2)
    return dict(mu=mu, sd=sd, V=V, esc=np.sqrt(((F @ V) ** 2).sum(1).mean()))


def rep_aplicar(r, X):
    return ((X.reshape(len(X), -1) - r["mu"]) / r["sd"]) @ r["V"] / r["esc"]


def kernel(Za, ha, Zb, hb, cfg):
    lin = Za @ Zb.T
    if cfg["tipo"] == "lin":
        base = lin
    else:
        d2 = (Za ** 2).sum(1)[:, None] + (Zb ** 2).sum(1)[None] - 2 * lin
        base = np.exp(-np.maximum(d2, 0) / (2 * cfg["ls"] ** 2))
    a = cfg.get("hora", 0.0)
    if a:
        kh = np.exp(-2 * np.sin(np.pi * (ha[:, None] - hb[None]) / 24) ** 2 / cfg.get("ell", 1.0) ** 2)
        base = base * ((1 - a) + a * kh)
    return base + 0.3


def _resolver(K, B, lams):
    """Coeficientes (K + lam' I)^-1 B para cada lambda, con una sola descomposición."""
    s, U = np.linalg.eigh(K)
    s = np.maximum(s, 0)
    UB = U.T @ B
    m = np.trace(K) / len(K)
    for l in lams:
        yield U @ (UB / (s + l * m * len(K) / 100)[:, None])


# ---------- ajuste ----------
def seleccionar(W, Y, t, configs, pots):
    err = {}
    for itr, iva in internos(t):
        A, C, sd = objetivo(Y[itr], t[itr])
        Av = ((Y[iva] - C[horas(t[iva])]) / sd).reshape(len(iva), -1)
        ref = np.sqrt(por_var((Av ** 2).mean(0)))
        for pot in pots:
            r = rep_ajustar(W[itr], pot)
            Z, Zv = rep_aplicar(r, W[itr]), rep_aplicar(r, W[iva])
            for ic, cfg in enumerate(configs):
                K = kernel(Z, horas(t[itr]), Z, horas(t[itr]), cfg)
                Kv = kernel(Zv, horas(t[iva]), Z, horas(t[itr]), cfg)
                s, U = np.linalg.eigh(K)
                s, m = np.maximum(s, 0), np.trace(K) / len(K)
                KU, UA = (Kv @ U).astype(np.float32), U.T.astype(np.float32) @ A
                for il, l in enumerate(LAMBDAS):       # barato: (n_val x n) @ (n x 9800) por lambda
                    P = (KU / (s + l * m * len(K) / 100).astype(np.float32)) @ UA
                    e = np.sqrt(por_var(((P - Av) ** 2).mean(0))) / ref
                    err.setdefault((pot, ic, il), []).append(e)
    llaves = list(err)
    M = np.array([np.mean(err[k], 0) for k in llaves])
    mejor = [llaves[i] for i in M.argmin(0)]
    return mejor, [float(1 - M[:, j].min()) for j in range(4)]


def eofs(A, r):
    """Primeras r componentes principales (filas ortonormales) de A (n, 9800), y la varianza que explican."""
    A64 = A.astype(np.float64)
    w, U = np.linalg.eigh(A64 @ A64.T)
    o = np.argsort(w)[::-1][:r]
    E = (U[:, o].T @ A64) / np.sqrt(w[o])[:, None]
    return E.astype(np.float32), float(w[o].sum() / w.sum())


def ajustar(W, Y, t, nombre, quick=False):
    """W: ventanas (n, 3, 17, 13, 4) · Y: (n, 70, 35, 4) · t: horas 'YYYYMMDDHH' (UTC)."""
    configs, pots = CONFIGS[nombre]
    if quick:                              # solo para probar que todo corre: rejilla mínima
        configs, pots = configs[:1], pots[:1]
    t = np.asarray(t).astype(str)
    mejor, interno = seleccionar(W, Y, t, configs, pots)
    A, C, sd = objetivo(Y, t)
    eof, energia = eofs(A, R_EOF)
    Ar = A.astype(np.float64) @ eof.T.astype(np.float64)
    h = horas(t)
    miembros = []
    for k in sorted(set(mejor)):
        pot, ic, il = k
        r = rep_ajustar(W, pot)
        Z = rep_aplicar(r, W)
        alpha = next(_resolver(kernel(Z, h, Z, h, configs[ic]), Ar, [LAMBDAS[il]])).astype(np.float32)
        miembros.append(dict(r, Z=Z, h=h, alpha=alpha, vars=np.array([j for j in range(4) if mejor[j] == k]),
                             cfg=configs[ic], pot=pot, lam=float(LAMBDAS[il])))
    return dict(nombre=nombre, clim=C.astype(np.float32), sd=sd.astype(np.float32), eof=eof, miembros=miembros,
                info=dict(skill_interno=dict(zip(VARS, interno)), energia_eof=energia, r_eof=R_EOF, n_pca=N_PCA,
                          quick=quick, n_train=len(t)))


# ---------- predicción (solo numpy) ----------
def predecir(mod, W, t):
    hv = horas(t)
    P = np.zeros((len(W), 2450, 4), np.float32)
    for m in mod["miembros"]:
        Kv = kernel(rep_aplicar(m, W), hv, m["Z"], m["h"], m["cfg"])
        p = ((Kv @ m["alpha"]).astype(np.float32) @ mod["eof"]).reshape(-1, 2450, 4)
        P[..., m["vars"]] = p[..., m["vars"]]
    out = mod["clim"][hv] + P.reshape(-1, 70, 35, 4) * mod["sd"]
    out[..., 0] = out[..., 0].clip(0, 100)
    return out.astype(np.float32)


CAMPOS = ("mu", "sd", "V", "esc", "Z", "h", "alpha", "vars")


def guardar(mod, ruta):
    d = dict(clim=mod["clim"], sd=mod["sd"], eof=mod["eof"], n_miembros=len(mod["miembros"]),
             meta=json.dumps(dict(nombre=mod["nombre"], info=mod["info"],
                                  miembros=[dict(cfg=m["cfg"], pot=m["pot"], lam=m["lam"]) for m in mod["miembros"]])))
    for i, m in enumerate(mod["miembros"]):
        d.update({f"m{i}_{c}": m[c] for c in CAMPOS})
    np.savez_compressed(ruta, **d)


def cargar(ruta):
    z = np.load(ruta)
    meta = json.loads(str(z["meta"]))
    miembros = [dict({c: z[f"m{i}_{c}"] for c in CAMPOS}, **meta["miembros"][i]) for i in range(int(z["n_miembros"]))]
    return dict(nombre=meta["nombre"], info=meta["info"], clim=z["clim"], sd=z["sd"], eof=z["eof"], miembros=miembros)


# ---- CLI (no va al notebook) ----
if __name__ == "__main__":
    import os, sys, time
    from pathlib import Path
    RAIZ = Path(__file__).resolve().parent.parent
    tr, te = np.load(RAIZ / "data" / "train.npz"), np.load(RAIZ / "data" / "test.npz")
    t, tt = tr["times"].astype(str), te["times"].astype(str)
    if "--validar" in sys.argv:            # 3 cortes con la validación oficial del repo
        sys.path.insert(0, str(RAIZ / "train"))
        import pandas as pd
        from validacion import evaluar
        R = pd.concat([evaluar(lambda Xa, Ya, ta, Xv, tv, s, n=n: predecir(ajustar(Xa, Ya, ta, n), Xv, tv), n, (0,))
                       for n in CONFIGS])
        print(R.groupby(["modelo", "corte"], sort=False)[["skill"] + [f"skill_{v}" for v in VARS]].mean().round(3).to_string())
        sys.exit()
    W, Wt = ventanas(tr["X"], t), ventanas(te["X"], tt)
    (RAIZ / "salidas").mkdir(exist_ok=True); (RAIZ / "models").mkdir(exist_ok=True)
    for n in CONFIGS:
        t0 = time.time(); mod = ajustar(W, tr["Y"], t, n); t1 = time.time()
        P = predecir(mod, Wt, tt); t2 = time.time()
        np.save(RAIZ / "salidas" / f"{n}_test.npy", P)
        ruta = RAIZ / "models" / f"{n}.npz"; guardar(mod, ruta)
        t3 = time.time(); P2 = predecir(cargar(ruta), Wt, tt); t4 = time.time()
        print(f"{n}: ajuste {t1 - t0:.0f}s · predicción test {t2 - t1:.1f}s · cargar+predecir {t4 - t3:.1f}s · "
              f"{os.path.getsize(ruta) / 1e6:.1f} MB · dif. máx. al recargar {np.abs(P - P2).max()} · "
              f"bit a bit {np.array_equal(P, P2)} · forma {P.shape}")
        print("   ", json.dumps(mod["info"]), [(m["cfg"], m["pot"], m["lam"], m["vars"].tolist()) for m in mod["miembros"]])
