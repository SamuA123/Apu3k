"""Graba el demo de la APP ANDROID real (Sierra Clara) en un celular conectado por adb y arma el video del pitch.

Salida: docs/video/salida/demo_movil.mp4 (1920x1080, 30 fps, voz es-PE y subtítulos) y demo_movil.srt.

Uso (desde la raíz del repositorio; ffmpeg y ffprobe en el PATH; el celular desbloqueado y enchufado):
    uv run --no-project --with edge-tts --with pillow --with qrcode python docs/video/grabar_movil.py -s 192.168.18.15:36043
    (o:  python -m pip install edge-tts pillow qrcode  y  python docs/video/grabar_movil.py -s <serie>)
Opciones: --adb <ruta a adb.exe>, --solo-montar (reusa los clips de salida/movil_clips), --api <URL del servicio>.

Cómo graba: por escena, `adb shell screenrecord` (un clip corto, < 180 s) mientras se maneja la app con
`input tap/swipe`; cada toque busca el botón por su texto en `uiautomator dump` (nunca coordenadas fijas).
La narración (edge-tts, es-PE-AlexNeural; envía el texto a Microsoft) usa los valores reales del servicio de
alertas que consulta la app (/api/alerta), así que dice lo mismo que la pantalla.
PRIVACIDAD: activa No molestar antes de grabar y lo deja como estaba al final; tapa la barra de estado en todos
los clips y, en la escena de la notificación, todo lo que no sea la notificación de Sierra Clara. Revise los clips.
screenrecord no graba el audio del celular: la narración explica el botón Escuchar.
"""
import argparse
import asyncio
import json
import math
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

AQUI = Path(__file__).resolve().parent
SALIDA = AQUI / "salida"
CLIPS = SALIDA / "movil_clips"
PAQUETE = "pe.apu3k.sierraclara"
API = "https://sierraclara.45-66-136-7.sslip.io"
DESCARGA = "sierraclara.45-66-136-7.sslip.io"
W, H, FPS = 1920, 1080, 30
TEL_H = 900                                     # alto del celular en el lienzo
AZUL, OCRE, CREMA = "#14213D", "#C8873A", "#F4EBDD"
VOZ, VELOCIDAD = "es-PE-AlexNeural", "+0%"
INICIO_CLIP = 0.8                               # s que se recortan al inicio de cada clip (arranque)
BARRA_ESTADO = 100                              # px del celular (1080x2340) que se tapan arriba


