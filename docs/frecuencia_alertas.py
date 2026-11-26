"""Frecuencia de alertas por celda agrícola (3000-4100 m), jun-ago 2026, con la lógica real de la app.

Uso, desde la raíz (necesita los pesos de models/; data/static.npz es opcional):
    python docs/frecuencia_alertas.py

Baja el GFS archivado de Open-Meteo (una sola consulta por rangos, unas 1 500 llamadas del plan gratis) y lo guarda
en app/cache/, que git ignora. Luego trata cada celda de la franja como una parcela en su centro y la evalúa con
nucleo.evaluar, igual que la app: cerca de una estación, calibración y probabilidad; lejos, regla prudente sobre el
modelo sin calibrar. Como referencia, el GFS interpolado con las reglas fijas (sin calibrar). Escribe
docs/frecuencia_alertas.png e imprime las tablas de docs/frecuencia_alertas.md. Solo para el producto.
"""
import sys
from datetime import date, timedelta
from pathlib import Path

import numpy as np

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "app"))
import calibracion as cb  # noqa: E402
import datos  # noqa: E402
import modelo  # noqa: E402
import nucleo as nu  # noqa: E402
from gfs_forecast import get_gfs_forecast  # noqa: E402

INICIO, FIN = date(2026, 6, 1), date(2026, 8, 31)
FRANJA = (3000, 4100)
FRANJAS = [(3000, 3300), (3300, 3600), (3600, 3900), (3900, 4100)]
CACHE = datos.CACHE / "gfs_jun_ago_2026.npz"
NIVEL = {nu.SIN_ALERTA: 0, nu.VIGILAR: 1, nu.PROTEGER: 2}


def gfs():
    if not CACHE.exists():
        # Un día antes para la ventana t-2 y un día después para cerrar la última noche.
        X, t = get_gfs_forecast(start_date=(INICIO - timedelta(days=1)).isoformat(),
                                end_date=(FIN + timedelta(days=1)).isoformat())
        CACHE.parent.mkdir(exist_ok=True)
        np.savez_compressed(CACHE, X=X, times=t)
    d = np.load(CACHE)
    return d["X"], d["times"].astype(str)


def pct(x):
    return " / ".join(f"{np.percentile(x, q):.0f}" for q in (10, 50, 90))


def tabla(nm, dem, celdas, n, nombre):
    print(f"\n**{nombre}** (noches por celda, p10 / p50 / p90, de {n})\n")
    print("| Franja | Celdas | Proteger | Vigilar | Cualquier alerta |")
    print("|---|---|---|---|---|")
    for lo, hi in FRANJAS + [FRANJA]:
        alt = np.array([dem[c] for c in celdas])
        m = (alt >= lo) & ((alt <= hi) if hi == FRANJA[1] else (alt < hi))
        if not m.any():
            continue
        nom = "Toda la franja" if (lo, hi) == FRANJA else f"{lo}–{hi} m"
        print(f"| {nom} | {int(m.sum())} | {pct((nm == 2).sum(0)[m])} | {pct((nm == 1).sum(0)[m])} | "
              f"{pct((nm >= 1).sum(0)[m])} |")


def figura(pm, pg, cerca, agro, dem, st, n, ruta):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.colors import LinearSegmentedColormap

    # Rampa secuencial azul de un solo tono (claro = pocas noches); fuera de la franja, gris.
    cmap = LinearSegmentedColormap.from_list(
        "azul", ["#cce3fd", "#9dc8f7", "#6aabf1", "#338ced", "#2370cd", "#1757ac", "#0e3d7e"])
    cmap.set_bad("#e6e6e6")
    la, lo = st["wrf_lats"], st["wrf_lons"]
    ext = [lo.min(), lo.max(), la.min(), la.max()]
    plt.rcParams.update({"font.size": 10, "axes.edgecolor": "#9a9a9a", "axes.labelcolor": "#333333",
                         "xtick.color": "#555555", "ytick.color": "#555555"})
    fig, ax = plt.subplots(1, 2, figsize=(8.4, 7.6), constrained_layout=True, sharey=True)
    xs, ys = np.linspace(*ext[:2], dem.shape[1]), np.linspace(*ext[2:], dem.shape[0])
    for a, z, tit in ((ax[0], pm, "App (calibrada cerca de estaciones)"), (ax[1], pg, "GFS interpolado (referencia)")):
        im = a.imshow(np.ma.masked_where(~agro, z), origin="lower", extent=ext, cmap=cmap, vmin=0, vmax=n,
                      interpolation="nearest", aspect="auto")
        a.contour(xs, ys, cerca.astype(float), levels=[0.5], colors="#222222", linewidths=1.0)
        a.set_title(tit, loc="left", fontsize=11, color="#222222")
        a.set_xlabel("Longitud")
    ax[0].set_ylabel("Latitud")
    cb_ = fig.colorbar(im, ax=ax, orientation="horizontal", shrink=0.6, pad=0.02)
    cb_.set_label(f"Noches con «Proteger», de {n} (jun–ago 2026)")
    cb_.outline.set_visible(False)
    fig.suptitle(f"Celdas de {FRANJA[0]} a {FRANJA[1]} m: noches con «Proteger»", x=0.02, ha="left",
                 fontsize=12, color="#222222")
    fig.text(0.02, -0.01, "Gris: fuera de la franja agrícola. Línea: zona a menos de 15 km de una estación "
             "(calibrada). Umbrales pendientes de revisión agronómica.", fontsize=8.5, color="#555555")
    fig.savefig(ruta, dpi=130, bbox_inches="tight")


