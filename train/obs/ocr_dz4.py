"""OCR de la tabla de Áncash en los boletines DZ4 cuya tabla es una imagen (sobre todo 2024).

Uso (con un entorno propio que tenga pymupdf y rapidocr-onnxruntime, NO el .venv compartido):
    externo/ocr_env/Scripts/python.exe -I train/obs/ocr_dz4.py <carpeta_externo> [--muestra ARCHIVO.pdf]
Salida: <externo>/tmin_ocr.csv (fecha, estacion, lat, lon, alt_m, tmax_c, tmin_c, archivo).
Cada fila se valida contra el catálogo de estaciones conocido (nombre y coordenadas leídos de los
boletines con texto); una fila se descarta si su latitud/longitud OCR no coincide con la del catálogo.
Verificar una muestra a mano antes de usar los valores.
"""
import csv
import re
import sys
from pathlib import Path

try:                                   # solo en el entorno de OCR; parsear() se prueba sin ellos
    import fitz
    from rapidocr_onnxruntime import RapidOCR
except ImportError:
    fitz = RapidOCR = None

NUM = re.compile(r"^-?\d{1,4}([.,]\d+)?$")


def filas_ocr(motor, pdf):
    doc = fitz.open(pdf)
    for pag in doc:
        txt = pag.get_text()
        if "Tabla 01" in txt and "ncash" in txt and "Yauli" not in txt:
            pix = pag.get_pixmap(dpi=220)
            res, _ = motor(pix.tobytes("png"))
            cajas = [(b[0][1] + b[2][1]) / 2 for b, *_ in res]
            items = sorted(((y, b[0][0], t.strip()) for (b, t, _), y in zip(res, cajas)), key=lambda r: (r[0], r[1]))
            filas, actual, y0 = [], [], None
            for y, x, t in items:                                # agrupar por renglón (tolerancia en px)
                if y0 is None or abs(y - y0) < 12:
                    actual.append((x, t)); y0 = y if y0 is None else (y0 + y) / 2
                else:
                    filas.append([t for _, t in sorted(actual)]); actual, y0 = [(x, t)], y
            if actual:
                filas.append([t for _, t in sorted(actual)])
            return filas
    return []


def fecha_de(doc):
    """Fecha del encabezado 'N° 138-21/07/2025' (igual que leer_obs.py); None si no la hay."""
    m = re.search(r"N°\s*\d+\s*-\s*(\d{2})/(\d{2})/(\d{4})", "".join(p.get_text() for p in doc))
    return f"{m[3]}-{m[2]}-{m[1]}" if m else None


def parsear(fila, catalogo):
    """Busca en el renglón 'lat lon alt tmax tmin' e identifica la estación por sus coordenadas
    (el OCR mezcla etiquetas del mapa vecino y a veces confunde el nombre). Exige altura igual a la del
    catálogo y exactamente dos valores después; si falta uno no se sabe cuál es, y la fila se descarta."""
    toks = " ".join(fila).replace(",", ".").split()
    for i in range(len(toks) - 2):
        try:
            lat, lon, alt = float(toks[i]), float(toks[i + 1]), int(toks[i + 2])
        except ValueError:
            continue
        cand = [n for n, c in catalogo.items() if abs(lat - c["lat"]) <= 0.0005 and abs(lon - c["lon"]) <= 0.0005]
        if len(cand) != 1 or catalogo[cand[0]]["alt_m"] != alt:
            continue
        resto = toks[i + 3:]
        if len(resto) != 2 or not all(NUM.match(v) for v in resto):
            return None
        c = catalogo[cand[0]]
        return dict(estacion=cand[0], lat=c["lat"], lon=c["lon"], alt_m=c["alt_m"],
                    tmax_c=float(resto[0]), tmin_c=float(resto[1]))
    return None


def main(ext, muestra):
    cat = {}
    with open(ext / "tmin_obs.csv", encoding="utf8") as fh:
        for r in csv.DictReader(fh):
            if r["fuente"] == "SENAMHI":
                cat[r["estacion"]] = dict(lat=float(r["lat"]), lon=float(r["lon"]), alt_m=int(r["alt_m"]))
    motor = RapidOCR()
    pdfs = [ext / "senamhi" / "pdf" / muestra] if muestra else sorted((ext / "senamhi" / "pdf").glob("*.pdf"))
    salida = []
    for pdf in pdfs:
        doc = fitz.open(pdf)
        if not muestra and any(re.search(r"\n[A-Z ]+ -\d+\.\d+ -7\d\.\d+ \d+ ", p.get_text()) for p in doc):
            continue                                          # tiene tabla en texto: la lee leer_obs.py
        fecha = fecha_de(doc)
        if fecha is None:
            print(f"{pdf.name}: sin fecha, se omite", flush=True)
            continue
        filas = filas_ocr(motor, pdf)
        if muestra:
            for f in filas:
                print(f)
        ok = [p for p in (parsear(f, cat) for f in filas) if p]
        print(f"{pdf.name}: {len(filas)} renglones, {len(ok)} estaciones válidas", flush=True)
        salida += [dict(fecha=fecha, archivo=pdf.name, **p) for p in ok]
    if not muestra:
        with open(ext / "tmin_ocr.csv", "w", newline="", encoding="utf8") as fh:
            w = csv.DictWriter(fh, fieldnames=["fecha", "estacion", "lat", "lon", "alt_m", "tmax_c", "tmin_c", "archivo"])
            w.writeheader(); w.writerows(salida)
        print("filas:", len(salida))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    a = sys.argv[1:]
    main(Path(a[0]).resolve(), a[a.index("--muestra") + 1] if "--muestra" in a else None)
