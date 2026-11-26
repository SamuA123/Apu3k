"""¿Suavizar en el tiempo la corrección de la red mejora el skill? Solo usa X (permitido): predice todas las horas.

Uso: python train/suavizado.py [--config gfs_global] [--semillas 0 1 2] [--cortes lejano junio mayo]
Se suaviza A = P - (base GFS + climatología del residuo), la parte aprendida, con pesos (w, 1-2w, w) sobre horas
contiguas reales (si falta la vecina, se usa la propia). Las horas evaluadas son las de cada 3 h.
"""
import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import validacion as V
from validacion import VARS, climatologia, horas, rmse
from unet import CONFIGS, base_gfs, entrenar, predecir

ap = argparse.ArgumentParser()
ap.add_argument("--config", default="gfs_global")
ap.add_argument("--semillas", nargs="+", type=int, default=[0, 1, 2])
ap.add_argument("--cortes", nargs="+", default=["lejano", "junio", "mayo"])
a = ap.parse_args()

tr = np.load(V.DATA / "train.npz")
t = tr["times"].astype(str)
W, Y = V.ventanas(tr["X"], t), tr["Y"]
ts = pd.to_datetime(t, format="%Y%m%d%H")
filas = []
for corte in a.cortes:
    ini, fin, *fin_tr = V.CORTES[corte]
    mtr = np.asarray(ts < pd.to_datetime(fin_tr[0] if fin_tr else ini, format="%Y%m%d%H") - pd.Timedelta(hours=24))
    mva = (t >= ini) & (t <= fin)
    tv = t[mva]
    ev = horas(tv) % 3 == 0
    ref = rmse(climatologia(Y[mtr], t[mtr])[horas(tv[ev])], Y[mva][ev])
    A, Bs = [], None
    for s in a.semillas:
        net, st = entrenar(W[mtr], Y[mtr], t[mtr], s, **CONFIGS[a.config])
        P = predecir(net, st, W[mva], tv)
        base = st["C"][horas(tv)] + (base_gfs(W[mva], st["lags"]) if st["base"] == "gfs" else 0.0)
        A.append(P - base)
        Bs = base
    A = np.mean(A, 0)
    tt = pd.to_datetime(tv, format="%Y%m%d%H")
    pos = {k: i for i, k in enumerate(tt)}
    prev = np.array([pos.get(k - pd.Timedelta(hours=1), i) for i, k in enumerate(tt)])
    nxt = np.array([pos.get(k + pd.Timedelta(hours=1), i) for i, k in enumerate(tt)])
    for w in (0.0, 0.1, 0.2, 0.25, 0.33):
        As = (1 - 2 * w) * A + w * A[prev] + w * A[nxt]
        Ps = Bs + As
        Ps[..., 0] = np.clip(Ps[..., 0], 0, 100)
        e = rmse(Ps[ev], Y[mva][ev])
        filas.append(dict(corte=corte, w=w, skill=1 - (e / ref).mean(),
                          **{f"skill_{v}": x for v, x in zip(VARS, 1 - e / ref)}))
    print(corte, "listo", flush=True)
R = pd.DataFrame(filas)
print(R.pivot_table(index="w", columns="corte", values="skill")[a.cortes].round(4).to_string())
print(R.groupby("w")[[f"skill_{v}" for v in VARS]].mean().round(3).to_string())
