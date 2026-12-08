"""Graba un video de la demo de la app (16:9, 1920x1080, la app en un marco de celular al centro).

Sigue docs/demo.md (caso del 20/07/2026) con la narración de docs/video/guion.md. Escribe en
docs/video/salida/ (git la ignora):
  - demo_con_voz.mp4   voz sintética es-PE (edge-tts) y subtítulos
  - demo_sin_voz.mp4   mismo video sin voz ni subtítulos, para narrar encima
  - voz.wav, subtitulos.srt y escenas.json (tiempos de cada escena)

Requisitos (solo para preparar el video; no están en requirements.txt):
    python -m pip install playwright edge-tts pillow     # y ffmpeg en el PATH; usa Microsoft Edge instalado
Uso, desde la raíz del repositorio:
    python docs/video/grabar_demo.py --python-app .venv\\Scripts\\python.exe

Levanta la app con la red bloqueada (proxy a un puerto cerrado), así que no consulta Open-Meteo: la noche de
demostración sale de app/cache/ si existe o de app/demo_offline/. La voz se genera con el servicio en línea de
edge-tts (envía el texto de la narración). Ideas de la receta «recorrido» de vidauto, reescritas aquí; la imagen se captura por CDP (Page.startScreencast).
"""
import argparse
import asyncio
import base64
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.request
import wave
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
SALIDA = Path(__file__).resolve().parent / "salida"
VIEW_W, VIEW_H, DPR = 390, 844, 2
W, H = 1920, 1080
PANTALLA_H = 940                               # alto de la pantalla del celular en el lienzo
PANTALLA_W = round(PANTALLA_H * VIEW_W / VIEW_H)
VOZ, VELOCIDAD = "es-PE-AlexNeural", "+4%"
BOTON = '[data-testid="stButtonGroup"] button'

# Narración: tramo «3. Demo en el celular» de docs/video/guion.md (versión Sierra Clara, ≤ 2 min).
ESCENAS = [
    ("inicio", "Esta es Sierra Clara: alerta de heladas con el modelo Apu3k de 3 kilómetros. Usamos una noche pasada "
               "del invierno de 2026, con tres lugares de ejemplo cerca de estaciones del SENAMHI."),
    ("decision", "Arriba, la respuesta: «Sí, proteger: 2 de 3». En la zona alta, proteger de 2 a 8 de la mañana. "
                 "Mínima esperada: menos 0.9 grados, probable entre menos 3.9 y 2.1."),
    ("porque", "¿Por qué? Aquí el modelo suele salir 2.7 grados más cálido, y se corrigió con la estación de Pachacoto, "
               "a 7 kilómetros. Aire calmado y casi saturado: probable helada blanca."),
    ("valle", "El valle no necesita protección: mínima esperada 6.4 grados. Con el pronóstico global habría que "
              "protegerlo también, y en Anta no hubo ninguna helada en 122 noches de invierno."),
    ("comparar", "En Comparar, una autoridad elige dos pueblos y una hora. Ve la temperatura, el viento en kilómetros "
                 "por hora y la humedad de cada celda de 3 kilómetros, y la diferencia entre ambos, lista para compartir."),
    ("whatsapp", "El mensaje queda listo para WhatsApp, y con «Escuchar resumen» el celular lo lee en voz alta, con el "
                 "mismo texto."),
    ("mapa", "En el mapa, la línea encierra la zona con una estación cerca. Más lejos, la corrección no funciona, y la "
             "app lo dice."),
    ("avisos", "Y en Avisos, un enlace directo a los avisos oficiales del SENAMHI: ante un aviso oficial, manda el aviso."),
]

TOQUE_JS = """(el) => {
  const r = el.getBoundingClientRect(), d = document.createElement('div');
  d.style.cssText = `position:fixed;left:${r.left + r.width / 2 - 22}px;top:${r.top + r.height / 2 - 22}px;width:44px;` +
    'height:44px;border-radius:50%;background:rgba(31,95,168,.35);border:2px solid rgba(31,95,168,.8);' +
    'z-index:99999;pointer-events:none;transition:transform .45s ease-out,opacity .45s ease-out';
  document.body.appendChild(d);
  requestAnimationFrame(() => { d.style.transform = 'scale(1.6)'; d.style.opacity = '0'; });
  setTimeout(() => d.remove(), 600);
}"""