# --- Celular ----------------------------------------------------------------------------------------
class Movil:
    def __init__(self, adb, serie):
        self.adb, self.serie = adb, serie

    def _cmd(self, *a, **k):
        return subprocess.run([self.adb, "-s", self.serie, *a], capture_output=True, **k)

    def sh(self, comando):
        return self._cmd("shell", comando, text=True, encoding="utf-8", errors="replace").stdout

    def nodos(self):
        self.sh("uiautomator dump /sdcard/sc_ui.xml >/dev/null")
        xml = self._cmd("exec-out", "cat /sdcard/sc_ui.xml").stdout.decode("utf-8", "replace")
        out = []
        for n in ET.fromstring(xml).iter("node"):
            m = re.match(r"\[(\d+),(\d+)\]\[(\d+),(\d+)\]", n.get("bounds", ""))
            if m:
                x1, y1, x2, y2 = map(int, m.groups())
                out.append(dict(texto=(n.get("text") or n.get("content-desc") or "").strip(), x1=x1, y1=y1, x2=x2, y2=y2))
        return out

    def buscar(self, texto, espera=20.0, exacto=True):
        fin = time.time() + espera
        while True:
            for n in self.nodos():
                ok = n["texto"] == texto if exacto else texto.lower() in n["texto"].lower()
                if ok and n["y2"] > n["y1"] + 10 and n["x2"] > n["x1"] + 10:
                    return n
            if time.time() > fin:
                raise RuntimeError(f"No aparece «{texto}» en la pantalla")
            time.sleep(0.6)

    def tocar(self, texto, espera=20.0, exacto=True, pausa=0.0):
        n = self.buscar(texto, espera, exacto)
        self.sh(f"input tap {(n['x1'] + n['x2']) // 2} {(n['y1'] + n['y2']) // 2}")
        time.sleep(pausa)
        return n

    def deslizar(self, y1=1800, y2=600, ms=500):
        self.sh(f"input swipe 540 {y1} 540 {y2} {ms}")
        time.sleep(0.8)

    def hasta_ver(self, texto, intentos=4, exacto=True):
        """Desliza hacia abajo hasta que `texto` esté visible."""
        for _ in range(intentos):
            try:
                return self.buscar(texto, 1.0, exacto)
            except RuntimeError:
                self.deslizar()
        return self.buscar(texto, 2.0, exacto)

    def arriba(self):
        for _ in range(3):
            self.deslizar(700, 2000, 250)

    def abrir_app(self):
        """Reinicia la pantalla de inicio sin pasar por el escritorio del celular (no muestra apps personales)."""
        self.sh(f"am start -n {PAQUETE}/.InicioActivity -f 0x10008000")

    def grabar(self, nombre, accion, minimo):
        """Graba la escena: screenrecord + acción; dura al menos `minimo` segundos. Devuelve el clip local."""
        remoto = f"/sdcard/sc_{nombre}.mp4"
        self.sh(f"rm -f {remoto}")
        p = subprocess.Popen([self.adb, "-s", self.serie, "shell", "screenrecord", "--bit-rate", "8000000",
                              "--time-limit", "170", remoto], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        time.sleep(1.2)                         # screenrecord tarda en arrancar
        t0 = time.time()
        marcas = accion(self) or {}
        resto = minimo - (time.time() - t0)
        if resto > 0:
            time.sleep(resto)
        time.sleep(0.6)
        self.sh("pkill -INT screenrecord")
        try:
            p.wait(timeout=15)
        except subprocess.TimeoutExpired:
            p.kill()
        time.sleep(1.0)
        local = CLIPS / f"{nombre}.mp4"
        self._cmd("pull", remoto, str(local))
        self.sh(f"rm -f {remoto}")
        if not local.exists() or local.stat().st_size < 1000:
            raise RuntimeError(f"No se pudo bajar el clip {nombre}")
        return local, marcas


# --- Datos reales de la app ---------------------------------------------------------------------------
def alerta(api, lugar, noche="hoy"):
    q = urllib.parse.urlencode(dict(lugar=lugar, noche=noche))
    with urllib.request.urlopen(f"{api}/api/alerta?{q}", timeout=60) as r:
        return json.loads(r.read().decode("utf-8"))


COLOR_FRASE = {"verde": "El verde quiere decir noche tranquila.", "ambar": "El ámbar quiere decir: esté atento.",
               "rojo": "El rojo quiere decir: proteja sus plantas.", "gris": "El gris quiere decir que faltan datos."}


def frase_estado(a, cuando):
    t = a["titulo_simple"].lower().replace("esta noche ", "").replace("mañana en la noche ", "")
    return f"{cuando} {t}"


def guion(api):
    rh, rm, pa = alerta(api, "recuay"), alerta(api, "recuay", "manana"), alerta(api, "pachacoto")
    lo_mas = lambda a: f"Lo más frío será {a['tmin_palabras']}, {a['hora_palabras']}." if a["tmin_palabras"] else ""
    escenas = [
        ("abrir", "Abrir la app",
         "Esta es Sierra Clara en un celular Android. Responde una sola pregunta: ¿hiela esta noche en mi chacra?"),
        ("pueblo", "¿Dónde está su chacra?",
         "Primero, la app pregunta dónde está su chacra. Puede usar su ubicación, o tocar el nombre de su pueblo. "
         "Elegimos Recuay."),
        ("tarjeta", "Esta noche",
         f"Esta noche en Recuay: {frase_estado(rh, '')}. {lo_mas(rh)} {COLOR_FRASE.get(rh['color'], '')}"),
        ("escuchar", "Escuchar",
         "Con Escuchar, el celular lee el aviso en voz alta, para quien prefiere oír antes que leer. "
         "Y con un toque se envía por WhatsApp."),
        ("manana", "Mañana",
         f"Con Mañana se ve la noche siguiente: {frase_estado(rm, '')}. {lo_mas(rm)}"),
        ("pachacoto", "Cambiar pueblo",
         f"Cambiamos a Pachacoto, más arriba, en Cátac. Esta noche: {frase_estado(pa, '')}. "
         f"{lo_mas(pa)} {COLOR_FRASE.get(pa['color'], '')}"),
        ("opciones", "Opciones",
         "En Opciones se elige la hora del aviso de cada tarde. Probamos una notificación."),
        ("notificacion", "Notificación",
         "El aviso llega solo, con el ícono de la montaña. Esta es una prueba, no el pronóstico de hoy."),
        ("detalles", "Ver más detalles",
         "En Ver más detalles está la vista completa: Comparar pone dos pueblos lado a lado, "
         "y el mapa muestra la temperatura más baja que calcula el modelo en cada cuadrado de tres kilómetros."),
        ("cierre", "Descárguela",
         "Sierra Clara: alerta de heladas para la Cordillera Blanca. El enlace de descarga está en pantalla."),
    ]
    datos = dict(recuay_hoy=rh, recuay_manana=rm, pachacoto_hoy=pa)
    return [dict(nombre=n, titulo=t, texto=" ".join(x.split())) for n, t, x in escenas], datos


# --- Acciones por escena --------------------------------------------------------------------------------
def a_abrir(m):
    m.abrir_app()
    m.buscar("Escuchar", 25)


def a_pueblo(m):
    m.hasta_ver("Cambiar pueblo")
    m.tocar("Cambiar pueblo", pausa=1.0)
    m.buscar("Usar mi ubicación", exacto=False)
    time.sleep(3.5)                             # se muestra «Usar mi ubicación», sin tocarlo
    m.tocar("Recuay", pausa=1.5)


def a_tarjeta(m):
    m.arriba()
    m.buscar("Lo más frío", exacto=False)


def a_escuchar(m):
    m.tocar("Escuchar", pausa=1.0)


def a_manana(m):
    m.arriba()
    m.tocar("Mañana", pausa=2.5)


def a_pachacoto(m):
    m.arriba()
    m.tocar("Esta noche", pausa=0.8)
    m.hasta_ver("Cambiar pueblo")
    m.tocar("Cambiar pueblo", pausa=1.2)
    m.tocar("Pachacoto (Cátac)", pausa=2.0)
    m.arriba()


def a_opciones(m):
    m.hasta_ver("Opciones")
    m.tocar("Opciones", pausa=1.2)
    m.hasta_ver("Probar notificación")
    time.sleep(1.5)
    m.tocar("Probar notificación", pausa=2.5)


def a_notificacion_previo(m):
    """Fuera de cámara: baja la cortina; el clip empieza con ella abierta y las tapas dejan ver solo Sierra Clara."""
    m.sh("cmd statusbar expand-notifications")
    time.sleep(1.5)
    n = m.buscar("Sierra Clara (prueba)", 8, exacto=False)
    arriba, abajo = max(0, n["y1"] - 60), min(2340, n["y1"] + 210)
    (CLIPS / "tapas_notificacion.json").write_text(json.dumps([arriba, abajo]), encoding="utf-8")


def a_notificacion(m):
    time.sleep(3.0)


def volver_a_recuay(m):
    """Deja la app como estaba (pueblo Recuay)."""
    m.sh("cmd statusbar collapse")
    m.abrir_app()
    m.buscar("Escuchar", 25)
    m.hasta_ver("Cambiar pueblo")
    m.tocar("Cambiar pueblo", pausa=1.0)
    m.tocar("Recuay", pausa=1.5)


def a_detalles_previo(m):
    """Fuera de cámara: vuelve al inicio y abre la vista completa hasta que cargue (tarda en el servidor)."""
    m.sh("cmd statusbar collapse")
    m.abrir_app()                               # no BACK: desde la raíz saldría a otra app del celular
    m.buscar("Escuchar", 25)
    m.hasta_ver("Ver más detalles", 5, exacto=False)
    m.tocar("Ver más detalles", exacto=False)
    m.buscar("Comparar", 90)
    time.sleep(2.0)


def a_detalles(m):
    m.tocar("Comparar", pausa=3.0)
    m.tocar("Mapa", pausa=2.0)
    m.deslizar(1900, 900, 700)
    time.sleep(6.0)


ACCIONES = dict(abrir=a_abrir, pueblo=a_pueblo, tarjeta=a_tarjeta, escuchar=a_escuchar, manana=a_manana,
                pachacoto=a_pachacoto, opciones=a_opciones, notificacion=a_notificacion, detalles=a_detalles)
def tapas_de(nombre):
    """Tapas extra (px del celular, 1080x2340). En la cortina se deja ver solo la notificación de Sierra Clara,
    ubicada con uiautomator al grabar (tapas_notificacion.json); si falta, se tapa toda la cortina salvo arriba."""
    if nombre != "notificacion":
        return []
    f = CLIPS / "tapas_notificacion.json"
    a, b = json.loads(f.read_text(encoding="utf-8")) if f.exists() else (400, 640)
    return [(0, 0, 1080, a, "0x3d424f"), (0, b, 1080, 2340, "0x3d424f")]


# --- Voz y subtítulos ---------------------------------------------------------------------------------
async def _tts(texto, ruta):
    import edge_tts
    palabras = []
    com = edge_tts.Communicate(texto, VOZ, rate=VELOCIDAD, boundary="WordBoundary")
    with open(ruta, "wb") as f:
        async for c in com.stream():
            if c["type"] == "audio":
                f.write(c["data"])
            elif c["type"] == "WordBoundary":
                palabras.append((c["text"], c["offset"] / 1e7, (c["offset"] + c["duration"]) / 1e7))
    return palabras


def duracion(ruta):
    return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                                 str(ruta)], capture_output=True, text=True, check=True).stdout)


