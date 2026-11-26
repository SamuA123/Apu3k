"""Figuras para el video y el reporte (PNG 1920x1080), en docs/figuras/.

Uso (desde la raíz):
    python -I train/obs/figuras.py --modelo externo/modelo/<pesos>.pt [--externo externo] [--todo]
--todo corre antes validar_obs.py y calibrar.py con esos pesos (si no, usa lo ya calculado y exige que
app/calibracion/calibracion_tmin.json sea del mismo modelo).

1_27km_vs_3km.png      T del GFS de entrada frente al modelo, misma noche y misma escala, sobre el relieve.
2_validacion_heladas.png  aciertos y falsas alarmas de helada (≤0 °C), sin calibrar y calibrados (LOYO).
3_cobertura.png        celdas a menos de 15 km de una estación.
4_serie_pachacoto.png  error de la Tmin (pronóstico − observado) en Pachacoto, jun–ago 2026, con la banda
                       del 80 % del modelo calibrado. Muestra errores, no la serie observada: los datos
                       crudos de SENAMHI no se redistribuyen.
"""
import json
import subprocess
import textwrap
import sys
from pathlib import Path

import numpy as np
import pandas as pd

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ / "app"), str(RAIZ / "train"), str(RAIZ / "train" / "obs")]
sys.stdout.reconfigure(encoding="utf-8")

import matplotlib  # noqa: E402
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap, TwoSlopeNorm  # noqa: E402

AZUL, NARANJA, GRIS = "#257de0", "#f47230", "#e8e8e8"
TXT, TXT2 = "#191919", "#666666"
DIVERG = LinearSegmentedColormap.from_list("frio_calido", ["#0b3d7a", AZUL, GRIS, NARANJA, "#8a3300"])
plt.rcParams.update({"font.size": 20, "axes.titlesize": 24, "axes.labelsize": 20, "xtick.labelsize": 16,
                     "ytick.labelsize": 16, "legend.fontsize": 18, "text.color": TXT, "axes.labelcolor": TXT,
                     "axes.edgecolor": "#bbbbbb", "xtick.color": TXT2, "ytick.color": TXT2, "font.family": "DejaVu Sans"})
FUENTE_EST = "Estaciones: SENAMHI, Reporte meteorológico DZ4 (gob.pe); NOAA NCEI ISD (SPHZ)."
FUENTE_GFS = "GFS: NOAA, vía Open-Meteo (CC BY 4.0). Relieve: SRTM (data oficial de la competencia)."


def lienzo():
    return plt.figure(figsize=(19.2, 10.8), dpi=100)


def pie(fig, texto):
    fig.text(0.01, 0.012, textwrap.fill(texto, 185), fontsize=14, color=TXT2, ha="left", va="bottom")


def sub(fig, y, texto):
    fig.text(0.07, y, textwrap.fill(texto, 125), fontsize=18, color=TXT2, va="top")


def guardar(fig, nombre):
    out = RAIZ / "docs" / "figuras" / nombre
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=100)
    plt.close(fig)
    print("figura:", out)


def extension(st):
    la, lo = st["wrf_lats"], st["wrf_lons"]
    dla, dlo = np.diff(la).mean() / 2, np.diff(lo).mean() / 2
    return [lo.min() - dlo, lo.max() + dlo, la.min() - dla, la.max() + dla]


