"""Pruebas de app/api_alerta.py sin internet, sin pesos y sin static.npz (modelo y GFS falsos)."""
import json
import sys
import threading
import urllib.error
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import api_alerta as A
import calibracion as cb
import datos
import modelo
import nucleo as nu
from gfs_forecast import LATS, LONS

WLAT, WLON = np.linspace(-10.2642, -8.4031, 70), np.linspace(-78.033, -77.1036, 35)
STATIC = dict(wrf_lats=WLAT, wrf_lons=WLON, gfs_lats=LATS, gfs_lons=LONS, dem=np.full((70, 35), 3500.0))
AHORA = datetime(2026, 7, 1, 20, tzinfo=timezone.utc)          # 15:00 en Lima: la noche "hoy" es la del 01/07
LUGARES = [dict(id="p1", nombre="Parcela Alta", lat=float(WLAT[10]), lon=float(WLON[5]), altura=None),
           dict(id="p2", nombre="Valle", lat=float(WLAT[50]), lon=float(WLON[20]), altura=None)]


def gfs_falso(horas=40):
    t0 = datetime(2026, 7, 1, 12, tzinfo=timezone.utc)
    times = np.array([nu.clave_de(t0 + timedelta(hours=k)) for k in range(horas)])
    return datos.GFS(np.zeros((horas, 17, 13, 4), np.float32), times, AHORA, "nuevo")


@pytest.fixture
def svc(monkeypatch):
    llamadas = dict(gfs=0, modelo=0)

    def predecir(Xw, times, static):
        llamadas["modelo"] += 1
        Y = np.zeros((len(times), 70, 35, 4))
        Y[..., 0], Y[..., 1], Y[..., 2] = 60.0, 273.15 + 8.0, 3.0
        Y[:, :35, :, 1] = 273.15 - 2.0                       # mitad sur: helada
        return Y

    def gfs_actual(cfg, forzar=False):
        llamadas["gfs"] += 1
        return gfs_falso()

    monkeypatch.setattr(datos, "cargar_static", lambda *a, **k: STATIC)
    monkeypatch.setattr(datos, "leer_parcelas_seguro", lambda *a, **k: (LUGARES, ""))
    monkeypatch.setattr(datos, "gfs_actual", gfs_actual)
    monkeypatch.setattr(modelo, "lags", lambda static, ruta=None: (2, 1, 0))
    monkeypatch.setattr(modelo, "predecir", predecir)
    monkeypatch.setattr(cb, "cargar", lambda ruta=None: (None, "no hay archivo de calibración"))
    monkeypatch.setattr(cb, "cargar_referencia", lambda *a, **k: None)
    s = A.Servicio(reloj=lambda: AHORA)
    s.comunidades = []                 # solo las parcelas falsas (los pueblos reales caen en otra celda)
    s.llamadas = llamadas
    return s


def test_contrato_y_niveles(svc):
    r = svc.alerta("p1")
    for k in ("version", "lugar", "fecha", "nivel", "tmin_c", "hora_min", "p_helada", "calibrado",
              "distancia_estacion_km", "mensaje", "generado_utc"):
        assert k in r
    assert (r["lugar"], r["fecha"], r["nivel"], r["tmin_c"]) == ("Parcela Alta", "2026-07-01", "Proteger", -2.0)
    assert r["calibrado"] is False and r["p_helada"] is None
    assert len(r["hora_min"]) == 5 and r["hora_min"][2] == ":"
    assert svc.alerta("Valle")["nivel"] == "Tranquilo"
    json.dumps(r)                                                   # serializable


def test_mensaje_es_el_de_la_app(svc):
    r = svc.alerta("p1")
    assert r["mensaje"].startswith("Helada, noche del mié 01/07")
    assert "Parcela Alta" in r["mensaje"] and "Sin calibrar con estaciones" in r["mensaje"]


def test_lugar_por_nombre_id_y_coordenadas(svc):
    assert svc.resolver("  parcela   alta ")["id"] == "p1"
    assert svc.resolver("P2")["id"] == "p2"
    p = svc.resolver(f"{WLAT[10]},{WLON[5]}")
    assert (p["lat"], p["lon"]) == (pytest.approx(WLAT[10]), pytest.approx(WLON[5]))


