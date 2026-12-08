"""Prueba de la calibración 1.2 con boletines SENAMHI no usados al calibrar (solo producto; nunca Kaggle ni entrenamiento).

Uso (desde la raíz, con pdftotext en el PATH y las cachés de train/obs/validar_obs.py y calibrar.py):
    python -I docs/validacion_boletines.py <carpeta_externo> <carpeta_con_el_boletin_DZ04>
- Noche nueva: 20→21 jul 2025 (boletín DZ04 N° 138; no estaba en las 1349 noches de la calibración).
  Predicción como en la app: GFS histórico de Open-Meteo, gfs_global_s01234, corrección de 00 UTC y la
  Tmin de 07:00 a 07:00 hora local (ventana de SENAMHI). Se evalúa de dos formas:
  "con su estación": sesgo_c y sigma_c del JSON 1.2 en la celda (la noche no se usó al calibrar);
  "sin su estación": sesgo y sigma de la validación dejando esa estación fuera (externo/cv_*.csv), es
  decir, como una parcela a d km de la estación calibrada más cercana.
- Noches 6–8 ago 2024: ya estaban en la calibración, así que se usan las filas "dejar un año fuera"
  (2024 fuera) y "dejar una estación fuera" del mismo cv_*.csv.
- Recuay, agosto 2024: días con Tcal ≤ 0 frente al informe nacional de heladas (6 días, mínima −2.8 el 7/08).
Escribe docs/figuras/5_boletines_nuevos.png e imprime las tablas en Markdown (solo valores agregados).
"""
import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
sys.stdout.reconfigure(encoding="utf-8")
sys.path[:0] = [str(RAIZ / "train" / "obs"), str(RAIZ / "app")]
import leer_obs  # noqa: E402
from validar_obs import bilineal, corregir_00utc, tmin_noche  # noqa: E402

MODELO = "gfs_global_s01234"
NOCHE = "2025-07-21"
AGO = ["2024-08-06", "2024-08-07", "2024-08-08"]


def phi(x):
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))


def horario(ext, mes):
    g = np.load(ext / "gfs" / f"{mes}.npz")
    horas = pd.to_datetime(g["times"].astype(str), format="%Y%m%d%H")
    Tm = corregir_00utc(np.load(ext / "gfs" / f"pred_{MODELO}_{mes}.npy"), horas)
    return g["X"], horas, Tm


def resumen(d, col_t, col_p):
    e = d[col_t] - d.obs
    o, p = d.obs <= 0, d[col_p] >= 0.3          # umbral "Proteger" de la app
    return dict(n=len(d), sesgo=e.mean(), mae=e.abs().mean(), heladas=int(o.sum()),
                detectadas=int((o & p).sum()), falsas=int((~o & p).sum()))


