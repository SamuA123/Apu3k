"""GFS con caché y respaldo, datos estáticos y parcelas."""
from __future__ import annotations

import json
import os
import threading
import time
import uuid
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import numpy as np

from gfs_forecast import get_gfs_forecast

APP = Path(__file__).resolve().parent
CACHE = APP / "cache"
STATIC = APP.parent / "data" / "static.npz"
PARCELAS, EJEMPLO, CASOS = APP / "parcelas.json", APP / "parcelas_ejemplo.json", APP / "casos_demo.json"
OFFLINE = APP / "demo_offline" / "gfs_casos_demo.json"   # GFS de Open-Meteo de las noches demo (sin internet)
_candado = threading.Lock()
ARCHIVO_ACTUAL = "gfs_actual_84h.npz"   # 84 h: cubre las próximas 3 noches
_fallos: dict = {}        # ruta -> (momento, excepción): evita insistir en cada recarga de la página


@dataclass
class GFS:
    X: np.ndarray
    times: np.ndarray
    descargado: datetime      # UTC
    origen: str               # "nuevo", "cache" o "respaldo"
    error: str = ""


def cargar_static(ruta=None, pesos=None):
    """data/static.npz; si no está, el DEM y las coordenadas guardados dentro de los pesos (si los traen)."""
    ruta = ruta or STATIC
    if Path(ruta).exists():
        with np.load(ruta) as d:
            return {k: d[k] for k in d.files}
    import modelo
    s = modelo.static_de_pesos(pesos)
    if s is None:
        raise FileNotFoundError(ruta)
    return s


def _guardar(ruta, X, times):
    ruta.parent.mkdir(exist_ok=True)
    tmp = ruta.with_name(f"tmp_{uuid.uuid4().hex}.npz")
    np.savez_compressed(tmp, X=X, times=times, descargado=datetime.now(timezone.utc).isoformat())
    os.replace(tmp, ruta)


def _leer(ruta, origen, error=""):
    try:
        with np.load(ruta) as d:
            return GFS(d["X"], d["times"].astype(str), datetime.fromisoformat(str(d["descargado"])), origen, error)
    except Exception:          # no existe o está dañada: equivale a no tener caché
        return None


def _con_limite(fn, segundos):
    """Deja de esperar a los `segundos`: gfs_forecast puede reintentar varios minutos."""
    caja = {}

    def correr():
        try:
            caja["ok"] = fn()
        except Exception as e:
            caja["error"] = e

    h = threading.Thread(target=correr, daemon=True)
    h.start()
    h.join(segundos)
    if h.is_alive():
        raise TimeoutError(f"Open-Meteo no respondió en {segundos:.0f} s")
    if "error" in caja:
        raise caja["error"]


def _obtener(ruta, bajar, max_horas, espera, forzar=False, pausa=0.0):
    with _candado:             # una descarga a la vez: cada una cuesta ~221 llamadas
        c = _leer(ruta, "cache")
        vigente = c and (max_horas is None or datetime.now(timezone.utc) - c.descargado < timedelta(hours=max_horas))
        if vigente and not forzar:
            return c

        previo = _fallos.get(ruta)
        if previo and not forzar and time.monotonic() - previo[0] < pausa:
            c = _leer(ruta, "respaldo", f"{type(previo[1]).__name__}: {previo[1]}")
            if c is None:
                raise previo[1]
            return c

        def tarea():
            X, t = bajar()
            if not len(t):
                raise RuntimeError("Open-Meteo no devolvió horas completas")
            _guardar(ruta, X, t)      # se guarda aunque ya nadie espere

        try:
            _con_limite(tarea, espera)
            _fallos.pop(ruta, None)
            return _leer(ruta, "nuevo")
        except Exception as e:
            _fallos[ruta] = (time.monotonic(), e)
            c = _leer(ruta, "respaldo", f"{type(e).__name__}: {e}")
            if c is None:
                raise
            return c


def gfs_actual(cfg, forzar=False) -> GFS:
    """Pronóstico vigente: 20 h atrás (noche en curso y ventana t-2) y 84 h adelante (3 noches)."""
    return _obtener(CACHE / ARCHIVO_ACTUAL, lambda: get_gfs_forecast(forecast_hours=84, past_hours=20),
                    cfg["datos"]["cache_horas"], cfg["datos"]["espera_api_s"], forzar,
                    cfg["datos"]["pausa_tras_fallo_s"])


