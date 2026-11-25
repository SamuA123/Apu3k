"""Investigación acotada (día 2): especialista en viento y self-training con el GFS sin etiquetas.

Uso: python train/investigacion.py [--cortes mayo junio] [--semillas 0 1 2]
Base: unet_global (predicciones en caché de mezclas.py / ensamble.py, mismas firmas).
- viento: red entrenada solo con pérdida en U y V (pesos_var 0,0,1,1); se toma su U, V.
- pseudo: el promedio base etiqueta las horas de validación (solo usa X, nunca Y de validación);
  luego se entrena una red con train + pseudoetiquetas. En la entrega, se haría con el GFS de test.npz.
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
from unet import CONFIGS, entrenar, modelo, predecir

SAL = Path(__file__).resolve().parent.parent / "salidas"
CONFIGS["g_solo_viento"] = dict(loss="rmse", k_global=48, pesos_var=(0, 0, 1, 1))


def cache(nombre, f, s, calcular):
    p = SAL / f"{nombre}_{f}_s{s}.npy"
    if not p.exists():
        np.save(p, calcular().astype(np.float32))
        print("   calculado", p.name, flush=True)
    return np.load(p)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--cortes", nargs="+", default=["mayo", "junio"])
    ap.add_argument("--semillas", nargs="+", type=int, default=[0, 1, 2])
    a = ap.parse_args()
    tr = np.load(V.DATA / "train.npz")
    t = tr["times"].astype(str)
    W, Y = V.ventanas(tr["X"], t), tr["Y"]
    ts = pd.to_datetime(t, format="%Y%m%d%H")
    filas = []
    for corte in a.cortes:
        ini, fin = V.CORTES[corte]
        mtr = np.asarray(ts < pd.to_datetime(ini, format="%Y%m%d%H") - pd.Timedelta(hours=24))
        mva = (t >= ini) & (t <= fin)            # todas las horas: X sin etiqueta para el pseudo
        mev = mva & (horas(t) % 3 == 0)          # horas evaluadas
        f = f"{zlib.crc32((''.join(t[mev]) + str(mtr.sum())).encode()):08x}"
        ref = rmse(climatologia(Y[mtr], t[mtr])[horas(t[mev])], Y[mev])
        sel = np.isin(np.where(mva)[0], np.where(mev)[0])   # posición de las horas evaluadas dentro de mva
        Xtr, Ytr, ttr = W[mtr], Y[mtr], t[mtr]
        base = [cache("unet_global", f, s, lambda s=s: modelo(**CONFIGS["unet_global"])(Xtr, Ytr, ttr, W[mev], t[mev], s))
                for s in a.semillas]
        B = np.mean(base, 0)
        cand = {"base": B}
        # 1) especialista en viento
        vi = [cache("g_solo_viento", f, s, lambda s=s: modelo(**CONFIGS["g_solo_viento"])(Xtr, Ytr, ttr, W[mev], t[mev], s))
              for s in a.semillas]
        Vv = np.mean(vi, 0)
        cand["base RH,T + viento esp. U,V"] = np.concatenate([B[..., :2], Vv[..., 2:]], -1)
        cand["base + 50% viento esp. en U,V"] = np.concatenate([B[..., :2], (B[..., 2:] + Vv[..., 2:]) / 2], -1)
        # 2) self-training: el profesor (promedio base, entrenado solo con train) etiqueta TODAS las horas de validación
        def pseudo(s):
            prof = []
            for k in a.semillas:
                net, st = entrenar(Xtr, Ytr, ttr, k, **CONFIGS["unet_global"])
                prof.append(predecir(net, st, W[mva], t[mva]))
            Pl = np.mean(prof, 0)
            net, st = entrenar(np.concatenate([Xtr, W[mva]]), np.concatenate([Ytr, Pl]), np.concatenate([ttr, t[mva]]),
                               s + 100, **CONFIGS["unet_global"])
            return predecir(net, st, W[mva], t[mva])[sel]
        ps = [cache("g_pseudo", f, s, lambda s=s: pseudo(s)) for s in a.semillas[:1]]
        cand["pseudo x1"] = ps[0]
        cand["base + pseudo x1 (50/50)"] = (B + ps[0]) / 2
        for n, P in cand.items():
            e = rmse(P, Y[mev])
            filas.append(dict(cand=n, corte=corte, skill=1 - (e / ref).mean(),
                              **{f"skill_{v}": x for v, x in zip(VARS, 1 - e / ref)}))
        print(corte, "listo", flush=True)
    R = pd.DataFrame(filas)
    R.to_csv(SAL / "investigacion.csv", index=False)
    print(R.pivot_table(index="cand", columns="corte", values="skill", sort=False)[a.cortes].round(4).to_string())
    print(R[R.corte == a.cortes[-1]].set_index("cand")[[f"skill_{v}" for v in VARS]].round(3).to_string())