def voces(escenas):
    for e in escenas:
        mp3 = CLIPS / f"voz_{e['nombre']}.mp3"
        e["palabras"] = asyncio.run(_tts(e["texto"], mp3))
        e["mp3"], e["voz"] = mp3, duracion(mp3)
        print(f"   voz {e['nombre']}: {e['voz']:.1f} s")


def ts(x):
    x = max(0.0, x)
    return f"{int(x // 3600):02d}:{int(x % 3600 // 60):02d}:{int(x % 60):02d},{int(x * 1000 % 1000):03d}"


def escribir_srt(escenas, ruta, retardo=0.4):
    filas, n, base = [], 1, 0.0
    for e in escenas:
        pal = e["palabras"] or [(w, 0, e["voz"]) for w in e["texto"].split()]
        grupo = []
        for i, p in enumerate(pal):
            grupo.append(p)
            corte = len(grupo) >= 8 or p[0].endswith((".", "?", ":", ",")) and len(grupo) >= 4 or i == len(pal) - 1
            if corte:
                ini, fin = base + retardo + grupo[0][1], base + retardo + grupo[-1][2] + 0.2
                filas.append(f"{n}\n{ts(ini)} --> {ts(fin)}\n{' '.join(w for w, _, _ in grupo)}\n")
                n, grupo = n + 1, []
        base += e["dur"]
    ruta.write_text("\n".join(filas), encoding="utf-8")


