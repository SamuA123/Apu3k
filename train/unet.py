"""U-Net residual con relieve (Apu3k). Predice la anomalía respecto de la climatología horaria.

Uso:  python train/unet.py NOMBRE [NOMBRE ...] [--cortes mayo junio] [--semillas 0 1 2]
Entradas: GFS t-2..t (data oficial), hora, DEM y sus derivadas. Épocas fijas: no mira la validación.
"""
import argparse
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
import torch
import torch.nn as nn
import torch.nn.functional as F

sys.path.insert(0, str(Path(__file__).resolve().parent))
import validacion as V
from validacion import DATA, VARS, climatologia, dev, horas
from red import _matriz_grid, construir

BASE = dict(w=48, unet=True, gfs_pos=8, est=8, k_global=0, drop=0.1, ruido=0.0, loss="mse",
            epocas=30, lr=2e-3, wd=1e-2, bs=32, dem_feats=True, pesos_var=(1, 1, 1, 1), tau=0, base="clim")
CONFIGS = {
    "unet": {},
    "unet_rmse": dict(loss="rmse"),
    "plano": dict(loss="rmse", unet=False),
    "unet_global": dict(loss="rmse", k_global=48),
    "unet_ruido": dict(loss="rmse", ruido=0.15),
    "unet_drop": dict(loss="rmse", drop=0.3, wd=5e-2),
    "unet_w24": dict(loss="rmse", w=24),
    "unet_w96": dict(loss="rmse", w=96),
    "unet_ep15": dict(loss="rmse", epocas=15),
    "unet_ep60": dict(loss="rmse", epocas=60),
    "unet_sin_relieve": dict(loss="rmse", dem_feats=False),
    "g_viento": dict(loss="rmse", k_global=48, pesos_var=(0.8, 0.8, 1.2, 1.2)),
    "g_k96": dict(loss="rmse", k_global=96),
    "g_w64": dict(loss="rmse", k_global=48, w=64),
    "g_ep40": dict(loss="rmse", k_global=48, epocas=40),
    "g_rec20": dict(loss="rmse", k_global=48, tau=20),
    "g_rec45": dict(loss="rmse", k_global=48, tau=45),
    "g_pasado6": dict(loss="rmse", k_global=48, lags=(5, 4, 3, 2, 1, 0)),
    "g_pasado12": dict(loss="rmse", k_global=48, lags=(12, 9, 6, 3, 2, 1, 0)),
    "gfs_global": dict(loss="rmse", k_global=48, base="gfs"),
    "gfs_w64": dict(loss="rmse", k_global=48, base="gfs", w=64),
    "gfs_viento": dict(loss="rmse", k_global=48, base="gfs", pesos_var=(0.8, 0.8, 1.2, 1.2)),
    "gfs_ep45": dict(loss="rmse", k_global=48, base="gfs", epocas=45),
    "gfs_drop": dict(loss="rmse", k_global=48, base="gfs", drop=0.25, wd=3e-2),
    "gfs_drop40": dict(loss="rmse", k_global=48, base="gfs", drop=0.4, wd=0.1),
    "gfs_drop25wd10": dict(loss="rmse", k_global=48, base="gfs", drop=0.25, wd=0.1),
    "gfs_drop25_ep20": dict(loss="rmse", k_global=48, base="gfs", drop=0.25, wd=3e-2, epocas=20),
    "gfs_ini": dict(loss="rmse", k_global=48, base="gfs", lags=(2, 1, 0, "ini")),
    "gfs_futuro3": dict(loss="rmse", k_global=48, base="gfs", lags=(2, 1, 0, -1, -2, -3)),
    "gfs_futuro1": dict(loss="rmse", k_global=48, base="gfs", lags=(2, 1, 0, -1)),
    "atencion": dict(loss="rmse", arq="atencion", d=128, capas=3),
    "g_futuro3": dict(loss="rmse", k_global=48, lags=(2, 1, 0, -1, -2, -3)),  # SOLO local: pendiente de reglas
}


def T(a):
    return torch.tensor(np.asarray(a), dtype=torch.float32, device=dev)


_MG = None


def base_gfs(X, lags=(2, 1, 0)):
    """GFS de la hora t (lag 0) interpolado bilinealmente a la grilla WRF: (n, 70, 35, 4), fila 0 = sur."""
    global _MG
    if _MG is None:
        st = np.load(DATA / "static.npz")
        LAT, LON = np.meshgrid(st["wrf_lats"], st["wrf_lons"], indexing="ij")
        g, o = st["gfs_lats"], st["gfs_lons"]
        _MG = _matriz_grid(np.stack([(LON - o[0]) / (o[-1] - o[0]) * 2 - 1, (LAT - g[0]) / (g[-1] - g[0]) * 2 - 1], -1), 17, 13)
    Xt = np.asarray(X[:, list(lags).index(0)], np.float32).reshape(len(X), 221, 4)
    return np.einsum("pq,nqc->npc", _MG, Xt).reshape(len(X), 70, 35, 4)


