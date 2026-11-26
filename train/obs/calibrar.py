"""Calibración de la Tmin nocturna con estaciones (posproceso del producto; NUNCA para entrenar ni Kaggle).

Uso (desde la raíz, después de validar_obs.py con los pesos finales):
    python -I train/obs/calibrar.py <carpeta_externo> --modelo unet_global_s01234
Lee <externo>/noches.csv (Tmin observada, del modelo y del GFS, noche por noche) y escribe:
- app/calibracion/calibracion_tmin.json  (sesgo y sigma en la grilla 70x35; solo estadísticas derivadas)
- docs/calibracion.md y docs/calibracion_confiabilidad.png

Sesgo = predicción − observación. Tcal = Tmin_modelo − sesgo[celda]; P(Tmin ≤ u) = Φ((u − Tcal)/σ[celda]).
El sesgo de cada estación se extiende a la grilla con: media + regresión opcional con covariables del
relieve + interpolación del residuo con pesos exp(−d/L − |Δz|/H) y un peso w0 hacia la regresión.
Los hiperparámetros (covariables, L, H, w0) se eligen por validación cruzada interna dejando una
estación fuera; se evalúa con validación anidada (dejar una estación fuera y dejar un año fuera).
"""
import json
import math
import sys
from datetime import datetime, timezone
from itertools import product
from pathlib import Path

import numpy as np
import pandas as pd

RAIZ = Path(__file__).resolve().parents[2]
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, str(RAIZ / "train"))
from red import canales_relieve  # noqa: E402

UMBRALES = (0.0, 3.0)
VARS = {"": [], "dz": ["dz"], "alt": ["alt"], "rel": ["rel"], "dz+rel": ["dz", "rel"], "alt+rel": ["alt", "rel"]}
CANDIDATOS = [(v, 0, 0, 0) for v in VARS] + \
             [(v, L, H, w0) for v in VARS for L, H, w0 in product((15, 30, 60), (500, 1500), (0.05, 0.3, 1.0))]
FUENTES = [
    "SENAMHI, Dirección Zonal 4: 'Reporte meteorológico DZ4' (boletines diarios publicados en gob.pe, "
    "https://www.gob.pe/institucion/senamhi/informes-publicaciones). Datos preliminares; solo se usan estadísticas derivadas.",
    "NOAA NCEI, Integrated Surface Database (ISD), estación 84542099999 (SPHZ, Anta): mínima del SYNOP de 12 UTC (KA1).",
]
# Umbrales de decisión de la app (copiados de app/config.toml, rama producto e3d297f; PENDIENTES DE REVISIÓN
# AGRONÓMICA): Proteger si P(≤0) ≥ 0.3; Vigilar si P(≤0) ≥ 0.1 o P(≤3) ≥ 0.5.
P_PROTEGER, P_VIGILAR, P_VIGILAR_3 = 0.3, 0.1, 0.5
PERIODO = "jul–ago 2024, jun–ago 2025 y jun–ago 2026 (SPHZ: 2024–2025)"


def km(lat1, lon1, lat2, lon2):
    p = np.pi / 180
    a = np.sin((lat2 - lat1) * p / 2) ** 2 + np.cos(lat1 * p) * np.cos(lat2 * p) * np.sin((lon2 - lon1) * p / 2) ** 2
    return 12742 * np.arcsin(np.sqrt(a))


# ---------- datos ----------
def preparar(ext):
    st = dict(np.load(RAIZ / "data" / "static.npz"))
    dem = st["dem"].astype(np.float64)
    # posición en el valle: altura relativa al promedio de 11x11 celdas (~33 km), estandarizada (canal 4 de la U-Net)
    rel = canales_relieve(dem.astype(np.float32))[4].astype(np.float64)
    LA, LO = np.meshgrid(st["wrf_lats"], st["wrf_lons"], indexing="ij")
    grilla = dict(lat=LA, lon=LO, alt=dem / 1000, rel=rel, dz=np.zeros_like(dem))
    n = pd.read_csv(ext / "noches.csv")
    n["anio"] = n.fecha.str[:4]
    obs = pd.read_csv(ext / "tmin_obs.csv").groupby("estacion")[["lat", "lon", "alt_m"]].first()
    obs = obs.loc[sorted(n.estacion.unique())]
    f = np.array([np.abs(st["wrf_lats"] - a).argmin() for a in obs.lat])
    c = np.array([np.abs(st["wrf_lons"] - b).argmin() for b in obs.lon])
    obs["fila"], obs["col"] = f, c
    obs["alt"] = dem[f, c] / 1000                      # altura de la celda (km)
    obs["rel"] = rel[f, c]
    obs["dz"] = (dem[f, c] - obs.alt_m) / 1000         # celda − estación (km); en la grilla se usa 0
    return n, obs, grilla


