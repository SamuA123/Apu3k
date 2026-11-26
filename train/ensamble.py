"""Evalúa la U-Net (promedio de semillas) y su ensamble con modelos de control de sesion2 (rama modelo-control).

Uso: python train/ensamble.py [--control RUTA_SALIDAS_CONTROL]
Las predicciones de la U-Net se guardan en salidas/ con la misma firma de corte que control.py.
Los pesos del ensamble son fijos (rejilla), se reportan todos; no se eligen con un solo corte.
"""
import argparse
import sys
import zlib
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import validacion as V
from validacion import VARS, climatologia, horas, rmse
from unet import CONFIGS, modelo

RAIZ = Path(__file__).resolve().parent.parent
SAL = RAIZ / "salidas"


def firma(tva, ttr):
    return f"{zlib.crc32((''.join(tva) + str(len(ttr))).encode()):08x}"


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--control", default=str(RAIZ / "salidas"), help="carpeta con las predicciones de control")
    ap.add_argument("--unet", default="unet_global")
    ap.add_argument("--semillas", nargs="+", type=int, default=[0, 1, 2])
    a = ap.parse_args()
    SAL.mkdir(exist_ok=True)
    ctrl = Path(a.control)

    tr = np.load(V.DATA / "train.npz")
    t = tr["times"].astype(str)
    W, Y = V.ventanas(tr["X"], t), tr["Y"]
    ts = pd.to_datetime(t, format="%Y%m%d%H")
    fn = modelo(**CONFIGS[a.unet])
    filas = []
    for corte, (ini, fin) in V.CORTES.items():
        mtr = np.asarray(ts < pd.to_datetime(ini, format="%Y%m%d%H") - pd.Timedelta(hours=24))
        mva = (t >= ini) & (t <= fin) & (horas(t) % 3 == 0)
        f = firma(t[mva], t[mtr])
        ref = rmse(climatologia(Y[mtr], t[mtr])[horas(t[mva])], Y[mva])
        U = []
        for s in a.semillas:
            p = SAL / f"{a.unet}_{f}_s{s}.npy"
            if not p.exists():
                np.save(p, fn(W[mtr], Y[mtr], t[mtr], W[mva], t[mva], s).astype(np.float32))
            U.append(np.load(p))
        cand = {f"{a.unet}_s0": U[0], f"{a.unet}_x{len(U)}": np.mean(U, 0)}
        for c in ("krr_rbf_hora", "krr_lin_hora"):
            p = ctrl / f"{c}_{f}_s0.npy"
            if p.exists():
                K = np.load(p)
                cand[c] = K
                for w in (0.6, 0.7, 0.8):
                    cand[f"{a.unet}_x{len(U)}*{w}+{c}"] = w * np.mean(U, 0) + (1 - w) * K
            else:
                print("falta", p)
        for n, P in cand.items():
            e = rmse(P, Y[mva])
            filas.append(dict(modelo=n, corte=corte, skill=1 - (e / ref).mean(),
                              **{f"skill_{v}": x for v, x in zip(VARS, 1 - e / ref)}))
        print(corte, "listo", flush=True)
    R = pd.DataFrame(filas)
    R.to_csv(SAL / "ensamble.csv", index=False)
    T = R.pivot_table(index="modelo", columns="corte", values="skill", sort=False)[list(V.CORTES)]
    T["media"] = T.mean(1)
    print(T.round(4).to_string())
    print(R[R.corte == "junio"].set_index("modelo")[[f"skill_{v}" for v in VARS]].round(3).to_string())
