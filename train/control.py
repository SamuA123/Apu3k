"""Modelos de control por CPU (kernel ridge y ridge local por píxel), para comparar y ensamblar con la U-Net.

Uso (desde la raíz):  python train/control.py [modelo ...]      (sin argumentos: todos menos el starter)
                      python train/control.py --ensambles       (usa lo ya guardado en salidas/)

Los hiperparámetros se eligen por variable con dos cortes temporales internos del train; el tramo
evaluado nunca se usa. Entradas: solo la data oficial, ventana GFS t-2..t, hora y DEM.
"""
import os
os.environ.setdefault("CUDA_VISIBLE_DEVICES", "-1")          # la GPU es de la U-Net
for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "8")
import sys, time, zlib
from pathlib import Path
import numpy as np
import pandas as pd
from validacion import DATA, VARS, baseline_starter, climatologia, evaluar, horas

SALIDAS = Path(__file__).resolve().parent.parent / "salidas"
LAMBDAS = 10.0 ** np.arange(-4, 2.01, 0.5)


# ---------- utilidades ----------
def objetivo(Y, t):
    """Anomalía frente a la climatología horaria, normalizada por variable: (n, 9800)."""
    C = climatologia(Y, t)
    A = Y - C[horas(t)]
    sd = A.std((0, 1, 2))
    return (A / sd).reshape(len(Y), -1).astype(np.float32), C, sd


def internos(t, dias=14):
    """Dos cortes internos: los últimos `dias` días y los `dias` previos, con 24 h de separación."""
    ts = pd.to_datetime(t, format="%Y%m%d%H")
    for k in (1, 2):
        a = ts[-1] - pd.Timedelta(days=dias * k)
        b = a + pd.Timedelta(days=dias)
        tr = np.asarray(ts < a - pd.Timedelta(hours=24))
        va = np.asarray((ts > a) & (ts <= b))
        if tr.sum() > 300:
            yield np.where(tr)[0], np.where(va)[0]


def k_hora(ha, hb, ell):
    return np.exp(-2 * np.sin(np.pi * (ha[:, None] - hb[None]) / 24) ** 2 / ell ** 2)


def por_var(E):
    """(..., 9800) -> media por variable (la variable es el último eje del mapa)."""
    return E.reshape(E.shape[:-1] + (2450, 4)).mean(-2)


# ---------- kernels ----------
class Rep:
    """Estandariza por celda con el train y proyecta a PCA; pot=1 blanquea, pot=0 no."""
    def __init__(self, X, pot=0.0, n=80):
        F = X.reshape(len(X), -1).astype(np.float64)
        self.mu, self.sd = F.mean(0), F.std(0) + 1e-6
        F = (F - self.mu) / self.sd
        w, U = np.linalg.eigh(F @ F.T / len(F))               # dual: n < 2652 en todos los cortes
        o = np.argsort(w)[::-1][:n]
        w, U = w[o], U[:, o]
        self.V = F.T @ U / np.sqrt(w * len(F)) * w ** (-pot / 2)
        self.esc = np.sqrt(((F @ self.V) ** 2).sum(1).mean())

    def __call__(self, X):
        F = (X.reshape(len(X), -1) - self.mu) / self.sd
        return F @ self.V / self.esc                          # norma cuadrada media = 1


def kernel(Za, ha, Zb, hb, cfg):
    lin = Za @ Zb.T
    if cfg["tipo"] == "lin":
        base = lin
    else:
        d2 = (Za ** 2).sum(1)[:, None] + (Zb ** 2).sum(1)[None] - 2 * lin
        base = np.exp(-np.maximum(d2, 0) / (2 * cfg["ls"] ** 2))
    a = cfg.get("hora", 0.0)                                  # fracción que interactúa con la hora
    K = base * ((1 - a) + a * k_hora(ha, hb, cfg.get("ell", 1.0))) if a else base
    return K + 0.3                                            # intercepto regularizado


def krr_lambdas(K, Kv, Y, lams):
    """Predicciones para cada lambda con una sola descomposición."""
    s, U = np.linalg.eigh(K)
    s = np.maximum(s, 0)
    UY = U.T.astype(np.float32) @ Y
    KU = (Kv @ U).astype(np.float32)
    m = np.trace(K) / len(K)
    for l in lams:
        yield (KU / (s + l * m * len(K) / 100).astype(np.float32)) @ UY