# --- Montaje (diseño del pitch) ------------------------------------------------------------------------
# Celular a la izquierda con marco y sombra; a la derecha, titular y dato de cada escena animados; subtítulos
# abajo en frases; transiciones cruzadas entre escenas; intro corta; cierre con código QR; barra de progreso.
# Del estilo de vidauto (render.py) se conserva el volumen normalizado a -14 LUFS.
# Tramos útiles de cada clip (s del clip crudo), elegidos mirando los cuadros de esta grabación: se quitan los
# tiempos muertos de uiautomator para que la pantalla vaya al ritmo de la voz. Sin entrada: todo el clip.
CORTES = {"pueblo": [(3.0, 5.0), (9.0, 14.5)], "pachacoto": [(7.5, 10.5), (17.5, 99)],
          "opciones": [(3.0, 4.5), (9.5, 15.0)], "detalles": [(3.0, 6.0), (8.5, 10.5), (11.0, 99)]}
TEL_H2 = 860                                    # alto de la pantalla del celular en el lienzo
TEL_W2 = round(TEL_H2 * 1080 / 2340)
TEL_X, TEL_Y = 600 - TEL_W2 // 2, 62            # esquina de la pantalla
PANEL_X = 980                                   # inicio del panel derecho
XFADE = 0.35
INTRO = 2.6
BLANCO, OSCURO = "&H00FFFFFF", "&H003D2114"     # ASS: &HAABBGGRR
CREMA_ASS, OCRE_ASS = "&H00DDEBF4", "&H003A87C8"
PILDORA = {"verde": ("&H003E6B40", "NO HIELA"), "ambar": ("&H0000B4F0", "PUEDE HELAR"),
           "rojo": ("&H002B2BC0", "ESTA NOCHE HIELA"), "gris": ("&H00808080", "SIN DATOS")}


def _fuente(negrita, tam):
    from PIL import ImageFont
    for f in (["segoeuib.ttf", "arialbd.ttf"] if negrita else ["segoeui.ttf", "arial.ttf"]):
        try:
            return ImageFont.truetype(f"C:/Windows/Fonts/{f}", tam)
        except OSError:
            pass
    return ImageFont.load_default()


