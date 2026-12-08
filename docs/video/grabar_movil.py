"""Graba el demo de la APP ANDROID real (Sierra Clara) en un celular conectado por adb y arma el video del pitch.

Salida: docs/video/salida/demo_movil.mp4 (1920x1080, 30 fps, voz es-PE y subtítulos) y demo_movil.srt.

Uso (desde la raíz del repositorio; ffmpeg y ffprobe en el PATH; el celular desbloqueado y enchufado):
    uv run --no-project --with edge-tts --with pillow python docs/video/grabar_movil.py -s 192.168.18.15:36043
    (o:  python -m pip install edge-tts pillow  y  python docs/video/grabar_movil.py -s <serie>)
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


# --- Subtítulos animados, gancho y tarjeta final (estilo de vidauto: captions.py y recetas/recorrido.py) ---
BLANCO, AMARILLO, OSCURO = "&H00FFFFFF", "&H0000E5FF", "&H003D2114"   # ASS: &HAABBGGRR
OCRE_ASS = "&H003A87C8"
GANCHO = "¿HIELA ESTA NOCHE?"


def _ass_ts(t):
    cs = int(round(max(0.0, t) * 100))
    h, cs = divmod(cs, 360000)
    m, cs = divmod(cs, 6000)
    sg, cs = divmod(cs, 100)
    return f"{h}:{m:02d}:{sg:02d}.{cs:02d}"


def _palabras_con_puntuacion(e):
    """Palabras de edge-tts con su tiempo y la puntuación que las sigue en el texto (para cortar los grupos)."""
    pal = e["palabras"] or [(w, 0, e["voz"]) for w in e["texto"].split()]
    out, cur = [], 0
    for w, a, b in pal:
        i = e["texto"].find(w, cur)
        cur = i + len(w) if i >= 0 else cur
        sig = e["texto"][cur:cur + 1] if i >= 0 else ""
        out.append(dict(word=w + (sig if sig in ".,;:?!" else ""), start=a, end=b))
    return out


def escribir_ass(escenas, ruta, retardo=0.4, max_palabras=3):
    """Grupos de 2-3 palabras en mayúsculas con la palabra que se dice en amarillo y un pequeño rebote al entrar
    (como vidauto/captions.py), en el panel derecho para no tapar el celular; gancho fijo a la izquierda y
    tarjeta final con velo oscuro."""
    der_l = W // 2 + round(TEL_H * 1080 / 2340) // 2 + 50
    cab = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Main,Arial Black,60,{BLANCO},{BLANCO},&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,4,2,5,{der_l},50,0,1
Style: Hook,Arial Black,40,{BLANCO},{BLANCO},{OCRE_ASS},{OCRE_ASS},-1,0,0,0,100,100,0,0,3,14,0,7,110,60,120,1
Style: Cta,Arial Black,84,{BLANCO},{BLANCO},{OSCURO},&H64000000,-1,0,0,0,100,100,0,0,3,26,0,5,60,60,0,1
Style: CtaSub,Arial Black,44,{OSCURO},{OSCURO},{BLANCO},&H64000000,-1,0,0,0,100,100,0,0,3,18,0,5,60,60,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    ev, base = [], 0.0
    x_c, y_c = (der_l + W - 50) // 2, int(H * 0.55)
    inicio_cta = None
    for e in escenas:
        if e["nombre"] == "cierre":
            inicio_cta = base
            base += e["dur"]
            continue
        pal = [dict(w, start=w["start"] + base + retardo, end=w["end"] + base + retardo) for w in _palabras_con_puntuacion(e)]
        grupos, cur = [], []
        for w in pal:
            if cur and (len(cur) >= max_palabras or w["start"] - cur[-1]["end"] > 0.6):
                grupos.append(cur); cur = []
            cur.append(w)
            if re.search(r"[.?!,;:]$", w["word"]):
                grupos.append(cur); cur = []
        if cur:
            grupos.append(cur)
        for gi, g in enumerate(grupos):
            sig = grupos[gi + 1][0]["start"] if gi + 1 < len(grupos) else g[-1]["end"] + 0.4
            fin_g = sig if sig - g[-1]["end"] < 0.4 else g[-1]["end"] + 0.15
            textos = [re.sub(r"[{}\\]", "", w["word"]).rstrip(",.;:").upper() for w in g]
            for wi, w in enumerate(g):
                fin = g[wi + 1]["start"] if wi + 1 < len(g) else fin_g
                if fin <= w["start"]:
                    continue
                partes = [f"{{\\c{AMARILLO}}}{t}{{\\c{BLANCO}}}" if i == wi else t for i, t in enumerate(textos) if t]
                pop = "\\fscx108\\fscy108\\t(0,80,\\fscx100\\fscy100)" if wi == 0 else ""
                ev.append(f"Dialogue: 0,{_ass_ts(w['start'])},{_ass_ts(fin)},Main,,0,0,0,,"
                          f"{{\\pos({x_c},{y_c}){pop}}}{' '.join(partes)}")
        base += e["dur"]
    fin_total = base
    inicio_cta = fin_total if inicio_cta is None else inicio_cta
    ev.append(f"Dialogue: 2,{_ass_ts(0)},{_ass_ts(inicio_cta)},Hook,,0,0,0,,"
              f"{{\\fad(120,150)\\fscx60\\fscy60\\t(0,160,\\fscx108\\fscy108)\\t(160,260,\\fscx100\\fscy100)}}{GANCHO}")
    ev.append(f"Dialogue: 4,{_ass_ts(inicio_cta)},{_ass_ts(fin_total)},Cta,,0,0,0,,"
              f"{{\\pos({W // 2},{int(H * 0.52)})\\fad(200,0)}}SIERRA CLARA\\NALERTA DE HELADAS")
    ev.append(f"Dialogue: 5,{_ass_ts(inicio_cta + 0.3)},{_ass_ts(fin_total)},CtaSub,,0,0,0,,"
              f"{{\\pos({W // 2},{int(H * 0.80)})\\fad(200,0)}}Descárguela en {DESCARGA}")
    ruta.write_text(cab + "\n".join(ev) + "\n", encoding="utf-8-sig")


# --- Montaje ----------------------------------------------------------------------------------------------
def _fuente(negrita, tam):
    from PIL import ImageFont
    for f in (["segoeuib.ttf", "arialbd.ttf"] if negrita else ["segoeui.ttf", "arial.ttf"]):
        try:
            return ImageFont.truetype(f"C:/Windows/Fonts/{f}", tam)
        except OSError:
            pass
    return ImageFont.load_default()


def _rombos(d, y, alto, ancho):
    paso = alto * 2
    for x in range(0, ancho + paso, paso):
        d.polygon([(x, y + alto // 2), (x + alto // 2, y), (x + alto, y + alto // 2), (x + alto // 2, y + alto)], fill=OCRE)
        d.ellipse([x + alto + paso // 4 - 3, y + alto // 2 - 3, x + alto + paso // 4 + 3, y + alto // 2 + 3], fill=OCRE)


def _logo(d, x, y, s):
    d.polygon([(x, y + s), (x + s * 0.38, y + s * 0.35), (x + s * 0.55, y + s * 0.6), (x + s * 0.72, y + s * 0.2),
               (x + s * 1.15, y + s)], fill="#C9D3E6")
    d.polygon([(x + s * 0.95, y), (x + s * 1.0, y + s * 0.1), (x + s * 1.1, y + s * 0.15), (x + s * 1.0, y + s * 0.2),
               (x + s * 0.95, y + s * 0.3), (x + s * 0.9, y + s * 0.2), (x + s * 0.8, y + s * 0.15),
               (x + s * 0.9, y + s * 0.1)], fill=OCRE)


def lienzo(e, k, total, ruta, tel_w):
    """Fondo de la escena: marca, título de la escena a la izquierda y marco del celular al centro."""
    from PIL import Image, ImageDraw
    im = Image.new("RGB", (W, H), AZUL)
    d = ImageDraw.Draw(im)
    _rombos(d, 0, 18, W)
    _rombos(d, H - 18, 18, W)
    cx = W // 2
    x1, y1 = cx - tel_w // 2, (H - TEL_H) // 2 - 10
    d.rounded_rectangle([x1 - 16, y1 - 16, x1 + tel_w + 16, y1 + TEL_H + 16], radius=48, fill="#05080c",
                        outline="#3a4a6b", width=3)
    izq = 110
    _logo(d, izq, 300, 70)
    d.text((izq + 100, 300), "Sierra Clara", font=_fuente(True, 50), fill="#ffffff")
    d.text((izq + 100, 362), "Alerta de heladas", font=_fuente(False, 28), fill=CREMA)
    d.text((izq, 470), f"{k}/{total}", font=_fuente(False, 26), fill=OCRE)
    y = 508
    for linea in _partir(e["titulo"], 16):
        d.text((izq, y), linea, font=_fuente(True, 44), fill="#ffffff")
        y += 58
    d.text((izq, 880), "App Android real · Galaxy A55", font=_fuente(False, 26), fill=CREMA)
    im.save(ruta)                               # el panel derecho queda libre para los subtítulos (estilo vidauto)


def _partir(texto, n):
    out, linea = [], ""
    for w in texto.split():
        if len(linea) + len(w) + 1 > n and linea:
            out.append(linea); linea = w
        else:
            linea = f"{linea} {w}".strip()
    return out + [linea]


def tarjeta_cierre(ruta):
    from PIL import Image, ImageDraw
    im = Image.new("RGB", (W, H), AZUL)
    d = ImageDraw.Draw(im)
    _rombos(d, 0, 18, W)
    _rombos(d, H - 18, 18, W)
    _logo(d, W // 2 - 80, 170, 140)
    im.save(ruta)                               # los textos de la tarjeta final van en el .ass (estilo vidauto)


def segmento(e, clip, png, ruta, tel_w, retardo=0.4):
    dur = e["dur"]
    voz = ["-i", str(e["mp3"])]
    audio = f"[2:a]adelay={int(retardo * 1000)}|{int(retardo * 1000)},apad,atrim=0:{dur:.2f},aformat=sample_rates=48000:channel_layouts=stereo[a]"
    if clip is None:                             # tarjeta de cierre
        cmd = ["ffmpeg", "-y", "-loglevel", "error", "-loop", "1", "-t", f"{dur:.2f}", "-i", str(png),
               "-f", "lavfi", "-t", f"{dur:.2f}", "-i", "anullsrc=r=48000:cl=stereo", *voz,
               "-filter_complex", f"[0:v]fps={FPS},format=yuv420p,fade=t=in:st=0:d=0.4[v];{audio}"]
    else:
        tapas = [(0, 0, 1080, BARRA_ESTADO, "0x182241")] + tapas_de(e["nombre"])
        cajas = ",".join(f"drawbox=x={x}:y={y}:w={w}:h={h - y}:color={c}:t=fill" for x, y, w, h, c in tapas)
        tel = (f"[0:v]fps={FPS},trim=start={INICIO_CLIP},setpts=(PTS-STARTPTS)/{e.get('vel', 1.0):.3f},scale=1080:2340,{cajas},scale={tel_w}:{TEL_H}:flags=lanczos,"
               f"setsar=1,tpad=stop_mode=clone:stop_duration={dur:.2f},trim=0:{dur:.2f}[tel]")
        cmd = ["ffmpeg", "-y", "-loglevel", "error", "-i", str(clip), "-loop", "1", "-t", f"{dur:.2f}", "-i", str(png),
               *voz, "-filter_complex",
               f"{tel};[1:v][tel]overlay=x=(W-w)/2:y=(H-h)/2-10:shortest=1,fps={FPS},format=yuv420p[v];{audio}"]
    cmd += ["-map", "[v]", "-map", "[a]", "-t", f"{dur:.2f}", "-c:v", "libx264", "-preset", "medium", "-crf", "19",
            "-r", str(FPS), "-c:a", "aac", "-b:a", "160k", "-ar", "48000", str(ruta)]
    subprocess.run(cmd, check=True)


def montar(escenas, clips):
    tel_w = round(TEL_H * 1080 / 2340)
    tmp = CLIPS / "seg"
    tmp.mkdir(exist_ok=True)
    partes = []
    for k, e in enumerate(escenas, 1):
        png = tmp / f"fondo_{e['nombre']}.png"
        if e["nombre"] == "cierre":
            tarjeta_cierre(png)
        else:
            lienzo(e, k, len(escenas) - 1, png, tel_w)
        seg = tmp / f"{k:02d}_{e['nombre']}.mp4"
        segmento(e, clips.get(e["nombre"]), png, seg, tel_w)
        partes.append(seg)
    lista = tmp / "lista.txt"
    lista.write_text("\n".join(f"file '{p.as_posix()}'" for p in partes), encoding="utf-8")
    unido = tmp / "unido.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lista), "-c", "copy",
                    str(unido)], check=True)
    escribir_srt(escenas, SALIDA / "demo_movil.srt")            # para montar_pitch.py
    ass = tmp / "demo_movil.ass"
    escribir_ass(escenas, ass)
    final = SALIDA / "demo_movil.mp4"
    # Como vidauto (render.py): subtítulos .ass quemados y volumen normalizado a -14 LUFS.
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(unido), "-vf", f"ass={ass.name}",
                    "-af", "loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000",
                    "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-pix_fmt", "yuv420p", "-c:a", "aac",
                    "-b:a", "192k", "-movflags", "+faststart", "final.mp4"], check=True, cwd=tmp)
    os.replace(tmp / "final.mp4", final)
    return final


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
        escenas = [dict(nombre=x["nombre"], titulo=x["titulo"], texto=x["texto"])
                   for x in json.loads(guardado.read_text(encoding="utf-8"))["escenas"]]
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
        e["vel"] = min(max(util / objetivo, 1.0), 2.2) if util else 1.0
        e["dur"] = round(max(objetivo, util / e["vel"]), 2)
        if e["nombre"] == "cierre":
            e["dur"] = round(e["voz"] + 2.0, 2)
    print("4/4 Montaje...")
    final = montar(escenas, {k: v for k, v in clips.items() if v.exists()})
    total = duracion(final)
    print(f"Listo: {final} ({total:.1f} s) y {final.with_suffix('.srt')}")
    if not 100 <= total <= 120:
        print(f"AVISO: dura {total:.1f} s (objetivo 100–120 s)")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
