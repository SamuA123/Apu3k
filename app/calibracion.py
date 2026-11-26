"""Calibración de la Tmin del modelo con estaciones (posproceso del producto; no toca train/ ni Kaggle).

Lee app/calibracion/calibracion_tmin.json (lo genera el equipo de validación). Contrato:
    version, creado, modelo, fuente [citas], periodo, ventana_tmin, grilla ("WRF 70x35, fila 0 = sur"),
    sesgo_c, sigma_c, dist_estacion_km: listas 70x35 (fila 0 = sur),
    estaciones [{nombre, lat, lon, alt_m, n_noches, sesgo_c}], metodo, metricas_cv {...}
    prob_ajuste (opcional): {"tipo": "ninguno"} si la normal con sigma_c ya es la mejor opción validada.
Aplicación: Tcal = Tmin_modelo - sesgo_c; P(Tmin <= u) = Phi((u - Tcal) / sigma_c).
Otro tipo de prob_ajuste no está implementado: la app calibra la T pero no muestra probabilidades.
Si el archivo falta o no es válido, la app sigue sin calibrar y lo avisa.
"""
from __future__ import annotations

import json
import math
from dataclasses import dataclass
from pathlib import Path

import numpy as np

APP = Path(__file__).resolve().parent
RUTA = APP / "calibracion" / "calibracion_tmin.json"
VERSION_MAYOR = 1
FORMA = (70, 35)
CLAVES = ("version", "creado", "modelo", "fuente", "periodo", "ventana_tmin", "grilla", "sesgo_c", "sigma_c",
          "dist_estacion_km", "estaciones", "metodo", "metricas_cv")


@dataclass
class Calibracion:
    version: str
    creado: str
    modelo: str
    fuente: list
    periodo: str
    ventana_tmin: str
    sesgo: np.ndarray        # (70, 35), °C; fila 0 = sur
    sigma: np.ndarray        # (70, 35), °C
    dist: np.ndarray         # (70, 35), km
    estaciones: list
    metodo: str
    metricas: dict
    ajuste: str = "ninguno"  # prob_ajuste.tipo

    @property
    def prob_valida(self) -> bool:
        """La normal con sigma_c es lo que la validación eligió; otro ajuste no está implementado."""
        return self.ajuste == "ninguno"


class CalibracionInvalida(ValueError):
    pass


def _rejilla(d, k, minimo=None):
    a = np.asarray(d[k], dtype=float)
    if a.shape != FORMA:
        raise CalibracionInvalida(f"{k} debe ser {FORMA[0]}x{FORMA[1]} y es {'x'.join(map(str, a.shape))}")
    if not np.isfinite(a).all():
        raise CalibracionInvalida(f"{k} tiene valores no finitos")
    if minimo is not None and (a <= minimo).any():
        raise CalibracionInvalida(f"{k} debe ser mayor que {minimo}")
    return a


def validar(d: dict) -> Calibracion:
    faltan = [k for k in CLAVES if k not in d]
    if faltan:
        raise CalibracionInvalida("faltan campos: " + ", ".join(faltan))
    mayor = str(d["version"]).split(".")[0]
    if mayor != str(VERSION_MAYOR):
        raise CalibracionInvalida(f"versión {d['version']} no admitida (se espera {VERSION_MAYOR}.x)")
    g = str(d["grilla"]).lower().replace(" ", "")
    if "70x35" not in g or "fila0=sur" not in g:
        raise CalibracionInvalida(f"grilla '{d['grilla']}' no es la WRF 70x35 con fila 0 = sur")
    est = d["estaciones"]
    if not isinstance(est, list) or not est:
        raise CalibracionInvalida("no hay estaciones")
    for e in est:
        if not {"nombre", "lat", "lon"} <= set(e) or not all(np.isfinite([e["lat"], e["lon"]])):
            raise CalibracionInvalida("estación sin nombre o coordenadas válidas")
    aj = d.get("prob_ajuste", {"tipo": "ninguno"})
    if not isinstance(aj, dict) or "tipo" not in aj:
        raise CalibracionInvalida("prob_ajuste debe tener 'tipo'")
    return Calibracion(str(d["version"]), str(d["creado"]), str(d["modelo"]), list(d["fuente"]), str(d["periodo"]),
                       str(d["ventana_tmin"]), _rejilla(d, "sesgo_c"), _rejilla(d, "sigma_c", 0.0),
                       _rejilla(d, "dist_estacion_km", -1e-9), est, str(d["metodo"]), dict(d["metricas_cv"]),
                       str(aj["tipo"]))


def para_estos_pesos(cal, nombre_pesos):
    """(cal, "") si la calibración se calculó con estos pesos; si no, (None, motivo). El sesgo de otro modelo no vale."""
    if cal is None:
        return None, ""
    if Path(str(cal.modelo)).stem != Path(str(nombre_pesos)).stem:
        return None, f"la calibración es de {cal.modelo} y el modelo cargado es {Path(str(nombre_pesos)).stem}"
    return cal, ""


def cargar(ruta=None):
    """(Calibracion, "") o (None, motivo). Nunca lanza por un archivo ausente o dañado."""
    ruta = Path(ruta or RUTA)
    if not ruta.exists():
        return None, "no hay archivo de calibración"
    try:
        return validar(json.loads(ruta.read_text(encoding="utf-8"))), ""
    except (OSError, ValueError, TypeError, KeyError) as e:
        return None, f"archivo de calibración no válido ({e})"


REF = APP / "calibracion" / "referencia_tmin_modelo.json"


def cargar_referencia(percentil="p25", ruta=None):
    """Rejilla 70x35 de la Tmin nocturna de referencia del modelo (sin calibrar), o None."""
    ruta = Path(ruta or REF)
    try:
        d = json.loads(ruta.read_text(encoding="utf-8"))
        a = np.asarray(d[percentil], dtype=float)
        return a if a.shape == FORMA and np.isfinite(a).all() else None
    except (OSError, ValueError, KeyError, TypeError):
        return None


# --- Probabilidad ------------------------------------------------------------
_erf = np.vectorize(math.erf, otypes=[float])


def phi(x):
    """Función de distribución normal estándar."""
    return 0.5 * (1.0 + _erf(np.asarray(x, float) / math.sqrt(2.0)))


def z_central(nivel: float) -> float:
    """z tal que el intervalo central [-z, z] contiene `nivel` (p. ej. 0.8 -> 1.2816)."""
    objetivo, lo, hi = 0.5 + nivel / 2, 0.0, 10.0
    for _ in range(80):
        m = (lo + hi) / 2
        lo, hi = (m, hi) if phi(m) < objetivo else (lo, m)
    return (lo + hi) / 2


def prob_bajo(umbral, t, sigma):
    """P(T <= umbral) si T ~ Normal(t, sigma)."""
    return phi((umbral - np.asarray(t, float)) / sigma)


# --- Estaciones --------------------------------------------------------------
def km(lat1, lon1, lat2, lon2):
    p1, p2 = math.radians(lat1), math.radians(lat2)
    a = math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lon2 - lon1) / 2) ** 2
    return 6371.0 * 2 * math.asin(math.sqrt(a))


def estacion_cercana(cal: Calibracion, lat, lon):
    """(nombre, distancia en km) de la estación más cercana a (lat, lon)."""
    d = [(km(lat, lon, e["lat"], e["lon"]), e["nombre"]) for e in cal.estaciones]
    dist, nombre = min(d)
    return nombre, dist