# --- Voz ------------------------------------------------------------------------------------------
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


def voces(tmp):
    out = []
    for k, (nombre, texto) in enumerate(ESCENAS):
        mp3 = tmp / f"voz_{k}_{nombre}.mp3"
        palabras = asyncio.run(_tts(texto, mp3))
        dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                                    str(mp3)], capture_output=True, text=True, check=True).stdout)
        out.append(dict(nombre=nombre, texto=texto, mp3=mp3, duracion=dur, palabras=palabras))
        print(f"   voz {nombre}: {dur:.1f} s")
    return out


# --- App ------------------------------------------------------------------------------------------
def levantar_app(python_app, puerto):
    env = {**os.environ, "HTTPS_PROXY": "http://127.0.0.1:9", "HTTP_PROXY": "http://127.0.0.1:9",
           "PYTHONUTF8": "1", "NO_PROXY": "127.0.0.1,localhost"}
    p = subprocess.Popen([python_app, "-m", "streamlit", "run", str(RAIZ / "app" / "streamlit_app.py"),
                          "--server.headless=true", "--server.address=127.0.0.1", f"--server.port={puerto}"],
                         cwd=RAIZ, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(90):
        try:
            if urllib.request.urlopen(f"http://127.0.0.1:{puerto}/_stcore/health", timeout=2).read() == b"ok":
                return p
        except Exception:
            time.sleep(1)
    p.kill()
    raise SystemExit("La app no arrancó")


def preparar_caso(pg, url, caso):
    pg.goto(url)
    pg.get_by_role("tab", name="Decisión").wait_for(timeout=180000)
    pg.locator(BOTON, has_text="Fecha pasada").click()
    pg.get_by_text("Casos de demostración").wait_for(timeout=180000)
    pg.wait_for_timeout(1500)


def ir_a(pg, loc):
    loc.evaluate("e => e.scrollIntoView({behavior: 'smooth', block: 'start'})")


def tocar(pg, loc):
    loc.evaluate(TOQUE_JS)
    pg.wait_for_timeout(250)
    loc.click()


def grabar(url, caso, canal, escenas, tmp):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch(channel=canal, headless=True) if canal else p.chromium.launch(headless=True)
        opciones = dict(viewport={"width": VIEW_W, "height": VIEW_H}, device_scale_factor=DPR, is_mobile=True,
                        has_touch=True, locale="es-PE", color_scheme="light")
        # Calentamiento: el modelo calcula la noche y Streamlit la guarda en caché, para que la grabación no espere.
        pg = b.new_page(**opciones)
        preparar_caso(pg, url, caso)
        pg.locator(BOTON, has_text=caso).click()
        pg.get_by_text("Compartir por WhatsApp").wait_for(timeout=180000)
        pg.wait_for_timeout(3000)
        pg.close()

        ctx = b.new_context(**opciones)
        pg = ctx.new_page()
        # Captura por CDP (Page.startScreencast): cuadros en resolución real (DPR 2) con su hora de pintado.
        cdp = ctx.new_cdp_session(pg)
        cuadros = []

        def al_cuadro(ev):
            cuadros.append((ev["metadata"]["timestamp"], base64.b64decode(ev["data"])))
            cdp.send("Page.screencastFrameAck", {"sessionId": ev["sessionId"]})

        cdp.on("Page.screencastFrame", al_cuadro)
        cdp.send("Page.startScreencast", {"format": "jpeg", "quality": 88,
                                          "maxWidth": VIEW_W * DPR, "maxHeight": VIEW_H * DPR})
        t0 = time.time()
        preparar_caso(pg, url, caso)
        marcas = {}

        def escena(nombre):
            marcas[nombre] = time.time() - t0
            return next(e for e in escenas if e["nombre"] == nombre)

        def hablar(e, extra=0.0):
            fin = marcas[e["nombre"]] + 0.4 + e["duracion"] + 0.7 + extra
            pg.wait_for_timeout(max(0, (fin - (time.time() - t0)) * 1000))

        e = escena("inicio")
        pg.wait_for_timeout(4500)
        tocar(pg, pg.locator(BOTON, has_text=caso))
        pg.get_by_text("Caso de demostración").first.wait_for(timeout=60000)
        hablar(e)

        e = escena("decision")
        ir_a(pg, pg.get_by_text("Sí, proteger").first)
        hablar(e)

        e = escena("porque")
        tocar(pg, pg.get_by_text("Por qué y hora por hora").first)
        pg.wait_for_timeout(700)
        ir_a(pg, pg.get_by_text("Por qué y hora por hora").first)
        hablar(e)

        e = escena("valle")
        pg.get_by_text("Por qué y hora por hora").first.click()
        pg.wait_for_timeout(400)
        tocar(pg, pg.get_by_text("GFS grueso y modelo de 3 km").first)
        pg.wait_for_timeout(700)
        ir_a(pg, pg.get_by_text("EJEMPLO C (valle)").first)
        pg.wait_for_timeout(max(0, (e["duracion"] * 0.45) * 1000))
        ir_a(pg, pg.get_by_text("GFS grueso y modelo de 3 km").first)
        hablar(e)

        e = escena("comparar")
        pg.get_by_text("GFS grueso y modelo de 3 km").first.click()
        ir_a(pg, pg.get_by_role("tab", name="Comparar"))
        pg.wait_for_timeout(600)
        tocar(pg, pg.get_by_role("tab", name="Comparar"))
        pg.get_by_text("Segundo lugar").wait_for(timeout=60000)
        pg.wait_for_timeout(1200)
        tocar(pg, pg.locator('[data-testid="stSelectbox"]').nth(1))
        pg.wait_for_timeout(700)
        tocar(pg, pg.get_by_role("option", name="EJEMPLO C (valle)"))
        pg.get_by_text("Diferencia estimada").first.wait_for(timeout=60000)
        pg.wait_for_timeout(max(0, e["duracion"] * 0.4 * 1000))
        ir_a(pg, pg.get_by_text("Diferencia estimada").first)
        hablar(e)

        e = escena("whatsapp")
        tocar(pg, pg.get_by_role("tab", name="Decisión"))
        pg.wait_for_timeout(1200)
        tocar(pg, pg.get_by_text("Compartir por WhatsApp").first)
        pg.wait_for_timeout(800)
        ir_a(pg, pg.get_by_text("Compartir por WhatsApp").first)
        pg.wait_for_timeout(max(0, e["duracion"] * 0.5 * 1000))
        tocar(pg, pg.frame_locator("iframe").last.locator("button"))
        hablar(e)

        e = escena("mapa")
        pg.get_by_text("Compartir por WhatsApp").first.click()
        ir_a(pg, pg.get_by_role("tab", name="Mapa"))
        pg.wait_for_timeout(600)
        tocar(pg, pg.get_by_role("tab", name="Mapa"))
        pg.wait_for_timeout(2500)
        ir_a(pg, pg.locator(".vega-embed").last)
        hablar(e)

        e = escena("avisos")
        pg.get_by_role("tab", name="Avisos").evaluate(
            "e => e.scrollIntoView({behavior: 'smooth', block: 'center', inline: 'center'})")
        pg.wait_for_timeout(900)
        av = pg.get_by_role("tab", name="Avisos")
        av.evaluate(TOQUE_JS)
        pg.wait_for_timeout(250)
        av.click(force=True)          # la barra del gráfico del mapa tapa la pestaña para Playwright
        pg.wait_for_timeout(800)
        if av.get_attribute("aria-selected") != "true":
            pg.get_by_role("tab", name="Mapa").focus()
            pg.keyboard.press("ArrowRight")
        pg.get_by_text("Avisos meteorológicos de SENAMHI").wait_for(timeout=60000)
        hablar(e, extra=1.0)
        fin = time.time() - t0
        cdp.send("Page.stopScreencast")
        ctx.close()
        b.close()
    return [(ts - t0, jpg) for ts, jpg in cuadros], marcas, fin


def cuadros_a_video(cuadros, inicio, fin, tmp):
    """Cuadros con su hora → video de 30 fps que empieza en `inicio` (concat de ffmpeg con duraciones)."""
    previos = [c for c in cuadros if c[0] <= inicio]
    usar = ([(inicio, previos[-1][1])] if previos else []) + [c for c in cuadros if inicio < c[0] < fin]
    carpeta = tmp / "cuadros"
    carpeta.mkdir(exist_ok=True)
    lineas = []
    for k, (ts, jpg) in enumerate(usar):
        f = carpeta / f"{k:06d}.jpg"
        f.write_bytes(jpg)
        dur = (usar[k + 1][0] if k + 1 < len(usar) else fin) - ts
        lineas += [f"file '{f.as_posix()}'", f"duration {max(dur, 0.001):.4f}"]
    lineas.append(f"file '{(carpeta / f'{len(usar) - 1:06d}.jpg').as_posix()}'")
    lista = tmp / "cuadros.txt"
    lista.write_text("\n".join(lineas), encoding="utf-8")
    salida = tmp / "app.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lista),
                    "-vf", "fps=30,format=yuv420p", "-c:v", "libx264", "-crf", "16", "-preset", "fast", str(salida)],
                   check=True)
    print(f"   {len(usar)} cuadros capturados")
    return salida


