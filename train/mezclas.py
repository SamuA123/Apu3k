"""Promedios de redes (semillas y arquitecturas) sobre los cortes de validación, con caché en salidas/.

Uso: python train/mezclas.py --redes unet_global:0-4 g_w64:0-2 --cortes mayo junio
Imprime el skill de cada promedio candidato. Las predicciones se guardan como {config}_{firma}_s{semilla}.npy.
"""
import argparse
import itertools
import sys
import zlib
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import validacion as V
from validacion import VARS, climatologia, horas, rmse
from unet import CONFIGS, modelo

import os
SAL = Path(os.environ.get("APU3K_SALIDAS", Path(__file__).resolve().parent.parent / "salidas"))


def rango(s):
    a, _, b = s.partition("-")
    return list(range(int(a), int(b or a) + 1))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--redes", nargs="+", required=True, help="config:semillas, p. ej. unet_global:0-4")
    ap.add_argument("--cortes", nargs="+", default=list(V.CORTES))
    a = ap.parse_args()
    redes = {n: rango(s) for n, s in (r.split(":") for r in a.redes)}
    tr = np.load(V.DATA / "train.npz")
    t = tr["times"].astype(str)
    W, Y = V.ventanas(tr["X"], t), tr["Y"]
    ts = pd.to_datetime(t, format="%Y%m%d%H")
    filas = []
    for corte in a.cortes:
        ini, fin, *fin_tr = V.CORTES[corte]
        mtr = np.asarray(ts < pd.to_datetime(fin_tr[0] if fin_tr else ini, format="%Y%m%d%H") - pd.Timedelta(hours=24))
        mva = (t >= ini) & (t <= fin) & (horas(t) % 3 == 0)
        f = f"{zlib.crc32((''.join(t[mva]) + str(mtr.sum())).encode()):08x}"
        ref = rmse(climatologia(Y[mtr], t[mtr])[horas(t[mva])], Y[mva])
        P = {}
        for n, ss in redes.items():
            for s in ss:
                p = SAL / f"{n}_{f}_s{s}.npy"
                if not p.exists():
                    np.save(p, modelo(**CONFIGS[n])(W[mtr], Y[mtr], t[mtr], W[mva], t[mva], s).astype(np.float32))
                    print(f"  {corte} {n} s{s}", flush=True)
                P[(n, s)] = np.load(p)
        cand = {}
        for n, ss in redes.items():
            for k in sorted({1, 3, len(ss)}):
                if k <= len(ss):
                    cand[f"{n} x{k}"] = [(n, s) for s in ss[:k]]
        if len(redes) > 1:
            cand["todas"] = list(P)
            for (n1, s1), (n2, s2) in itertools.combinations(redes.items(), 2):
                k = min(len(s1), len(s2))
                cand[f"{n1} x{k} + {n2} x{k}"] = [(n1, s) for s in s1[:k]] + [(n2, s) for s in s2[:k]]
        for nombre, miembros in cand.items():
            e = rmse(np.mean([P[m] for m in miembros], 0), Y[mva])
            filas.append(dict(mezcla=nombre, corte=corte, skill=1 - (e / ref).mean(),
                              **{f"skill_{v}": x for v, x in zip(VARS, 1 - e / ref)}))
    R = pd.DataFrame(filas)
    print(R.pivot_table(index="mezcla", columns="corte", values="skill", sort=False)[a.cortes].round(4).to_string())
    print(R[R.corte == a.cortes[-1]].set_index("mezcla")[[f"skill_{v}" for v in VARS]].round(3).to_string())
