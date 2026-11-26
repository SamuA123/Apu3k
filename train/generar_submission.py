"""Entrena una configuración con TODO train, predice test y escribe submission.csv + pesos.

Uso (desde la raíz):  python train/generar_submission.py unet_global --semillas 0 1 2
Los pesos guardan la red y la normalización (mu, sd, climatología, asd), para que el producto
no necesite train.npz.
"""
import argparse
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd
os.environ.setdefault("CUBLAS_WORKSPACE_CONFIG", ":4096:8")  # cuBLAS determinista
import torch

torch.use_deterministic_algorithms(True)
torch.backends.cudnn.deterministic = True
torch.backends.cudnn.benchmark = False
sys.path.insert(0, str(Path(__file__).resolve().parent))
from validacion import DATA, VARS, ventanas
from unet import BASE, CONFIGS, entrenar, predecir

RAIZ = Path(__file__).resolve().parent.parent

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("nombre")
    ap.add_argument("--semillas", nargs="+", type=int, default=[0])
    a = ap.parse_args()

    tr, te = np.load(DATA / "train.npz"), np.load(DATA / "test.npz")
    ttr, tte = tr["times"].astype(str), te["times"].astype(str)
    cfg = {**BASE, **CONFIGS[a.nombre]}
    lags = tuple(cfg.get("lags", (2, 1, 0)))
    Wtr, Wte = ventanas(tr["X"], ttr, lags), ventanas(te["X"], tte, lags)

    P, pesos = [], []
    for s in a.semillas:
        net, st = entrenar(Wtr, tr["Y"], ttr, s, **CONFIGS[a.nombre])
        P.append(predecir(net, st, Wte, tte))
        pesos.append({k: v.cpu() for k, v in net.state_dict().items()})
        print("semilla", s, "lista", flush=True)
    P = np.mean(P, 0)

    sample = pd.read_csv(DATA / "sample_submission.csv")
    pos = {k: i for i, k in enumerate(tte)}
    p = sample["id"].str.split("_", expand=True)
    ti, r, c = p[0].map(pos).values, p[1].astype(int).values, p[2].astype(int).values
    assert not np.isnan(ti.astype(float)).any()
    sub = pd.DataFrame({"id": sample["id"]})
    for k, v in enumerate(VARS):
        sub[v] = P[ti, r, c, k].round(3)
    assert sub.shape == sample.shape and np.isfinite(sub[VARS].values).all()

    etiqueta = f"{a.nombre}_s{''.join(map(str, a.semillas))}"
    salida = RAIZ / "salidas" / f"submission_{etiqueta}.csv"
    salida.parent.mkdir(exist_ok=True)
    sub.to_csv(salida, index=False)
    (RAIZ / "models").mkdir(exist_ok=True)
    torch.save({"config": cfg, "semillas": a.semillas, "pesos": pesos,
                "norm": {k: torch.tensor(np.asarray(v)) for k, v in st.items() if k in ("mu", "sd", "C", "asd")},
                "static": {k: torch.tensor(np.asarray(np.load(DATA / "static.npz")[k]))
                           for k in ("dem", "wrf_lats", "wrf_lons", "gfs_lats", "gfs_lons")}},
               RAIZ / "models" / f"{etiqueta}.pt")
    print("CSV:", salida, sub.shape)
    print("medias", sub[VARS].mean().round(3).to_dict())
