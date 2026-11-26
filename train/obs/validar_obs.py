"""Valida la Tmin nocturna de la U-Net y del GFS contra estaciones reales (solo producto y reporte).

Uso (desde la raíz, después de descargar_obs.py y leer_obs.py):
    python -I train/obs/validar_obs.py <carpeta_externo> <pesos.pt> [--solo-gfs]
- GFS histórico de Open-Meteo con app/gfs_forecast.py: una descarga de la grilla por mes, en caché
  en <externo>/gfs/AAAA-MM.npz y con 3 minutos entre meses (límite del plan gratis).
- Modelo: red.cargar/predecir en CPU sobre las ventanas [t-2, t-1, t]; se usa la celda WRF más cercana.
- GFS "crudo": interpolación bilineal de la grilla 17x13 a la estación.
- Tmin por noche: SENAMHI, 24 h que terminan a las 12 UTC (07:00 local); SPHZ, 00–12 UTC (KA1 de 12 h).
- Corrección por altura (análisis aparte): -6.5 °C/km por la diferencia estación - superficie del dato.
  Para el modelo la superficie es el DEM de la celda; para el GFS, la altura que Open-Meteo usó en cada
  punto de la grilla (su "elevation"), interpolada a la estación.
Escribe <externo>/noches.csv (por noche) y docs/validacion_observaciones.md (solo métricas agregadas).
"""
import json
import sys
import time
import urllib.request
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ / "app"), str(RAIZ / "train")]
from gfs_forecast import LATS, LONS, get_gfs_forecast, make_windows   # noqa: E402

MESES = ["2024-07", "2024-08", "2025-06", "2025-07", "2025-08", "2026-06", "2026-07", "2026-08"]
LAPSE = -6.5 / 1000
CORREGIR_00UTC = "--sin-corregir-00utc" not in sys.argv     # por defecto, igual que la app (config.toml)


def gfs_mes(ext, mes):
    f = ext / "gfs" / f"{mes}.npz"
    if not f.exists():
        f.parent.mkdir(exist_ok=True)
        a = date.fromisoformat(mes + "-01")
        b = (a + timedelta(days=32)).replace(day=1) - timedelta(days=1)
        X, t = get_gfs_forecast(start_date=(a - timedelta(days=1)).isoformat(), end_date=b.isoformat())
        np.savez_compressed(f, X=X, times=t)
        print(f"GFS {mes}: {X.shape}", flush=True)
        return np.load(f), True
    return np.load(f), False


def elevaciones_gfs(ext):
    """Altura (m) que Open-Meteo asigna a cada punto de la grilla GFS 17x13 (la de los datos de X)."""
    f = ext / "gfs" / "elevacion.npy"
    if not f.exists():
        f.parent.mkdir(exist_ok=True)
        LA, LO = np.meshgrid(LATS, LONS, indexing="ij")
        z = []
        for i in range(0, 221, 100):
            q = (f"https://api.open-meteo.com/v1/elevation?latitude={','.join(map(str, LA.ravel()[i:i + 100]))}"
                 f"&longitude={','.join(map(str, LO.ravel()[i:i + 100]))}")
            z += json.load(urllib.request.urlopen(q, timeout=60))["elevation"]
            time.sleep(2)
        np.save(f, np.array(z).reshape(17, 13))
    return np.load(f)


def bilineal(campo, lat, lon):
    """campo (..., 17, 13) con fila 0 = norte -> valor en (lat, lon)."""
    fi = np.interp(-lat, -LATS, np.arange(17)); fj = np.interp(lon, LONS, np.arange(13))
    i, j = min(int(fi), 15), min(int(fj), 11); a, b = fi - i, fj - j
    return ((campo[..., i, j] * (1 - b) + campo[..., i, j + 1] * b) * (1 - a)
            + (campo[..., i + 1, j] * (1 - b) + campo[..., i + 1, j + 1] * b) * a)


def corregir_00utc(Y, horas):
    """Igual que app/nucleo.corregir_00utc: cada hora 00 UTC = promedio de 23 y 01 UTC (si existen ambas).
    El WRF de entrenamiento salta a las 00 UTC (reinicio de sus corridas) y el modelo lo reproduce."""
    pos = {k: i for i, k in enumerate(horas)}
    Z = np.array(Y, copy=True)
    for i, k in enumerate(horas):
        if k.hour == 0:
            a, b = pos.get(k - pd.Timedelta(hours=1)), pos.get(k + pd.Timedelta(hours=1))
            if a is not None and b is not None:
                Z[i] = (Y[a] + Y[b]) / 2
    return Z


def tmin_app(serie, horas, fecha):
    """Tmin con la ventana de la app: 18:00 del día anterior a 08:00 de `fecha`, hora de Lima (23–13 UTC)."""
    fin = pd.Timestamp(fecha) + pd.Timedelta(hours=13)
    m = (horas >= fin - pd.Timedelta(hours=14)) & (horas <= fin)
    return float(serie[m].min()) if m.sum() >= 13 else np.nan


