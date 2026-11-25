"""Arquitectura de la U-Net de Apu3k, sin dependencias de la data de entrenamiento.

La usan train/unet.py (entrenamiento) y app/ (producto). `static` es el dict de static.npz.
Los buffers (grid, relieve) se crean en CPU; `.to(device)` los mueve junto con la red.
"""
import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F


def _t(a):
    return torch.tensor(np.asarray(a), dtype=torch.float32)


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


def _interp_1d(n_out, n_in):
    """Matriz (n_out, n_in) de F.interpolate bilineal con align_corners=False, en una dimensión."""
    M = np.zeros((n_out, n_in), np.float32)
    for o in range(n_out):
        src = max((o + 0.5) * n_in / n_out - 0.5, 0.0)
        i0 = min(int(np.floor(src)), n_in - 1)
        i1 = min(i0 + 1, n_in - 1)
        l1 = src - i0
        M[o, i0] += 1 - l1
        M[o, i1] += l1
    return M


def _matriz_grid(grid, H, W):
    """Matriz (Hout*Wout, H*W) equivalente a F.grid_sample(..., align_corners=True, padding zeros).
    Como multiplicación de matrices, su gradiente es determinista en GPU (grid_sample no lo es)."""
    gx, gy = grid[..., 0].ravel(), grid[..., 1].ravel()
    x, y = (gx + 1) / 2 * (W - 1), (gy + 1) / 2 * (H - 1)
    M = np.zeros((len(x), H * W), np.float32)
    x0, y0 = np.floor(x).astype(int), np.floor(y).astype(int)
    for dy in (0, 1):
        for dx in (0, 1):
            xi, yi = x0 + dx, y0 + dy
            w = (1 - np.abs(x - xi)) * (1 - np.abs(y - yi))
            ok = (xi >= 0) & (xi < W) & (yi >= 0) & (yi < H)
            M[np.where(ok)[0], (yi * W + xi)[ok]] += w[ok]
    return M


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
    """Entrada: x (B, L, 17, 13, 4) GFS normalizado en las horas de c["lags"] (por defecto t-2, t-1, t), h (B,) hora UTC.
    Salida: (B, 70, 35, 4) anomalía normalizada respecto de la climatología horaria. Fila 0 = sur."""

    def __init__(self, c, static):
        super().__init__()
        self.c, w = c, c["w"]
        nx = 4 * len(c.get("lags", (2, 1, 0)))  # canales GFS de entrada
        LAT, LON = np.meshgrid(static["wrf_lats"], static["wrf_lons"], indexing="ij")
        g, o = static["gfs_lats"], static["gfs_lons"]
        grid = np.stack([(LON - o[0]) / (o[-1] - o[0]) * 2 - 1, (LAT - g[0]) / (g[-1] - g[0]) * 2 - 1], -1)
        self.register_buffer("grid", _t(grid[None]))  # se conserva por compatibilidad con pesos guardados
        # interpolaciones como matrices fijas (no persistentes): mismas cuentas, gradiente determinista
        self.register_buffer("Mg", _t(_matriz_grid(grid, 17, 13)), persistent=False)
        for nombre, (ho, hi) in {"y2": (35, 17), "x2": (17, 8), "y1": (70, 35), "x1": (35, 17)}.items():
            self.register_buffer("R" + nombre, _t(_interp_1d(ho, hi)), persistent=False)
        dem = canales_relieve(np.asarray(static["dem"], np.float32), c["dem_feats"])
        self.register_buffer("rel", _t(dem)[None])
        self.pos = nn.Parameter(torch.zeros(1, c["gfs_pos"], 17, 13))
        self.est = nn.Parameter(torch.zeros(1, c["est"], 70, 35))
        self.enc = nn.Sequential(nn.Conv2d(nx + 2 + c["gfs_pos"], w, 3, padding=1), nn.GELU(), nn.Dropout2d(c["drop"]),
                                 nn.Conv2d(w, w, 3, padding=1), nn.GELU())
        e, p = w + nx + 2 + len(dem) + c["est"], c["drop"]
        if c["unet"]:
            self.d1, self.d2, self.d3 = Bloque(e, w, 0.0), Bloque(w, 2 * w, p), Bloque(2 * w, 2 * w, p)
            self.u2, self.u1 = Bloque(4 * w, w, p), Bloque(2 * w, w, 0.0)
        else:
            self.d1, self.u1 = Bloque(e, w, p), Bloque(w, w, 0.0)
        self.out = nn.Conv2d(w, 4, 1)
        if c["k_global"]:
            k = c["k_global"]
            self.glob = nn.Sequential(nn.Flatten(), nn.Linear((nx + 2) * 221, 128), nn.GELU(), nn.Dropout(0.3),
                                      nn.Linear(128, k))
            self.mapas = nn.Parameter(torch.randn(k, 4, 70, 35) * 0.01)

    def forward(self, x, h):
        B = len(x)
        x = x.permute(0, 1, 4, 2, 3).reshape(B, -1, 17, 13)
        ang = 2 * np.pi * h / 24
        hh = torch.stack([torch.sin(ang), torch.cos(ang)], 1)[..., None, None]
        xh = torch.cat([x, hh.expand(B, 2, 17, 13)], 1)

        def ex(a):
            return a.expand(B, -1, -1, -1)

        def up(q, ry, rx):
            return torch.einsum("oh,bchw,pw->bcop", ry, q, rx)

        f = torch.cat([self.enc(torch.cat([xh, ex(self.pos)], 1)), x], 1)
        f = (f.reshape(B, f.shape[1], 221) @ self.Mg.T).reshape(B, -1, 70, 35)
        a = self.d1(torch.cat([f, hh.expand(B, 2, 70, 35), ex(self.rel), ex(self.est)], 1))
        if self.c["unet"]:
            b = self.d2(F.max_pool2d(a, 2))
            d = self.d3(F.max_pool2d(b, 2))
            b = self.u2(torch.cat([up(d, self.Ry2, self.Rx2), b], 1))
            a = self.u1(torch.cat([up(b, self.Ry1, self.Rx1), a], 1))
        else:
            a = self.u1(a)
        y = self.out(a)
        if self.c["k_global"]:
            y = y + torch.einsum("bk,kcij->bcij", self.glob(xh), self.mapas)
        return y.permute(0, 2, 3, 1)