def gfs_noche_pasada(fecha: date, cfg) -> GFS:
    """Noche ya ocurrida, del archivo histórico. No caduca si están las 48 horas UTC.
    Si no hay red ni caché y la noche es un caso de demostración, usa el GFS guardado en el repositorio."""
    f = fecha.isoformat()
    ruta = CACHE / f"gfs_{f}.npz"
    c = _leer(ruta, "cache")
    completa = c is None or len(c.times) >= 48
    try:
        return _obtener(ruta, lambda: get_gfs_forecast(start_date=f, end_date=(fecha + timedelta(days=1)).isoformat()),
                        None if completa else cfg["datos"]["cache_horas"], cfg["datos"]["espera_api_s"],
                        pausa=cfg["datos"]["pausa_tras_fallo_s"])
    except Exception as e:
        off = gfs_offline(fecha, f"{type(e).__name__}: {e}")
        if off is None:
            raise
        return off


def gfs_offline(fecha: date, error="", ruta=None):
    """GFS guardado de una noche de demostración (origen "sin_red"), o None si no está."""
    try:
        d = json.loads(Path(ruta or OFFLINE).read_text(encoding="utf-8"))
        n = d["noches"][fecha.isoformat()]
        X = np.asarray(n["X"], dtype=np.float32)
        t = np.asarray(n["times"]).astype(str)
        if X.shape != (len(t), 17, 13, 4) or not np.isfinite(X).all():
            return None
        return GFS(X, t, datetime.fromisoformat(n["descargado"]), "sin_red", error)
    except (OSError, ValueError, KeyError, TypeError):
        return None


# --- Parcelas --------------------------------------------------------------
def leer_parcelas(ruta=None):
    return leer_parcelas_seguro(ruta)[0]


def _parcela_valida(p):
    try:
        return (isinstance(p, dict) and str(p.get("nombre", "")).strip() and p.get("id")
                and -90 <= float(p["lat"]) <= 90 and -180 <= float(p["lon"]) <= 180)
    except (KeyError, TypeError, ValueError):
        return False


def leer_parcelas_seguro(ruta=None):
    """(lista, aviso). Si el archivo está dañado, lo respalda y devuelve los ejemplos; descarta entradas inválidas."""
    ruta = Path(ruta or PARCELAS)
    if not ruta.exists():
        return json.loads(EJEMPLO.read_text(encoding="utf-8")), ""
    try:
        lista = json.loads(ruta.read_text(encoding="utf-8"))
        if not isinstance(lista, list):
            raise ValueError("no es una lista")
    except (OSError, ValueError) as e:
        copia = ruta.with_name(f"{ruta.stem}.danado-{datetime.now():%Y%m%d-%H%M%S}{ruta.suffix}")
        try:
            os.replace(ruta, copia)
            donde = f" Se guardó una copia en {copia.name}."
        except OSError:
            donde = ""
        return json.loads(EJEMPLO.read_text(encoding="utf-8")), (
            f"No se pudo leer el archivo de parcelas ({type(e).__name__}); se muestran los ejemplos.{donde}")
    validas = [p for p in lista if _parcela_valida(p)]
    aviso = "" if len(validas) == len(lista) else f"Se ignoraron {len(lista) - len(validas)} parcelas con datos inválidos."
    return validas, aviso


def casos_demo(ruta=None):
    """Noches pasadas y parcelas de ejemplo para mostrar la app."""
    d = json.loads((ruta or CASOS).read_text(encoding="utf-8"))
    return [date.fromisoformat(f) for f in d["casos"]], d["parcelas"]


def guardar_parcelas(lista, ruta=None):
    ruta = ruta or PARCELAS
    tmp = ruta.with_suffix(".tmp")
    tmp.write_text(json.dumps(lista, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, ruta)


def nueva_parcela(nombre, lat, lon, altura=None):
    nombre = " ".join(str(nombre or "").split())
    if not nombre:
        raise ValueError("Escriba un nombre.")
    if lat is None or lon is None or not (-90 <= lat <= 90 and -180 <= lon <= 180):
        raise ValueError("Revise la latitud y la longitud.")
    if altura is not None and not 0 <= altura <= 7000:
        raise ValueError("Revise la altura (0 a 7000 m).")
    return dict(id=uuid.uuid4().hex[:8], nombre=nombre, lat=float(lat), lon=float(lon),
                altura=None if altura is None else float(altura), ejemplo=False)
