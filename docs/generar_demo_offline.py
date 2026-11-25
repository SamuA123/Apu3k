"""Guarda el GFS de Open-Meteo de las noches de los casos de demostración para usar la app sin internet.

Uso, desde la raíz:  python docs/generar_demo_offline.py
Lee las fechas de app/casos_demo.json, toma el GFS archivado de Open-Meteo (de app/cache/ o lo descarga) y
escribe app/demo_offline/gfs_casos_demo.json con la grilla 17x13 y solo las horas de cada noche, con 3 h de
margen a cada lado para las ventanas del modelo. Son datos de Open-Meteo (CC BY 4.0), no de Kaggle.
Vuelva a correrlo si cambian los casos de demostración.
"""
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "app"))
import datos  # noqa: E402
import nucleo as nu  # noqa: E402

MARGEN_H = 3
DECIMALES = (1, 2, 2, 2)   # RH %, T K, U m/s, V m/s


def main():
    cfg = nu.cargar_config()
    casos, _ = datos.casos_demo()
    noches = {}
    for fecha in casos:
        g = datos.gfs_noche_pasada(fecha, cfg)
        if g.origen == "sin_red":
            raise SystemExit(f"{fecha}: no hay conexión ni caché; no se puede regenerar desde el archivo guardado")
        cl = nu.horas_noche(fecha, cfg["noche"]["inicio"], cfg["noche"]["fin"])
        ini = nu.utc_de(cl[0]) - timedelta(hours=MARGEN_H)
        fin = nu.utc_de(cl[-1]) + timedelta(hours=MARGEN_H)
        sel = [i for i, k in enumerate(g.times) if ini <= nu.utc_de(k) <= fin]
        faltan = [k for k in cl if k not in set(g.times)]
        if faltan:
            raise SystemExit(f"{fecha}: faltan horas de la noche en el GFS: {faltan}")
        X = g.X[sel].astype(np.float64)
        for v, dec in enumerate(DECIMALES):
            X[..., v] = np.round(X[..., v], dec)
        noches[fecha.isoformat()] = {"descargado": g.descargado.isoformat(), "times": [str(g.times[i]) for i in sel],
                                     "X": X.tolist()}
        print(f"{fecha}: {len(sel)} horas ({g.times[sel[0]]} a {g.times[sel[-1]]} UTC)")
    d = {"descripcion": "GFS de las noches de los casos de demostración, para usar la app sin internet.",
         "fuente": "GFS de NOAA mediante Open-Meteo (https://open-meteo.com/), licencia CC BY 4.0. No es data de Kaggle.",
         "generado": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"),
         "variables": ["RH %", "T K", "U m/s", "V m/s"],
         "grilla": "GFS 0.25°, 17x13, fila 0 = norte (lat -7.25 a -11.25), columna 0 = oeste (lon -79 a -76)",
         "noches": noches}
    salida = datos.OFFLINE
    salida.parent.mkdir(exist_ok=True)
    salida.write_text(json.dumps(d, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"{salida.relative_to(RAIZ)}: {salida.stat().st_size / 1e6:.2f} MB")


if __name__ == "__main__":
    main()