def main(ext, carpeta):
    st = dict(np.load(RAIZ / "data" / "static.npz"))
    cal = json.loads((RAIZ / "app" / "calibracion" / "calibracion_tmin.json").read_text(encoding="utf-8"))
    assert cal["modelo"] == MODELO, cal["modelo"]
    sesgo, sig = np.array(cal["sesgo_c"]), np.array(cal["sigma_c"])
    cv = pd.read_csv(ext / f"cv_{MODELO}.csv")
    loso = cv[cv.esquema == "LOSO"].assign(b=lambda q: q.modelo - q.tcal).groupby("estacion")[["b", "sig", "d"]].mean()

    filas, _ = leer_obs.senamhi(carpeta)
    nuevas = pd.DataFrame([r for r in filas if r["tmin_c"] is not None and r["fecha"] == NOCHE])
    # mismo filtro que leer_obs.plausibles, con la mediana de cada estación en las noches ya leídas
    med = pd.read_csv(ext / "tmin_obs.csv").groupby("estacion").tmin_c.median()
    nuevas = nuevas[[abs(t - med.get(s, t)) <= 10 for s, t in zip(nuevas.estacion, nuevas.tmin_c)]]
    X, horas, Tm = horario(ext, "2025-07")
    R = []
    for _, o in nuevas.iterrows():
        f = int(np.abs(st["wrf_lats"] - o.lat).argmin()); c = int(np.abs(st["wrf_lons"] - o.lon).argmin())
        t = tmin_noche(Tm[:, f, c], horas, NOCHE, "SENAMHI")
        tg = tmin_noche(bilineal(X[..., 1], o.lat, o.lon) - 273.15, horas, NOCHE, "SENAMHI")
        r = dict(estacion=o.estacion, alt_m=o.alt_m, obs=o.tmin_c, gfs=tg, modelo=t,
                 t_con=t - sesgo[f, c], p_con=phi((0 - (t - sesgo[f, c])) / sig[f, c]))
        if o.estacion in loso.index:
            L = loso.loc[o.estacion]
            r.update(t_sin=t - L.b, p_sin=phi((0 - (t - L.b)) / L.sig), d_sin=L.d)
        R.append(r)
    R = pd.DataFrame(R)

    A = cv[cv.fecha.isin(AGO)].copy()
    A["p"] = A.p0
    loyo, losoA = A[A.esquema == "LOYO"], A[A.esquema == "LOSO"]

    # Recuay, agosto 2024 completo con el sesgo de "2024 fuera"
    X8, h8, T8 = horario(ext, "2024-08")
    ob = pd.read_csv(ext / "tmin_obs.csv").groupby("estacion")[["lat", "lon"]].first().loc["Recuay"]
    f = int(np.abs(st["wrf_lats"] - ob.lat).argmin()); c = int(np.abs(st["wrf_lons"] - ob.lon).argmin())
    q = cv[(cv.esquema == "LOYO") & (cv.estacion == "Recuay") & (cv.anio == 2024)]
    b, s = float((q.modelo - q.tcal).mean()), float(q.sig.mean())
    dias = [f"2024-08-{k:02d}" for k in range(1, 32)]
    tc = np.array([tmin_noche(T8[:, f, c], h8, x, "SENAMHI") for x in dias]) - b
    ok = np.isfinite(tc)
    rec = dict(noches=int(ok.sum()), dias_tcal_le0=int((tc[ok] <= 0).sum()),
               esperados=float(sum(phi(-v / s) for v in tc[ok])), tmin=float(np.nanmin(tc)),
               fecha_tmin=dias[int(np.nanargmin(tc))])

    # ---- tablas
    fmt = lambda v: "" if pd.isna(v) else (f"{v:.2f}" if isinstance(v, float) and abs(v) < 1 else f"{v:.1f}" if isinstance(v, float) else str(v))
    print(f"\n### Noche {NOCHE} por estación (°C; P = P(Tmin ≤ 0))\n")
    cols = ["estacion", "alt_m", "obs", "gfs", "modelo", "t_con", "p_con", "t_sin", "p_sin", "d_sin"]
    print("| " + " | ".join(cols) + " |\n|" + "---|" * len(cols))
    for _, r in R.iterrows():
        print("| " + " | ".join(fmt(r[k]) for k in cols) + " |")
    T = [("21 jul 2025, GFS interpolado (sin calibrar)", resumen(R.assign(pg=np.nan), "gfs", "pg")),
         ("21 jul 2025, modelo sin calibrar", resumen(R.assign(pm=np.nan), "modelo", "pm")),
         ("21 jul 2025, calibrado con su estación", resumen(R, "t_con", "p_con"))]
    Rs = R.dropna(subset=["t_sin"])
    T += [(f"21 jul 2025, calibrado sin su estación, d ≤ 15 km", resumen(Rs[Rs.d_sin <= 15], "t_sin", "p_sin")),
          (f"21 jul 2025, calibrado sin su estación, d > 15 km", resumen(Rs[Rs.d_sin > 15], "t_sin", "p_sin")),
          ("6–8 ago 2024, dejando 2024 fuera", resumen(loyo, "tcal", "p")),
          ("6–8 ago 2024, sin su estación, d ≤ 15 km", resumen(losoA[losoA.d <= 15], "tcal", "p")),
          ("6–8 ago 2024, sin su estación, d > 15 km", resumen(losoA[losoA.d > 15], "tcal", "p"))]
    print("\n| caso | n | sesgo | MAE | heladas obs. | detectadas (P ≥ 0.3) | falsas alarmas |\n|---|---|---|---|---|---|---|")
    for nom, m in T:
        sin_p = "sin calibrar" in nom
        print(f"| {nom} | {m['n']} | {m['sesgo']:+.2f} | {m['mae']:.2f} | {m['heladas']} | "
              f"{'—' if sin_p else m['detectadas']} | {'—' if sin_p else m['falsas']} |")
    print(f"\nRecuay ago 2024 (2024 fuera): {rec}")

    # ---- figura (tabla)
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(11, 0.45 * (len(T) + 2)))
    ax.axis("off")
    cel = [[nom, m["n"], f"{m['sesgo']:+.2f}", f"{m['mae']:.2f}", m["heladas"],
            "—" if "sin calibrar" in nom else m["detectadas"], "—" if "sin calibrar" in nom else m["falsas"]] for nom, m in T]
    tb = ax.table(cellText=cel, colLabels=["caso", "n", "sesgo °C", "MAE °C", "heladas obs.", "detectadas", "falsas"],
                  loc="center", colWidths=[0.47, 0.05, 0.09, 0.08, 0.1, 0.1, 0.08])
    tb.auto_set_font_size(False); tb.set_fontsize(9); tb.scale(1, 1.4)
    ax.set_title("Calibración 1.2: noche nueva (21 jul 2025) y validación cruzada (6–8 ago 2024); detectada = P(≤0 °C) ≥ 0.3",
                 fontsize=10)
    fig.tight_layout()
    fig.savefig(RAIZ / "docs" / "figuras" / "5_boletines_nuevos.png", dpi=150)


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
