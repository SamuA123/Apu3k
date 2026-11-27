"""LightGBM sobre el residuo de la base GFS, para dar diversidad al ensamble de gfs_global (solo data oficial).

Uso (desde la raíz):  python train/lgbm.py            (cortes mayo, junio y lejano + modelo con todo train)
Objetivo por variable: R = Y − GFS(t) interpolado − climatología horaria del residuo (igual que unet.py, base "gfs").
Filas: (hora, píxel) con submuestreo de píxeles por hora. Un modelo por variable. El número de árboles se elige con
parada temprana en los últimos 14 días del tramo de entrenamiento (24 h de separación) y luego se reentrena con todo
el tramo; el tramo evaluado nunca se usa.
Salidas (ignoradas por git): salidas/lgbm_<firma>.npy por corte, salidas/lgbm_test.npy (792, 70, 35, 4) y
salidas/lgbm_reporte.txt.
"""
import os
import sys
import time
import zlib
from pathlib import Path

import numpy as np
import pandas as pd

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import lightgbm as lgb  # noqa: E402
import unet  # noqa: E402
import validacion as V  # noqa: E402
from red import canales_relieve  # noqa: E402
from validacion import VARS, climatologia, horas, rmse  # noqa: E402

SAL = AQUI.parent / "salidas"
GFS_CACHE = Path(os.environ.get("GFS_CACHE", AQUI.parent.parent / "Apu3k-unet" / "salidas"))
PIX_POR_HORA = int(os.environ.get("PIX_POR_HORA", 260))
HILOS = int(os.environ.get("HILOS", 6))
PARAMS = dict(objective="regression", learning_rate=0.08, num_leaves=63, min_data_in_leaf=200, feature_fraction=0.8,
              bagging_fraction=0.8, bagging_freq=1, lambda_l2=1.0, verbose=-1, num_threads=HILOS, seed=0)
MAX_ARBOLES = 1500


def estaticos():
    st = np.load(V.DATA / "static.npz")
    dem = st["dem"].astype(np.float32)
    rel = canales_relieve(dem)                                     # (6, 70, 35)
    LA, LO = np.meshgrid(st["wrf_lats"], st["wrf_lons"], indexing="ij")
    E = np.concatenate([rel, (dem / 1000)[None], LA[None], LO[None]]).reshape(9, -1).T.astype(np.float32)
    return E                                                       # (2450, 9)


def mg():
    unet.base_gfs(np.zeros((1, 3, 17, 13, 4), np.float32))       # inicializa la matriz de interpolación
    return unet._MG.astype(np.float32)                            # (2450, 221)


def campos_gfs(W):
    """Campos en la grilla GFS por hora: (n, 221, c) con t, t-1, t-2, t − t-2, gradientes y vecindad 3×3 en t."""
    t0, t1, t2 = W[:, 2], W[:, 1], W[:, 0]                        # (n, 17, 13, 4)
    gy, gx = np.gradient(t0, axis=1), np.gradient(t0, axis=2)
    P = np.pad(t0, ((0, 0), (1, 1), (1, 1), (0, 0)), mode="edge")
    m3 = sum(P[:, i:i + 17, j:j + 13] for i in range(3) for j in range(3)) / 9
    F = np.concatenate([t0, t1, t2, t0 - t2, gx, gy, m3 - t0], -1)  # 28 canales
    return F.reshape(len(W), 221, -1).astype(np.float32)


def matriz(W, t, M, E, base_media, pix=None, lote=150):
    """Variables por (hora, píxel). pix: (n, k) índices de píxel por hora, o None para todos."""
    n = len(W)
    h = horas(t)
    k = 2450 if pix is None else pix.shape[1]
    X = np.empty((n * k, 28 + 9 + 2 + 4), np.float32)
    for a in range(0, n, lote):
        b = min(a + lote, n)
        G = np.einsum("pq,nqc->npc", M, campos_gfs(W[a:b]))        # (m, 2450, 28)
        B = G[..., :4]                                             # base GFS(t) interpolada
        anom = B - base_media[h[a:b]].reshape(b - a, 2450, 4)
        idx = np.arange(2450)[None].repeat(b - a, 0) if pix is None else pix[a:b]
        filas = np.arange(b - a)[:, None]
        ang = 2 * np.pi * h[a:b] / 24
        bloque = np.concatenate([G[filas, idx], E[idx],
                                 np.broadcast_to(np.stack([np.sin(ang), np.cos(ang)], 1)[:, None], (b - a, k, 2)),
                                 anom[filas, idx]], -1)
        X[a * k:b * k] = bloque.reshape(-1, X.shape[1])
    return X