# ---------- 1: 27 km frente a 3 km ----------
def fig_resolucion(st, pesos, ext, estaciones, fecha_utc="2026061611"):
    import red
    from gfs_forecast import LATS, LONS, make_windows
    from validar_obs import corregir_00utc
    g = np.load(ext / "gfs" / f"{fecha_utc[:4]}-{fecha_utc[4:6]}.npz")
    X, t = g["X"], g["times"].astype(str)
    i = int(np.where(t == fecha_utc)[0][0])
    Xw, _ = make_windows(X, t)
    redes, norm, cfg = red.cargar(pesos, dict(st), device="cpu")
    sl = slice(max(i - 1, 0), i + 2)                       # vecinas para la corrección de 00 UTC
    Y = red.predecir(redes, norm, Xw[sl], t[sl], device="cpu")[..., 1] - 273.15
    Y = corregir_00utc(Y, pd.to_datetime(t[sl], format="%Y%m%d%H"))[i - sl.start]
    G = X[i, ..., 1] - 273.15
    E = extension(st)
    v = max(abs(np.percentile(Y, 1)), abs(np.percentile(Y, 99)), 1)
    norma = TwoSlopeNorm(vmin=min(Y.min(), G.min()), vcenter=0, vmax=max(Y.max(), G.max()))
    fig = lienzo()
    axs = [fig.add_axes([0.05, 0.15, 0.34, 0.74]), fig.add_axes([0.45, 0.15, 0.34, 0.74])]
    dla, dlo = 0.125, 0.125
    axs[0].pcolormesh(np.r_[LONS - dlo, LONS[-1] + dlo], np.r_[LATS + dla, LATS[-1] - dla], G,
                      cmap=DIVERG, norm=norma, shading="flat", edgecolors="white", linewidth=1.5)
    im = axs[1].imshow(Y, origin="lower", extent=E, cmap=DIVERG, norm=norma, interpolation="nearest")
    for ax, tit in zip(axs, ["Pronóstico global GFS: celdas de ~27 km", "Modelo Apu3k: celdas de 3 km"]):
        ax.contour(st["wrf_lons"], st["wrf_lats"], st["dem"], levels=[3000, 4500], colors=["#444444", "#000000"],
                   linewidths=[1.2, 1.6], linestyles=["--", "-"])
        ax.scatter(estaciones.lon, estaciones.lat, marker="^", s=140, c="white", edgecolors="black", linewidths=1.5,
                   zorder=5)
        ax.set_xlim(E[0], E[1]); ax.set_ylim(E[2], E[3]); ax.set_aspect("equal")
        ax.set_title(tit, loc="left", pad=12)
        ax.set_xlabel("Longitud (°)")
    axs[0].set_ylabel("Latitud (°)")
    cax = fig.add_axes([0.83, 0.18, 0.018, 0.62])
    cb = fig.colorbar(im, cax=cax)
    cb.set_label("Temperatura a 2 m (°C)")
    hl = (pd.Timestamp(fecha_utc[:8]) + pd.Timedelta(hours=int(fecha_utc[8:]) - 5))
    fig.text(0.05, 0.955, f"La misma hora, dos resoluciones · {hl:%d/%m/%Y, %H:00} hora de Lima",
             fontsize=28, fontweight="bold")
    fig.text(0.83, 0.15, "▲ estación\n- - 3000 m\n— 4500 m", fontsize=16, color=TXT2, va="top")
    pie(fig, f"{FUENTE_GFS} Modelo: {Path(pesos).stem} (temperatura sin calibrar con estaciones). {FUENTE_EST}")
    guardar(fig, "1_27km_vs_3km.png")