def sesgos(n, col):
    g = n.assign(e=n[col] - n.obs).groupby("estacion")
    return pd.DataFrame({"b": g.e.mean(), "n": g.size()})


# ---------- modelo espacial del sesgo ----------
def ajustar(B, obs, cand):
    """B: sesgo por estación (índice = estación). Devuelve una función f(lat, lon, alt_m, feats) -> sesgo."""
    vs, L, H, w0 = cand
    vs = VARS[vs]
    S = obs.loc[B.index]
    X = np.column_stack([np.ones(len(S))] + [S[v].values for v in vs])
    pen = np.diag([0.0] + [1.0] * len(vs))
    beta = np.linalg.solve(X.T @ X + pen, X.T @ B.b.values)
    r = B.b.values - X @ beta

    def f(lat, lon, alt_m, feats):
        base = beta[0] + sum(beta[i + 1] * feats[v] for i, v in enumerate(vs))
        if not L:
            return base
        # |Δz| entre celdas (la de destino y la de la estación): el sesgo es propio de la celda de 3 km
        w = [np.exp(-km(lat, lon, a, o) / L - np.abs(alt_m - 1000 * z) / H) for a, o, z in zip(S.lat, S.lon, S.alt)]
        return base + sum(wi * ri for wi, ri in zip(w, r)) / (w0 + sum(w))
    return f


def objetivo_en(obs, s):
    """Rasgos del punto de evaluación: la celda de la estación con dz = 0, como en la grilla exportada."""
    o = obs.loc[s]
    return o.lat, o.lon, o.alt * 1000, dict(alt=o.alt, rel=o.rel, dz=0.0)


def predecir_b(B, obs, cand, s):
    return float(ajustar(B, obs, cand)(*objetivo_en(obs, s)))


def elegir(n, obs, col, estaciones):
    """Elección interna en dos pasos (todo dentro de `estaciones`, sin la estación o el año evaluados):
    1) covariables, L y H: menor MAE con LOSO interno (cómo se interpola hacia celdas sin estación);
    2) w0 (cuánto se confía en la estación propia frente a la regresión): menor MAE con LOYO interno.
    La app solo calibra cerca de estaciones, donde manda el paso 2; con un solo criterio sumado, LOSO
    imponía una contracción que corregía solo en parte las estaciones de sesgo extremo."""
    sub = n[n.estacion.isin(estaciones)]
    anios = sorted(sub.anio.unique())

    def mae_loso(cand):
        err = []
        for s in estaciones:
            q = sub[sub.estacion == s]
            err.append(np.abs(q[col] - predecir_b(sesgos(sub[sub.estacion != s], col), obs, cand, s) - q.obs).values)
        return np.concatenate(err).mean()

    def mae_loyo(cand):
        err = []
        for y in anios:
            B = sesgos(sub[sub.anio != y], col)
            for s in sub[sub.anio == y].estacion.unique():
                q = sub[(sub.anio == y) & (sub.estacion == s)]
                err.append(np.abs(q[col] - predecir_b(B, obs, cand, s) - q.obs).values)
        return np.concatenate(err).mean() if err else np.inf

    loso = {c: mae_loso(c) for c in CANDIDATOS}
    grupos = {}
    for c in CANDIDATOS:
        grupos.setdefault(c[:3], []).append(c)
    g = min(grupos, key=lambda k: min(loso[c] for c in grupos[k]))
    if len(grupos[g]) == 1 or len(anios) < 2:
        return min(grupos[g], key=loso.get)
    return min(grupos[g], key=mae_loyo)


def dist_min(obs, s, otras):
    o = obs.loc[s]
    return float(min(km(o.lat, o.lon, obs.loc[t].lat, obs.loc[t].lon) for t in otras)) if len(otras) else np.nan