class RedAtencion(nn.Module):
    """Variante con atención: cada celda GFS es un token; cada píxel de 3 km (con su relieve y posición)
    consulta a toda la grilla por atención cruzada; luego un refinado convolucional local."""

    def __init__(self, c, static):
        super().__init__()
        self.c, d = c, c.get("d", 128)
        nx = 4 * len(c.get("lags", (2, 1, 0)))
        g, o = np.asarray(static["gfs_lats"]), np.asarray(static["gfs_lons"])
        wl, wo = np.asarray(static["wrf_lats"]), np.asarray(static["wrf_lons"])
        lat0, dlat, lon0, dlon = g.mean(), np.ptp(g), o.mean(), np.ptp(o)

        def fourier(la, lo, k=4):
            a = np.stack([(la - lat0) / dlat, (lo - lon0) / dlon], -1)
            f = [a] + [fn(np.pi * 2 ** i * a) for i in range(k) for fn in (np.sin, np.cos)]
            return np.concatenate(f, -1)

        GL, GO = np.meshgrid(g, o, indexing="ij")
        WL, WO = np.meshgrid(wl, wo, indexing="ij")
        self.register_buffer("pos_g", _t(fourier(GL, GO).reshape(221, -1)))
        rel = canales_relieve(np.asarray(static["dem"], np.float32), c["dem_feats"])
        q = np.concatenate([fourier(WL, WO), np.moveaxis(rel, 0, -1)], -1).reshape(2450, -1)
        self.register_buffer("q_est", _t(q))
        self.rel_canales = len(rel)
        self.emb_g = nn.Linear(nx + 2 + self.pos_g.shape[1], d)
        capa = nn.TransformerEncoderLayer(d, 4, 2 * d, c["drop"], batch_first=True, norm_first=True, activation="gelu")
        self.enc = nn.TransformerEncoder(capa, c.get("capas", 3), enable_nested_tensor=False)
        self.emb_q = nn.Linear(q.shape[1] + 2, d)
        self.pix = nn.Parameter(torch.zeros(1, 2450, d))
        self.cross = nn.ModuleList([nn.MultiheadAttention(d, 4, dropout=c["drop"], batch_first=True) for _ in range(2)])
        self.ln = nn.ModuleList([nn.LayerNorm(d) for _ in range(4)])
        self.mlp = nn.ModuleList([nn.Sequential(nn.Linear(d, 2 * d), nn.GELU(), nn.Linear(2 * d, d)) for _ in range(2)])
        self.refina = nn.Sequential(Bloque(d, 64, 0.0), Bloque(64, 64, 0.0))
        self.out = nn.Conv2d(64, 4, 1)

    def forward(self, x, h):
        B = len(x)
        x = x.permute(0, 2, 3, 1, 4).reshape(B, 221, -1)
        ang = 2 * np.pi * h / 24
        hh = torch.stack([torch.sin(ang), torch.cos(ang)], 1)
        tok = torch.cat([x, hh[:, None].expand(B, 221, 2), self.pos_g.expand(B, -1, -1)], -1)
        mem = self.enc(self.emb_g(tok))
        q = self.emb_q(torch.cat([self.q_est.expand(B, -1, -1), hh[:, None].expand(B, 2450, 2)], -1)) + self.pix
        for i in range(2):
            a = self.ln[2 * i](q)
            q = q + self.cross[i](a, mem, mem, need_weights=False)[0]
            q = q + self.mlp[i](self.ln[2 * i + 1](q))
        f = q.transpose(1, 2).reshape(B, -1, 70, 35)
        return self.out(self.refina(f)).permute(0, 2, 3, 1)


