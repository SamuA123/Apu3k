"""Genera train/submission_notebook.ipynb con copias textuales de red.py, unet.py y validacion.py.

Kaggle no puede importar archivos del repo, así que el notebook lleva el código dentro. Si cambias
red.py, unet.py o validacion.py, vuelve a correr:  python train/hacer_notebook.py
(luego ejecuta el notebook para guardar sus salidas). Las copias son el texto exacto de cada función.
"""
import ast
import json
from pathlib import Path

AQUI = Path(__file__).resolve().parent


def trozos(archivo, nombres):
    src = (AQUI / archivo).read_text(encoding="utf8")
    nodos = {}
    for n in ast.parse(src).body:
        if isinstance(n, (ast.FunctionDef, ast.ClassDef)):
            nodos[n.name] = n
        elif isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Name):
            nodos[n.targets[0].id] = n
    faltan = [k for k in nombres if k not in nodos]
    assert not faltan, f"{archivo}: no encuentro {faltan}"
    return "\n\n\n".join(ast.get_source_segment(src, nodos[k]) for k in nombres)


def md(s):
    return {"cell_type": "markdown", "metadata": {}, "source": s.strip("\n").splitlines(True)}


def code(s):
    return {"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [],
            "source": s.strip("\n").splitlines(True)}


def red_sin_imports():
    src = (AQUI / "red.py").read_text(encoding="utf8")
    cuerpo = ast.parse(src).body
    ini = next(n for n in cuerpo if not isinstance(n, (ast.Import, ast.ImportFrom, ast.Expr)))
    return "\n".join(src.splitlines()[ini.lineno - 1:]).rstrip() + "\n"