def _rombos(d, y, alto, ancho, color=OCRE):
    paso = alto * 2
    for x in range(0, ancho + paso, paso):
        d.polygon([(x, y + alto // 2), (x + alto // 2, y), (x + alto, y + alto // 2), (x + alto // 2, y + alto)], fill=color)


def _logo(d, x, y, s):
    d.polygon([(x, y + s), (x + s * 0.38, y + s * 0.35), (x + s * 0.55, y + s * 0.6), (x + s * 0.72, y + s * 0.2),
               (x + s * 1.15, y + s)], fill="#C9D3E6")
    d.polygon([(x + s * 0.95, y), (x + s * 1.0, y + s * 0.1), (x + s * 1.1, y + s * 0.15), (x + s * 1.0, y + s * 0.2),
               (x + s * 0.95, y + s * 0.3), (x + s * 0.9, y + s * 0.2), (x + s * 0.8, y + s * 0.15),
               (x + s * 0.9, y + s * 0.1)], fill=OCRE)


def fondo_base():
    """Degradado azul noche con cordillera tenue, franja de rombos y marca pequeña arriba a la derecha."""
    from PIL import Image, ImageDraw, ImageFilter
    im = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(im)
    for y in range(H):
        a = y / H
        d.line([(0, y), (W, y)], fill=(int(46 + (28 - 46) * a), int(74 + (46 - 74) * a), int(122 + (84 - 122) * a)))
    capa = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    c = ImageDraw.Draw(capa)
    c.polygon([(0, H), (0, 820), (260, 690), (420, 780), (700, 560), (930, 760), (1180, 600), (1420, 740),
               (1640, 640), (1920, 780), (1920, H)], fill=(78, 108, 160, 110))
    c.polygon([(0, H), (0, 900), (380, 800), (640, 880), (980, 740), (1300, 870), (1600, 790), (1920, 880),
               (1920, H)], fill=(60, 88, 136, 150))
    im = Image.alpha_composite(im.convert("RGBA"), capa)
    d = ImageDraw.Draw(im)
    _rombos(d, 0, 12, W)
    _logo(d, W - 300, 44, 34)
    d.text((W - 250, 40), "Sierra Clara", font=_fuente(True, 30), fill="#ffffff")
    # sombra y marco del celular
    sombra = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(sombra).rounded_rectangle([TEL_X - 4, TEL_Y + 18, TEL_X + TEL_W2 + 28, TEL_Y + TEL_H2 + 40],
                                             radius=64, fill=(0, 0, 0, 150))
    im = Image.alpha_composite(im, sombra.filter(ImageFilter.GaussianBlur(26)))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([TEL_X - 14, TEL_Y - 14, TEL_X + TEL_W2 + 14, TEL_Y + TEL_H2 + 14], radius=58,
                        fill="#06090f", outline="#4a5a7c", width=3)
    return im.convert("RGB")


def mascara_pantalla(ruta):
    """Máscara de esquinas redondeadas para la pantalla grabada."""
    from PIL import Image, ImageDraw
    m = Image.new("L", (TEL_W2, TEL_H2), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, TEL_W2 - 1, TEL_H2 - 1], radius=44, fill=255)
    m.save(ruta)


def fondo_tarjeta(ruta, qr=None):
    """Fondo de intro y cierre (sin celular). Con `qr`, agrega el código QR de descarga a la derecha."""
    from PIL import Image, ImageDraw
    im = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(im)
    for y in range(H):
        a = y / H
        d.line([(0, y), (W, y)], fill=(int(46 + (28 - 46) * a), int(74 + (46 - 74) * a), int(122 + (84 - 122) * a)))
    _rombos(d, 0, 12, W)
    _rombos(d, H - 12, 12, W)
    if qr:
        import qrcode
        q = qrcode.QRCode(border=2, box_size=10)
        q.add_data(qr)
        img = q.make_image(fill_color="#14213D", back_color="white").convert("RGB").resize((360, 360))
        im.paste(img, (1340, 330))
    im.save(ruta)


def _a(t):
    cs = int(round(max(0.0, t) * 100))
    h, cs = divmod(cs, 360000)
    m, cs = divmod(cs, 6000)
    sg, cs = divmod(cs, 100)
    return f"{h}:{m:02d}:{sg:02d}.{cs:02d}"


def contenido(e, datos):
    """Titular, apoyo y dato del panel derecho de cada escena (los datos son los de la grabación)."""
    def grados_cortos(t):
        return "—" if t is None else f"{math.floor(float(t) + 0.5)} °C"   # mitades hacia arriba, como la app
    d = lambda k: datos.get(k) or {}
    tabla = {
        "abrir": ("Una pregunta, una respuesta", "¿Hiela esta noche en mi chacra?", None),
        "pueblo": ("¿Dónde está su chacra?", "Con su ubicación o tocando el nombre de su pueblo", None),
        "tarjeta": ("Esta noche en Recuay", None, d("recuay_hoy")),
        "escuchar": ("Escuchar y compartir", "El celular lee el aviso en voz alta\\Ny se envía por WhatsApp", None),
        "manana": ("Mañana en la noche", None, d("recuay_manana")),
        "pachacoto": ("Pachacoto, Cátac", None, d("pachacoto_hoy")),
        "opciones": ("Un aviso cada tarde", "Usted elige la hora en Opciones", None),
        "notificacion": ("Llega solo", "Notificación de prueba con el ícono de la montaña", None),
        "detalles": ("La vista completa", "Comparar dos pueblos y el mapa de 3 km", None),
    }
    tit, apoyo, dato = tabla.get(e["nombre"], (e["titulo"], None, None))
    if dato:
        dato = dict(grande=grados_cortos(dato.get("tmin_c")), chico=f"lo más frío, {dato.get('hora_palabras', '')}",
                    color=dato.get("color", "gris"))
    return tit, apoyo, dato


def escribir_ass(escenas, inicios, datos, ruta, total, retardo=0.4):
    cab = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Sub,Segoe UI Semibold,46,{BLANCO},{BLANCO},&H00301A10,&H96000000,-1,0,0,0,100,100,0,0,1,3,2,2,60,60,34,1
Style: Paso,Segoe UI Semibold,30,{OCRE_ASS},{OCRE_ASS},&H00000000,&H00000000,-1,0,0,0,100,100,3,0,1,0,0,7,0,0,0,1
Style: Titular,Segoe UI,72,{BLANCO},{BLANCO},&H00000000,&H00000000,-1,0,0,0,100,100,0,0,1,0,0,7,0,0,0,1
Style: Apoyo,Segoe UI,40,{CREMA_ASS},{CREMA_ASS},&H00000000,&H00000000,0,0,0,0,100,100,0,0,1,0,0,7,0,0,0,1
Style: Grande,Segoe UI,170,{BLANCO},{BLANCO},&H00000000,&H00000000,-1,0,0,0,100,100,-2,0,1,0,0,7,0,0,0,1
Style: Pildora,Segoe UI Semibold,40,{BLANCO},{BLANCO},&H003E6B40,&H003E6B40,-1,0,0,0,100,100,2,0,3,16,0,7,0,0,0,1
Style: Intro,Segoe UI,96,{BLANCO},{BLANCO},&H00000000,&H00000000,-1,0,0,0,100,100,0,0,1,0,0,5,0,0,0,1
Style: IntroSub,Segoe UI,40,{CREMA_ASS},{CREMA_ASS},&H00000000,&H00000000,0,0,0,0,100,100,1,0,1,0,0,5,0,0,0,1
Style: Url,Segoe UI Semibold,44,{OCRE_ASS},{OCRE_ASS},&H00000000,&H00000000,-1,0,0,0,100,100,0,0,1,0,0,7,0,0,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    ev = []
    entra = lambda x, y, dt=0: f"{{\\fad(260,200)\\move({x + 50},{y},{x},{y},{dt},{dt + 320})}}"
    n_paso = sum(1 for e in escenas if e["nombre"] not in ("cierre", "intro"))
    k = 0
    for e, t0 in zip(escenas, inicios):
        t1 = t0 + e["dur"]
        if e["nombre"] == "intro":
            ev.append(f"Dialogue: 1,{_a(t0)},{_a(t1)},Intro,,0,0,0,,{{\\fad(300,250)\\pos({W // 2},{H // 2 - 40})}}Sierra Clara")
            ev.append(f"Dialogue: 1,{_a(t0 + 0.3)},{_a(t1)},IntroSub,,0,0,0,,"
                      f"{{\\fad(300,250)\\pos({W // 2},{H // 2 + 60})}}Demo en un celular Android real")
            continue
        if e["nombre"] == "cierre":
            x = 220
            ev.append(f"Dialogue: 1,{_a(t0)},{_a(t1)},Intro,,0,0,0,,{{\\an7\\fad(300,0)\\pos({x},330)}}Sierra Clara")
            ev.append(f"Dialogue: 1,{_a(t0 + 0.2)},{_a(t1)},Apoyo,,0,0,0,,"
                      f"{{\\fad(300,0)\\pos({x},470)}}Alerta de heladas para la Cordillera Blanca")
            ev.append(f"Dialogue: 1,{_a(t0 + 0.4)},{_a(t1)},Apoyo,,0,0,0,,{{\\fad(300,0)\\pos({x},590)}}Descárguela en")
            ev.append(f"Dialogue: 1,{_a(t0 + 0.4)},{_a(t1)},Url,,0,0,0,,{{\\fad(300,0)\\pos({x},645)}}{DESCARGA}")
            ev.append(f"Dialogue: 1,{_a(t0 + 0.6)},{_a(t1)},Apoyo,,0,0,0,,{{\\fad(300,0)\\pos(1340,705)}}o escanee el código")
        else:
            k += 1
            tit, apoyo, dato = contenido(e, datos)
            ev.append(f"Dialogue: 1,{_a(t0)},{_a(t1)},Paso,,0,0,0,,{entra(PANEL_X, 250)}{k:02d} / {n_paso:02d}")
            ev.append(f"Dialogue: 1,{_a(t0 + 0.1)},{_a(t1)},Titular,,0,0,0,,{entra(PANEL_X, 295)}{tit}")
            if apoyo:
                ev.append(f"Dialogue: 1,{_a(t0 + 0.25)},{_a(t1)},Apoyo,,0,0,0,,{entra(PANEL_X, 410)}{apoyo}")
            if dato:
                col, txt = PILDORA.get(dato["color"], PILDORA["gris"])
                ev.append(f"Dialogue: 1,{_a(t0 + 0.4)},{_a(t1)},Pildora,,0,0,0,,"
                          f"{{\\3c{col}\\4c{col}}}{entra(PANEL_X + 16, 425)} {txt} ")
                ev.append(f"Dialogue: 1,{_a(t0 + 0.6)},{_a(t1)},Grande,,0,0,0,,"
                          f"{{\\fad(260,200)\\pos({PANEL_X},480)\\fscx85\\fscy85\\t(0,260,\\fscx100\\fscy100)}}{dato['grande']}")
                ev.append(f"Dialogue: 1,{_a(t0 + 0.8)},{_a(t1)},Apoyo,,0,0,0,,{entra(PANEL_X, 700)}{dato['chico']}")
        # subtítulos: frases cortas abajo
        pal = e.get("palabras") or [(w, 0, e.get("voz", 1)) for w in e["texto"].split()]
        texto, cur, grupo = e["texto"], 0, []
        for i, (w, a, b) in enumerate(pal):
            j = texto.find(w, cur)
            cur = j + len(w) if j >= 0 else cur
            sig = texto[cur:cur + 1] if j >= 0 else ""
            grupo.append((w + (sig if sig in ".,;:?!" else ""), a, b))
            fin_frase = sig in ".?!" or (sig in ",:;" and len(grupo) >= 5) or len(grupo) >= 9 or i == len(pal) - 1
            if fin_frase:
                ini, fin = t0 + retardo + grupo[0][1], t0 + retardo + grupo[-1][2] + 0.25
                linea = " ".join(" ".join(x for x, _, _ in grupo).replace("{", "").replace("}", "").replace(chr(92), "").split())
                ev.append(f"Dialogue: 2,{_a(ini)},{_a(min(fin, t1))},Sub,,0,0,0,,{{\\fad(80,80)}}{linea}")
                grupo = []
    ruta.write_text(cab + "\n".join(ev) + "\n", encoding="utf-8-sig")


def segmento(e, clip, png, mascara, ruta, retardo=0.4):
    dur = e["dur"]
    entradas = ["-loop", "1", "-t", f"{dur:.2f}", "-i", str(png)]
    if e.get("mp3"):
        entradas += ["-i", str(e["mp3"])]
        audio = (f"[1:a]adelay={int(retardo * 1000)}|{int(retardo * 1000)},apad,atrim=0:{dur:.2f},"
                 f"aformat=sample_rates=48000:channel_layouts=stereo[a]")
    else:
        entradas += ["-f", "lavfi", "-t", f"{dur:.2f}", "-i", "anullsrc=r=48000:cl=stereo"]
        audio = "[1:a]anull[a]"
    if clip is None:
        grafo = f"[0:v]fps={FPS},format=yuv420p[v];{audio}"
    else:
        entradas += ["-i", str(clip), "-loop", "1", "-i", str(mascara)]
        tapas = [(0, 0, 1080, BARRA_ESTADO, "0x182241")] + tapas_de(e["nombre"])
        cajas = ",".join(f"drawbox=x={x}:y={y}:w={w}:h={h - y}:color={c}:t=fill" for x, y, w, h, c in tapas)
        if e["nombre"] in CORTES:
            sel = "+".join(f"between(t,{a},{b})" for a, b in CORTES[e["nombre"]])
            corte = f"select='{sel}',setpts=N/{FPS}/TB,setpts=PTS/{e.get('vel', 1.0):.3f}"
        else:
            corte = f"trim=start={INICIO_CLIP},setpts=(PTS-STARTPTS)/{e.get('vel', 1.0):.3f}"
        grafo = (f"[2:v]fps={FPS},{corte},"
                 f"scale=1080:2340,{cajas},scale={TEL_W2}:{TEL_H2}:flags=lanczos,setsar=1,format=yuva420p,"
                 f"tpad=stop_mode=clone:stop_duration={dur:.2f},trim=0:{dur:.2f}[t0];"
                 f"[3:v]format=gray,scale={TEL_W2}:{TEL_H2}[m];[t0][m]alphamerge[tel];"
                 f"[0:v][tel]overlay=x={TEL_X}:y={TEL_Y}:shortest=1,fps={FPS},format=yuv420p[v];{audio}")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *entradas, "-filter_complex", grafo, "-map", "[v]",
                    "-map", "[a]", "-t", f"{dur:.2f}", "-c:v", "libx264", "-preset", "medium", "-crf", "18",
                    "-r", str(FPS), "-c:a", "aac", "-b:a", "192k", "-ar", "48000", str(ruta)], check=True)