def ajustar_krr(configs, pots):
    def fn(Xtr, Ytr, ttr, Xva, tva, semilla):
        err = {}
        for itr, iva in internos(ttr):
            Y, C, sd = objetivo(Ytr[itr], ttr[itr])
            Yv = ((Ytr[iva] - C[horas(ttr[iva])]) / sd).reshape(len(iva), -1).astype(np.float32)
            ref = np.sqrt(por_var((Yv ** 2).mean(0)))
            for pot in pots:
                R = Rep(Xtr[itr], pot)
                Z, Zv = R(Xtr[itr]), R(Xtr[iva])
                for ic, cfg in enumerate(configs):
                    K = kernel(Z, horas(ttr[itr]), Z, horas(ttr[itr]), cfg)
                    Kv = kernel(Zv, horas(ttr[iva]), Z, horas(ttr[itr]), cfg)
                    for il, P in enumerate(krr_lambdas(K, Kv, Y, LAMBDAS)):
                        e = np.sqrt(por_var(((P - Yv) ** 2).mean(0))) / ref
                        err.setdefault((pot, ic, il), []).append(e)
        llaves = list(err)
        M = np.array([np.mean(err[k], 0) for k in llaves])    # (opciones, 4 variables)
        mejor = [llaves[i] for i in M.argmin(0)]
        print("   interno:", {v: (k[0], configs[k[1]], f"lam={LAMBDAS[k[2]]:.1e}", round(float(1 - M[:, j].min()), 3))
                              for j, (v, k) in enumerate(zip(VARS, mejor))}, flush=True)
        Y, C, sd = objetivo(Ytr, ttr)
        P = np.empty((len(Xva), 2450, 4), np.float32)
        for k in set(mejor):
            R = Rep(Xtr, k[0])
            Z, Zv = R(Xtr), R(Xva)
            K = kernel(Z, horas(ttr), Z, horas(ttr), configs[k[1]])
            Kv = kernel(Zv, horas(tva), Z, horas(ttr), configs[k[1]])
            p = next(krr_lambdas(K, Kv, Y, [LAMBDAS[k[2]]])).reshape(-1, 2450, 4)
            for j in range(4):
                if mejor[j] == k:
                    P[..., j] = p[..., j]
        out = C[horas(tva)] + P.reshape(-1, 70, 35, 4) * sd
        out[..., 0] = out[..., 0].clip(0, 100)
        return out.astype(np.float32)
    return fn


# ---------- ridge local por píxel ----------
def matriz_interp(st):
    """(2450, 221): interpolación bilineal de la grilla GFS (fila 0 = norte) a la WRF (fila 0 = sur)."""
    fi = np.interp(-st["wrf_lats"], -st["gfs_lats"], np.arange(17))
    fj = np.interp(st["wrf_lons"], st["gfs_lons"], np.arange(13))
    W = np.zeros((70 * 35, 17 * 13), np.float32)
    for r in range(70):
        for c in range(35):
            i, j = int(min(fi[r], 15)), int(min(fj[c], 11))
            a, b = fi[r] - i, fj[c] - j
            for di, wa in ((0, 1 - a), (1, a)):
                for dj, wb in ((0, 1 - b), (1, b)):
                    W[r * 35 + c, (i + di) * 13 + j + dj] += wa * wb
    return W


def locales(X, st, W, dem):
    """Predictores por píxel (n, 2450, p): 4 variables en t, su cambio, gradientes GFS, rapidez y, si dem, ascenso."""
    g = X.reshape(len(X), 3, 221, 4)
    at, d, gr = g[:, 2], g[:, 2] - g[:, 0], X[:, 2]
    gx = np.gradient(gr, axis=2).reshape(len(X), 221, 4)
    gy = -np.gradient(gr, axis=1).reshape(len(X), 221, 4)
    F = [np.einsum("pc,ncv->npv", W, q, optimize=True) for q in (at, d, gx, gy)]
    u, v = F[0][..., 2], F[0][..., 3]
    rap = np.hypot(u, v)
    ex = [rap, u * rap, v * rap]
    if dem:
        # u*sx + v*sy ya lo generan u y v por píxel; lo no lineal es su parte positiva y negativa
        sy, sx = np.gradient(st["dem"].astype(np.float32) / 3000.0)
        w = u * sx.ravel() + v * sy.ravel()
        ex += [np.maximum(w, 0), np.maximum(-w, 0)]
    return np.concatenate(F + [np.stack(ex, -1)], -1).astype(np.float32)


