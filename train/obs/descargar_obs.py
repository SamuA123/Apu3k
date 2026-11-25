"""Descarga observaciones públicas para validar el producto (NUNCA para Kaggle ni para entrenar).

Uso:  python -I train/obs/descargar_obs.py <carpeta_externo>
Fuentes:
- NOAA GSOD e ISD horario, estación 84542099999 (SPHZ, Anta-Huaraz, 2749.9 m).
- SENAMHI, "Reporte meteorológico DZ4" (boletines diarios en PDF publicados en gob.pe) con Tmax/Tmin
  de las estaciones de Áncash, ventana de 07:00 a 07:00 hora local.
Los archivos descargados se tratan como no confiables: solo se leen como datos y se guardan en <carpeta_externo>.
Reintenta solo lo que falta; espera 1 s entre descargas.
"""
import re
import sys
import time
import urllib.request
from pathlib import Path

UA = {"User-Agent": "apu3k-validacion/0.1"}
GOB = "https://www.gob.pe/institucion/senamhi/informes-publicaciones/"
MESES = ["5779880-reporte-meteorologico-dz4-julio-2024", "5867964-reporte-meteorologico-dz4-agosto-2024",
         "6877903-reporte-meteorologico-dz4-junio-2025", "6949498-reporte-meteorologico-dz4-julio-2025",
         "7102303-reporte-meteorologico-dz4-agosto-2025", "8215039-reporte-meteorologico-dz4-2026-junio",
         "8317250-reporte-meteorologico-dz4-2026-julio", "8450741-reporte-meteorologico-dz4-2026-agosto"]


def bajar(url, destino):
    if destino.exists() and destino.stat().st_size > 0:
        return False
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120) as r:
        destino.write_bytes(r.read())
    time.sleep(1)
    return True


def main(ext):
    noaa, sen = ext / "noaa", ext / "senamhi" / "pdf"
    noaa.mkdir(parents=True, exist_ok=True); sen.mkdir(parents=True, exist_ok=True)
    for y in (2024, 2025):
        bajar(f"https://www.ncei.noaa.gov/data/global-summary-of-the-day/access/{y}/84542099999.csv",
              noaa / f"gsod_84542099999_{y}.csv")
        bajar(f"https://noaa-global-hourly-pds.s3.amazonaws.com/{y}/84542099999.csv", noaa / f"isd_84542099999_{y}.csv")
    n = 0
    for m in MESES:
        with urllib.request.urlopen(urllib.request.Request(GOB + m, headers=UA), timeout=120) as r:
            html = r.read().decode("utf8", "replace")
        urls = sorted(set(re.findall(r"https://cdn\.www\.gob\.pe/uploads/document/file/\d+/[\w.-]+?\.pdf", html)))
        print(m, len(urls), "PDF", flush=True)
        for u in urls:
            n += bajar(u, sen / u.rsplit("/", 1)[1])
        time.sleep(1)
    print("descargados nuevos:", n)


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve())