@pytest.mark.parametrize("lugar, http, error", [
    ("", 400, "falta_lugar"), ("no existe", 404, "lugar_no_encontrado"),
    ("-12.5,-70.0", 422, "fuera_de_zona"), ("95,10", 400, "coordenadas_invalidas")])
def test_errores(svc, lugar, http, error):
    with pytest.raises(A.ErrorApi) as e:
        svc.alerta(lugar)
    assert (e.value.http, e.value.error) == (http, error)


def test_cache_una_hora_y_modelo_una_vez(svc, monkeypatch):
    svc.alerta("p1"); svc.alerta("p1"); svc.alerta("p2")
    assert svc.llamadas["modelo"] == 1                              # mismas salidas para todos los lugares
    assert svc.llamadas["gfs"] == 2                                 # p1 sale de la caché de respuestas
    t = [1000.0]
    monkeypatch.setattr(A.time, "monotonic", lambda: t[0])
    svc._resp.clear(); svc.alerta("p1"); t[0] += A.TTL_S + 1; svc.alerta("p1")
    assert svc.llamadas["gfs"] == 4


def test_sin_pronostico_da_503(svc, monkeypatch):
    def falla(cfg, forzar=False):
        raise OSError("sin red")
    monkeypatch.setattr(datos, "gfs_actual", falla)
    with pytest.raises(A.ErrorApi) as e:
        svc.alerta("p1")
    assert e.value.http == 503


def test_noche_manana(svc):
    assert svc.alerta("p1", "manana")["fecha"] == "2026-07-02"
    with pytest.raises(A.ErrorApi):
        svc.alerta("p1", "ayer")


def test_http_cors_json_y_errores(svc):
    srv = A.servidor(svc, "127.0.0.1", 0)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_address[1]}"
    try:
        with urllib.request.urlopen(base + "/api/alerta?lugar=Parcela%20Alta") as r:
            assert r.status == 200 and r.headers["Access-Control-Allow-Origin"] == "*"
            assert json.loads(r.read().decode("utf-8"))["nivel"] == "Proteger"
        with urllib.request.urlopen(base + "/api/lugares") as r:
            assert [x["id"] for x in json.loads(r.read())] == ["p1", "p2"]
        with urllib.request.urlopen(base + "/salud") as r:
            assert json.loads(r.read())["ok"] is True
        for ruta, codigo in (("/api/alerta?lugar=nada", 404), ("/otra", 404), ("/api/alerta", 400)):
            with pytest.raises(urllib.error.HTTPError) as e:
                urllib.request.urlopen(base + ruta)
            assert e.value.code == codigo and "error" in json.loads(e.value.read())
    finally:
        srv.shutdown(); srv.server_close()


def test_demo_offline_usa_las_noches_guardadas(svc, monkeypatch):
    usadas = []

    def offline(fecha, error="", ruta=None):
        usadas.append(fecha)
        g = gfs_falso()
        return datos.GFS(g.X, g.times, g.descargado, "sin_red")
    monkeypatch.setattr(datos, "gfs_offline", offline)
    svc.demo = True
    svc.casos, svc.parcelas_demo = [date(2026, 7, 1)], LUGARES
    r = svc.alerta("p1")
    assert usadas == [date(2026, 7, 1)] and r["demo"] is True and r["fecha"] == "2026-07-01"
    assert "Noche pasada, solo de demostración." in r["mensaje"]
    with pytest.raises(A.ErrorApi) as e:
        svc.alerta("p1", fecha="2026-01-01")
    assert e.value.http == 404


def test_comunidades_reales_primero_y_con_ids_unicos(svc):
    d = json.loads(A.COMUNIDADES.read_text(encoding="utf-8"))["comunidades"]
    ids = [c["id"] for c in d]
    assert ids[0] == "recuay" and len(set(ids)) == len(ids)
    assert all(WLAT[0] <= c["lat"] <= WLAT[-1] and WLON[0] <= c["lon"] <= WLON[-1] for c in d)   # dentro de la grilla
    svc.comunidades = d
    assert [p["id"] for p in svc.lugares()][:len(d)] == ids and svc.resolver("Chavín de Huántar")["id"] == "chavin"


def test_ficha_sin_calibracion(svc):
    f = svc.ficha(LUGARES[0])
    assert (f["id"], f["calibrado"], f["distancia_estacion_km"]) == ("p1", False, None)