def entrenar(X, Y, t, semilla, **cfg):
    c = {**BASE, **cfg}
    torch.manual_seed(semilla)
    rng = np.random.default_rng(semilla)
    mu, sd = X[:, -1].mean((0, 1, 2)), X[:, -1].std((0, 1, 2))
    B = base_gfs(X, c.get("lags", (2, 1, 0))) if c["base"] == "gfs" else 0.0   # base "gfs": corrige al GFS interpolado
    C = climatologia(Y - B, t)
    A = Y - B - C[horas(t)]
    asd = A.std((0, 1, 2))
    x, y, h = T((X - mu) / sd), T(A / asd), T(horas(t))
    net = construir(c, dict(np.load(DATA / "static.npz"))).to(dev)
    opt = torch.optim.AdamW(net.parameters(), lr=c["lr"], weight_decay=c["wd"])
    nb = -(-len(x) // c["bs"])
    sch = torch.optim.lr_scheduler.OneCycleLR(opt, max_lr=c["lr"], total_steps=c["epocas"] * nb)
    net.train()
    if c["tau"]:  # muestreo con más peso a lo reciente (días); mismo número de pasos
        dias = (pd.to_datetime(t, format="%Y%m%d%H") - pd.to_datetime(t[-1], format="%Y%m%d%H")).total_seconds() / 86400
        pr = np.exp(np.asarray(dias) / c["tau"])
        pr = pr / pr.sum()
    for _ in range(c["epocas"]):
        orden = rng.choice(len(x), len(x), p=pr) if c["tau"] else rng.permutation(len(x))
        for b in np.array_split(orden, nb):
            b = torch.as_tensor(b, device=dev)
            xb = x[b]
            if c["ruido"]:  # desplazamiento por variable, común a toda la ventana
                xb = xb + c["ruido"] * torch.randn(len(b), 1, 1, 1, 4, device=dev)
            e = ((net(xb, h[b]) - y[b]) ** 2).mean((0, 1, 2))
            pv = torch.tensor(c["pesos_var"], device=dev, dtype=torch.float32)
            loss = (e * pv).mean() if c["loss"] == "mse" else ((e + 1e-6).sqrt() * pv).mean()
            opt.zero_grad()
            loss.backward()
            nn.utils.clip_grad_norm_(net.parameters(), 1.0)
            opt.step()
            sch.step()
    net.eval()
    return net, dict(mu=mu, sd=sd, C=C, asd=asd, base=c["base"], lags=tuple(c.get("lags", (2, 1, 0))))


def predecir(net, s, X, t, bs=128):
    with torch.no_grad():
        p = torch.cat([net(T((X[i:i + bs] - s["mu"]) / s["sd"]), T(horas(t[i:i + bs])))
                       for i in range(0, len(X), bs)])
    Y = s["C"][horas(t)] + p.cpu().numpy() * s["asd"]
    if s.get("base") == "gfs":
        Y = Y + base_gfs(X, s["lags"])
    Y[..., 0] = np.clip(Y[..., 0], 0, 100)
    return Y


def modelo(**cfg):
    def fn(Xtr, Ytr, ttr, Xva, tva, semilla):
        net, s = entrenar(Xtr, Ytr, ttr, semilla, **cfg)
        return predecir(net, s, Xva, tva)
    return fn


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("nombres", nargs="+")
    ap.add_argument("--cortes", nargs="+", default=list(V.CORTES))
    ap.add_argument("--semillas", nargs="+", type=int, default=[0])
    ap.add_argument("--csv")
    a = ap.parse_args()
    V.CORTES = {k: V.CORTES[k] for k in a.cortes}
    todo = []
    for n in a.nombres:
        t0 = time.time()
        fn = V.baseline_starter if n == "starter" else modelo(**CONFIGS[n])
        R = V.evaluar(fn, n, tuple(a.semillas), {**BASE, **CONFIGS.get(n, {})}.get("lags", (2, 1, 0)))
        todo.append(R)
        g = R.groupby("corte", sort=False)[["skill"] + [f"skill_{v}" for v in VARS]].mean().round(3)
        print(f"\n{n}  ({time.time() - t0:.0f}s)\n{g.to_string()}", flush=True)
        if a.csv:
            pd.concat(todo).to_csv(a.csv, index=False)
