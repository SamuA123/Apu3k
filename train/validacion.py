"""Validación temporal de Apu3k: 3 cortes, métrica oficial y baseline del starter.

Uso (desde la raíz):  python train/validacion.py
Para un modelo nuevo: evaluar(fn), con fn(Xtr, Ytr, ttr, Xva, tva, semilla) -> (n, 70, 35, 4).
Xtr y Xva son ventanas [t-2, t-1, t]: (n, 3, 17, 13, 4).
- Cada corte entrena solo con el pasado y deja 24 h de separación.
- Solo puntúan las horas 00, 03, ..., 21 UTC, como en Kaggle.
- fn no recibe Yva: no se puede elegir la época con el tramo evaluado.
"""
from pathlib import Path
import numpy as np
import pandas as pd
import torch, torch.nn as nn, torch.nn.functional as F

import os
DATA = Path(os.environ.get("APU3K_DATA", Path(__file__).resolve().parent.parent / "data"))
VARS = ["RH", "T", "U", "V"]
DIV_KAGGLE = np.array([25.360, 2.0652, 2.6776, 2.0876])
CORTES = {"abril": ("2024041000", "2024042323"),
          "mayo": ("2024051600", "2024053023"),
          "junio": ("2024061600", "2024063023"),
          # simula el salto de estación del test: entrena solo hasta el 15 de mayo y evalúa fines de junio
          "lejano": ("2024061600", "2024063023", "2024051600")}
dev = "cuda" if torch.cuda.is_available() else "cpu"


def horas(t):
    return np.array([int(k[-2:]) for k in t])


def climatologia(Y, t):
    return np.stack([Y[horas(t) == k].mean(0) for k in range(24)])


def ventanas(X, t, lags=(2, 1, 0)):
    """lags en horas antes de t (negativos = horas futuras del GFS). Si falta una hora,
    usa la disponible más cercana en dirección a t."""
    ts = pd.to_datetime(t, format="%Y%m%d%H")
    pos = {k: i for i, k in enumerate(ts)}
    out = np.empty((len(X), len(lags)) + X.shape[1:], np.float32)
    for i, k in enumerate(ts):
        for j, lag in enumerate(lags):
            if lag == "ini":  # GFS de las 00 UTC del mismo día (inicio de la corrida diaria del WRF)
                lag = int((k - k.normalize()) / pd.Timedelta(hours=1))
            paso = -1 if lag >= 0 else 1
            out[i, j] = X[next(pos[k - pd.Timedelta(hours=q)] for q in range(lag, paso, paso)
                               if k - pd.Timedelta(hours=q) in pos)]
    return out


def rmse(P, Y):
    return np.sqrt(((P.astype(np.float64) - Y) ** 2).mean((0, 1, 2)))


def evaluar(fn, nombre, semillas=(0, 1, 2), lags=(2, 1, 0)):
    tr = np.load(DATA / "train.npz")
    W, Y, t = ventanas(tr["X"], tr["times"].astype(str), lags), tr["Y"], tr["times"].astype(str)
    ts = pd.to_datetime(t, format="%Y%m%d%H")
    filas = []
    for corte, (a, b, *fin_tr) in CORTES.items():
        ini = pd.to_datetime(fin_tr[0] if fin_tr else a, format="%Y%m%d%H")
        mtr = np.asarray(ts < ini - pd.Timedelta(hours=24))
        mva = (t >= a) & (t <= b) & (horas(t) % 3 == 0)
        ref = rmse(climatologia(Y[mtr], t[mtr])[horas(t[mva])], Y[mva])
        for s in semillas:
            e = rmse(fn(W[mtr], Y[mtr], t[mtr], W[mva], t[mva], s), Y[mva])
            filas.append(dict(modelo=nombre, corte=corte, semilla=s, n_tr=int(mtr.sum()), n_va=int(mva.sum()),
                              skill=1 - (e / ref).mean(), kaggle=1 - (e / DIV_KAGGLE).mean(),
                              **{f"skill_{v}": x for v, x in zip(VARS, 1 - e / ref)},
                              **{f"rmse_{v}": x for v, x in zip(VARS, e)}))
    return pd.DataFrame(filas)