# --- Montaje ----------------------------------------------------------------------------------------
def fondo(ruta):
    from PIL import Image, ImageDraw, ImageFont
    im = Image.new("RGB", (W, H), "#0f1720")
    d = ImageDraw.Draw(im)
    cx, cy = W // 2, H // 2
    borde = 18
    d.rounded_rectangle([cx - PANTALLA_W // 2 - borde, cy - PANTALLA_H // 2 - borde,
                         cx + PANTALLA_W // 2 + borde, cy + PANTALLA_H // 2 + borde], radius=56, fill="#05080c",
                        outline="#2a3644", width=3)
    try:
        f1 = ImageFont.truetype("C:/Windows/Fonts/segoeuib.ttf", 46)
        f2 = ImageFont.truetype("C:/Windows/Fonts/segoeui.ttf", 28)
    except OSError:
        f1 = f2 = ImageFont.load_default()
    izq = 120
    d.text((izq, 380), "Sierra Clara", font=f1, fill="#ffffff")
    d.text((izq, 450), "Alerta de heladas a 3 km", font=f2, fill="#c9d5e1")
    d.text((izq, 500), "Modelo Apu3k", font=f2, fill="#c9d5e1")
    der = cx + PANTALLA_W // 2 + 110
    for k, linea in enumerate(["Caso de demostración", "Noche del 20/07/2026", "Lugares de ejemplo,", "no son lugares reales"]):
        d.text((der, 400 + 44 * k), linea, font=f2, fill="#c9d5e1" if k else "#ffffff")
    im.save(ruta)


def srt(escenas, marcas, inicio, ruta):
    def ts(x):
        x = max(0.0, x)
        return f"{int(x // 3600):02d}:{int(x % 3600 // 60):02d}:{int(x % 60):02d},{int(x * 1000 % 1000):03d}"
    filas, n = [], 1
    for e in escenas:
        base = marcas[e["nombre"]] + 0.4 - inicio
        pal = e["palabras"] or [(w, 0, e["duracion"]) for w in e["texto"].split()]
        for i in range(0, len(pal), 7):
            g = pal[i:i + 7]
            filas.append(f"{n}\n{ts(base + g[0][1])} --> {ts(base + g[-1][2] + 0.15)}\n{' '.join(w for w, _, _ in g)}\n")
            n += 1
    ruta.write_text("\n".join(filas), encoding="utf-8")


def mezclar_voz(escenas, marcas, inicio, dur, ruta):
    entradas, filtros = [], []
    for k, e in enumerate(escenas):
        entradas += ["-i", str(e["mp3"])]
        ms = int((marcas[e["nombre"]] + 0.4 - inicio) * 1000)
        filtros.append(f"[{k}:a]adelay={ms}|{ms}[a{k}]")
    filtros.append("".join(f"[a{k}]" for k in range(len(escenas))) +
                   f"amix=inputs={len(escenas)}:normalize=0,apad=whole_dur={dur:.2f},atrim=0:{dur:.2f}[v]")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *entradas, "-filter_complex", ";".join(filtros),
                    "-map", "[v]", "-ar", "48000", "-ac", "2", str(ruta)], check=True)