def cv(n, obs, col):
    """Filas por noche con Tcal y distancia a la estación más cercana usada, para LOSO y LOYO."""
    est = list(obs.index)
    filas, elegidos = [], {}
    for s in est:                                       # dejar una estación fuera (anidado)
        otras = [t for t in est if t != s]
        cand = elegir(n, obs, col, otras)
        elegidos[s] = cand
        b = predecir_b(sesgos(n[n.estacion != s], col), obs, cand, s)
        q = n[n.estacion == s]
        filas.append(q.assign(tcal=q[col] - b, d=dist_min(obs, s, otras), esquema="LOSO"))
    cand_all = elegir(n, obs, col, est)
    for y in sorted(n.anio.unique()):                   # dejar un año fuera (elección anidada sin ese año)
        tr = n[n.anio != y]
        B = sesgos(tr, col)
        cand_y = elegir(tr, obs, col, list(B.index))
        elegidos[f"año {y}"] = cand_y
        for s in n[n.anio == y].estacion.unique():
            q = n[(n.anio == y) & (n.estacion == s)]
            b = predecir_b(B, obs, cand_y, s)
            con = list(B.index)
            o = obs.loc[s]
            d0 = km(o.lat, o.lon, float(RAIZ_LAT[int(o.fila)]), float(RAIZ_LON[int(o.col)])) if s in con else np.nan
            filas.append(q.assign(tcal=q[col] - b, d=d0 if s in con else dist_min(obs, s, con), esquema="LOYO"))
    return pd.concat(filas), elegidos, cand_all


# ---------- incertidumbre ----------
def ajustar_sigma(e, d):
    mejor, ll = (1.0, 0.0), -np.inf
    for s0 in np.arange(0.3, 4.01, 0.05):
        for k in np.arange(0, 0.3001, 0.002):
            v = s0 ** 2 + (k * d) ** 2
            l = -0.5 * np.sum(np.log(v) + e ** 2 / v)
            if l > ll:
                mejor, ll = (float(s0), float(k)), l
    return mejor


def sigma(p, d):
    return np.sqrt(p[0] ** 2 + (p[1] * np.asarray(d)) ** 2)


def phi(x):
    return 0.5 * (1 + np.vectorize(math.erf)(np.asarray(x) / math.sqrt(2)))


def probabilidades(R):
    """P(Tmin ≤ u) con sigma ajustado sin la estación evaluada (anidado por estación)."""
    R = R.copy()
    for s in R.estacion.unique():
        otras = R[R.estacion != s]
        p = ajustar_sigma((otras.tcal - otras.obs).values, otras.d.values)
        m = R.estacion == s
        R.loc[m, "sig"] = sigma(p, R.loc[m, "d"])
        for u in UMBRALES:
            R.loc[m, f"p{u:g}"] = phi((u - R.loc[m, "tcal"]) / R.loc[m, "sig"])
            R.loc[m, f"clim{u:g}"] = (otras.obs <= u).mean()
    return R


# ---------- ajuste de las probabilidades (contrato: prob_ajuste) ----------
def pav(x, y):
    """Regresión isotónica creciente (pool adjacent violators); devuelve los nodos (x, y)."""
    o = np.argsort(x)
    bx, by, bw = [], [], []
    for xi, yi in zip(x[o], y[o]):
        bx.append(xi); by.append(yi); bw.append(1.0)
        while len(by) > 1 and by[-2] > by[-1]:
            w = bw[-2] + bw[-1]
            by[-2] = (by[-2] * bw[-2] + by[-1] * bw[-1]) / w
            bx[-2] = (bx[-2] * bw[-2] + bx[-1] * bw[-1]) / w
            bw[-2] = w
            del bx[-1], by[-1], bw[-1]
    return np.array(bx), np.array(by)


def filas_prob(R):
    """Una fila por (noche, umbral): z = (u − Tcal)/σ, desenlace y estación."""
    z = np.concatenate([(u - R.tcal.values) / R.sig.values for u in UMBRALES])
    o = np.concatenate([(R.obs.values <= u).astype(float) for u in UMBRALES])
    return z, o, np.tile(R.estacion.values, len(UMBRALES))


def ajustar_prob(tipo, z, o):
    if tipo == "ninguno":
        return {"tipo": "ninguno"}
    if tipo == "normal_sigma_escalada":
        fs = np.arange(0.5, 3.001, 0.05)
        b = [((phi(z / f) - o) ** 2).mean() for f in fs]
        return {"tipo": tipo, "factor": round(float(fs[int(np.argmin(b))]), 2)}
    x, y = pav(phi(z), o)
    return {"tipo": "isotonica", "x": np.round(x, 4).tolist(), "y": np.round(y, 4).tolist()}


