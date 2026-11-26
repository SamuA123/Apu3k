"""Referencia de invierno para la regla sin estación cercana: percentiles de la Tmin nocturna del modelo por celda.

Uso, desde la raíz (necesita data/static.npz y los pesos de models/):
    python docs/referencia_tmin.py

Usa el GFS archivado de jun–ago 2026 (misma caché que docs/frecuencia_alertas.py, app/cache/, que git ignora)
y escribe app/calibracion/referencia_tmin_modelo.json con p10, p25 y p50 en °C (70x35, fila 0 = sur). Es la
salida del modelo SIN calibrar, después de corregir la hora 00 UTC: sirve para comparar una noche con las
noches típicas de la misma celda, no como temperatura real. Solo para el producto.
"""
import json
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import numpy as np

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "docs"))
sys.path.insert(0, str(RAIZ / "app"))
import datos  # noqa: E402
import modelo  # noqa: E402
import nucleo as nu  # noqa: E402
from frecuencia_alertas import FIN, INICIO, gfs  # noqa: E402
from gfs_forecast import make_windows  # noqa: E402

SALIDA = RAIZ / "app" / "calibracion" / "referencia_tmin_modelo.json"


def main():
    st, cfg = datos.cargar_static(), nu.cargar_config()
    X, t = gfs()
    Xw, tw = make_windows(X, t)
    Y, _ = nu.corregir_00utc(modelo.predecir(Xw, tw, st), tw)
    pos = {k: i for i, k in enumerate(tw)}
    tmin, f = [], INICIO
    while f <= FIN:
        cl = nu.horas_noche(f, cfg["noche"]["inicio"], cfg["noche"]["fin"])
        if all(k in pos for k in cl):
            tmin.append(Y[[pos[k] for k in cl]][..., 1].min(0) - 273.15)
        f += timedelta(days=1)
    tmin = np.array(tmin)
    p = {q: np.round(np.percentile(tmin, int(q[1:]), axis=0), 2).tolist() for q in ("p10", "p25", "p50")}
    d = {"descripcion": "Percentiles de la Tmin nocturna (18:00–08:00, hora de Lima) del modelo SIN calibrar, por celda. "
                        "Para comparar noches, no como temperatura real.",
         "modelo": modelo.NOMBRE, "pesos": modelo.RUTA.name,
         "periodo": f"{INICIO.isoformat()} a {FIN.isoformat()} ({len(tmin)} noches completas)",
         "fuente": "GFS archivado de Open-Meteo (CC BY 4.0) pasado por el modelo; corrección de 00 UTC aplicada",
         "creado": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"),
         "grilla": "WRF 70x35, fila 0 = sur", **p}
    SALIDA.parent.mkdir(exist_ok=True)
    SALIDA.write_text(json.dumps(d, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"{SALIDA.relative_to(RAIZ)}: {len(tmin)} noches; p25 de {np.min(p['p25']):.1f} a {np.max(p['p25']):.1f} °C")


if __name__ == "__main__":
    main()