# ---------- 2: validación honesta ----------
def fig_validacion(cal):
    mc = cal["metricas_cv"]
    casos = [("GFS interpolado · LOYO · sin calibrar", "GFS\nsin calibrar"),
             ("U-Net · LOYO · sin calibrar", "Modelo\nsin calibrar"),
             ("GFS interpolado · LOYO · calibrada", "GFS\ncalibrado"),
             ("U-Net · LOYO · calibrada", "Modelo\ncalibrado")]
    vals = []
    for k, _ in casos:
        o, a, f, p = map(int, mc[k]["≤0: obs/acierto/falsa/perdida"].split("/"))
        vals.append((o, a, f))
    n_obs = vals[0][0]
    fig = lienzo()
    ax = fig.add_axes([0.07, 0.17, 0.88, 0.66])
    x = np.arange(len(casos))
    w = 0.36
    b1 = ax.bar(x - w / 2 - 0.01, [v[1] for v in vals], w, color=AZUL, label="Heladas detectadas")
    b2 = ax.bar(x + w / 2 + 0.01, [v[2] for v in vals], w, color=NARANJA, hatch="//", edgecolor="white",
                label="Falsas alarmas")
    for bars in (b1, b2):
        for r in bars:
            ax.text(r.get_x() + r.get_width() / 2, r.get_height() + 3, f"{int(r.get_height())}", ha="center",
                    va="bottom", fontsize=22, color=TXT)
    ax.axhline(n_obs, color=TXT2, lw=1.5, ls="--")
    ax.text(len(casos) - 0.5, n_obs + 3, f"{n_obs} noches con helada observada (≤0 °C)", ha="right", va="bottom",
            fontsize=17, color=TXT2)
    ax.set_xticks(x, [c[1] for c in casos], fontsize=20)
    ax.set_ylabel("Número de noches")
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="y", color="#eeeeee"); ax.set_axisbelow(True)
    ax.legend(loc="upper center", frameon=False, ncol=2)
    nt = mc["U-Net · LOYO · calibrada"]["n"]
    fig.text(0.07, 0.94, "Heladas (≤0 °C) detectadas y falsas alarmas, cerca de estaciones", fontsize=28,
             fontweight="bold")
    sub(fig, 0.905, f"{nt} noches de 13 estaciones, jun–ago 2024–2026. Calibrado: sesgo de cada estación "
                    "estimado con los otros años (validación dejando un año fuera).")
    pie(fig, f"Modelo: {cal['modelo']}; calibración {cal['version']}. Lejos de una estación la calibración no "
             f"funciona (ver docs/calibracion.md). {FUENTE_EST}")
    guardar(fig, "2_validacion_heladas.png")


# ---------- 3: cobertura ----------
def fig_cobertura(st, cal):
    D = np.array(cal["dist_estacion_km"])
    dem = st["dem"]
    E = extension(st)
    banda = (dem >= 3000) & (dem <= 4100)
    pct = 100 * (D[banda] < 15).mean()
    fig = lienzo()
    ax = fig.add_axes([0.05, 0.13, 0.42, 0.76])
    ax.imshow(dem, origin="lower", extent=E, cmap="Greys", vmin=0, vmax=7000, interpolation="nearest")
    cub = np.ma.masked_where(D >= 15, np.ones_like(D))
    ax.imshow(cub, origin="lower", extent=E, cmap=LinearSegmentedColormap.from_list("c", [AZUL, AZUL]),
              alpha=0.45, interpolation="nearest")
    ax.contour(st["wrf_lons"], st["wrf_lats"], dem, levels=[3000, 4100], colors="#222222", linewidths=1.2,
               linestyles="--")
    for e in cal["estaciones"]:
        ax.scatter(e["lon"], e["lat"], marker="^", s=150, c="white", edgecolors="black", linewidths=1.5, zorder=5)
        ax.annotate(e["nombre"], (e["lon"], e["lat"]), xytext=(8, 4), textcoords="offset points", fontsize=15,
                    color=TXT, zorder=6,
                    bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="none", alpha=0.75))
    ax.set_xlim(E[0], E[1]); ax.set_ylim(E[2], E[3]); ax.set_aspect("equal")
    ax.set_xlabel("Longitud (°)"); ax.set_ylabel("Latitud (°)")
    fig.text(0.05, 0.94, "Dónde la alerta calibrada es confiable", fontsize=28, fontweight="bold")
    tx = fig.add_axes([0.52, 0.2, 0.45, 0.65]); tx.axis("off")
    tx.text(0, 1, f"{pct:.0f} %", fontsize=72, fontweight="bold", color=AZUL, va="top")
    tx.text(0, 0.78, "de las celdas entre 3000 y 4100 m\n(zona agrícola, línea discontinua)\nestá a menos de "
                     "15 km de una estación.", fontsize=22, va="top")
    tx.text(0, 0.42, "■ zona azul: a menos de 15 km de una estación\n▲ estación con Tmin nocturna "
                     f"({len(cal['estaciones'])})\n\nMás lejos, la app muestra la temperatura del modelo\n"
                     "sin calibrar y avisa que puede desviarse varios grados.", fontsize=18, color=TXT2, va="top")
    pie(fig, f"Distancia calculada desde cada celda de 3 km a la estación más cercana. {FUENTE_EST}")
    guardar(fig, "3_cobertura.png")