class StarterNet(nn.Module):
    def __init__(self, grid, dem, w=64):
        super().__init__()
        self.register_buffer("grid", grid); self.register_buffer("dem", dem)
        self.enc = nn.Sequential(nn.Conv2d(14, w, 3, padding=1), nn.GELU(), nn.Conv2d(w, w, 3, padding=1), nn.GELU())
        self.static = nn.Parameter(torch.zeros(1, 8, 70, 35))
        self.dec = nn.Sequential(nn.Conv2d(w + 9, w, 3, padding=1), nn.GELU(),
                                 nn.Conv2d(w, w, 3, padding=1), nn.GELU(), nn.Conv2d(w, 4, 1))

    def forward(self, x, h):
        B = len(x)
        x = x.permute(0, 1, 4, 2, 3).reshape(B, 12, 17, 13)
        ang = 2 * np.pi * h / 24
        hh = torch.stack([torch.sin(ang), torch.cos(ang)], 1)[..., None, None].expand(B, 2, 17, 13)
        f = F.grid_sample(self.enc(torch.cat([x, hh], 1)), self.grid.expand(B, -1, -1, -1), align_corners=True)
        f = torch.cat([f, self.dem.expand(B, -1, -1, -1), self.static.expand(B, -1, -1, -1)], 1)
        return self.dec(f).permute(0, 2, 3, 1)


def baseline_starter(Xtr, Ytr, ttr, Xva, tva, semilla, epocas=25):
    torch.manual_seed(semilla); rng = np.random.default_rng(semilla)
    st = np.load(DATA / "static.npz")
    LAT, LON = np.meshgrid(st["wrf_lats"], st["wrf_lons"], indexing="ij")
    gy = (LAT - st["gfs_lats"][0]) / (st["gfs_lats"][-1] - st["gfs_lats"][0]) * 2 - 1
    gx = (LON - st["gfs_lons"][0]) / (st["gfs_lons"][-1] - st["gfs_lons"][0]) * 2 - 1
    T = lambda a: torch.tensor(a, dtype=torch.float32, device=dev)
    d = st["dem"]
    net = StarterNet(T(np.stack([gx, gy], -1)[None]), T((d - d.mean()) / d.std())[None, None]).to(dev)
    mu, sd = Xtr[:, -1].mean((0, 1, 2)), Xtr[:, -1].std((0, 1, 2))
    C = climatologia(Ytr, ttr)
    asd = (Ytr - C[horas(ttr)]).std((0, 1, 2))
    x, y, h = T((Xtr - mu) / sd), T((Ytr - C[horas(ttr)]) / asd), T(horas(ttr))
    opt = torch.optim.AdamW(net.parameters(), lr=2e-3, weight_decay=1e-4)
    sch = torch.optim.lr_scheduler.OneCycleLR(opt, max_lr=2e-3, total_steps=epocas * -(-len(x) // 32))
    for _ in range(epocas):
        for b in np.array_split(rng.permutation(len(x)), -(-len(x) // 32)):
            b = torch.as_tensor(b, device=dev)
            loss = F.mse_loss(net(x[b], h[b]), y[b])
            opt.zero_grad(); loss.backward(); opt.step(); sch.step()
    net.eval()
    with torch.no_grad():
        p = torch.cat([net(T((Xva[i:i + 128] - mu) / sd), T(horas(tva[i:i + 128]))) for i in range(0, len(Xva), 128)])
    return C[horas(tva)] + p.cpu().numpy() * asd


if __name__ == "__main__":
    clim = lambda Xtr, Ytr, ttr, Xva, tva, s: climatologia(Ytr, ttr)[horas(tva)]
    R = pd.concat([evaluar(clim, "climatologia", (0,)), evaluar(baseline_starter, "starter")])
    num = [c for c in R.columns if c.startswith(("skill", "kaggle", "rmse"))]
    pd.set_option("display.width", 220, "display.max_columns", 30)
    print(R.groupby(["modelo", "corte"], sort=False)[["n_tr", "n_va"] + num].mean().round(3).to_string())
    print("\nstarter, desviación entre semillas (skill):")
    print(R[R.modelo == "starter"].groupby("corte", sort=False)["skill"].std().round(4).to_string())