def tmin_noche(serie, horas, fecha, fuente):
    """Mínimo de la serie horaria en la ventana nocturna que termina el día `fecha` a las 12 UTC."""
    fin = pd.Timestamp(fecha) + pd.Timedelta(hours=12)
    ini = fin - pd.Timedelta(hours=23 if fuente == "SENAMHI" else 12)
    m = (horas >= ini) & (horas <= fin)
    esperado = 24 if fuente == "SENAMHI" else 13
    return float(serie[m].min()) if m.sum() >= esperado - 2 else np.nan


def metricas(d, col):
    e = d[col] - d.obs
    fila = dict(n=len(d), sesgo=e.mean(), mae=e.abs().mean(), r=np.corrcoef(d[col], d.obs)[0, 1])
    for u in (0, 3):
        o, p = d.obs <= u, d[col] <= u
        fila.update({f"obs<={u}": int(o.sum()), f"acierto<={u}": int((o & p).sum()),
                     f"falsa<={u}": int((~o & p).sum()), f"perdida<={u}": int((o & ~p).sum())})
    return fila


def main(ext, pesos, solo_gfs):
    import torch
    torch.set_num_threads(8)
    import red
    static = dict(np.load(RAIZ / "data" / "static.npz"))
    obs = pd.read_csv(ext / "tmin_obs.csv")
    obs = obs[obs.fecha.str[:7].isin(MESES)].drop_duplicates(["fecha", "estacion"])
    est = obs.groupby("estacion")[["lat", "lon", "alt_m"]].first()
    wl, wo = static["wrf_lats"], static["wrf_lons"]
    est["fila"] = [int(np.abs(wl - a).argmin()) for a in est.lat]
    est["col"] = [int(np.abs(wo - b).argmin()) for b in est.lon]
    est["alt_celda"] = static["dem"][est.fila, est.col]
    zg = elevaciones_gfs(ext)
    est["alt_gfs"] = [float(bilineal(zg, a, b)) for a, b in zip(est.lat, est.lon)]

    if not solo_gfs:
        redes, norm, cfg = red.cargar(pesos, static, device="cpu")
    filas = []
    for k, mes in enumerate(MESES):
        g, nuevo = gfs_mes(ext, mes)
        if nuevo and k < len(MESES) - 1:
            time.sleep(180)
        X, t = g["X"], g["times"].astype(str)
        horas = pd.to_datetime(t, format="%Y%m%d%H")
        Tg = {n: bilineal(X[..., 1], r.lat, r.lon) - 273.15 for n, r in est.iterrows()}
        if solo_gfs:
            continue
        cache = ext / "gfs" / f"pred_{Path(pesos).stem}_{mes}.npy"     # una caché por archivo de pesos
        if not cache.exists():
            Xw, _ = make_windows(X, t)
            t0 = time.time()
            np.save(cache, red.predecir(redes, norm, Xw, t, device="cpu")[..., 1] - 273.15)
            print(f"modelo {mes}: {time.time() - t0:.0f}s", flush=True)
        Tm = np.load(cache)
        Tm_cruda = Tm
        if CORREGIR_00UTC:
            Tm = corregir_00utc(Tm, horas)
        for _, o in obs[obs.fecha.str[:7] == mes].iterrows():
            e = est.loc[o.estacion]
            filas.append(dict(fecha=o.fecha, estacion=o.estacion, fuente=o.fuente, obs=o.tmin_c,
                              modelo=tmin_noche(Tm[:, int(e.fila), int(e.col)], horas, o.fecha, o.fuente),
                              gfs=tmin_noche(Tg[o.estacion], horas, o.fecha, o.fuente),
                              modelo_ventana_app=tmin_app(Tm[:, int(e.fila), int(e.col)], horas, o.fecha),
                              modelo_sin_corr_00=tmin_noche(Tm_cruda[:, int(e.fila), int(e.col)], horas, o.fecha, o.fuente)))
    if solo_gfs:
        return
    d = pd.DataFrame(filas).dropna(subset=["obs", "modelo", "gfs"])
    d = d.merge(est[["alt_m", "alt_celda", "alt_gfs"]], left_on="estacion", right_index=True)
    d["modelo_alt"] = d.modelo + LAPSE * (d.alt_m - d.alt_celda)
    d["gfs_alt"] = d.gfs + LAPSE * (d.alt_m - d.alt_gfs)
    d.to_csv(ext / "noches.csv", index=False)
    informe(d, est)


def a_md(df):
    df = df.astype(object).where(df.notna(), "")
    filas = [list(map(str, df.columns))] + [[str(v) for v in r] for r in df.values]
    return "\n".join("| " + " | ".join(f) + " |" for f in [filas[0], ["---"] * len(filas[0])] + filas[1:])