def montar(video, png, inicio, dur, salida, voz=None, subs=None):
    pos = f"x=(W-w)/2:y=(H-h)/2"
    vf = (f"[0:v]trim=start={inicio:.2f}:duration={dur:.2f},setpts=PTS-STARTPTS,fps=30,"
          f"scale={PANTALLA_W}:{PANTALLA_H}:flags=lanczos,setsar=1[app];[1:v][app]overlay={pos}")
    if subs:
        esc = str(subs).replace("\\", "/").replace(":", "\\:")
        vf += (f",subtitles='{esc}':force_style='FontName=Segoe UI,FontSize=13,PrimaryColour=&H00FFFFFF,"
               f"OutlineColour=&H00000000,BorderStyle=3,Outline=1,Shadow=0,MarginV=24,Alignment=2'")
    vf += "[v]"
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-i", str(video), "-loop", "1", "-i", str(png)]
    if voz:
        cmd += ["-i", str(voz)]
    cmd += ["-filter_complex", vf, "-map", "[v]"]
    cmd += ["-map", "2:a", "-c:a", "aac", "-b:a", "160k"] if voz else ["-an"]
    cmd += ["-t", f"{dur:.2f}", "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
            "-movflags", "+faststart", str(salida)]
    subprocess.run(cmd, check=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--python-app", default=str(RAIZ / ".venv" / "Scripts" / "python.exe"),
                    help="Python del entorno de la app (con streamlit y torch)")
    ap.add_argument("--puerto", type=int, default=8790)
    ap.add_argument("--caso", default="lun 20/07")
    ap.add_argument("--canal", default="msedge", help="msedge, chrome o vacío para el Chromium de Playwright")
    a = ap.parse_args()
    if not shutil.which("ffmpeg"):
        raise SystemExit("Falta ffmpeg en el PATH")
    SALIDA.mkdir(exist_ok=True)
    tmp = SALIDA / "tmp"
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir()
    print("1/4 Voz (edge-tts)...")
    escenas = voces(tmp)
    print("2/4 Levantando la app sin red...")
    app = levantar_app(a.python_app, a.puerto)
    try:
        print("3/4 Grabando la app en vista de celular (tiempo real)...")
        cuadros, marcas, fin = grabar(f"http://127.0.0.1:{a.puerto}/", a.caso, a.canal or None, escenas, tmp)
    finally:
        app.terminate()
    inicio = max(0.0, marcas["inicio"] - 0.3)
    dur = fin - inicio
    print("4/4 Montaje 16:9...")
    png, voz, subs = tmp / "fondo.png", SALIDA / "voz.wav", SALIDA / "subtitulos.srt"
    fondo(png)
    video = cuadros_a_video(cuadros, inicio, fin, tmp)
    mezclar_voz(escenas, marcas, inicio, dur, voz)
    srt(escenas, marcas, inicio, subs)
    shutil.copy(subs, tmp / "subs.srt")
    montar(video, png, 0.0, dur, SALIDA / "demo_con_voz.mp4", voz=voz, subs=tmp / "subs.srt")
    montar(video, png, 0.0, dur, SALIDA / "demo_sin_voz.mp4")
    (SALIDA / "escenas.json").write_text(json.dumps(
        {"duracion_s": round(dur, 2), "voz": VOZ, "escenas": [
            {"nombre": e["nombre"], "inicio_s": round(marcas[e["nombre"]] - inicio, 2),
             "voz_s": round(e["duracion"], 2), "texto": e["texto"]} for e in escenas]},
        ensure_ascii=False, indent=2), encoding="utf-8")
    shutil.rmtree(tmp, ignore_errors=True)
    print(f"Listo: {SALIDA} ({dur:.1f} s)")


if __name__ == "__main__":
    sys.exit(main())