# ---------- 4: serie de errores en una estación ----------
def fig_serie(cv, cal, estacion="Pachacoto", anio="2026"):
    q = cv[(cv.estacion == estacion) & (cv.esquema == "LOYO") & (cv.fecha.str[:4] == anio)].sort_values("fecha")
    if q.empty:
        print("sin datos para la serie de", estacion); return
    f = pd.to_datetime(q.fecha)
    e_m, e_g = q.tcal - q.obs, q.gfs - q.obs
    z = 1.2816                                              # banda central del 80 %, como la app
    dentro = (e_m.abs() <= z * q.sig).mean()
    fig = lienzo()
    ax = fig.add_axes([0.07, 0.15, 0.9, 0.66])
    ax.fill_between(f, -z * q.sig, z * q.sig, color=AZUL, alpha=0.15, step="mid", lw=0,
                    label="Banda del 80 % del modelo calibrado")
    ax.axhline(0, color=TXT2, lw=1.2)
    ax.plot(f, e_g, color=NARANJA, lw=2, ls="--", label="GFS interpolado")
    ax.plot(f, e_m, color=AZUL, lw=2, marker="o", ms=8, label="Modelo calibrado")
    ax.set_ylabel("Error de la Tmin (°C)\npronóstico − observado")
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="y", color="#eeeeee"); ax.set_axisbelow(True)
    ax.legend(loc="upper left", frameon=False, ncol=3)
    est = next(e for e in cal["estaciones"] if e["nombre"] == estacion)
    fig.text(0.07, 0.94, f"Error noche a noche en {estacion} ({est['alt_m']} m), jun–ago {anio}", fontsize=28,
             fontweight="bold")
    sub(fig, 0.905, f"Modelo calibrado: error medio {e_m.mean():+.1f} °C, absoluto {e_m.abs().mean():.1f} °C; "
             f"GFS: {e_g.mean():+.1f} °C y {e_g.abs().mean():.1f} °C. El {100 * dentro:.0f} % de las noches cae en la "
             f"banda del 80 %. {len(q)} noches.")
    pie(fig, f"Calibración con el sesgo de {estacion} estimado en otros años (validación dejando un año fuera). "
             f"Se muestran errores, no la serie observada. Modelo: {cal['modelo']}. {FUENTE_EST}")
    guardar(fig, "4_serie_pachacoto.png")


def main():
    a = sys.argv[1:]
    pesos = Path(a[a.index("--modelo") + 1]).resolve()
    ext = Path(a[a.index("--externo") + 1] if "--externo" in a else RAIZ / "externo").resolve()
    modelo = pesos.stem
    py = sys.executable
    if "--todo" in a:
        subprocess.run([py, "-I", str(RAIZ / "train/obs/validar_obs.py"), str(ext), str(pesos)], check=True)
        extra = [o for k in ("--version", "--antes") if k in a for o in (k, a[a.index(k) + 1])]
        subprocess.run([py, "-I", str(RAIZ / "train/obs/calibrar.py"), str(ext), "--modelo", modelo] + extra, check=True)
    cal = json.loads((RAIZ / "app" / "calibracion" / "calibracion_tmin.json").read_text(encoding="utf8"))
    if cal["modelo"] != modelo:
        sys.exit(f"calibracion_tmin.json es de {cal['modelo']}, no de {modelo}: corre con --todo")
    st = np.load(RAIZ / "data" / "static.npz")
    est = pd.DataFrame(cal["estaciones"])
    fig_resolucion(st, str(pesos), ext, est)
    fig_validacion(cal)
    fig_cobertura(st, cal)
    cv = ext / f"cv_{modelo}.csv"
    if cv.exists():
        fig_serie(pd.read_csv(cv), cal)
    else:
        print("falta", cv, "(corre con --todo)")


if __name__ == "__main__":
    main()