def montar(escenas, clips, datos):
    tmp = CLIPS / "seg"
    tmp.mkdir(exist_ok=True)
    base = tmp / "fondo_celular.png"
    fondo_base().save(base)
    mascara = tmp / "mascara.png"
    mascara_pantalla(mascara)
    intro, cierre = tmp / "fondo_intro.png", tmp / "fondo_cierre.png"
    fondo_tarjeta(intro)
    fondo_tarjeta(cierre, qr=f"https://{DESCARGA}")
    todas = [dict(nombre="intro", titulo="", texto="", palabras=[], dur=INTRO)] + escenas
    partes = []
    for k, e in enumerate(todas):
        png = intro if e["nombre"] == "intro" else cierre if e["nombre"] == "cierre" else base
        seg = tmp / f"{k:02d}_{e['nombre']}.mp4"
        segmento(e, clips.get(e["nombre"]), png, mascara, seg)
        partes.append(seg)
    # transiciones cruzadas (video y audio)
    inicios, t = [], 0.0
    for k, e in enumerate(todas):
        inicios.append(t)
        t += e["dur"] - XFADE
    total = t + XFADE
    entradas, fv, fa = [], [], []
    for p in partes:
        entradas += ["-i", str(p)]
    prev_v, prev_a = "[0:v]", "[0:a]"
    for k in range(1, len(partes)):
        off = inicios[k]
        fv.append(f"{prev_v}[{k}:v]xfade=transition=fade:duration={XFADE}:offset={off:.3f}[v{k}]")
        fa.append(f"{prev_a}[{k}:a]acrossfade=d={XFADE}:c1=tri:c2=tri[a{k}]")
        prev_v, prev_a = f"[v{k}]", f"[a{k}]"
    unido = tmp / "unido.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *entradas, "-filter_complex", ";".join(fv + fa),
                    "-map", prev_v, "-map", prev_a, "-c:v", "libx264", "-preset", "medium", "-crf", "18",
                    "-c:a", "aac", "-b:a", "192k", str(unido)], check=True)
    ass = tmp / "demo_movil.ass"
    escribir_ass(todas, inicios, datos, ass, total)
    srt_desde_ass(todas, inicios, SALIDA / "demo_movil.srt")
    # barra de progreso ocre abajo, subtítulos y volumen a -14 LUFS (como vidauto/render.py)
    vf = (f"drawbox=x=0:y={H - 6}:w=iw:h=6:color=0x0a1324:t=fill,"
          f"drawbox=x=0:y={H - 6}:w='iw*t/{total:.2f}':h=6:color=0xC8873A:t=fill,ass={ass.name}")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(unido), "-vf", vf,
                    "-af", "loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000",
                    "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-pix_fmt", "yuv420p", "-c:a", "aac",
                    "-b:a", "192k", "-movflags", "+faststart", "final.mp4"], check=True, cwd=tmp)
    final = SALIDA / "demo_movil.mp4"
    try:
        os.replace(tmp / "final.mp4", final)
    except PermissionError:                     # el video anterior está abierto en un reproductor
        final = SALIDA / "demo_movil_nuevo.mp4"
        os.replace(tmp / "final.mp4", final)
        print(f"AVISO: demo_movil.mp4 está abierto; se guardó como {final.name}")
    return final


