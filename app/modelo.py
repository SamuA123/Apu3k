"""Única puerta de entrada al modelo de downscaling: la U-Net con la que compite el equipo.

Contrato (no cambiar sin avisar):
    predecir(Xw, times, static) -> np.ndarray (N, 70, 35, 4)
      Xw     : (N, L, 17, 13, 4) ventanas GFS en las horas de lags() (por defecto [t-2, t-1, t]);
               RH %, T K, U y V m/s; fila 0 = norte. Ármelas con nucleo.ventanas(X, times, lags(static)).
      times  : (N,) 'YYYYMMDDHH' en UTC, la hora t de cada ventana
      static : dict con dem, wrf_lats, wrf_lons, gfs_lats, gfs_lons
      salida : RH %, T K, U y V m/s; fila 0 = sur

La arquitectura vive en train/red.py (la misma que entrena y genera la submission). Los pesos se
cargan una vez por proceso y se usan en CPU. Si faltan, se lanza ModeloNoDisponible: no hay
ningún modelo de reemplazo.
"""
import importlib.util
import threading
from pathlib import Path

import numpy as np

RAIZ = Path(__file__).resolve().parent.parent
RUTA = RAIZ / "models" / "unet_global_s01234.pt"
NOMBRE = "U-Net unet_global (5 semillas)"
PROVISIONAL = not RUTA.exists()

_cache: dict = {}
_candado = threading.Lock()


class ModeloNoDisponible(RuntimeError):
    pass


def _modulo_red():
    spec = importlib.util.spec_from_file_location("apu3k_red", RAIZ / "train" / "red.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _cargado(static, ruta=None):
    ruta = Path(ruta or RUTA)
    if not ruta.exists():
        raise ModeloNoDisponible(f"Faltan los pesos del modelo: {ruta.relative_to(RAIZ) if ruta.is_relative_to(RAIZ) else ruta}")
    clave = (str(ruta), ruta.stat().st_mtime)
    with _candado:
        if clave not in _cache:
            red = _modulo_red()
            try:
                redes, norm, config = red.cargar(ruta, static, "cpu")   # strict: falla si static.npz no es el de entrenamiento
            except Exception as e:  # archivo dañado o arquitectura distinta a train/red.py
                raise ModeloNoDisponible(f"Los pesos de {ruta.name} están dañados o no coinciden con train/red.py "
                                         f"({type(e).__name__})") from e
            _cache.clear()
            _cache[clave] = (red, redes, norm, config)
        return _cache[clave]


def lags(static, ruta=None):
    """Horas de entrada del modelo como desfases (t-L); por defecto (2, 1, 0) = [t-2, t-1, t]."""
    return tuple(_cargado(static, ruta)[3].get("lags", (2, 1, 0)))


def predecir(Xw, times, static, ruta=None):
    Xw, times = np.asarray(Xw, np.float32), np.asarray(times).astype(str)
    if Xw.ndim != 5 or Xw.shape[2:] != (17, 13, 4):           # comprobaciones baratas antes de cargar pesos
        raise ValueError(f"Xw debe ser (N, L, 17, 13, 4) y llegó {Xw.shape}")
    if len(times) != len(Xw):
        raise ValueError(f"times tiene {len(times)} horas y Xw {len(Xw)}")
    n = len(lags(static, ruta))
    if Xw.shape[1] != n:
        raise ValueError(f"el modelo usa {n} horas de entrada y Xw trae {Xw.shape[1]}")
    red, redes, norm, _ = _cargado(static, ruta)
    Y = red.predecir(redes, norm, Xw, times)
    if Y.shape != (len(Xw), 70, 35, 4):
        raise ValueError(f"El modelo devolvió {Y.shape}, se esperaba ({len(Xw)}, 70, 35, 4)")
    if not np.isfinite(Y).all():
        raise ValueError("El modelo devolvió valores no finitos")
    return Y
