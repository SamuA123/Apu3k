"""Capturas de la app en tamaño celular para el storyboard (docs/video/capturas/*.png).

Requiere la app corriendo y Playwright con Microsoft Edge (o Chromium) instalado aparte:
    pip install playwright            # no está en requirements.txt: solo para preparar el video
    streamlit run app/streamlit_app.py --server.headless=true --server.port=8501
    python docs/video/capturas.py --url http://localhost:8501 --caso "lun 20/07"

Las capturas reflejan los pesos, la calibración y el GFS archivado en ese momento: regenérelas antes de
grabar para que coincidan con las cifras del guion.
"""
import argparse
from pathlib import Path

SALIDA = Path(__file__).resolve().parent / "capturas"
BOTON = '[data-testid="stButtonGroup"] button'


def capturar(url, caso, canal, oscuro):
    from playwright.sync_api import sync_playwright

    SALIDA.mkdir(exist_ok=True)
    with sync_playwright() as p:
        b = p.chromium.launch(channel=canal, headless=True) if canal else p.chromium.launch(headless=True)
        pg = b.new_page(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True,
                        color_scheme="dark" if oscuro else "light")
        pg.set_default_timeout(180000)
        sufijo = "_oscuro" if oscuro else ""

        def foto(nombre, completa=False):
            pg.wait_for_timeout(1500)
            pg.screenshot(path=str(SALIDA / f"{nombre}{sufijo}.png"), full_page=completa)

        def clic_texto(texto):
            pg.get_by_text(texto).first.evaluate("e => e.click()")

        pg.goto(url)
        pg.get_by_text("Compartir por WhatsApp").wait_for()
        foto("inicio")
        pg.locator(BOTON, has_text="Fecha pasada").click()
        pg.get_by_text("Casos de demostración").wait_for()
        pg.locator(BOTON, has_text=caso).click()
        pg.get_by_text("Caso de demostración").first.wait_for()
        pg.wait_for_timeout(4000)
        foto("caso")
        clic_texto("Por qué y hora por hora")
        pg.get_by_text("Por qué y hora por hora").first.evaluate("e => e.scrollIntoView({block: 'start'})")
        foto("porque")
        clic_texto("Por qué y hora por hora")
        clic_texto("GFS grueso y modelo de 3 km")
        pg.get_by_text("GFS grueso y modelo de 3 km").first.evaluate("e => e.scrollIntoView({block: 'start'})")
        foto("contraste")
        clic_texto("GFS grueso y modelo de 3 km")
        clic_texto("Compartir por WhatsApp")
        pg.get_by_text("Compartir por WhatsApp").first.evaluate("e => e.scrollIntoView({block: 'start'})")
        foto("whatsapp")
        pg.get_by_role("tab", name="Mapa").evaluate("e => e.click()")
        pg.wait_for_timeout(3500)
        pg.locator(".vega-embed").last.evaluate("e => e.scrollIntoView({block: 'start'})")   # scroll interno de Streamlit
        foto("mapa")
        pg.get_by_role("tab", name="Info").evaluate("e => e.click()")
        pg.wait_for_timeout(2500)
        foto("info")
        pg.locator(BOTON, has_text="Esta noche").click()
        pg.wait_for_timeout(4000)
        pg.get_by_role("tab", name="3 noches").evaluate("e => e.click()")
        foto("tres_noches")
        b.close()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://localhost:8501")
    ap.add_argument("--caso", default="lun 20/07", help="etiqueta del caso de demostración, como aparece en la app")
    ap.add_argument("--canal", default="msedge", help="msedge, chrome o vacío para el Chromium de Playwright")
    ap.add_argument("--oscuro", action="store_true")
    a = ap.parse_args()
    capturar(a.url, a.caso, a.canal or None, a.oscuro)
    print("Capturas en", SALIDA)