MODELO = "?"


def informe(d, est):
    cols = [("modelo", "U-Net"), ("gfs", "GFS interpolado"), ("modelo_alt", "U-Net + corr. altura"),
            ("gfs_alt", "GFS + corr. altura")]
    d = d.assign(anio=d.fecha.str[:4])
    out = []

    def tabla(sub, etiqueta):
        for c, nom in cols:
            out.append(dict(grupo=etiqueta, fuente=nom, **metricas(sub, c)))
    tabla(d, "todas")
    for a, s in d.groupby("anio"):
        tabla(s, a)
    T = pd.DataFrame(out)
    por_est = []
    for n, s in d.groupby("estacion"):
        r = est.loc[n]
        m, g = metricas(s, "modelo"), metricas(s, "gfs")
        por_est.append(dict(estacion=n, alt_m=int(r.alt_m), alt_celda=round(float(r.alt_celda)),
                            alt_gfs=round(r.alt_gfs), noches=m["n"], obs_media=round(s.obs.mean(), 1),
                            mae_unet=round(m["mae"], 2), mae_gfs=round(g["mae"], 2),
                            sesgo_unet=round(m["sesgo"], 2), sesgo_gfs=round(g["sesgo"], 2),
                            r_unet=round(m["r"], 2), r_gfs=round(g["r"], 2)))
    E = pd.DataFrame(por_est)
    for n, s in d.groupby("estacion"):        # correlación de anomalías: solo la variación día a día
        for c, k in (("modelo", "r_anom_unet"), ("gfs", "r_anom_gfs")):
            E.loc[E.estacion == n, k] = round(float(np.corrcoef(s[c] - s[c].mean(), s.obs - s.obs.mean())[0, 1]), 2)
    # Sesgo por estación estimado con los OTROS años (validación cruzada por año): separa el error de nivel
    # (corregible con observaciones locales) del error día a día.
    cv = []
    for c, nom in (("modelo", "U-Net"), ("gfs", "GFS interpolado")):
        partes = []
        for (n, a), s in d.groupby(["estacion", "anio"]):
            otros = d[(d.estacion == n) & (d.anio != a)]
            if len(otros) >= 10:
                partes.append(s.assign(**{c: s[c] - (otros[c] - otros.obs).mean()}))
        cv.append(dict(fuente=nom + " con sesgo por estación (CV por año)", **metricas(pd.concat(partes), c)))
    CV = pd.DataFrame(cv)
    md = RAIZ / "docs" / "validacion_observaciones.md"
    md.parent.mkdir(exist_ok=True)
    md.write_text(
        "# Validación de la Tmin nocturna contra estaciones (generado por train/obs/validar_obs.py)\n\n"
        "Solo para el producto y el reporte: estas observaciones no se usan para entrenar ni para Kaggle.\n\n"
        "**Fuentes.** SENAMHI, *Reporte meteorológico DZ4* (boletines diarios publicados en gob.pe; Tmin de "
        "07:00 a 07:00 hora local; datos preliminares, sin control de calidad propio; en muchos boletines de "
        "2024 la tabla es una imagen y esos días faltan). NOAA ISD, estación 84542099999 (SPHZ, Anta, 2750 m): "
        "solo la mínima del parte SYNOP de 12 UTC (KA1, 12 h), porque el aeropuerto no reporta de noche. "
        "Meses: jul–ago 2024, jun–ago 2025 y jun–ago 2026 (SPHZ sin datos en 2026).\n\n"
        f"**Comparación.** U-Net `{MODELO}` en la celda WRF de 3 km más cercana, con GFS histórico de "
        "Open-Meteo; GFS = interpolación bilineal de la grilla de entrada. Corrección por altura (análisis aparte): "
        "−6.5 °C/km por la diferencia entre la estación y la altura de la celda (U-Net) o la altura que "
        "Open-Meteo asignó al punto GFS.\n\n"
        "Métricas en °C (sesgo = predicción − observación). Helada: Tmin ≤ 0 °C y ≤ 3 °C; "
        "acierto/falsa/perdida = aciertos, falsas alarmas y eventos no detectados.\n\n"
        "## Por fuente\n\n" + a_md(T.round(2)) +
        "\n\n## Con sesgo por estación corregido (validación cruzada por año)\n\n" + a_md(CV.round(2)) +
        "\n\n## Por estación (sin corrección por altura; r_anom = correlación de anomalías)\n\n" + a_md(E) + "\n",
        encoding="utf8")
    pd.set_option("display.width", 250, "display.max_columns", 30)
    print(T.round(2).to_string(index=False)); print(); print(CV.round(2).to_string(index=False))
    print(); print(E.to_string(index=False))


if __name__ == "__main__":
    MODELO = Path(sys.argv[2]).stem
    main(Path(sys.argv[1]).resolve(), sys.argv[2], "--solo-gfs" in sys.argv)
