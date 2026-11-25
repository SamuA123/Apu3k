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

BASE = dict(w=48, unet=True, gfs_pos=8, est=8, k_global=0, drop=0.1, ruido=0.0, loss="mse",
            epocas=30, lr=2e-3, wd=1e-2, bs=32, dem_feats=True)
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
}


def T(a):
    return torch.tensor(np.asarray(a), dtype=torch.float32, device=dev)


def canales_relieve(dem, completo=True):
    z = (dem - dem.mean()) / dem.std()
    if not completo:
        return np.stack([z])
    gy, gx = np.gradient(dem, 3000.0)
    d = torch.tensor(dem, dtype=torch.float32)[None, None]

    def suave(k):
        return F.avg_pool2d(F.pad(d, (k // 2,) * 4, mode="replicate"), k, 1)[0, 0].numpy()

    r = [z, gx / gx.std(), gy / gy.std()]
    r += [(dem - suave(k)) / (dem - suave(k)).std() for k in (5, 11, 21)]
    return np.stack(r)


class Bloque(nn.Module):
    def __init__(self, a, b, drop):
        super().__init__()
        self.c = nn.Sequential(
            nn.Conv2d(a, b, 3, padding=1, padding_mode="replicate"), nn.GroupNorm(8, b), nn.GELU(), nn.Dropout2d(drop),
            nn.Conv2d(b, b, 3, padding=1, padding_mode="replicate"), nn.GroupNorm(8, b), nn.GELU())
        self.s = nn.Conv2d(a, b, 1)

    def forward(self, x):
        return self.c(x) + self.s(x)


class Red(nn.Module):
    def __init__(self, c):
        super().__init__()
        st = np.load(DATA / "static.npz")
        self.c, w = c, c["w"]
        LAT, LON = np.meshgrid(st["wrf_lats"], st["wrf_lons"], indexing="ij")
        g, o = st["gfs_lats"], st["gfs_lons"]
        self.register_buffer("grid", T(np.stack([(LON - o[0]) / (o[-1] - o[0]) * 2 - 1,
                                                 (LAT - g[0]) / (g[-1] - g[0]) * 2 - 1], -1)[None]))
        dem = canales_relieve(st["dem"].astype(np.float32), c["dem_feats"])
        self.register_buffer("rel", T(dem)[None])
        self.pos = nn.Parameter(torch.zeros(1, c["gfs_pos"], 17, 13))
        self.est = nn.Parameter(torch.zeros(1, c["est"], 70, 35))
        self.enc = nn.Sequential(nn.Conv2d(14 + c["gfs_pos"], w, 3, padding=1), nn.GELU(), nn.Dropout2d(c["drop"]),
                                 nn.Conv2d(w, w, 3, padding=1), nn.GELU())
        e, p = w + 12 + 2 + len(dem) + c["est"], c["drop"]
        if c["unet"]:
            self.d1, self.d2, self.d3 = Bloque(e, w, 0.0), Bloque(w, 2 * w, p), Bloque(2 * w, 2 * w, p)
            self.u2, self.u1 = Bloque(4 * w, w, p), Bloque(2 * w, w, 0.0)
        else:
            self.d1, self.u1 = Bloque(e, w, p), Bloque(w, w, 0.0)
        self.out = nn.Conv2d(w, 4, 1)
        if c["k_global"]:
            k = c["k_global"]
            self.glob = nn.Sequential(nn.Flatten(), nn.Linear(14 * 221, 128), nn.GELU(), nn.Dropout(0.3),
                                      nn.Linear(128, k))
            self.mapas = nn.Parameter(torch.randn(k, 4, 70, 35) * 0.01)

    def forward(self, x, h):
        B = len(x)
        x = x.permute(0, 1, 4, 2, 3).reshape(B, 12, 17, 13)
        ang = 2 * np.pi * h / 24
        hh = torch.stack([torch.sin(ang), torch.cos(ang)], 1)[..., None, None]
        xh = torch.cat([x, hh.expand(B, 2, 17, 13)], 1)

        def ex(a):
            return a.expand(B, -1, -1, -1)

        def up(q, r):
            return F.interpolate(q, size=r.shape[-2:], mode="bilinear", align_corners=False)

        f = torch.cat([self.enc(torch.cat([xh, ex(self.pos)], 1)), x], 1)
        f = F.grid_sample(f, ex(self.grid), align_corners=True)
        a = self.d1(torch.cat([f, hh.expand(B, 2, 70, 35), ex(self.rel), ex(self.est)], 1))
        if self.c["unet"]:
            b = self.d2(F.max_pool2d(a, 2))
            d = self.d3(F.max_pool2d(b, 2))
            b = self.u2(torch.cat([up(d, b), b], 1))
            a = self.u1(torch.cat([up(b, a), a], 1))
        else:
            a = self.u1(a)
        y = self.out(a)
        if self.c["k_global"]:
            y = y + torch.einsum("bk,kcij->bcij", self.glob(xh), self.mapas)
        return y.permute(0, 2, 3, 1)


def entrenar(X, Y, t, semilla, **cfg):
    c = {**BASE, **cfg}
    torch.manual_seed(semilla)
    rng = np.random.default_rng(semilla)
    mu, sd = X[:, -1].mean((0, 1, 2)), X[:, -1].std((0, 1, 2))
    C = climatologia(Y, t)
    A = Y - C[horas(t)]
    asd = A.std((0, 1, 2))
    x, y, h = T((X - mu) / sd), T(A / asd), T(horas(t))
    net = Red(c).to(dev)
    opt = torch.optim.AdamW(net.parameters(), lr=c["lr"], weight_decay=c["wd"])
    nb = -(-len(x) // c["bs"])
    sch = torch.optim.lr_scheduler.OneCycleLR(opt, max_lr=c["lr"], total_steps=c["epocas"] * nb)
    net.train()
    for _ in range(c["epocas"]):
        for b in np.array_split(rng.permutation(len(x)), nb):
            b = torch.as_tensor(b, device=dev)
            xb = x[b]
            if c["ruido"]:  # desplazamiento por variable, común a toda la ventana
                xb = xb + c["ruido"] * torch.randn(len(b), 1, 1, 1, 4, device=dev)
            e = ((net(xb, h[b]) - y[b]) ** 2).mean((0, 1, 2))
            loss = e.mean() if c["loss"] == "mse" else (e + 1e-6).sqrt().mean()
            opt.zero_grad()
            loss.backward()
            nn.utils.clip_grad_norm_(net.parameters(), 1.0)
            opt.step()
            sch.step()
    net.eval()
    return net, dict(mu=mu, sd=sd, C=C, asd=asd)


def predecir(net, s, X, t, bs=128):
    with torch.no_grad():
        p = torch.cat([net(T((X[i:i + bs] - s["mu"]) / s["sd"]), T(horas(t[i:i + bs])))
                       for i in range(0, len(X), bs)])
    Y = s["C"][horas(t)] + p.cpu().numpy() * s["asd"]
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
        R = V.evaluar(fn, n, tuple(a.semillas))
        todo.append(R)
        g = R.groupby("corte", sort=False)[["skill"] + [f"skill_{v}" for v in VARS]].mean().round(3)
        print(f"\n{n}  ({time.time() - t0:.0f}s)\n{g.to_string()}", flush=True)
        if a.csv:
            pd.concat(todo).to_csv(a.csv, index=False)