CELDAS = [
    md("""
# Apu3k · Notebook de la submission final (U-Net `gfs_global`: corrige al GFS interpolado)

De la data oficial de Kaggle al `submission.csv`, de principio a fin y **solo con la data oficial**.

1. Carga `train.npz`, `test.npz` y `static.npz` (en Kaggle desde `/kaggle/input`; en local desde `data/`).
2. Arma las ventanas GFS `[t-2, t-1, t]`.
3. Entrena `gfs_global` (la red predice la corrección sobre el GFS de la hora t interpolado a 3 km) con **todo train** y las semillas 0 a 4, y promedia (RH recortada a 0–100 por semilla).
4. Escribe `submission.csv` y guarda `models/gfs_global_s01234.pt` (config, semillas, pesos y normalización).
   Es el archivo que carga el producto con `red.cargar` / `red.predecir`.

**Opciones** (variables de entorno):
- `QUICK=1`: solo para comprobar que todo corre (1 semilla, 2 épocas). Los archivos llevan el sufijo `_quick`.
- `VALIDAR=1`: activa la celda opcional de validación con el corte de junio (desactivada por defecto).

**Reproducibilidad.** Semillas fijas y modo determinista de PyTorch (`torch.use_deterministic_algorithms(True)`,
`CUBLAS_WORKSPACE_CONFIG=:4096:8`, `cudnn.deterministic=True`). Las interpolaciones de la red son matrices fijas
(equivalentes a `grid_sample`/`interpolate`), así que en la misma GPU dos corridas dan pesos y `submission.csv`
idénticos. Entre GPU distintas o frente a CPU puede haber diferencias numéricas pequeñas. La submission final se
generó con este notebook en una NVIDIA RTX 3060 (CUDA).

El código de las celdas de modelo es **copia textual** de `train/red.py`, `train/unet.py` y `train/validacion.py`
(regenerar con `python train/hacer_notebook.py`).
"""),
    code("""
import os
os.environ.setdefault('CUBLAS_WORKSPACE_CONFIG', ':4096:8')  # antes de iniciar CUDA, para cuBLAS determinista
import glob, time, types
from pathlib import Path
import numpy as np
import pandas as pd
import torch
import torch.nn as nn
import torch.nn.functional as F

QUICK = os.environ.get('QUICK') == '1'
VALIDAR = os.environ.get('VALIDAR') == '1'
NOMBRE, SEMILLAS = 'gfs_global', ([0] if QUICK else [0, 1, 2, 3, 4])
EXTRA = dict(epocas=2) if QUICK else {}
SUF = '_quick' if QUICK else ''

np.random.seed(0); torch.manual_seed(0)
torch.use_deterministic_algorithms(True)
torch.backends.cudnn.deterministic = True
torch.backends.cudnn.benchmark = False
dev = 'cuda' if torch.cuda.is_available() else 'cpu'
VARS = ['RH', 'T', 'U', 'V']

def find(name):
    hits = (glob.glob(f'/kaggle/input/**/{name}', recursive=True) + glob.glob(f'../data/**/{name}', recursive=True)
            + glob.glob(f'data/**/{name}', recursive=True) + glob.glob(f'**/{name}', recursive=True))
    assert hits, f'No encuentro {name}'
    return hits[0]

DATA = Path(find('static.npz')).parent          # los 4 archivos oficiales están juntos
tr, te = np.load(DATA / 'train.npz'), np.load(DATA / 'test.npz')
Xtr, Ytr, ttr = tr['X'], tr['Y'], tr['times'].astype(str)
Xte, tte = te['X'], te['times'].astype(str)
static = dict(np.load(DATA / 'static.npz'))

base = '..' if os.path.isdir('../models') else '.'
DIR_MODELS = os.path.join(base, 'models'); os.makedirs(DIR_MODELS, exist_ok=True)
print(f'QUICK={QUICK} VALIDAR={VALIDAR} dev={dev} torch={torch.__version__} semillas={SEMILLAS}')
print('train', Xtr.shape, Ytr.shape, ttr[0], '->', ttr[-1], '| test', Xte.shape, tte[0], '->', tte[-1])
"""),
    md("## Utilidades de datos (copia de `train/validacion.py`)"),
    None,  # validacion
    md("""
## Arquitectura (copia de `train/red.py`)

Se guarda en el espacio `red`, porque `train/unet.py` define otra función `predecir` (la de entrenamiento).
"""),
    None,  # red
    md("## Entrenamiento (copia de `train/unet.py`: `BASE`, `CONFIGS`, `T`, `base_gfs`, `entrenar`, `predecir`)"),
    None,  # unet
    md("""
## Validación opcional: corte de junio

Entrena con lo anterior al 15 de junio (24 h de separación), 1 semilla, y puntúa las horas 00, 03, …, 21 UTC
del 16 al 30 de junio con el skill frente a la climatología del tramo de entrenamiento. Desactivada por defecto.
"""),
    code("""
LAGS = {**BASE, **CONFIGS[NOMBRE]}.get('lags', (2, 1, 0))     # horas de entrada GFS (por defecto t-2, t-1, t)
print('horas de entrada (lags):', LAGS)
if VALIDAR:
    W = ventanas(Xtr, ttr, LAGS)
    ts = pd.to_datetime(ttr, format='%Y%m%d%H')
    mtr = np.asarray(ts < pd.Timestamp('2024-06-16') - pd.Timedelta(hours=24))
    mva = (ttr >= '2024061600') & (ttr <= '2024063023') & (horas(ttr) % 3 == 0)
    t0 = time.time()
    net, st = entrenar(W[mtr], Ytr[mtr], ttr[mtr], SEMILLAS[0], **{**CONFIGS[NOMBRE], **EXTRA})
    P = predecir(net, st, W[mva], ttr[mva])
    ref = climatologia(Ytr[mtr], ttr[mtr])[horas(ttr[mva])]
    rmse = lambda a: np.sqrt(((a.astype(np.float64) - Ytr[mva]) ** 2).mean((0, 1, 2)))
    sk = 1 - rmse(P) / rmse(ref)
    print(f'junio · skill {sk.mean():.3f} ·', dict(zip(VARS, sk.round(3))), f'· {time.time() - t0:.0f}s')
else:
    print('Validación desactivada (VALIDAR=1 para activarla)')
"""),
    md("## Entrenamiento con todo train y predicción del test"),
    code("""
cfg = {**BASE, **CONFIGS[NOMBRE], **EXTRA}
Wtr, Wte = ventanas(Xtr, ttr, LAGS), ventanas(Xte, tte, LAGS)
P, pesos = [], []
for s in SEMILLAS:
    t0 = time.time()
    net, st = entrenar(Wtr, Ytr, ttr, s, **{**CONFIGS[NOMBRE], **EXTRA})
    P.append(predecir(net, st, Wte, tte))
    pesos.append({k: v.cpu() for k, v in net.state_dict().items()})
    print(f'semilla {s} lista · {time.time() - t0:.0f}s', flush=True)
P = np.mean(P, 0)

etiqueta = f"{NOMBRE}_s{''.join(map(str, SEMILLAS))}{SUF}"
ruta_pesos = os.path.join(DIR_MODELS, f'{etiqueta}.pt')
torch.save({'config': cfg, 'semillas': SEMILLAS, 'pesos': pesos,
            'norm': {k: torch.tensor(np.asarray(v)) for k, v in st.items() if k in ('mu', 'sd', 'C', 'asd')},
            # relieve y coordenadas (permitido por la organización): el producto corre sin descargar la data
            'static': {k: torch.tensor(np.asarray(np.load(find('static.npz'))[k]))
                       for k in ('dem', 'wrf_lats', 'wrf_lons', 'gfs_lats', 'gfs_lons')}}, ruta_pesos)
print('pesos:', ruta_pesos, f'({os.path.getsize(ruta_pesos) / 1e6:.1f} MB)')
"""),
    md("## Submission"),
    code("""
sample = pd.read_csv(find('sample_submission.csv'))
pos = {k: i for i, k in enumerate(tte)}
p = sample['id'].str.split('_', expand=True)
ti, r, c = p[0].map(pos).values, p[1].astype(int).values, p[2].astype(int).values
assert not np.isnan(ti.astype(float)).any()
sub = pd.DataFrame({'id': sample['id']})
for k, v in enumerate(VARS):
    sub[v] = P[ti, r, c, k].round(3)
assert sub.shape == sample.shape and np.isfinite(sub[VARS].values).all()
sub.to_csv(f'submission{SUF}.csv', index=False)
print(f'submission{SUF}.csv', sub.shape, '| medias', sub[VARS].mean().round(3).to_dict())
sub.head()
"""),
    md("""
## Verificación: el producto recarga los mismos pesos

`red.cargar` + `red.predecir` (lo que usa `app/`) deben reproducir la predicción de arriba. En el mismo
dispositivo la diferencia es ~0; si el entrenamiento fue en GPU y aquí se predice en CPU, del orden de 1e-3–1e-2.
"""),
    code("""
redes, norm, cfg2 = red.cargar(ruta_pesos, static, device=dev)
P2 = red.predecir(redes, norm, Wte, tte, device=dev)
assert cfg2 == cfg and len(redes) == len(SEMILLAS)
print('dif. máx. por variable:', dict(zip(VARS, np.abs(P2 - P).max((0, 1, 2)).round(6))))
"""),
]


def main():
    val = trozos("validacion.py", ["horas", "climatologia", "ventanas"])
    unet = trozos("unet.py", ["BASE", "CONFIGS", "T", "_MG", "base_gfs", "entrenar", "predecir"])
    red = red_sin_imports() + "\n\nred = types.SimpleNamespace(Red=Red, cargar=cargar, predecir=predecir, canales_relieve=canales_relieve)\n"
    celdas = list(CELDAS)
    for i, s in zip([i for i, c in enumerate(celdas) if c is None], [val, red, unet]):
        celdas[i] = code(s)
    for i, c in enumerate(celdas):  # nbformat 4.5 exige un id por celda (estable, sin uuid)
        c["id"] = f"celda-{i:02d}"
    nb = {"cells": celdas, "nbformat": 4, "nbformat_minor": 5,
          "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
                       "language_info": {"name": "python"}}}
    (AQUI / "submission_notebook.ipynb").write_text(json.dumps(nb, ensure_ascii=False, indent=1), encoding="utf8")
    print("ok:", AQUI / "submission_notebook.ipynb")


if __name__ == "__main__":
    main()