def srt_desde_ass(todas, inicios, ruta, retardo=0.4):
    """Mismos cortes de frase que los subtítulos del video, en .srt para montar_pitch.py."""
    filas, n = [], 1
    for e, t0 in zip(todas, inicios):
        pal = e.get("palabras") or []
        texto, cur, grupo = e.get("texto", ""), 0, []
        for i, (w, a, b) in enumerate(pal):
            j = texto.find(w, cur)
            cur = j + len(w) if j >= 0 else cur
            sig = texto[cur:cur + 1] if j >= 0 else ""
            grupo.append((w + (sig if sig in ".,;:?!" else ""), a, b))
            if sig in ".?!" or (sig in ",:;" and len(grupo) >= 5) or len(grupo) >= 9 or i == len(pal) - 1:
                ini, fin = t0 + retardo + grupo[0][1], min(t0 + retardo + grupo[-1][2] + 0.25, t0 + e["dur"])
                filas.append(f"{n}\n{ts(ini)} --> {ts(fin)}\n{' '.join(x for x, _, _ in grupo)}\n")
                n, grupo = n + 1, []
    ruta.write_text("\n".join(filas), encoding="utf-8")


# --- Principal --------------------------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("-s", "--serie", default="", help="serie adb del celular, p. ej. 192.168.18.15:36043")
    ap.add_argument("--adb", default=str(Path(os.environ.get("LOCALAPPDATA", "")) / "Android/Sdk/platform-tools/adb.exe"))
    ap.add_argument("--api", default=API)
    ap.add_argument("--solo-montar", action="store_true")
    ap.add_argument("--escenas", default="", help="regrabar solo estas escenas (coma); las demás se reusan")
    o = ap.parse_args()
    for exe in ("ffmpeg", "ffprobe"):
        if not shutil.which(exe):
            raise SystemExit(f"Falta {exe} en el PATH")
    CLIPS.mkdir(parents=True, exist_ok=True)
    if not o.solo_montar and not o.serie:
        raise SystemExit("Indique la serie adb del celular con -s (o use --solo-montar)")
    guardado = CLIPS / "guion.json"
    if o.solo_montar and guardado.exists():     # el guion de la grabación: los valores que salen en los clips
        print("1/4 Guion guardado de la grabación...")
        g = json.loads(guardado.read_text(encoding="utf-8"))
        escenas = [dict(nombre=x["nombre"], titulo=x["titulo"], texto=x["texto"]) for x in g["escenas"]]
        datos = g.get("datos", {})
    else:
        print("1/4 Guion con los valores reales del servicio de alertas...")
        escenas, datos = guion(o.api)
        guardado.write_text(json.dumps(dict(escenas=escenas, datos=datos), ensure_ascii=False, indent=1),
                            encoding="utf-8")
    for e in escenas:
        print(f"   {e['nombre']}: {e['texto']}")
    print("2/4 Voz (edge-tts)...")
    voces(escenas)
    clips = {}
    regrabar = set(filter(None, o.escenas.split(","))) or set(ACCIONES)
    m = Movil(o.adb, o.serie)
    if not o.solo_montar:
        print("3/4 Grabando en el celular...")
        estado = m._cmd("get-state", text=True).stdout.strip()
        if estado != "device":
            raise SystemExit(f"El celular {o.serie} no está conectado ({estado or 'sin respuesta'})")
        zen_antes = m.sh("settings get global zen_mode").strip()
        m.sh("cmd notification set_dnd priority")
        m.sh("svc power stayon true")
        try:
            for e in escenas:
                n = e["nombre"]
                if n not in ACCIONES or n not in regrabar:
                    continue
                if n == "detalles":
                    a_detalles_previo(m)
                if n == "notificacion":
                    a_notificacion_previo(m)
                print(f"   grabando {n}...", flush=True)
                clips[n], _ = m.grabar(n, ACCIONES[n], e["voz"] + 1.0)
                m.sh("cmd statusbar collapse")
            volver_a_recuay(m)
        finally:
            m.sh("cmd statusbar collapse")
            if zen_antes in ("0", ""):
                m.sh("cmd notification set_dnd off")
    for n in ACCIONES:
        clips.setdefault(n, CLIPS / f"{n}.mp4")
    for e in escenas:
        c = clips.get(e["nombre"])
        largo = duracion(c) if c and c.exists() else 0.0
        # Si la acción tarda más que la voz, el clip se acelera (hasta 2.2x) para que la escena siga a la voz.
        util, objetivo = max(0.0, largo - INICIO_CLIP - 0.4), e["voz"] + 1.5
        if e["nombre"] in CORTES and largo:
            util = sum(min(b, largo) - a for a, b in CORTES[e["nombre"]] if a < largo)
        e["vel"] = min(max(util / objetivo, 1.0), 2.2) if util else 1.0
        e["dur"] = round(max(objetivo, util / e["vel"]), 2)
        if e["nombre"] == "cierre":
            e["dur"] = round(max(e["voz"] + 2.0, 7.0), 2)
    print("4/4 Montaje...")
    final = montar(escenas, {k: v for k, v in clips.items() if v.exists()}, datos)
    total = duracion(final)
    print(f"Listo: {final} ({total:.1f} s) y {final.with_suffix('.srt')}")
    if not 100 <= total <= 120:
        print(f"AVISO: dura {total:.1f} s (objetivo 100–120 s)")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