def construir(c, static):
    return RedAtencion(c, static) if c.get("arq") == "atencion" else Red(c, static)


def cargar(ruta, static, device="cpu"):
    """Carga el archivo de generar_submission.py: devuelve (lista de redes en eval, norm en numpy, config)."""
    d = torch.load(ruta, map_location="cpu", weights_only=True)
    redes = []
    for sd in d["pesos"]:
        r = construir(d["config"], static)
        r.load_state_dict(sd, strict=True)
        redes.append(r.to(device).eval())
    return redes, {k: v.numpy() for k, v in d["norm"].items()}, d["config"]


def predecir(redes, norm, Xw, times, device="cpu", bs=64):
    """Xw (N, L, 17, 13, 4) en unidades físicas, con las horas de config["lags"], times 'YYYYMMDDHH' UTC -> (N, 70, 35, 4) físico, fila 0 = sur."""
    h = np.array([int(str(k)[-2:]) for k in times])
    c = redes[0].c
    B = 0.0
    if c.get("base") == "gfs":  # la red corrige al GFS de la hora t interpolado a 3 km
        i0 = list(c.get("lags", (2, 1, 0))).index(0)
        Mg = redes[0].Mg.detach().cpu().numpy()
        B = np.einsum("pq,nqc->npc", Mg, np.asarray(Xw[:, i0], np.float32).reshape(len(Xw), 221, 4)).reshape(len(Xw), 70, 35, 4)
    P = []
    for r in redes:  # igual que generar_submission: desnormaliza y recorta RH por semilla, luego promedia
        out = []
        with torch.no_grad():
            for i in range(0, len(Xw), bs):
                x = _t((np.asarray(Xw[i:i + bs], np.float32) - norm["mu"]) / norm["sd"]).to(device)
                out.append(r(x, _t(h[i:i + bs]).to(device)).cpu().numpy())
        Y = B + norm["C"][h] + np.concatenate(out) * norm["asd"]
        Y[..., 0] = np.clip(Y[..., 0], 0, 100)
        P.append(Y)
    return np.mean(P, 0).astype(np.float32)