def main():
    st, cfg = datos.cargar_static(), nu.cargar_config()
    cal, _ = cb.cargar()
    cal, motivo = cb.para_estos_pesos(cal, modelo.RUTA.name)
    if cal is None:
        raise SystemExit(f"Sin calibración válida para estos pesos: {motivo}")
    ref = cb.cargar_referencia(cfg["lejos"]["percentil_vigilar"])
    X, t = gfs()
    W, tw = nu.ventanas(X, t, modelo.lags(st))
    Y, _ = nu.corregir_00utc(modelo.predecir(W, tw, st), tw)
    G = nu.gfs_grueso(X, st)
    dem = st["dem"]
    agro = (dem >= FRANJA[0]) & (dem <= FRANJA[1])
    cerca_g = cal.dist < cfg["probabilidad"]["max_km_confiable"]
    celdas = [tuple(c) for c in np.argwhere(agro)]
    parcelas = [dict(id=f"{i}_{j}", nombre="celda", lat=float(st["wrf_lats"][i]), lon=float(st["wrf_lons"][j]),
                     altura=None) for i, j in celdas]
    noches, f = [], INICIO
    while f <= FIN:
        cl = nu.horas_noche(f, cfg["noche"]["inicio"], cfg["noche"]["fin"])
        if all(k in set(tw) for k in cl):
            noches.append(cl)
        f += timedelta(days=1)
    n = len(noches)
    nm = np.zeros((n, len(celdas)), int)
    ng = np.zeros((n, len(celdas)), int)
    for k, cl in enumerate(noches):
        for c, p in enumerate(parcelas):
            nm[k, c] = NIVEL[nu.evaluar(p, Y, tw, st, cl, cfg, None, cal, ref).nivel]
            ng[k, c] = NIVEL[nu.evaluar(p, G, tw, st, cl, cfg).nivel]
    cerca = np.array([cerca_g[c] for c in celdas])
    print(f"Noches completas: {n} | celdas de la franja: {len(celdas)} ({int(cerca.sum())} a menos de "
          f"{cfg['probabilidad']['max_km_confiable']:.0f} km de una estación) | pesos: {modelo.NOMBRE} | "
          f"calibración {cal.version}")
    tabla(nm[:, cerca], dem, [c for c, s in zip(celdas, cerca) if s], n, "App, celdas con estación cercana (calibradas)")
    tabla(nm[:, ~cerca], dem, [c for c, s in zip(celdas, cerca) if not s], n, "App, celdas sin estación cercana (regla prudente)")
    tabla(ng, dem, celdas, n, "GFS interpolado con reglas fijas (referencia)")
    pm, pg = (nm == 2).sum(0), (ng == 2).sum(0)
    print("\n| Celdas de la franja | App | GFS |\n|---|---|---|")
    print(f"| Proteger en ≥ 50 % de las noches | {int((pm >= n / 2).sum())} | {int((pg >= n / 2).sum())} |")
    print(f"| Proteger en ≥ 80 % de las noches | {int((pm >= 0.8 * n).sum())} | {int((pg >= 0.8 * n).sum())} |")
    print(f"| Ninguna noche con Proteger | {int((pm == 0).sum())} | {int((pg == 0).sum())} |")
    PM, PG = np.full(dem.shape, np.nan), np.full(dem.shape, np.nan)
    for (i, j), a, b in zip(celdas, pm, pg):
        PM[i, j], PG[i, j] = a, b
    figura(PM, PG, cerca_g, agro, dem, st, n, Path(__file__).with_suffix(".png"))
    print("Figura:", Path(__file__).with_suffix(".png").relative_to(RAIZ))


if __name__ == "__main__":
    main()
