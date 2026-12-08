"""API JSON de alertas de helada para la APK de Sierra Clara (solo biblioteca estándar: http.server).

Ejecutar desde la raíz del repositorio:
    python app/api_alerta.py                         # pronóstico actual (Open-Meteo), 127.0.0.1:8502
    python app/api_alerta.py --host 0.0.0.0          # visible en la red local (para el celular)
    python app/api_alerta.py --demo-offline          # sin red: noches de demostración guardadas en el repo

Rutas (todas GET, CORS abierto, respuestas JSON UTF-8):
    /api/alerta?lugar=<id | nombre | lat,lon>[&noche=hoy|manana][&fecha=AAAA-MM-DD en --demo-offline]
    /api/lugares   -> [{id, nombre, lat, lon, calibrado, distancia_estacion_km, estacion}]
                      (pueblos de app/comunidades.json y luego las parcelas de la app; en demo, las de ejemplo)
    /salud         -> {ok, version, modelo, calibrado, demo}
Campos en lenguaje simple (nucleo.textos_simples): titulo_simple, accion_simple, color, hora_palabras,
tmin_palabras, probabilidad_palabras, dia_palabras y frase_simple (para voz, WhatsApp y notificación).
Errores: {"error": código, "detalle": texto} con 400 / 404 / 422 (fuera de la zona) / 503 / 500.

Usa exactamente la cadena de la app Streamlit: datos.gfs_actual (Open-Meteo, con su caché y respaldo),
nucleo.ventanas + modelo.predecir (pesos cargados una sola vez, en CPU), corregir_00utc, calibración 1.2
(calibracion.cargar + para_estos_pesos), nucleo.evaluar y nucleo.mensaje (el texto de WhatsApp).
Las respuestas se guardan 1 h por lugar y noche; las salidas del modelo se reutilizan mientras no cambie el GFS.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import threading
import time
from datetime import date, datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

sys.path.insert(0, str(Path(__file__).resolve().parent))
import calibracion as cb  # noqa: E402
import datos  # noqa: E402
import modelo  # noqa: E402
import nucleo as nu  # noqa: E402

VERSION = "1"
PUERTO = 8502
TTL_S = 3600.0
NIVELES = {nu.PROTEGER: "Proteger", nu.VIGILAR: "Vigilar", nu.SIN_ALERTA: "Tranquilo", nu.SIN_DATOS: "Sin datos"}
COMUNIDADES = Path(__file__).resolve().parent / "comunidades.json"
LATLON = re.compile(r"^\s*(-?\d+(?:\.\d+)?)\s*,\s*(-?\d+(?:\.\d+)?)\s*$")


class ErrorApi(Exception):
    def __init__(self, codigo_http, error, detalle):
        super().__init__(detalle)
        self.http, self.error, self.detalle = codigo_http, error, detalle


def _r(x, n=1):
    return None if x is None else round(float(x) + 0.0, n)


class Servicio:
    """Estado compartido: configuración, relieve, calibración, salidas del modelo y caché de respuestas."""

    def __init__(self, demo=False, reloj=None):
        self.demo, self.reloj = demo, reloj or (lambda: datetime.now(timezone.utc))
        self.cfg = nu.cargar_config()
        self.static = datos.cargar_static()
        cal, _ = cb.cargar()
        self.cal, self.motivo_cal = cb.para_estos_pesos(cal, modelo.RUTA.name)
        self.ref = cb.cargar_referencia(self.cfg["lejos"]["percentil_vigilar"])
        self.casos, self.parcelas_demo = datos.casos_demo()
        self.comunidades = json.loads(COMUNIDADES.read_text(encoding="utf-8"))["comunidades"] if COMUNIDADES.exists() else []
        self._mapas = {}             # clave del GFS -> (Y corregido, times); solo la última
        self._resp = {}              # (lugar, noche) -> (momento, dict)
        self._candado = threading.Lock()

    # --- lugares
    def lugares(self):
        """Pueblos de comunidades.json primero; después las parcelas de la app (en demo, las de ejemplo)."""
        ids = {c.get("id") for c in self.comunidades}
        extra = self.parcelas_demo if self.demo else datos.leer_parcelas_seguro()[0]
        return self.comunidades + [p for p in extra if p.get("id") not in ids]   # sin repetir pueblos precargados

    def ficha(self, p):
        """{id, nombre, lat, lon, calibrado, distancia_estacion_km, estacion}, con la misma regla que nucleo.evaluar."""
        out = dict(id=p.get("id"), nombre=p["nombre"], lat=p["lat"], lon=p["lon"], calibrado=False,
                   distancia_estacion_km=None, estacion=None)
        c = nu.celda(p["lat"], p["lon"], self.static["wrf_lats"], self.static["wrf_lons"])
        if c is None or self.cal is None:
            return out
        nombre, km = cb.estacion_cercana(self.cal, p["lat"], p["lon"])
        conf = float(self.cal.dist[c]) < self.cfg["probabilidad"]["max_km_confiable"] and self.cal.prob_valida
        return out | dict(calibrado=bool(conf), distancia_estacion_km=_r(km), estacion=nombre)

    def resolver(self, texto):
        texto = (texto or "").strip()
        if not texto:
            raise ErrorApi(400, "falta_lugar", "Indique ?lugar=<id, nombre o lat,lon>.")
        m = LATLON.match(texto)
        if m:
            lat, lon = float(m[1]), float(m[2])
            if not (-90 <= lat <= 90 and -180 <= lon <= 180):
                raise ErrorApi(400, "coordenadas_invalidas", "Latitud o longitud fuera de rango.")
            return dict(id=f"{lat:.4f},{lon:.4f}", nombre=f"{lat:.4f}, {lon:.4f}", lat=lat, lon=lon, altura=None)
        k = texto.casefold()
        for p in self.lugares():
            if str(p.get("id", "")).casefold() == k or " ".join(str(p["nombre"]).split()).casefold() == " ".join(k.split()):
                return p
        raise ErrorApi(404, "lugar_no_encontrado", f"No hay un lugar llamado «{texto}». Vea /api/lugares.")

    # --- pronóstico
    def _noche(self, noche, fecha):
        if self.demo:
            if fecha:
                try:
                    f = date.fromisoformat(fecha)
                except ValueError:
                    raise ErrorApi(400, "fecha_invalida", "Use fecha=AAAA-MM-DD.")
                if f not in self.casos:
                    raise ErrorApi(404, "fecha_sin_datos", "En modo demo solo hay estas noches: "
                                   + ", ".join(c.isoformat() for c in self.casos))
                return f, None
            return self.casos[0], None
        if noche not in ("hoy", "manana", "mañana"):
            raise ErrorApi(400, "noche_invalida", "Use noche=hoy o noche=manana.")
        ahora = self.reloj()
        hoy = nu.noche_actual(ahora, self.cfg["noche"]["fin"])
        if noche == "hoy":
            return hoy, ahora.replace(minute=0, second=0, microsecond=0)
        return hoy + timedelta(days=1), None

    def _gfs(self, fecha):
        try:
            g = datos.gfs_offline(fecha) if self.demo else datos.gfs_actual(self.cfg)
        except Exception as e:
            raise ErrorApi(503, "sin_pronostico", f"No se pudo descargar el pronóstico y no hay respaldo ({type(e).__name__}).")
        if g is None:
            raise ErrorApi(503, "sin_pronostico", "No hay datos guardados para esa noche de demostración.")
        return g

    def _salidas(self, g):
        clave = (g.descargado.isoformat(), len(g.times), str(g.times[0]))
        if clave not in self._mapas:
            try:
                Xw, times = nu.ventanas(g.X, g.times, modelo.lags(self.static))
                Y = modelo.predecir(Xw, times, self.static)
            except modelo.ModeloNoDisponible as e:
                raise ErrorApi(503, "sin_modelo", str(e))
            if self.cfg["modelo"]["corregir_00utc"]:
                Y, _ = nu.corregir_00utc(Y, times)
            self._mapas = {clave: (Y, times)}      # una sola copia en memoria
        return self._mapas[clave]

    # --- alerta
    def alerta(self, lugar, noche="hoy", fecha=None):
        p = self.resolver(lugar)
        with self._candado:                        # una predicción a la vez (RAM justa)
            f, desde = self._noche(noche, fecha)
            clave = (str(p.get("id")), p["lat"], p["lon"], f.isoformat())
            ya = self._resp.get(clave)
            if ya and time.monotonic() - ya[0] < TTL_S:
                return ya[1]
            g = self._gfs(f)
            Y, times = self._salidas(g)
            claves = nu.horas_noche(f, self.cfg["noche"]["inicio"], self.cfg["noche"]["fin"])
            r = nu.evaluar(p, Y, times, self.static, claves, self.cfg, desde, self.cal, self.ref)
            if r.nivel == nu.FUERA:
                raise ErrorApi(422, "fuera_de_zona", f"«{p['nombre']}» está fuera de la zona del modelo (Cordillera Blanca).")
            cuando = "fecha" if self.demo else ("hoy" if noche == "hoy" else "manana")
            out = self._json(p, r, f, g, cuando)
            self._resp[clave] = (time.monotonic(), out)
            return out

    def _json(self, p, r, f, g, cuando="hoy"):
        conf = bool(r.cal and r.cal["confiable"])
        if self.demo:
            descarga = "archivo de una noche pasada"
        else:
            b = g.descargado.astimezone(nu.LIMA)
            descarga = f"descargado {nu.texto_dia(b)} {b:%H:%M}"
        notas = nu.notas_estado(self.cfg, self.demo, g.origen, self.cal is not None)
        texto = nu.mensaje([r], f, self.cfg["mensaje"]["es"], descarga, notas, self.cal is not None)
        return dict(
            version=VERSION, lugar=p["nombre"], id=p.get("id"), lat=p["lat"], lon=p["lon"], fecha=f.isoformat(),
            nivel=NIVELES[r.nivel], tmin_c=_r(r.tmin),
            hora_min=None if r.i_min is None else f"{nu.a_lima(r.claves[r.i_min]):%H:%M}",
            p_helada=_r(r.cal["p0"], 3) if conf else None,
            rango_c=[_r(r.cal["bajo"]), _r(r.cal["alto"])] if conf else None,
            calibrado=conf, distancia_estacion_km=_r(r.cal["km"]) if r.cal else None,
            estacion=r.cal["estacion"] if r.cal else None,
            altura_celda_m=_r(r.altura_celda, 0),
            periodos=[dict(inicio=f"{a:%H:%M}", fin=f"{b:%H:%M}") for a, b, _ in r.periodos],
            avisos=list(r.avisos), mensaje=texto, origen_datos=g.origen,
            gfs_descargado_utc=g.descargado.astimezone(timezone.utc).isoformat(timespec="seconds"),
            generado_utc=self.reloj().astimezone(timezone.utc).isoformat(timespec="seconds"),
            modelo=modelo.NOMBRE, demo=self.demo, **nu.textos_simples(r, f, cuando, self.cfg))

    def salud(self):
        return dict(ok=True, version=VERSION, modelo=modelo.NOMBRE, calibrado=self.cal is not None,
                    motivo_sin_calibrar=self.motivo_cal or None, demo=self.demo,
                    casos_demo=[c.isoformat() for c in self.casos] if self.demo else None)


def manejador(servicio):
    class H(BaseHTTPRequestHandler):
        server_version = "SierraClaraAPI/1"

        def _enviar(self, codigo, cuerpo):
            data = json.dumps(cuerpo, ensure_ascii=False).encode("utf-8")
            self.send_response(codigo)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Access-Control-Allow-Methods", "GET, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "*")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)

        def do_OPTIONS(self):  # noqa: N802
            self.send_response(204)
            for k, v in (("Access-Control-Allow-Origin", "*"), ("Access-Control-Allow-Methods", "GET, OPTIONS"),
                         ("Access-Control-Allow-Headers", "*"), ("Content-Length", "0")):
                self.send_header(k, v)
            self.end_headers()

        def do_GET(self):  # noqa: N802
            u = urlparse(self.path)
            q = {k: v[0] for k, v in parse_qs(u.query).items()}
            ruta = u.path.rstrip("/") or "/"
            try:
                if ruta == "/salud":
                    return self._enviar(200, servicio.salud())
                if ruta == "/api/lugares":
                    return self._enviar(200, [servicio.ficha(p) for p in servicio.lugares()])
                if ruta == "/api/alerta":
                    return self._enviar(200, servicio.alerta(q.get("lugar"), q.get("noche", "hoy").lower(),
                                                             q.get("fecha")))
                raise ErrorApi(404, "ruta_desconocida", "Rutas: /api/alerta, /api/lugares, /salud.")
            except ErrorApi as e:
                self._enviar(e.http, dict(error=e.error, detalle=e.detalle))
            except Exception as e:  # nunca HTML ni traza al cliente
                self.log_error("error interno: %r", e)
                self._enviar(500, dict(error="interno", detalle=type(e).__name__))

        def log_message(self, fmt, *args):
            sys.stderr.write(f"{self.log_date_time_string()} {self.address_string()} {fmt % args}\n")

    return H


def servidor(servicio, host="127.0.0.1", puerto=PUERTO):
    return ThreadingHTTPServer((host, puerto), manejador(servicio))


def main(argv=None):
    a = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    a.add_argument("--host", default="127.0.0.1", help="0.0.0.0 para que la vea el celular en la red local")
    a.add_argument("--puerto", type=int, default=PUERTO)
    a.add_argument("--demo-offline", action="store_true", help="noches de demostración guardadas, sin red")
    o = a.parse_args(argv)
    s = Servicio(demo=o.demo_offline)
    srv = servidor(s, o.host, o.puerto)
    print(f"Sierra Clara API en http://{o.host}:{o.puerto}  (demo={o.demo_offline}, calibrado={s.cal is not None})",
          flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
