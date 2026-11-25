"""Convierte las observaciones descargadas en una tabla de Tmin nocturna por estación y fecha.

Uso:  python -I train/obs/leer_obs.py <carpeta_externo>       (requiere pdftotext de poppler)
Salida: <carpeta_externo>/tmin_obs.csv con fecha (día en que termina la noche, hora local), estacion,
fuente, lat, lon, alt_m y tmin_c.
- SENAMHI: Tmin "correspondiente al día de hoy", ventana de 07:00 de ayer a 07:00 de hoy (hora local).
- SPHZ: solo la mínima medida del parte SYNOP de las 12 UTC (07:00 local), campo KA1, que cubre
  12 h (19:00–07:00). El aeropuerto solo reporta de 11 a 21 UTC, así que la Tmin de GSOD
  derivada de observaciones horarias no ve la noche y se descarta.
"""
import csv
import re
import subprocess
import sys
from datetime import date
from pathlib import Path

DOMINIO = (-10.26, -8.40, -78.03, -77.10)
FILA = re.compile(r"^([A-ZÁÉÍÓÚÑ][A-ZÁÉÍÓÚÑ .'-]*?)\s+(-\d{1,2}[.,]\d+)\s+(-\d{2}[.,]\d+)\s+(\d{1,4})\s+(\S+)\s+(\S+)\s*$")
FECHA = re.compile(r"N°\s*\d+\s*-\s*(\d{2})/(\d{2})/(\d{4})")


def num(s):
    s = s.replace(",", ".")
    try:
        v = float(s)
    except ValueError:
        return None
    return None if v <= -100 else v


def dentro(lat, lon):
    return DOMINIO[0] <= lat <= DOMINIO[1] and DOMINIO[2] <= lon <= DOMINIO[3]


def senamhi(carpeta):
    filas, avisos = [], []
    for pdf in sorted(carpeta.glob("*.pdf")):
        txt = subprocess.run(["pdftotext", "-raw", "-enc", "UTF-8", str(pdf), "-"], capture_output=True).stdout
        txt = txt.decode("utf8", "replace")
        m = FECHA.search(txt)
        if not m:
            avisos.append(f"{pdf.name}: sin fecha"); continue
        f = date(int(m[3]), int(m[2]), int(m[1]))
        # Se leen todas las filas "ESTACIÓN lat lon alt tmax tmin" del texto; el dominio deja fuera a Lima.
        # En muchos boletines de 2024 la tabla es una imagen (sin texto): esos días no aportan filas.
        vistas, n = set(), 0
        for linea in txt.splitlines():
            r = FILA.match(linea.strip())
            if not r:
                continue
            lat, lon = num(r[2]), num(r[3])
            if lat is None or lon is None or not dentro(lat, lon):
                continue
            nombre = re.sub(r"\s+II$", "", r[1].strip()).title()      # "PISCOBAMBA II" = misma estación
            if nombre in vistas:
                continue
            vistas.add(nombre); n += 1
            filas.append(dict(fecha=f.isoformat(), estacion=nombre, fuente="SENAMHI",
                              lat=lat, lon=lon, alt_m=int(r[4]), tmin_c=num(r[6])))
        if n == 0:
            avisos.append(f"{pdf.name}: sin filas de texto en el dominio")
    return filas, avisos


def sphz(carpeta):
    filas = []
    for f in sorted(carpeta.glob("isd_84542099999_*.csv")):
        with open(f, encoding="utf8", newline="") as fh:
            for r in csv.DictReader(fh):
                if not r["DATE"].endswith("T12:00:00"):
                    continue
                for k in ("KA1", "KA2"):
                    v = (r.get(k) or "").split(",")
                    if len(v) == 4 and v[1] == "N" and v[0] == "120" and v[3] in ("1", "5") and v[2] != "+9999":
                        filas.append(dict(fecha=r["DATE"][:10], estacion="Anta (SPHZ)", fuente="NOAA ISD KA1",
                                          lat=-9.347, lon=-77.598, alt_m=2750, tmin_c=int(v[2]) / 10))
    return filas


def plausibles(filas, umbral=10.0):
    """Control de plausibilidad, igual para todas las filas: fuera la Tmin que se aleja más de `umbral` °C de la
    mediana de su estación (p. ej. el boletín del 24/07/2024 repite en Pariacoto, a 1312 m, la Tmin de Aija).
    Devuelve (filas que quedan, filas descartadas)."""
    med = {}
    for r in filas:
        med.setdefault(r["estacion"], []).append(r["tmin_c"])
    med = {k: sorted(v)[len(v) // 2] for k, v in med.items()}
    ok = [r for r in filas if abs(r["tmin_c"] - med[r["estacion"]]) <= umbral]
    return ok, [r for r in filas if abs(r["tmin_c"] - med[r["estacion"]]) > umbral]


if __name__ == "__main__":
    ext = Path(sys.argv[1]).resolve()
    s, avisos = senamhi(ext / "senamhi" / "pdf")
    a = sphz(ext / "noaa")
    todo = [r for r in s + a if r["tmin_c"] is not None]
    # Filas leídas por OCR (train/obs/ocr_dz4.py) de los boletines cuya tabla es una imagen: solo las que el
    # texto no tiene. Verificación: 847/847 iguales al texto donde hay ambos y 20/20 a mano contra el PDF.
    ocr = ext / "tmin_ocr.csv"
    if ocr.exists() and "--sin-ocr" not in sys.argv:
        hay = {(r["fecha"], r["estacion"]) for r in todo}
        with open(ocr, encoding="utf8") as fh:
            extra = [dict(fecha=r["fecha"], estacion=r["estacion"], fuente="SENAMHI", lat=float(r["lat"]),
                          lon=float(r["lon"]), alt_m=int(r["alt_m"]), tmin_c=float(r["tmin_c"]))
                     for r in csv.DictReader(fh) if r["tmin_c"] and (r["fecha"], r["estacion"]) not in hay]
        todo += extra
        print(f"OCR: {len(extra)} filas nuevas")
    todo, fuera = plausibles(todo)
    print(f"control de plausibilidad: {len(fuera)} filas descartadas",
          [(r["fecha"], r["estacion"], r["tmin_c"]) for r in fuera][:10])
    with open(ext / "tmin_obs.csv", "w", newline="", encoding="utf8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(todo[0]))
        w.writeheader(); w.writerows(todo)
    print("\n".join(avisos) or "sin avisos")
    print(f"SENAMHI: {len(s)} filas en el dominio ({sum(r['tmin_c'] is not None for r in s)} con Tmin) · SPHZ: {len(a)} noches")