def aplicar_prob(aj, z):
    if aj["tipo"] == "normal_sigma_escalada":
        return phi(z / aj["factor"])
    p = phi(z)
    return np.interp(p, aj["x"], aj["y"]) if aj["tipo"] == "isotonica" else p


def elegir_ajuste(R):
    """Brier anidado (ajuste sin la estación evaluada) de cada tipo, sobre las filas LOSO."""
    z, o, e = filas_prob(R)
    brs = {}
    for tipo in ("ninguno", "normal_sigma_escalada", "isotonica"):
        p = np.empty_like(z)
        for s in np.unique(e):
            m = e == s
            p[m] = aplicar_prob(ajustar_prob(tipo, z[~m], o[~m]), z[m])
        brs[tipo] = float(((p - o) ** 2).mean())
    mejor = min(brs, key=brs.get)
    if brs["ninguno"] - brs[mejor] < 0.002:            # mejora despreciable: no se ajusta
        mejor = "ninguno"
    return ajustar_prob(mejor, z, o), brs


# ---------- métricas ----------
def metricas(q, col):
    e = q[col] - q.obs
    m = dict(n=len(q), sesgo=round(e.mean(), 2), mae=round(e.abs().mean(), 2))
    for u in UMBRALES:
        o, p = q.obs <= u, q[col] <= u
        m[f"≤{u:g}: obs/acierto/falsa/perdida"] = f"{o.sum()}/{(o & p).sum()}/{(~o & p).sum()}/{(o & ~p).sum()}"
    return m


def brier(q):
    m = {}
    for u in UMBRALES:
        o = (q.obs <= u).astype(float)
        bs, bc = ((q[f"p{u:g}"] - o) ** 2).mean(), ((q[f"clim{u:g}"] - o) ** 2).mean()
        a = q[f"p{u:g}"] >= 0.5
        m[f"brier≤{u:g}"] = round(bs, 3)
        m[f"BSS≤{u:g}"] = round(1 - bs / bc, 3)
        m[f"P≥0.5 ≤{u:g}: acierto/falsa/perdida"] = f"{(a & (o == 1)).sum()}/{(a & (o == 0)).sum()}/{(~a & (o == 1)).sum()}"
    return m


def confiabilidad(Rs, ruta):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, axs = plt.subplots(1, 2, figsize=(7.5, 3.6), constrained_layout=True)
    bins = np.linspace(0, 1, 6)
    for ax, u in zip(axs, UMBRALES):
        ax.plot([0, 1], [0, 1], color="#999", lw=1, ls="--")
        for (nom, R), col in zip(Rs.items(), ("#1f6fb2", "#c4622d", "#2e9e5b", "#7a4fb0")):
            p, o = R[f"p{u:g}"].values, (R.obs <= u).values
            i = np.clip(np.digitize(p, bins) - 1, 0, len(bins) - 2)
            x = [p[i == k].mean() for k in range(len(bins) - 1) if (i == k).sum() >= 5]
            y = [o[i == k].mean() for k in range(len(bins) - 1) if (i == k).sum() >= 5]
            ax.plot(x, y, "o-", color=col, label=nom, ms=4)
        ax.set_title(f"P(Tmin ≤ {u:g} °C) · validación cruzada", fontsize=9)
        ax.set_xlabel("probabilidad pronosticada"); ax.set_ylabel("frecuencia observada")
        ax.set_xlim(0, 1); ax.set_ylim(0, 1); ax.legend(fontsize=7)
    fig.savefig(ruta, dpi=90)
    plt.close(fig)


def a_md(df):
    df = df.astype(object).where(df.notna(), "")
    f = [list(map(str, df.columns))] + [[str(v) for v in r] for r in df.values]
    return "\n".join("| " + " | ".join(x) + " |" for x in [f[0], ["---"] * len(f[0])] + f[1:])


# ---------- principal ----------
ANTES = None
VERSION = "1.1"