def ajustar(W, Y, t, M, E, semilla=0):
    """Entrena 4 modelos (uno por variable) sobre el residuo; devuelve función de predicción física."""
    rng = np.random.default_rng(semilla)
    B = unet.base_gfs(W)
    C = climatologia(Y - B, t)
    R = (Y - B - C[horas(t)]).reshape(len(t), 2450, 4)
    base_media = climatologia(B, t)                                # (24, 70, 35, 4)
    pix = np.stack([rng.choice(2450, PIX_POR_HORA, replace=False) for _ in range(len(t))])
    X = matriz(W, t, M, E, base_media, pix)
    yy = R[np.arange(len(t))[:, None], pix].reshape(-1, 4)
    ts = pd.to_datetime(t, format="%Y%m%d%H")
    corte = ts[-1] - pd.Timedelta(days=14)
    itr = np.repeat(np.asarray(ts < corte - pd.Timedelta(hours=24)), PIX_POR_HORA)
    iva = np.repeat(np.asarray(ts > corte), PIX_POR_HORA)
    modelos, arboles = [], []
    for j in range(4):
        d_tr = lgb.Dataset(X[itr], yy[itr, j], free_raw_data=False)
        d_va = lgb.Dataset(X[iva], yy[iva, j], reference=d_tr)
        m = lgb.train(PARAMS, d_tr, MAX_ARBOLES, valid_sets=[d_va], callbacks=[lgb.early_stopping(50, verbose=False)])
        n_arb = max(50, int(m.best_iteration * 1.1))
        arboles.append(n_arb)
        modelos.append(lgb.train(PARAMS, lgb.Dataset(X, yy[:, j]), n_arb))
    del X

    def predecir(Wv, tv):
        Xv = matriz(Wv, tv, M, E, base_media)
        Rv = np.stack([mo.predict(Xv, num_threads=HILOS) for mo in modelos], -1).reshape(len(tv), 70, 35, 4)
        P = unet.base_gfs(Wv) + C[horas(tv)] + Rv
        P[..., 0] = P[..., 0].clip(0, 100)
        return P.astype(np.float32)
    return predecir, arboles


def puntaje(P, Y, ref):
    e = rmse(P, Y)
    return 1 - (e / ref).mean(), 1 - e / ref


def main():
    SAL.mkdir(exist_ok=True)
    M, E = mg(), estaticos()
    tr, te = np.load(V.DATA / "train.npz"), np.load(V.DATA / "test.npz")
    t, tt = tr["times"].astype(str), te["times"].astype(str)
    W, Y = V.ventanas(tr["X"], t), tr["Y"]
    ts = pd.to_datetime(t, format="%Y%m%d%H")
    lineas = []

    def log(s):
        print(s, flush=True); lineas.append(s)
    log(f"LightGBM {lgb.__version__} · {PIX_POR_HORA} píxeles por hora · {HILOS} hilos · params {PARAMS}")
    for corte in ("lejano", "junio", "mayo"):
        a, b, *fin = V.CORTES[corte]
        ini = pd.to_datetime(fin[0] if fin else a, format="%Y%m%d%H")
        mtr = np.asarray(ts < ini - pd.Timedelta(hours=24))
        mva = (t >= a) & (t <= b) & (horas(t) % 3 == 0)
        f = f"{zlib.crc32((''.join(t[mva]) + str(mtr.sum())).encode()):08x}"
        t0 = time.time()
        pred, arb = ajustar(W[mtr], Y[mtr], t[mtr], M, E)
        P = pred(W[mva], t[mva])
        np.save(SAL / f"lgbm_{f}.npy", P)
        ref = rmse(climatologia(Y[mtr], t[mtr])[horas(t[mva])], Y[mva])
        G = np.mean([np.load(GFS_CACHE / f"gfs_global_{f}_s{s}.npy") for s in range(3)], 0)
        log(f"\n{corte} (firma {f}, {time.time() - t0:.0f} s, árboles por variable {arb})")
        for nom, Q in (("lgbm solo", P), ("gfs_global x3", G), ("mezcla 50/50", 0.5 * G + 0.5 * P),
                       ("mezcla 70/30 (gfs/lgbm)", 0.7 * G + 0.3 * P)):
            s, sv = puntaje(Q, Y[mva], ref)
            log(f"  {nom:26s} skill {s:.4f} · " + " ".join(f"{v} {x:.3f}" for v, x in zip(VARS, sv)))
    t0 = time.time()
    pred, arb = ajustar(W, Y, t, M, E)
    Pt = pred(V.ventanas(te["X"], tt), tt)
    np.save(SAL / "lgbm_test.npy", Pt)
    log(f"\ntest: salidas/lgbm_test.npy {Pt.shape}, todo train, {time.time() - t0:.0f} s, árboles {arb}")
    (SAL / "lgbm_reporte.txt").write_text("\n".join(lineas), encoding="utf8")


if __name__ == "__main__":
    main()