def ridge_local(dem, armonicos=2):
    lam = 10.0 ** np.arange(0, 4.6, 0.5)

    def diseno(F, mu, sd, h):
        Z = (F - mu) / sd
        ang = 2 * np.pi * h / 24
        arm = [np.ones(len(h))] + [f(k * ang) for k in range(1, armonicos + 1) for f in (np.sin, np.cos)]
        return np.concatenate([Z * a[:, None, None].astype(np.float32) for a in arm], -1)

    def ajusta(F, Ya, h, Fv, hv, lams):
        mu, sd = F.mean(0), F.std(0) + 1e-5
        Yp = Ya.reshape(len(F), 2450, 4)
        out = np.empty((len(lams), len(Fv), 2450, 4), np.float32)
        for s in range(0, 2450, 70):                          # por bloques, para no agotar la RAM
            q = slice(s, s + 70)
            D = diseno(F[:, q], mu[q], sd[q], h).transpose(1, 0, 2).astype(np.float64)
            Dv = diseno(Fv[:, q], mu[q], sd[q], hv).transpose(1, 0, 2).astype(np.float64)
            G = D.transpose(0, 2, 1) @ D
            B = D.transpose(0, 2, 1) @ Yp[:, q].transpose(1, 0, 2)
            e, V = np.linalg.eigh(G)
            VB, DV = V.transpose(0, 2, 1) @ B, Dv @ V
            for i, l in enumerate(lams):
                out[i][:, q] = (DV @ (VB / (e + l)[..., None])).transpose(1, 0, 2)
        return out

    def fn(Xtr, Ytr, ttr, Xva, tva, semilla):
        st = np.load(DATA / "static.npz")
        W = matriz_interp(st)
        F, Fv, err = locales(Xtr, st, W, dem), locales(Xva, st, W, dem), []
        for itr, iva in internos(ttr):
            Y, C, sd = objetivo(Ytr[itr], ttr[itr])
            Yv = ((Ytr[iva] - C[horas(ttr[iva])]) / sd).reshape(len(iva), 2450, 4)
            P = ajusta(F[itr], Y, horas(ttr[itr]), F[iva], horas(ttr[iva]), lam)
            err.append([np.sqrt(((p - Yv) ** 2).mean((0, 1)) / (Yv ** 2).mean((0, 1))) for p in P])
        E = np.mean(err, 0)
        b = E.argmin(0)
        print("   interno:", dict(zip(VARS, [(f"lam={lam[i]:.0f}", round(float(1 - E[i, j]), 3)) for j, i in enumerate(b)])), flush=True)
        Y, C, sd = objetivo(Ytr, ttr)
        us = sorted(set(b))
        P = ajusta(F, Y, horas(ttr), Fv, horas(tva), lam[us])
        Q = np.stack([P[us.index(b[j])][..., j] for j in range(4)], -1)
        out = C[horas(tva)] + Q.reshape(-1, 70, 35, 4) * sd
        out[..., 0] = out[..., 0].clip(0, 100)
        return out.astype(np.float32)
    return fn


# ---------- catálogo ----------
def catalogo():
    lin_h = [dict(tipo="lin", hora=a, ell=e) for a in (0.5, 0.9) for e in (0.7, 1.4)]
    rbf = [dict(tipo="rbf", ls=l) for l in (0.7, 1.4, 2.8)]
    rbf_h = [dict(tipo="rbf", ls=l, hora=a, ell=1.0) for l in (0.7, 1.4, 2.8) for a in (0.5, 0.9)]
    return {
        "krr_lineal": ajustar_krr([dict(tipo="lin")], [0.0, 0.5]),
        "krr_lin_hora": ajustar_krr(lin_h, [0.0, 0.5]),
        "krr_rbf": ajustar_krr(rbf, [0.0, 0.5]),
        "krr_rbf_hora": ajustar_krr(rbf_h, [0.0, 0.5]),
        "local_ridge": ridge_local(False),
        "local_ridge_dem": ridge_local(True),
        "starter_cpu": baseline_starter,
    }


def con_cache(nombre, fn):
    def g(Xtr, Ytr, ttr, Xva, tva, s):
        SALIDAS.mkdir(exist_ok=True)
        firma = zlib.crc32(("".join(tva) + str(len(ttr))).encode())
        f = SALIDAS / f"{nombre}_{firma:08x}_s{s}.npy"
        if not f.exists():
            t0 = time.time()
            np.save(f, fn(Xtr, Ytr, ttr, Xva, tva, s).astype(np.float32))
            print(f"   {nombre}: {time.time() - t0:.0f}s", flush=True)
        return np.load(f)
    return g


def tabla(R):
    c = ["skill"] + [f"skill_{v}" for v in VARS]
    return R.groupby(["modelo", "corte"], sort=False)[c].mean().round(3).to_string()


if __name__ == "__main__":
    cat = catalogo()
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if "--ensambles" in sys.argv:
        cs = {k: con_cache(k, f) for k, f in cat.items()}

        def media(ns):
            return lambda *a: np.mean([cs[n](*a) for n in ns], 0)
        grupos = [["krr_lin_hora", "starter_cpu"], ["krr_rbf_hora", "starter_cpu"],
                  ["krr_rbf_hora", "local_ridge"], ["krr_rbf_hora", "local_ridge", "starter_cpu"]]
        R = pd.concat([evaluar(media(g), "+".join(g), (0,)) for g in grupos])
    else:
        R = pd.concat([evaluar(con_cache(k, cat[k]), k, (0,)) for k in (args or [k for k in cat if k != "starter_cpu"])])
    print(tabla(R))
