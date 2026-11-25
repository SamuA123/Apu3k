"""Frecuencia de alertas por celda agrícola (3000-4100 m), jun-ago 2026: modelo de 3 km frente a GFS interpolado.

Uso, desde la raíz del repositorio (necesita data/static.npz y models/unet_global_s012.pt):
    python docs/frecuencia_alertas.py

Baja el GFS archivado de Open-Meteo (una sola consulta por rangos, unas 1 500 llamadas del plan gratis)
y lo guarda en app/cache/, que git ignora. Las siguientes ejecuciones usan esa caché.
Solo para el producto: no se usa para entrenar. Escribe docs/frecuencia_alertas.png e imprime las tablas
de docs/frecuencia_alertas.md. Las cifras cambian si cambian los pesos o los umbrales de app/config.toml.
"""
import sys
from datetime import date, timedelta
from pathlib import Path

import numpy as np

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "app"))
import datos  # noqa: E402
import modelo  # noqa: E402
import nucleo as nu  # noqa: E402
from gfs_forecast import get_gfs_forecast, make_windows  # noqa: E402

INICIO, FIN = date(2026, 6, 1), date(2026, 8, 31)
FRANJA = (3000, 4100)
FRANJAS = [(3000, 3300), (3300, 3600), (3600, 3900), (3900, 4100)]
CACHE = datos.CACHE / "gfs_jun_ago_2026.npz"


def gfs():
    if not CACHE.exists():
        # Un día antes para la ventana t-2 y un día después para cerrar la última noche.
        X, t = get_gfs_forecast(start_date=(INICIO - timedelta(days=1)).isoformat(),
                                end_date=(FIN + timedelta(days=1)).isoformat())
        CACHE.parent.mkdir(exist_ok=True)
        np.savez_compressed(CACHE, X=X, times=t)
    d = np.load(CACHE)
    return d["X"], d["times"].astype(str)


def reglas(A, idx, um):
    """Por celda y noche: 0 nada, 1 Vigilar, 2 Proteger por frío+calma+seco (sin T<=0), 3 Proteger por T<=0."""
    t = A[idx][..., 1] - 273.15
    rh = np.clip(A[idx][..., 0], 0, 100)
    v = np.hypot(A[idx][..., 2], A[idx][..., 3])
    frio = t <= um["t_vigilar_c"]
    cms = frio & (v < um["viento_calma_ms"]) & (nu.punto_rocio(t, rh) <= um["rocio_seco_c"])
    out = np.where(frio.any(0), 1, 0)
    out[cms.any(0)] = 2
    out[(t <= um["t_proteger_c"]).any(0)] = 3
    return out


def tabla(A, dem, n, nombre):
    p = lambda x: " / ".join(f"{np.percentile(x, q):.0f}" for q in (10, 50, 90))
    print(f"\n**{nombre}** (noches por celda, p10 / p50 / p90, de {n})\n")
    print("| Franja | Celdas | Proteger | por T ≤ 0 | por frío + calma + seco | Vigilar | Cualquier alerta |")
    print("|---|---|---|---|---|---|---|")
    for lo, hi in FRANJAS + [FRANJA]:
        m = (dem >= lo) & ((dem <= hi) if (lo, hi) == FRANJA or hi == FRANJAS[-1][1] else (dem < hi))
        nom = "Toda la franja" if (lo, hi) == FRANJA else f"{lo}–{hi} m"
        print(f"| {nom} | {int(m.sum())} | {p((A >= 2).sum(0)[m])} | {p((A == 3).sum(0)[m])} | "
              f"{p((A == 2).sum(0)[m])} | {p((A == 1).sum(0)[m])} | {p((A >= 1).sum(0)[m])} |")


def figura(pm, pg, agro, dem, st, n, ruta):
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
    for a, z, tit in ((ax[0], pm, "Modelo de 3 km"), (ax[1], pg, "GFS interpolado (referencia)")):
        im = a.imshow(np.ma.masked_where(~agro, z), origin="lower", extent=ext, cmap=cmap, vmin=0, vmax=n,
                      interpolation="nearest", aspect="auto")
        a.contour(np.linspace(*ext[:2], dem.shape[1]), np.linspace(*ext[2:], dem.shape[0]), dem,
                  levels=list(FRANJA), colors="#8a8a8a", linewidths=0.6)
        a.set_title(tit, loc="left", fontsize=11, color="#222222")
        a.set_xlabel("Longitud")
    ax[0].set_ylabel("Latitud")
    cb = fig.colorbar(im, ax=ax, orientation="horizontal", shrink=0.6, pad=0.02)
    cb.set_label(f"Noches con «Proteger», de {n} (jun–ago 2026)")
    cb.outline.set_visible(False)
    fig.suptitle(f"Celdas de {FRANJA[0]} a {FRANJA[1]} m: noches con «Proteger»", x=0.02, ha="left",
                 fontsize=12, color="#222222")
    fig.text(0.02, -0.01, f"Gris: fuera de la franja agrícola. Línea: curvas de {FRANJA[0]} y {FRANJA[1]} m. "
             "Umbrales actuales, pendientes de revisión agronómica.", fontsize=8.5, color="#555555")
    fig.savefig(ruta, dpi=130, bbox_inches="tight")


def main():
    st, cfg = datos.cargar_static(), nu.cargar_config()
    um, dem = cfg["umbrales"], st["dem"]
    X, t = gfs()
    Xw, tw = make_windows(X, t)
    Y, _ = nu.corregir_00utc(modelo.predecir(Xw, tw, st), tw)
    G = nu.gfs_grueso(X, st)
    pos = {k: i for i, k in enumerate(tw)}
    M, Gg, tmin = [], [], []
    f = INICIO
    while f <= FIN:
        cl = nu.horas_noche(f, cfg["noche"]["inicio"], cfg["noche"]["fin"])
        if all(k in pos for k in cl):
            idx = [pos[k] for k in cl]
            M.append(reglas(Y, idx, um))
            Gg.append(reglas(G, idx, um))
            tmin.append(Y[idx][..., 1].min(0) - 273.15)
        f += timedelta(days=1)
    M, Gg, tmin = np.array(M), np.array(Gg), np.array(tmin)
    n = len(M)
    agro = (dem >= FRANJA[0]) & (dem <= FRANJA[1])
    print(f"Noches completas: {n} | celdas de la franja: {int(agro.sum())} | pesos: {modelo.NOMBRE}")
    tabla(M, dem, n, "Modelo de 3 km")
    tabla(Gg, dem, n, "GFS interpolado (referencia)")
    pm, pg = (M >= 2).sum(0), (Gg >= 2).sum(0)
    print("\n| Celdas de la franja | Modelo | GFS |\n|---|---|---|")
    print(f"| Proteger en ≥ 50 % de las noches | {int((pm[agro] >= n / 2).sum())} | {int((pg[agro] >= n / 2).sum())} |")
    print(f"| Proteger en ≥ 80 % de las noches | {int((pm[agro] >= 0.8 * n).sum())} | {int((pg[agro] >= 0.8 * n).sum())} |")
    print(f"| Ninguna noche con Proteger | {int((pm[agro] == 0).sum())} | {int((pg[agro] == 0).sum())} |")
    sel = (M == 2) & agro[None]
    if sel.any():
        print("\nTmin del modelo en noches Proteger por frío+calma+seco (p10/p50/p90):",
              np.percentile(tmin[sel], [10, 50, 90]).round(1))
    figura(pm, pg, agro, dem, st, n, Path(__file__).with_suffix(".png"))
    print("Figura:", Path(__file__).with_suffix(".png").relative_to(RAIZ))


if __name__ == "__main__":
    main()
