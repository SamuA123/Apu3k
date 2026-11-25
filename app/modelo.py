"""Única puerta de entrada al modelo de downscaling.

Contrato (no cambiar sin avisar):
    predecir(Xw, times, static) -> np.ndarray (N, 70, 35, 4)
      Xw     : (N, 3, 17, 13, 4) ventanas GFS [t-2, t-1, t]; RH %, T K, U y V m/s; fila 0 = norte
      times  : (N,) 'YYYYMMDDHH' en UTC, la hora t de cada ventana
      static : dict con dem, wrf_lats, wrf_lons, gfs_lats, gfs_lons
      salida : RH %, T K, U y V m/s; fila 0 = sur

PROVISIONAL: hoy usa el relleno de ejemplo_producto.py (interpolación + altura).
NO es un modelo válido para la entrega. Al integrar los pesos de Kaggle se
reemplaza `_calcular`, se cambia NOMBRE y se pone PROVISIONAL = False.
"""
import numpy as np

from ejemplo_producto import predecir as _relleno

PROVISIONAL = True
NOMBRE = "relleno de ejemplo (interpolación + altura)"


def _calcular(Xw, times, static):
    return _relleno(Xw, static)


def predecir(Xw, times, static):
    Xw, times = np.asarray(Xw, np.float32), np.asarray(times).astype(str)
    if Xw.ndim != 5 or Xw.shape[1:] != (3, 17, 13, 4):
        raise ValueError(f"Xw debe ser (N, 3, 17, 13, 4) y llegó {Xw.shape}")
    if len(times) != len(Xw):
        raise ValueError(f"times tiene {len(times)} horas y Xw {len(Xw)}")
    Y = np.asarray(_calcular(Xw, times, static))
    if Y.shape != (len(Xw), 70, 35, 4):
        raise ValueError(f"El modelo devolvió {Y.shape}, se esperaba ({len(Xw)}, 70, 35, 4)")
    if not np.isfinite(Y).all():
        raise ValueError("El modelo devolvió valores no finitos")
    return Y