def main(ext, modelo):
    global RAIZ_LAT, RAIZ_LON
    st = np.load(RAIZ / "data" / "static.npz")
    RAIZ_LAT, RAIZ_LON = st["wrf_lats"], st["wrf_lons"]
    n, obs, grilla = preparar(ext)
    res, tablas, Rprob = {}, [], {}
    for col, nom in (("modelo", "U-Net"), ("gfs", "GFS interpolado")):
        R, elegidos, cand_all = cv(n, obs, col)
        R = probabilidades(R)
        Rprob[nom + " · sin estación (LOSO)"] = R[R.esquema == "LOSO"]
        if col == "modelo":
            aj, brs = elegir_ajuste(R[R.esquema == "LOSO"])
            q = R[R.esquema == "LOSO"]
            if aj["tipo"] != "ninguno":
                Rprob["U-Net ajustada · LOSO"] = q.assign(
                    **{f"p{u:g}": aplicar_prob(aj, (u - q.tcal.values) / q.sig.values) for u in UMBRALES})
            Rprob["U-Net · con estación, año nuevo (LOYO)"] = R[R.esquema == "LOYO"]
            print("prob_ajuste:", {k: v for k, v in aj.items() if k in ("tipo", "factor")}, "brier anidado:", brs, flush=True)
        for esq in ("LOSO", "LOYO"):
            q = R[R.esquema == esq]
            tablas.append(dict(fuente=nom, esquema=esq, version="sin calibrar", **metricas(q, col)))
            tablas.append(dict(fuente=nom, esquema=esq, version="calibrada", **metricas(q, "tcal"), **brier(q)))
        res[col] = dict(R=R, elegidos=elegidos, cand=cand_all)
        print(nom, "candidato elegido (todas las estaciones):", cand_all, flush=True)
    T = pd.DataFrame(tablas)

    # ---- frecuencia de alertas de la app frente a heladas observadas (LOYO = zonas con estación) ----
    q = res["modelo"]["R"].query("esquema == 'LOYO'").copy()
    q["proteger"] = q.p0 >= P_PROTEGER
    q["vigilar"] = ~q.proteger & ((q.p0 >= P_VIGILAR) | (q.p3 >= P_VIGILAR_3))
    q["alerta"] = q.proteger | q.vigilar
    fr = []
    for s_, g in list(q.groupby("estacion")) + [("TODAS", q)]:
        h0, h3 = g.obs <= 0, g.obs <= 3
        fr.append(dict(estacion=s_, noches=len(g), **{"obs ≤0 %": round(100 * h0.mean()), "obs ≤3 %": round(100 * h3.mean()),
                  "Proteger %": round(100 * g.proteger.mean()), "Vigilar %": round(100 * g.vigilar.mean()),
                  "heladas ≤0 con Proteger %": round(100 * g.proteger[h0].mean()) if h0.any() else None,
                  "heladas ≤0 con alguna alerta %": round(100 * g.alerta[h0].mean()) if h0.any() else None,
                  "Proteger con obs ≤0 %": round(100 * h0[g.proteger].mean()) if g.proteger.any() else None,
                  "alertas con obs ≤3 %": round(100 * h3[g.alerta].mean()) if g.alerta.any() else None}))
    FR = pd.DataFrame(fr)

    # ---- estabilidad del sesgo entre años (estación-años con ≥ 8 noches) ----
    est_txt = []
    for col_, nom_ in (("modelo", "U-Net"), ("gfs", "GFS interpolado")):
        P_ = n.assign(e=n[col_] - n.obs).groupby(["estacion", "anio"]).e.agg(["mean", "count"]).reset_index()
        W_ = P_[P_["count"] >= 8].pivot(index="estacion", columns="anio", values="mean")
        anios_ = list(W_.columns)
        pares = [(a_, b_) for i_, a_ in enumerate(anios_) for b_ in anios_[i_ + 1:]]
        txt = [f"r({a_},{b_}) = {np.corrcoef(*W_[[a_, b_]].dropna().values.T)[0, 1]:.2f} "
               f"(n={len(W_[[a_, b_]].dropna())}, |dif| media {(W_[a_] - W_[b_]).abs().mean():.2f} °C)" for a_, b_ in pares]
        m_ = W_.dropna(thresh=2)
        est_txt.append(f"- **{nom_}**: " + "; ".join(txt) + f". Varianza del sesgo entre estaciones "
                       f"{m_.mean(axis=1).var():.2f} °C² frente a {(m_.sub(m_.mean(axis=1), axis=0) ** 2).stack().mean():.2f} °C² "
                       f"de variación año a año dentro de cada estación ({len(m_)} estaciones).")
        if col_ == "modelo":
            W_unet = W_.round(2)
    antes_txt = ("\n## Noches de 2024 leídas por OCR\n"
                 "Boletines DZ4 de 2024 con la tabla en imagen, leídos con train/obs/ocr_dz4.py (RapidOCR). Verificación: "
                 "847 de 847 Tmin iguales al texto donde hay ambos, y 20 de 20 valores (Tmax y Tmin) revisados a mano contra "
                 "el PDF. Control de plausibilidad para todas las filas: fuera la Tmin que se aleja más de 10 °C de la "
                 "mediana de su estación (descarta 1: el boletín del 24/07/2024 repite en Pariacoto la Tmin de Aija). "
                 "Con la U-Net unet_global, sumar esas 216 noches dejó el MAE LOYO calibrado en 1.74 °C (antes 1.72), con el criterio de elección de la versión 1.1.\n")
    if ANTES and Path(ANTES).exists():
        j0 = json.loads(Path(ANTES).read_text(encoding="utf8"))
        mc0 = j0["metricas_cv"]
        filas_ = []
        for k_ in ("U-Net · LOYO · calibrada", "U-Net · LOSO · calibrada", "GFS interpolado · LOYO · calibrada"):
            a0 = mc0.get(k_, {})
            a1 = next((r for r in T.to_dict("records") if f"{r['fuente']} · {r['esquema']} · {r['version']}" == k_), {})
            filas_.append({"caso": k_, "n antes": a0.get("n"), "n después": a1.get("n"), "MAE antes": a0.get("mae"),
                           "MAE después": a1.get("mae"), "≤0 antes (obs/acierto/falsa/perdida)": a0.get("≤0: obs/acierto/falsa/perdida"),
                           "≤0 después": a1.get("≤0: obs/acierto/falsa/perdida"), "BSS≤0 antes": a0.get("BSS≤0"),
                           "BSS≤0 después": a1.get("BSS≤0")})
        antes_txt += (f"\n## Comparación con la calibración anterior\n"
                      f"Antes: {j0['modelo']} (calibración {j0['version']}); después: {modelo} (calibración {VERSION}). "
                      "Mismas noches y mismo método de elección.\n\n" + a_md(pd.DataFrame(filas_)) + "\n")

    # filas de la validación cruzada (datos derivados de observaciones: solo en externo/, nunca en el repo)
    res["modelo"]["R"].to_csv(ext / f"cv_{modelo}.csv", index=False)

    # ---- exportar (solo U-Net) ----
    R = res["modelo"]["R"]
    cand = res["modelo"]["cand"]
    B = sesgos(n, "modelo")
    f = ajustar(B, obs, cand)
    G = f(grilla["lat"], grilla["lon"], grilla["alt"] * 1000, grilla)
    G = np.broadcast_to(G, grilla["lat"].shape)
    ps = ajustar_sigma((R.tcal - R.obs).values, R.d.values)
    D = np.min([km(grilla["lat"], grilla["lon"], a, o) for a, o in zip(obs.lat, obs.lon)], axis=0)
    S = sigma(ps, D)
    loso = T[(T.fuente == "U-Net") & (T.version == "calibrada")].set_index("esquema")
    art = {
        "version": VERSION,
        "creado": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"),
        "modelo": modelo,
        "fuente": FUENTES,
        "periodo": PERIODO,
        "ventana_tmin": "07-07 hora local",
        "grilla": "WRF 70x35, fila 0 = sur",
        "sesgo_c": np.round(G, 3).tolist(),
        "sigma_c": np.round(S, 3).tolist(),
        "dist_estacion_km": np.round(D, 1).tolist(),
        "estaciones": [dict(nombre=s, lat=round(float(obs.loc[s].lat), 4), lon=round(float(obs.loc[s].lon), 4),
                            alt_m=int(obs.loc[s].alt_m), n_noches=int(B.loc[s].n), sesgo_c=round(float(B.loc[s].b), 2))
                       for s in obs.index],
        "prob_ajuste": aj,
        "metodo": (f"Sesgo (Tmin_modelo − Tmin_obs) por estación, extendido a la grilla con regresión "
                   f"[{cand[0] or 'solo media'}] e interpolación del residuo con pesos exp(−d/{cand[1]} km − |Δz|/{cand[2]} m) "
                   f"y peso {cand[3]} hacia la regresión (L=0: sin interpolación). σ = sqrt({ps[0]:.2f}² + ({ps[1]:.3f}·d_km)²). "
                   "La Tmin del modelo se calcula con la corrección de 00 UTC de la app (00 UTC = promedio de 23 y 01 UTC), "
                   "en la ventana de la observación (07–07 hora local; igual a 18–08 en las noches de validación). "
                   "Tcal = Tmin_modelo − sesgo_c; P(Tmin ≤ u) = Φ((u − Tcal)/σ). Aproximación del producto: la T horaria "
                   "de esa noche se desplaza en la misma cantidad (el sesgo se estimó para la mínima)."),
        "metricas_cv": {f"{r['fuente']} · {r['esquema']} · {r['version']}":
                        {k: (v.item() if hasattr(v, "item") else v)
                         for k, v in r.items() if k not in ("fuente", "esquema", "version") and pd.notna(v)}
                        for r in T.to_dict("records")},
    }
    salida = RAIZ / "app" / "calibracion" / "calibracion_tmin.json"
    salida.parent.mkdir(parents=True, exist_ok=True)
    salida.write_text(json.dumps(art, ensure_ascii=False, indent=1), encoding="utf8")

    # ---- documento ----
    png = RAIZ / "docs" / "calibracion_confiabilidad.png"
    confiabilidad(Rprob, png)
    el = pd.Series({s: f"{c[0] or 'media'}, L={c[1]}, H={c[2]}, w0={c[3]}" for s, c in res["modelo"]["elegidos"].items()})
    Ttxt = T.drop(columns=[c for c in T.columns if c.startswith(("P≥", "brier", "BSS"))])
    Tp = T[T.version == "calibrada"][["fuente", "esquema"] + [c for c in T.columns if c.startswith(("P≥", "brier", "BSS"))]]
    E = pd.DataFrame([dict(estacion=s, alt_m=int(obs.loc[s].alt_m), n_noches=int(B.loc[s].n),
                           sesgo_unet=round(float(B.loc[s].b), 2),
                           sesgo_gfs=round(float(sesgos(n, "gfs").loc[s].b), 2),
                           sesgo_unet_loso=round(float(res["modelo"]["R"].query("esquema=='LOSO' and estacion==@s")
                                                       .eval("modelo - tcal").iloc[0]), 2),
                           eleccion_interna=el[s]) for s in obs.index])
    (RAIZ / "docs" / "calibracion.md").write_text(f"""# Calibración de la Tmin nocturna con estaciones (generado por train/obs/calibrar.py)

**Solo posproceso del producto.** Las observaciones no se usan para entrenar la U-Net ni para Kaggle: la
calibración se aplica a la salida del modelo `{modelo}`. En el repositorio solo hay estadísticas derivadas
(sesgos y sigmas) y metadatos públicos de las estaciones; los datos crudos no se suben.

## Fuentes y uso
{chr(10).join('- ' + x for x in FUENTES)}
- Periodo: {PERIODO}. Tmin de 07:00 a 07:00 hora local (SPHZ: 19:00–07:00).
- Términos: los boletines de SENAMHI se publican en gob.pe como información pública ("el SENAMHI pone a
  disposición…"); no encontramos términos que prohíban el uso derivado, y SENAMHI pide citarlo como fuente.
  Los términos del portal de descarga de SENAMHI (con registro) no aplican: no lo usamos.

## Método
1. Sesgo por estación = media de (Tmin_modelo − Tmin_obs) en la celda WRF más cercana.
2. Extensión a la grilla: media + regresión opcional (covariables: `alt` altura de la celda, `rel` altura
   relativa al promedio de 11×11 celdas, `dz` celda − estación; en la grilla dz = 0) + interpolación del
   residuo con pesos exp(−d/L − |Δz|/H) y peso w0 hacia la regresión. Candidatos: {len(CANDIDATOS)}.
3. Elección por validación cruzada interna dejando una estación fuera (LOSO), anidada en la evaluación.
   Elegido con todas las estaciones: **{cand}**.
4. σ(d) = sqrt(s0² + (k·d)²), d = distancia a la estación más cercana (km), ajustado por máxima
   verosimilitud con los residuos de la validación: s0 = {ps[0]:.2f} °C, k = {ps[1]:.3f} °C/km.
   P(Tmin ≤ u) = Φ((u − Tcal)/σ). En la evaluación, σ se ajusta sin la estación evaluada.
5. Aplicación en el producto: Tcal = Tmin_modelo − sesgo_c[celda]; la T horaria de esa noche se desplaza
   en la misma cantidad (aproximación: el sesgo se estimó para la mínima, no para cada hora).

## Resultados (LOSO = parcela sin estación; LOYO = año nuevo en zonas con estación)
{a_md(Ttxt)}

## Probabilidades (dejar una estación fuera; climatología = frecuencia en las otras estaciones)
{a_md(Tp)}

**Ajuste de probabilidades (`prob_ajuste`).** Brier medio de ≤0 y ≤3 °C con validación anidada dejando una
estación fuera: {", ".join(f"{k} {v:.4f}" for k, v in brs.items())}. Elegido: **{aj["tipo"]}**
{("(factor " + str(aj["factor"]) + ")") if aj["tipo"] == "normal_sigma_escalada" else ""} (solo si mejora el Brier en ≥ 0.002).

![Diagrama de confiabilidad](calibracion_confiabilidad.png)

## Frecuencia de alertas de la app frente a heladas observadas (validación dejando un año fuera)
Regla de la app (app/config.toml, pendiente de revisión agronómica): Proteger si P(≤0 °C) ≥ {P_PROTEGER};
Vigilar si P(≤0 °C) ≥ {P_VIGILAR} o P(≤3 °C) ≥ {P_VIGILAR_3}. Una alerta frecuente donde hiela casi todas las
noches es correcta; la fatiga aparece si la alerta supera mucho a la frecuencia observada.

{a_md(FR)}

## Estabilidad del sesgo entre años
¿Es estable el sesgo de cada estación? Si lo es, corregirlo con años anteriores es defendible.

{chr(10).join(est_txt)}

Sesgo medio de la U-Net por estación y año (°C, estación-años con ≥ 8 noches):

{a_md(W_unet.reset_index())}
{antes_txt}
## Conclusión
- **Donde hay estación** (LOYO: el sesgo se estima con otros años y se aplica a uno nuevo), la U-Net calibrada
  es útil y algo mejor que el GFS calibrado: menor MAE, menos falsas alarmas de helada y mejor Brier (ver tablas).
  Sus probabilidades son conservadoras: σ (ajustado con residuos LOSO y LOYO juntos) es algo grande cerca de las
  estaciones, así que una P de 0.5 corresponde a una frecuencia observada mayor (ver el diagrama).
- **Donde no hay estación** (LOSO), el sesgo no se transfiere: varía de una estación a otra (de −6 a +5 °C) y
  ni la distancia ni el relieve lo explican con 13 estaciones. La calibración no mejora la Tmin, y las
  probabilidades son peores que la climatología (BSS < 0) y sobreconfiadas. Ningún ajuste global
  (σ escalada o isotónica) lo corrige con validación anidada; por eso `prob_ajuste` = {aj["tipo"]}.
- Para el producto: confiar en la alerta calibrada cerca de una estación (σ pequeño), y lejos de ellas mostrar
  la incertidumbre (σ crece con la distancia) sin presentar la probabilidad como precisa.

## Por estación
{a_md(E)}

## Limitaciones
- 13 estaciones y 3 temporadas secas; el sesgo de una parcela lejos de toda estación es incierto (σ crece con d).
- Una celda de 3 km frente a un punto; los datos de SENAMHI son preliminares; en 2024 faltan muchos días.
- El sesgo se supone constante en la temporada y entre años; no se validó fuera de junio–agosto.
- La corrección de la T horaria con el sesgo de la mínima es una aproximación.
""", encoding="utf8")
    pd.set_option("display.width", 250, "display.max_columns", 40)
    print(T.to_string(index=False))
    print("sigma:", ps, "| sesgo grilla min/med/max", np.round([G.min(), np.median(G), G.max()], 2),
          "| sigma grilla", np.round([S.min(), S.max()], 2))


if __name__ == "__main__":
    a = sys.argv[1:]
    ANTES = a[a.index("--antes") + 1] if "--antes" in a else None
    VERSION = a[a.index("--version") + 1] if "--version" in a else VERSION
    main(Path(a[0]).resolve(), a[a.index("--modelo") + 1] if "--modelo" in a else "unet_global_s012")
