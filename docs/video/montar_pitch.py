"""Monta el pitch final (≤ 5 min) con los tramos grabados por el equipo y el video de la demo.

Orden: carátula (3 s) · tramo1 problema · tramo2 propuesta Sierra Clara · demo de la app Android (--demo-web: la web) · tramo3 modelo (con la figura
GFS 27 km → 3 km intercalada) · tramo4 validación (con la tabla de boletines intercalada) · tramo5 cierre · lámina final
(4 s, repositorio e integrantes).

Todo se normaliza a 1920×1080, 30 fps, H.264 y AAC 48 kHz estéreo con loudnorm (−16 LUFS). Si falta un tramo, se salta
con un aviso. Si el total pasa de --tope (4:55), se recorta el final de la demo. Con faster-whisper instalado, escribe
además pitch_final.srt (tramos transcritos en local y la demo con sus propios subtítulos).

Requisitos: ffmpeg y ffprobe en el PATH, y  pip install pillow  (opcional:  pip install faster-whisper).
Uso, desde la raíz del repositorio:
    python docs/video/montar_pitch.py
    python docs/video/montar_pitch.py --tramos C:/ruta/a/los/clips --sin-srt
    python docs/video/montar_pitch.py --prueba          # placeholders de color con tono, para probar el montaje
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parents[1]
SALIDA = AQUI / "salida"
LAMINAS = AQUI / "laminas"
FIGURAS = RAIZ / "docs" / "figuras"
TRAMOS_POR_DEFECTO = RAIZ.parent / "Apu3k-coordinacion" / "video"
W, H, FPS, AR = 1920, 1080, 30, 48000
FUNDIDO = 0.3
BANDA, PIP_W, PIP_H, MARGEN = 120, W // 4, H // 4, 36     # la lámina deja libre la columna del recuadro

TITULO = "Sierra Clara"
SUBTITULO = "alerta de heladas — Equipo Apu3k"
EVENTO = "Hackathon IA PUCP 2026"
REPO = "https://github.com/SamuA123/Apu3k"
INTEGRANTES = "Samuel Araujo · Ariana G · Giselle Swayne · Hanna Marca"
SCORE = "0.49324"          # Kaggle, leaderboard público de gfs_global_s01234 (README); cambiar con --score

# (nombre del archivo, lámina intercalada o None)
TRAMOS = [("tramo1", None), ("tramo2", None), ("demo", None), ("tramo3", "lamina_modelo.png"),
          ("tramo4", "lamina_boletines.png"), ("tramo5", None)]


def run(cmd):
    subprocess.run(cmd, check=True)


def ffprobe(ruta):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration:stream=codec_type", "-of", "json",
                          str(ruta)], capture_output=True, text=True, check=True).stdout
    d = json.loads(out)
    return float(d["format"]["duration"]), any(s["codec_type"] == "audio" for s in d.get("streams", []))


# --- Láminas ------------------------------------------------------------------------------------------
def _fuentes():
    from PIL import ImageFont
    try:
        b = "C:/Windows/Fonts/segoeuib.ttf"
        r = "C:/Windows/Fonts/segoeui.ttf"
        return lambda n: ImageFont.truetype(b, n), lambda n: ImageFont.truetype(r, n)
    except OSError:
        return (lambda n: ImageFont.load_default(n),) * 2


def _centrado(d, y, texto, fuente, color):
    x0, _, x1, _ = d.textbbox((0, 0), texto, font=fuente)
    d.text(((W - (x1 - x0)) // 2, y), texto, font=fuente, fill=color)


def laminas(score):
    from PIL import Image, ImageDraw
    negrita, normal = _fuentes()
    LAMINAS.mkdir(exist_ok=True)
    fondo, claro, tenue, acento = "#0f1720", "#ffffff", "#c9d5e1", "#7fb3e6"

    im = Image.new("RGB", (W, H), fondo)
    d = ImageDraw.Draw(im)
    _centrado(d, 380, TITULO, negrita(120), claro)
    _centrado(d, 540, SUBTITULO, normal(52), tenue)
    d.line([(W // 2 - 160, 640), (W // 2 + 160, 640)], fill=acento, width=4)
    _centrado(d, 680, EVENTO, normal(40), tenue)
    im.save(LAMINAS / "caratula.png")

    im = Image.new("RGB", (W, H), fondo)
    d = ImageDraw.Draw(im)
    _centrado(d, 300, TITULO, negrita(96), claro)
    _centrado(d, 440, "Código, modelo y validación", normal(40), tenue)
    _centrado(d, 500, REPO, negrita(52), acento)
    _centrado(d, 650, "Equipo Apu3k", negrita(44), claro)
    _centrado(d, 720, INTEGRANTES, normal(40), tenue)
    _centrado(d, 860, EVENTO, normal(32), tenue)
    im.save(LAMINAS / "cierre.png")

    def con_banda(fig, texto, ruta):
        im = Image.new("RGB", (W, H), "#ffffff")
        f = Image.open(fig).convert("RGB")
        ancho_util, alto_util = W - PIP_W - 2 * MARGEN, H - BANDA
        k = min(ancho_util / f.width, alto_util / f.height)
        f = f.resize((round(f.width * k), round(f.height * k)), Image.LANCZOS)
        im.paste(f, (MARGEN // 2 + (ancho_util - f.width) // 2, (alto_util - f.height) // 2))
        d = ImageDraw.Draw(im)
        d.rectangle([0, H - BANDA, W, H], fill=fondo)
        _centrado(d, H - BANDA + 25, texto, negrita(46), claro)
        im.save(ruta)

    con_banda(FIGURAS / "1_27km_vs_3km.png", f"GFS de 27 km → modelo Apu3k de 3 km · Kaggle público {score}",
              LAMINAS / "lamina_modelo.png")
    con_banda(FIGURAS / "5_boletines_nuevos.png", "Prueba con boletines SENAMHI que el modelo no vio",
              LAMINAS / "lamina_boletines.png")


# --- Normalización -------------------------------------------------------------------------------------
ESCALA = (f"scale={W}:{H}:force_original_aspect_ratio=decrease,pad={W}:{H}:(ow-iw)/2:(oh-ih)/2:color=black,"
          f"setsar=1,fps={FPS}")
CODIF = ["-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p", "-r", str(FPS),
         "-c:a", "aac", "-b:a", "192k", "-ar", str(AR), "-ac", "2", "-movflags", "+faststart"]


def _fundidos(dur):
    fin = max(0.0, dur - FUNDIDO)
    return (f"fade=t=in:st=0:d={FUNDIDO},fade=t=out:st={fin:.3f}:d={FUNDIDO}",
            f"afade=t=in:st=0:d={FUNDIDO},afade=t=out:st={fin:.3f}:d={FUNDIDO}")


def segmento_imagen(png, dur, salida):
    v, a = _fundidos(dur)
    run(["ffmpeg", "-y", "-loglevel", "error", "-loop", "1", "-t", f"{dur}", "-i", str(png),
         "-f", "lavfi", "-t", f"{dur}", "-i", f"anullsrc=r={AR}:cl=stereo",
         "-filter_complex", f"[0:v]{ESCALA},format=yuv420p,{v}[v];[1:a]{a}[a]", "-map", "[v]", "-map", "[a]",
         *CODIF, "-t", f"{dur}", str(salida)])


def segmento_video(ruta, salida, recorte=None, lamina=None, ventana=(0.2, 0.8)):
    """Normaliza un clip. `lamina`: imagen a pantalla completa entre las fracciones `ventana` de la duración, con la
    persona en un recuadro (picture-in-picture) a la derecha, sobre la banda; el audio sigue sin cortes."""
    dur, con_audio = ffprobe(ruta)
    dur = min(dur, recorte) if recorte else dur
    v, a = _fundidos(dur)
    entradas = ["-i", str(ruta)]
    if not con_audio:
        entradas += ["-f", "lavfi", "-t", f"{dur}", "-i", f"anullsrc=r={AR}:cl=stereo"]
    audio_in = "[0:a]" if con_audio else "[1:a]"
    grafo = f"[0:v]{ESCALA},split=2[base][pip0];"
    if lamina:
        li = 1 if con_audio else 2
        entradas += ["-loop", "1", "-i", str(lamina)]
        t0, t1 = dur * ventana[0], dur * ventana[1]
        en = f"enable='between(t,{t0:.2f},{t1:.2f})'"
        pw, ph, m = PIP_W, PIP_H, MARGEN
        grafo += (f"[{li}:v]{ESCALA}[lam];[pip0]scale={pw}:{ph}[pip];"
                  f"[base][lam]overlay=0:0:{en}:shortest=1[c1];"
                  f"[c1][pip]overlay={W - pw - m}:{H - BANDA - ph - m}:{en}[c2];[c2]format=yuv420p,{v}[v];")
    else:
        grafo += f"[pip0]nullsink;[base]format=yuv420p,{v}[v];"
    grafo += f"{audio_in}aresample={AR},loudnorm=I=-16:TP=-1.5:LRA=11,aresample={AR},{a}[a]"
    run(["ffmpeg", "-y", "-loglevel", "error", *entradas, "-filter_complex", grafo, "-map", "[v]", "-map", "[a]",
         *CODIF, "-t", f"{dur:.3f}", str(salida)])
    return dur


# --- Subtítulos ----------------------------------------------------------------------------------------
def _ts(x):
    x = max(0.0, x)
    return f"{int(x // 3600):02d}:{int(x % 3600 // 60):02d}:{int(x % 60):02d},{int(round(x * 1000)) % 1000:03d}"


def _leer_srt(ruta):
    def seg(t):
        h, m, s = t.replace(",", ".").split(":")
        return int(h) * 3600 + int(m) * 60 + float(s)
    out = []
    for bloque in re.split(r"\n\s*\n", ruta.read_text(encoding="utf-8").strip()):
        lineas = bloque.splitlines()
        if len(lineas) >= 3 and "-->" in lineas[1]:
            a, b = (x.strip() for x in lineas[1].split("-->"))
            out.append((seg(a), seg(b), " ".join(lineas[2:])))
    return out


GLOSARIO = ("Equipo Apu3k. Sierra Clara. SENAMHI. Pachacoto, Recuay, Cátac, Huaraz, Cordillera Blanca, Áncash. "
            "GFS, Kaggle, U-Net, Open-Meteo. Chacra, habas, quechua, helada.")
CORRECCIONES = [(r"\bA?P[OU]\s*3\s*K\b|\bAbu\s*Tresk[áa]\b|\bA\s*Potrezca\b", "Apu3k"),
                (r"\bSenami\b|\bcename\b", "SENAMHI"), (r"\bRekwai\b|\brecuay\b", "Recuay"),
                (r"\bCorillera\b", "Cordillera"), (r"\bAncash\b", "Áncash"), (r"\bes ?CORT\b|\bescort\b", "score"),
                (r"\bGFSS\b", "GFS"), (r"\bDiscord\b", "score"), (r"\bescultivo\b", "cultivo"),
                (r"\bnoche bailar\b", "noche va a helar"), (r"\bOpenMeteo\b", "Open-Meteo"), (r"\bjacat[óo]n\b", "hackathon")]


def transcribir(ruta, modelo):
    from faster_whisper import WhisperModel
    m = WhisperModel(modelo, device="cpu", compute_type="int8")
    # Sin filtro de voz: con audio de celular el VAD descartaba frases enteras. El glosario corrige nombres propios.
    segs, _ = m.transcribe(str(ruta), language="es", vad_filter=False, condition_on_previous_text=False,
                           initial_prompt=GLOSARIO)
    out = []
    for s in segs:
        t = s.text.strip()
        for mal, bien in CORRECCIONES:
            t = re.sub(mal, bien, t, flags=re.I)
        if t:
            out.append((s.start, s.end, t))
    return out


# --- Placeholders de prueba ----------------------------------------------------------------------------
def placeholders(carpeta):
    """Clips de color con un tono (sin voces) para ensayar el montaje; tramo3 sin audio para probar ese caso."""
    carpeta.mkdir(parents=True, exist_ok=True)
    datos = [("tramo1", 40, "0x7a3b3b", 330), ("tramo2", 35, "0x3b7a4a", 392), ("tramo3", 45, "0x3b4f7a", None),
             ("tramo4", 40, "0x6a3b7a", 494), ("tramo5", 30, "0x7a6a3b", 523)]
    for nombre, dur, color, tono in datos:
        txt = f"drawtext=text='{nombre} (prueba)':fontcolor=white:fontsize=72:x=(w-tw)/2:y=(h-th)/2:" \
              "fontfile='C\\:/Windows/Fonts/segoeui.ttf'"
        audio = ["-f", "lavfi", "-t", str(dur), "-i", f"sine=frequency={tono}:sample_rate=44100"] if tono else []
        run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-t", str(dur), "-i",
             f"color=c={color}:s=1280x720:r=25", *audio, "-vf", txt, "-c:v", "libx264", "-pix_fmt", "yuv420p",
             *(["-c:a", "aac", "-af", "volume=0.2"] if tono else []), "-shortest" if tono else "-an",
             str(carpeta / f"{nombre}.mp4")])
    print(f"   placeholders en {carpeta}")


# --- Principal -----------------------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--tramos", type=Path, default=TRAMOS_POR_DEFECTO, help="carpeta con tramo1.mp4 … tramo5.mp4")
    ap.add_argument("--demo", type=Path, default=None,
                    help="video de la demo (por defecto salida/demo_movil.mp4, la app Android de grabar_movil.py)")
    ap.add_argument("--demo-web", action="store_true",
                    help="respaldo: usar salida/demo_con_voz.mp4 (la app web de grabar_demo.py)")
    ap.add_argument("--salida", type=Path, default=SALIDA / "pitch_final.mp4")
    ap.add_argument("--tope", type=float, default=295.0, help="duración máxima en segundos (4:55)")
    ap.add_argument("--score", default=SCORE, help="score que se muestra en la lámina del modelo")
    ap.add_argument("--sin-srt", action="store_true", help="no transcribir (más rápido)")
    ap.add_argument("--modelo-srt", default="small", help="modelo de faster-whisper (base, small…)")
    ap.add_argument("--prueba", action="store_true", help="usa placeholders de color con tono (salida *_prueba)")
    a = ap.parse_args()
    if a.demo is None:
        a.demo = SALIDA / ("demo_con_voz.mp4" if a.demo_web else "demo_movil.mp4")
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        sys.exit("Falta ffmpeg/ffprobe en el PATH")

    SALIDA.mkdir(exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="pitch_", dir=SALIDA))
    if a.prueba:
        a.tramos = tmp / "placeholders"
        placeholders(a.tramos)
        a.salida = a.salida.with_name(a.salida.stem + "_prueba.mp4")

    print("1/4 Láminas...")
    laminas(a.score)

    print("2/4 Revisando clips...")
    fuentes, faltan = [], []
    for nombre, lamina in TRAMOS:
        ruta = a.demo if nombre == "demo" else a.tramos / f"{nombre}.mp4"
        if not ruta.exists():
            faltan.append(nombre)
            print(f"   AVISO: falta {ruta}, se salta")
            continue
        fuentes.append((nombre, ruta, lamina, ffprobe(ruta)[0]))
    fijo = 3 + 4 + sum(d for n, _, _, d in fuentes if n != "demo")
    recorte_demo = None
    for n, _, _, d in fuentes:
        if n == "demo" and fijo + d > a.tope:
            recorte_demo = max(20.0, a.tope - fijo)
            print(f"   la demo se recorta de {d:.1f} s a {recorte_demo:.1f} s para no pasar de {a.tope:.0f} s")
    if fijo + (recorte_demo or 0) > a.tope and recorte_demo is not None:
        print(f"   AVISO: aun recortando la demo el total pasa de {a.tope:.0f} s: acorte algún tramo")

    print("3/4 Normalizando...")
    partes, marcas, t = [], [], 0.0
    p = tmp / "00_caratula.mp4"
    segmento_imagen(LAMINAS / "caratula.png", 3, p)
    partes.append(p)
    t += 3
    for k, (nombre, ruta, lamina, _) in enumerate(fuentes, 1):
        p = tmp / f"{k:02d}_{nombre}.mp4"
        dur = segmento_video(ruta, p, recorte_demo if nombre == "demo" else None,
                             LAMINAS / lamina if lamina else None)
        dur = ffprobe(p)[0]
        marcas.append((nombre, p, t, dur))      # se transcribe el clip normalizado (siempre tiene audio)
        print(f"   {nombre}: {t:6.1f} s → {t + dur:6.1f} s")
        partes.append(p)
        t += dur
    p = tmp / "99_cierre.mp4"
    segmento_imagen(LAMINAS / "cierre.png", 4, p)
    partes.append(p)

    print("4/4 Uniendo...")
    lista = tmp / "lista.txt"
    lista.write_text("\n".join(f"file '{x.as_posix()}'" for x in partes), encoding="utf-8")
    run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lista), "-c", "copy",
         "-movflags", "+faststart", str(a.salida)])
    total = ffprobe(a.salida)[0]

    srt_ok = False
    if not a.sin_srt:
        try:
            import faster_whisper  # noqa: F401
            cues = []
            for nombre, ruta, ini, dur in marcas:
                if nombre == "demo":
                    srt_demo = a.demo.with_suffix(".srt")            # demo_movil.srt
                    if not srt_demo.exists():
                        srt_demo = a.demo.with_name("subtitulos.srt")  # demo_con_voz.mp4 (grabar_demo.py)
                    segs = _leer_srt(srt_demo) if srt_demo.exists() else []
                else:
                    print(f"   transcribiendo {nombre}...")
                    try:
                        segs = transcribir(ruta, a.modelo_srt)
                    except Exception as e:
                        print(f"   AVISO: no se pudo transcribir {nombre} ({type(e).__name__}); queda sin subtítulos")
                        segs = []
                cues += [(ini + s, ini + min(e, dur), txt) for s, e, txt in segs if s < dur]
            a.salida.with_suffix(".srt").write_text(
                "\n".join(f"{i}\n{_ts(s)} --> {_ts(e)}\n{txt}\n" for i, (s, e, txt) in enumerate(cues, 1)),
                encoding="utf-8")
            srt_ok = True
        except ImportError:
            print("   (sin faster-whisper: no se escribe el .srt)")

    shutil.rmtree(tmp, ignore_errors=True)
    print(f"Listo: {a.salida} ({total:.1f} s = {int(total // 60)}:{total % 60:04.1f})"
          + (f" + {a.salida.with_suffix('.srt').name}" if srt_ok else ""))
    if faltan:
        print(f"Faltaron: {', '.join(faltan)}")
    if total > a.tope + 0.5:
        print(f"AVISO: el pitch dura más de {a.tope:.0f} s")


if __name__ == "__main__":
    main()
