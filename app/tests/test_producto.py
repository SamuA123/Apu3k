"""Pruebas de lógica. Desde la raíz:  python -m pytest app/tests -q   (no usan internet ni static.npz)"""
import os
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import datos
import modelo
import nucleo as nu
from gfs_forecast import LATS, LONS

CFG = nu.cargar_config()
WLAT, WLON = np.linspace(-10.2642, -8.4031, 70), np.linspace(-78.033, -77.1036, 35)
STATIC = dict(wrf_lats=WLAT, wrf_lons=WLON, gfs_lats=LATS, gfs_lons=LONS,
              dem=np.repeat(np.linspace(1000, 4450, 70)[:, None], 35, 1))      # sur bajo, norte alto
UTC = timezone.utc


def Y_fija(n, t=10.0, rh=50.0, u=3.0, v=0.0):
    Y = np.zeros((n, 70, 35, 4))
    Y[..., 0], Y[..., 1], Y[..., 2], Y[..., 3] = rh, t + 273.15, u, v
    return Y


def noche():
    return nu.horas_noche(date(2026, 7, 1), 18, 8)


def parcela(**k):
    return dict(id="x", nombre="P", lat=WLAT[10], lon=WLON[5], altura=None) | k


# --- Zona horaria y noche que cruza medianoche
def test_utc_a_lima_cambia_de_dia():
    assert nu.a_lima("2026070203").strftime("%Y-%m-%d %H") == "2026-07-01 22"


def test_noche_cruza_medianoche_y_mes():
    h = nu.horas_noche(date(2026, 6, 30), 18, 8)
    assert (h[0], h[-1], len(h)) == ("2026063023", "2026070113", 15)
    assert nu.a_lima(h[0]).hour == 18 and nu.a_lima(h[-1]).hour == 8


@pytest.mark.parametrize("utc, esperada", [
    (datetime(2026, 7, 2, 7, tzinfo=UTC), date(2026, 7, 1)),     # 02:00 en Lima: sigue la noche de ayer
    (datetime(2026, 7, 2, 12, 59, tzinfo=UTC), date(2026, 7, 1)),
    (datetime(2026, 7, 2, 13, tzinfo=UTC), date(2026, 7, 2)),    # 08:00: ya es la próxima
    (datetime(2026, 7, 2, 2, tzinfo=UTC), date(2026, 7, 1)),     # 21:00 en Lima
])
def test_noche_actual(utc, esperada):
    assert nu.noche_actual(utc, 8) == esperada


# --- Orientación y celda más cercana
def test_fila_cero_es_el_sur():
    assert nu.celda(WLAT[0], WLON[0], WLAT, WLON) == (0, 0)
    assert nu.celda(WLAT[-1], WLON[-1], WLAT, WLON) == (69, 34)
    assert nu.celda(-10.2, -77.5, WLAT, WLON)[0] < nu.celda(-8.5, -77.5, WLAT, WLON)[0]


def test_celda_mas_cercana():
    d = WLAT[1] - WLAT[0]
    assert nu.celda(WLAT[20] + 0.4 * d, WLON[7], WLAT, WLON) == (20, 7)
    assert nu.celda(WLAT[20] + 0.6 * d, WLON[7], WLAT, WLON) == (21, 7)


def test_fuera_del_dominio():
    assert nu.celda(-12.05, -77.04, WLAT, WLON) is None
    assert nu.celda(WLAT[0] - 0.02, WLON[0], WLAT, WLON) is None
    assert nu.celda(float("nan"), -77.5, WLAT, WLON) is None
    r = nu.evaluar(parcela(lat=-12.05), Y_fija(15), noche(), STATIC, noche(), CFG)
    assert r.nivel == nu.FUERA


def test_sin_pesos_error_claro_y_sin_reemplazo(tmp_path):
    Xw = np.zeros((2, 3, 17, 13, 4), np.float32)
    with pytest.raises(modelo.ModeloNoDisponible, match="Faltan los pesos"):
        modelo.predecir(Xw, ["2026070200", "2026070201"], STATIC, ruta=tmp_path / "no_existe.pt")


def test_contrato_del_modelo_rechaza_formas():
    with pytest.raises(ValueError):
        modelo.predecir(np.zeros((2, 17, 13, 4)), ["a", "b"], STATIC)
    with pytest.raises(ValueError):
        modelo.predecir(np.zeros((2, 3, 17, 13, 4)), ["2026070200"], STATIC)


# --- Física
def test_punto_de_rocio():
    assert nu.punto_rocio(20, 50) == pytest.approx(9.3, abs=0.1)
    assert nu.punto_rocio(5, 100) == pytest.approx(5, abs=1e-6)
    assert np.isfinite(nu.punto_rocio(0, 0))


def test_rumbo_es_de_donde_viene():
    assert nu.rumbo(5, 0) == "oeste" and nu.rumbo(0, 5) == "sur" and nu.rumbo(0, -5) == "norte"


# --- Decisión: las cuatro salidas cuentan
def nivel(**k):
    return nu.evaluar(parcela(), Y_fija(15, **k), noche(), STATIC, noche(), CFG).nivel


def test_niveles_por_temperatura():
    assert nivel(t=10) == nu.SIN_ALERTA
    assert nivel(t=2, rh=95, u=4) == nu.VIGILAR
    assert nivel(t=-1) == nu.PROTEGER


def test_humedad_y_viento_cambian_la_decision():
    assert nivel(t=2, rh=50, u=0.5) == nu.PROTEGER        # frío, seco y calmado
    assert nivel(t=2, rh=99, u=0.5) == nu.VIGILAR         # húmedo
    assert nivel(t=2, rh=50, u=4) == nu.VIGILAR           # ventoso por U
    assert nivel(t=2, rh=50, u=0, v=4) == nu.VIGILAR      # ventoso por V


def test_hasta_que_hora():
    h, Y = noche(), Y_fija(15)
    Y[8:12, ..., 1] = 273.15 - 2                          # índices 8..11 = 02:00 a 05:00; a las 06:00 ya no
    r = nu.evaluar(parcela(), Y, h, STATIC, h, CFG)
    assert nu.texto_periodo(r) == "02:00 a 06:00"


def test_riesgo_al_cierre_no_inventa_final():
    h, Y = noche(), Y_fija(15)
    Y[12:, ..., 1] = 273.15 - 2
    assert nu.texto_periodo(nu.evaluar(parcela(), Y, h, STATIC, h, CFG)) == "06:00 a al menos 08:00"


def test_horas_faltantes_nunca_dan_sin_alerta():
    h = noche()
    quedan = h[:6] + h[8:]
    r = nu.evaluar(parcela(), Y_fija(13), quedan, STATIC, h, CFG)
    assert (r.nivel, r.faltan) == (nu.SIN_DATOS, 2)
    r = nu.evaluar(parcela(), Y_fija(13, t=-1), quedan, STATIC, h, CFG)
    assert r.nivel == nu.PROTEGER and r.periodos[0][2] and len(r.periodos) == 2   # el hueco corta el tramo


def test_riesgo_con_pausa_dice_hasta_la_ultima_hora():
    h, Y = noche(), Y_fija(15)
    Y[[8, 9, 11], ..., 1] = 273.15 - 2                    # 02:00, 03:00 y 05:00
    r = nu.evaluar(parcela(), Y, h, STATIC, h, CFG)
    assert nu.texto_periodo(r) == "02:00 a 06:00"
    assert nu.texto_tramos(r) == "02:00 a 04:00; 05:00 a 06:00"


def test_horas_pasadas_no_cuentan():
    h, Y = noche(), Y_fija(15)
    Y[:3, ..., 1] = 273.15 - 5
    assert nu.evaluar(parcela(), Y, h, STATIC, h, CFG).nivel == nu.PROTEGER
    assert nu.evaluar(parcela(), Y, h, STATIC, h, CFG, desde=nu.utc_de(h[3])).nivel == nu.SIN_ALERTA


def test_aviso_por_altura():
    z = STATIC["dem"][10, 5]
    ev = lambda a: nu.evaluar(parcela(altura=a), Y_fija(15), noche(), STATIC, noche(), CFG).avisos
    assert not ev(None) and not ev(z + 100)
    assert "más baja" in ev(z + 300)[0] and "más alta" in ev(z - 300)[0]


def test_mensaje_whatsapp():
    h, Y = noche(), Y_fija(15, t=10)
    Y[8:12, ..., 1] = 273.15 - 1.6                         # 02:00 a 05:00
    rs = [nu.evaluar(parcela(nombre="Alta"), Y, h, STATIC, h, CFG),
          nu.evaluar(parcela(nombre="Lejos", lat=-12.05), Y, h, STATIC, h, CFG)]
    m = nu.mensaje(rs, date(2026, 7, 1), CFG["mensaje"]["es"], "mié 01/07 15:00", ["Umbrales pendientes."])
    assert m.splitlines() == [
        "Helada, noche del mié 01/07 (hora de Lima):",
        "- Alta: PROTEGER, de 02:00 a 06:00. Mínima cerca de -1.6 °C.",
        "- Lejos: fuera de la zona que cubre el modelo.",
        "",
        "Umbrales pendientes.",
        "Pronóstico GFS de Open-Meteo (mié 01/07 15:00) con modelo de 3 km. Es un pronóstico, puede fallar."]
    for e in "🚨⚠❗":
        assert e not in m


def test_mensaje_sin_riesgo_y_redondeo():
    r = nu.evaluar(parcela(nombre="Valle"), Y_fija(15, t=7.5), noche(), STATIC, noche(), CFG)
    assert nu.linea(r, CFG["mensaje"]["es"]) == "- Valle: sin alerta. Mínima cerca de 7.5 °C."
    r = nu.evaluar(parcela(nombre="V"), Y_fija(15, t=-0.04), noche(), STATIC, noche(), CFG)
    assert "cerca de 0.0 °C" in nu.linea(r, CFG["mensaje"]["es"])    # sin "-0.0"
    r = nu.evaluar(parcela(nombre="V"), Y_fija(15, t=3.04), noche(), STATIC, noche(), CFG)
    assert r.nivel == nu.SIN_ALERTA and "cerca de 3.0 °C" in nu.linea(r, CFG["mensaje"]["es"])


def test_quechua_no_se_ofrece_hasta_estar_completo():
    assert nu.idiomas(CFG) == {"es": "Español"}
    lleno = CFG["mensaje"] | {"qu": {k: "x" for k in CFG["mensaje"]["es"]}}
    assert "qu" in nu.idiomas(CFG | {"mensaje": lleno})
    assert all(v == "" for v in CFG["mensaje"]["qu"].values())        # nadie lo tradujo automáticamente


def test_casos_demo_son_pasados_y_de_ejemplo():
    casos, parcelas = datos.casos_demo()
    assert len(casos) >= 2 and all(c.year == 2026 and 6 <= c.month <= 8 for c in casos)
    assert parcelas and all(p["ejemplo"] and p["nombre"].startswith("EJEMPLO") for p in parcelas)
    assert all(nu.celda(p["lat"], p["lon"], WLAT, WLON) for p in parcelas)


def test_tres_noches_seguidas():
    assert nu.noches(date(2026, 12, 30), 3) == [date(2026, 12, 30), date(2026, 12, 31), date(2027, 1, 1)]


# --- Caché y respaldo
X1, T1 = np.zeros((2, 17, 13, 4), np.float32), np.array(["2026070200", "2026070201"])


def test_cache_respaldo_y_error(tmp_path):
    ruta, n = tmp_path / "c" / "g.npz", []

    def ok():
        n.append(1)
        return X1, T1

    def falla():
        raise ConnectionError("sin red")

    with pytest.raises(ConnectionError):
        datos._obtener(ruta, falla, 3, 5)
    assert datos._obtener(ruta, ok, 3, 5).origen == "nuevo"
    assert datos._obtener(ruta, ok, 3, 5).origen == "cache" and len(n) == 1
    r = datos._obtener(ruta, falla, 0, 5)
    assert r.origen == "respaldo" and "sin red" in r.error and list(r.times) == list(T1)


def test_api_lenta_usa_respaldo(tmp_path):
    import time
    ruta = tmp_path / "g.npz"
    datos._obtener(ruta, lambda: (X1, T1), 3, 5)
    t0 = time.time()
    assert datos._obtener(ruta, lambda: time.sleep(3) or (X1, T1), 0, 0.2).origen == "respaldo"
    assert time.time() - t0 < 2


def test_cache_danada_se_descarga_de_nuevo(tmp_path):
    ruta = tmp_path / "g.npz"
    ruta.write_bytes(b"basura")
    assert datos._obtener(ruta, lambda: (X1, T1), 3, 5).origen == "nuevo"


def _finge_429(monkeypatch):
    import gfs_forecast
    llamadas, esperas = [], []
    monkeypatch.setattr(gfs_forecast.requests, "get", lambda *a, **k: llamadas.append(1) or type("R", (), {"status_code": 429})())
    monkeypatch.setattr(gfs_forecast.time, "sleep", esperas.append)
    return llamadas, esperas


def test_429_real_de_gfs_forecast_usa_respaldo(tmp_path, monkeypatch):
    monkeypatch.setattr(datos, "CACHE", tmp_path)
    ruta = tmp_path / datos.ARCHIVO_ACTUAL
    datos._guardar(ruta, X1, T1)
    llamadas, esperas = _finge_429(monkeypatch)
    cfg = CFG | {"datos": CFG["datos"] | {"cache_horas": 0}}
    g = datos.gfs_actual(cfg)
    assert g.origen == "respaldo" and "Open-Meteo no respondió" in g.error
    assert len(llamadas) == 5 and esperas == [30, 60, 90, 120, 150]
    for _ in range(3):                                    # recargar la página no vuelve a golpear la API
        assert datos.gfs_actual(cfg).origen == "respaldo"
    assert len(llamadas) == 5


def test_429_sin_respaldo_falla_claro_y_sin_insistir(tmp_path, monkeypatch):
    monkeypatch.setattr(datos, "CACHE", tmp_path)
    llamadas, _ = _finge_429(monkeypatch)
    for _ in range(3):
        with pytest.raises(RuntimeError):
            datos.gfs_noche_pasada(date(2025, 6, 1), CFG)
    assert len(llamadas) == 5


def test_tras_la_pausa_reintenta(tmp_path):
    ruta = tmp_path / "g.npz"

    def falla():
        raise ConnectionError("x")

    with pytest.raises(ConnectionError):
        datos._obtener(ruta, falla, 3, 5, pausa=600)
    with pytest.raises(ConnectionError):
        datos._obtener(ruta, lambda: (X1, T1), 3, 5, pausa=600)
    assert datos._obtener(ruta, lambda: (X1, T1), 3, 5, pausa=0).origen == "nuevo"


# --- Corrección de 00 UTC
def test_corrige_00utc_con_promedio_de_vecinas():
    h = ["2026070122", "2026070123", "2026070200", "2026070201"]
    Y = np.zeros((4, 70, 35, 4))
    Y[:, 0, 0] = [[50, 280, 1, 1], [60, 282, 2, 0], [99, 270, 0, 0], [80, 284, 4, 2]]
    Z, sin = nu.corregir_00utc(Y, h)
    assert np.allclose(Z[2, 0, 0], [70, 283, 3, 1]) and sin == []
    assert Y[2, 0, 0, 1] == 270                           # no modifica la entrada
    assert np.array_equal(Z[[0, 1, 3]], Y[[0, 1, 3]])


def test_00utc_sin_vecina_queda_y_se_marca():
    Y = np.random.default_rng(0).normal(size=(3, 70, 35, 4))
    Z, sin = nu.corregir_00utc(Y, ["2026070122", "2026070200", "2026070201"])   # falta 23 UTC
    assert sin == ["2026070200"] and np.array_equal(Z, Y)


def test_corregir_00utc_activado_por_defecto():
    assert CFG["modelo"]["corregir_00utc"] is True


# --- Contraste
def test_gfs_grueso_es_bilineal_sin_relieve():
    X = np.zeros((1, 17, 13, 4), np.float32)
    X[..., 1] = 280 + LATS[:, None]                       # T lineal en latitud
    G = nu.gfs_grueso(X, STATIC)
    assert np.allclose(G[0, :, 4, 1], 280 + WLAT, atol=1e-3)
    assert np.array_equal(G, nu.gfs_grueso(X, STATIC | dict(dem=STATIC["dem"] + 2000)))


# --- Parcelas
def test_parcelas_guardar_y_validar(tmp_path):
    ruta = tmp_path / "p.json"
    assert all(p["ejemplo"] for p in datos.leer_parcelas(ruta))          # sin archivo: solo ejemplos
    p = datos.nueva_parcela("  Ñahui  alta ", -9.5, -77.5, 3500)
    datos.guardar_parcelas([p], ruta)
    assert datos.leer_parcelas(ruta) == [p] and p["nombre"] == "Ñahui alta"
    for malo in (("", -9, -77), ("a", None, -77), ("a", -95, -77), ("a", -9, -77, 9000)):
        with pytest.raises(ValueError):
            datos.nueva_parcela(*malo)


# --- Modelo real (se saltan si faltan los pesos o la data)
RAIZ = Path(__file__).resolve().parents[2]
DATA = RAIZ / "data"
CSV = RAIZ / "salidas" / "submission_gfs_global_s01234.csv"
con_pesos = pytest.mark.skipif(not modelo.RUTA.exists(), reason="faltan los pesos de models/")


@con_pesos
@pytest.mark.skipif(not ((DATA / "test.npz").exists() and (DATA / "static.npz").exists() and CSV.exists()),
                    reason="faltan data/test.npz, data/static.npz o el CSV enviado en salidas/")
def test_no_regresion_contra_la_submission():
    """El producto reproduce el CSV enviado a Kaggle con los mismos pesos (tolerancia 0.02)."""
    import pandas as pd
    sys.path.insert(0, str(RAIZ / "train"))
    from validacion import ventanas                     # mismas ventanas que generar_submission (con huecos)
    te, st = np.load(DATA / "test.npz"), datos.cargar_static(DATA / "static.npz")
    t = te["times"].astype(str)
    W = ventanas(te["X"], t)
    elegidas = [i for i, k in enumerate(t) if int(k[-2:]) % 3 == 0][::8]        # 33 horas evaluadas
    Y = modelo.predecir(W[elegidas], t[elegidas], st)
    sub = pd.read_csv(CSV).set_index("id")
    for n, i in enumerate(elegidas):
        ids = [f"{t[i]}_{r:02d}_{c:02d}" for r in range(70) for c in range(35)]
        ref = sub.loc[ids, ["RH", "T", "U", "V"]].to_numpy().reshape(70, 35, 4)  # fila 0 = sur en ambos
        assert np.abs(Y[n] - ref).max() < 0.02, (t[i], np.abs(Y[n] - ref).max((0, 1)))


@con_pesos
@pytest.mark.skipif(os.environ.get("APU3K_RED") != "1", reason="usa internet: APU3K_RED=1 para correrla")
def test_punta_a_punta_gfs_actual(tmp_path, monkeypatch):
    """Open-Meteo -> ventanas -> modelo -> decisión, sin caché previa."""
    from gfs_forecast import make_windows
    monkeypatch.setattr(datos, "CACHE", tmp_path)
    g = datos.gfs_actual(CFG, forzar=True)
    assert g.origen == "nuevo" and len(g.times) >= 48
    st = datos.cargar_static()
    Xw, t = make_windows(g.X, g.times)
    Y = modelo.predecir(Xw, t, st)
    assert 0 <= Y[..., 0].min() and Y[..., 0].max() <= 100 and 230 < Y[..., 1].min() and Y[..., 1].max() < 320
    fecha = nu.noche_actual(datetime.now(UTC), CFG["noche"]["fin"]) + timedelta(days=1)
    r = nu.evaluar(parcela(), Y, t, st, nu.horas_noche(fecha, 18, 8), CFG)
    assert r.nivel != nu.FUERA and r.faltan == 0 and r.tmin is not None


# --- Calibración con estaciones (JSON SINTÉTICO de pruebas)
import json as _json
import calibracion as cb

SINT = Path(__file__).resolve().parent / "calibracion_sintetica.json"


def cal_sint():
    c, motivo = cb.cargar(SINT)
    assert c is not None, motivo
    return c


def test_carga_calibracion_sintetica():
    c = cal_sint()
    assert c.sesgo.shape == (70, 35) and c.sesgo[0, 0] == 2.0 and c.sesgo[69, 0] == -1.0   # fila 0 = sur
    assert "SINTÉTICO" in c.fuente[0]


def test_sin_archivo_funciona_sin_calibrar(tmp_path):
    c, motivo = cb.cargar(tmp_path / "no_existe.json")
    assert c is None and "no hay archivo" in motivo
    r = nu.evaluar(parcela(), Y_fija(15, t=2), noche(), STATIC, noche(), CFG, cal=None)
    assert r.cal is None and r.tmin == pytest.approx(2)


@pytest.mark.parametrize("cambio, texto", [
    (lambda d: d.update(version="2.0"), "versión"),
    (lambda d: d.update(sesgo_c=d["sesgo_c"][:69]), "sesgo_c"),
    (lambda d: d.update(sigma_c=[[0.0] * 35] * 70), "sigma_c"),
    (lambda d: d.update(grilla="GFS 17x13"), "grilla"),
    (lambda d: d.pop("estaciones"), "faltan"),
])
def test_calibracion_invalida_se_rechaza(tmp_path, cambio, texto):
    d = _json.loads(SINT.read_text(encoding="utf-8"))
    cambio(d)
    (tmp_path / "c.json").write_text(_json.dumps(d), encoding="utf-8")
    c, motivo = cb.cargar(tmp_path / "c.json")
    assert c is None and texto in motivo


def test_aplica_sesgo_a_toda_la_noche_y_conserva_humedad():
    h, Y = noche(), Y_fija(15, t=4, rh=60)
    Y[5, ..., 1] = 273.15 + 1                                          # hora más fría: 1 °C
    r = nu.evaluar(parcela(), Y, h, STATIC, h, CFG, cal=cal_sint())    # celda sur: sesgo +2.0
    assert r.tmin == pytest.approx(-1.0) and r.serie["t"][0] == pytest.approx(2.0)
    s0 = nu.serie_celda(Y[:1], 10, 5)
    assert r.serie["rocio"][0] == pytest.approx(min(s0["rocio"][0], 2.0))   # mismo rocío si no satura
    assert r.serie["rh"].max() <= 100 and (r.serie["rocio"] <= r.serie["t"] + 1e-9).all()
    norte = nu.evaluar(parcela(lat=WLAT[60], lon=WLON[30]), Y, h, STATIC, h, CFG, cal=cal_sint())
    assert norte.tmin == pytest.approx(2.0)                            # sesgo -1.0: sube


def test_probabilidades_monotonas_y_acotadas():
    t = np.linspace(-10, 10, 201)
    p0, p3 = cb.prob_bajo(0, t, 1.5), cb.prob_bajo(3, t, 1.5)
    assert ((0 <= p0) & (p0 <= 1)).all() and (np.diff(p0) <= 0).all()
    assert (p3 >= p0).all()
    assert cb.prob_bajo(0, 0, 1.5) == pytest.approx(0.5)
    assert cb.z_central(0.8) == pytest.approx(1.2816, abs=1e-3)


def test_nivel_por_probabilidad_y_rango():
    cal = cal_sint()
    ev = lambda t: nu.evaluar(parcela(), Y_fija(15, t=t), noche(), STATIC, noche(), CFG, cal=cal)
    assert ev(10).nivel == nu.SIN_ALERTA                    # Tcal 8 °C
    assert ev(4).nivel == nu.VIGILAR                        # Tcal 2 °C: P(<=3) alta, P(<=0) baja
    r = ev(1)                                               # Tcal -1 °C
    assert r.nivel == nu.PROTEGER and r.cal["p0"] > 0.5
    assert r.cal["bajo"] < r.tmin < r.cal["alto"]
    assert r.cal["alto"] - r.tmin == pytest.approx(1.2816 * 1.5, abs=1e-2)


def test_regla_de_distancia_cerca_calibra_lejos_no():
    cal = cal_sint()
    cerca = nu.evaluar(parcela(), Y_fija(15, t=1), noche(), STATIC, noche(), CFG, cal=cal)
    assert cal.dist[10, 5] < CFG["probabilidad"]["max_km_confiable"]
    assert cerca.cal["confiable"] and cerca.tmin == pytest.approx(-1.0)          # calibrada (sesgo +2.0)
    assert any("Calibrado con la estación SINTÉTICA Sur" in x for x in cerca.porque)
    assert any("Probabilidad estimada" in x for x in cerca.porque)
    lejos = nu.evaluar(parcela(lat=WLAT[35], lon=WLON[0]), Y_fija(15, t=1), noche(), STATIC, noche(), CFG, cal=cal)
    assert cal.dist[35, 0] >= CFG["probabilidad"]["max_km_confiable"]
    assert not lejos.cal["confiable"] and lejos.tmin == pytest.approx(1.0)       # sin calibrar
    assert any("Sin estación cercana" in a and "varios grados" in a for a in lejos.avisos)
    assert not any("Probabilidad" in x for x in lejos.porque)
    m = nu.linea(lejos, CFG["mensaje"]["es"])
    assert "sin estación cercana" in m and "probable" not in m and "%" not in m


def test_limite_de_distancia_configurable():
    cal = cal_sint()
    cfg = CFG | {"probabilidad": CFG["probabilidad"] | {"max_km_confiable": 0.0}}
    r = nu.evaluar(parcela(), Y_fija(15, t=1), noche(), STATIC, noche(), cfg, cal=cal)
    assert not r.cal["confiable"]


@pytest.mark.parametrize("t, ref, nivel", [
    (-0.5, None, nu.PROTEGER),      # el modelo llega a 0 °C
    (2.5, None, nu.VIGILAR),        # llega a 3 °C
    (6.0, 7.0, nu.VIGILAR),         # noche entre las más frías de la celda
    (6.0, 5.0, nu.SIN_ALERTA),
    (6.0, None, nu.SIN_ALERTA),
])
def test_regla_prudente_sin_estacion(t, ref, nivel):
    cal = cal_sint()
    rejilla = None if ref is None else np.full((70, 35), ref)
    r = nu.evaluar(parcela(lat=WLAT[35], lon=WLON[0]), Y_fija(15, t=t), noche(), STATIC, noche(), CFG, cal=cal, ref=rejilla)
    assert r.nivel == nivel and not r.cal["confiable"]


def test_prob_ajuste_no_implementado_no_calibra(tmp_path):
    d = _json.loads(SINT.read_text(encoding="utf-8"))
    d["prob_ajuste"] = {"tipo": "isotonica", "x": [0, 1], "y": [0, 1]}
    (tmp_path / "c.json").write_text(_json.dumps(d), encoding="utf-8")
    c, _ = cb.cargar(tmp_path / "c.json")
    assert c is not None and not c.prob_valida
    r = nu.evaluar(parcela(), Y_fija(15, t=1), noche(), STATIC, noche(), CFG, cal=c)
    assert r.tmin == pytest.approx(1.0) and not r.cal["confiable"]      # modo prudente, sin probabilidad
    d["prob_ajuste"] = {"tipo": "ninguno"}
    (tmp_path / "c.json").write_text(_json.dumps(d), encoding="utf-8")
    assert cb.cargar(tmp_path / "c.json")[0].prob_valida


def test_referencia_tmin(tmp_path):
    assert cb.cargar_referencia(ruta=tmp_path / "no.json") is None
    (tmp_path / "r.json").write_text(_json.dumps({"p25": np.full((70, 35), 4.0).tolist()}), encoding="utf-8")
    assert cb.cargar_referencia("p25", tmp_path / "r.json")[0, 0] == 4.0
    assert cb.cargar_referencia("p10", tmp_path / "r.json") is None


def test_mensaje_calibrado_dice_probable_sin_porcentajes():
    r = nu.evaluar(parcela(nombre="Alta"), Y_fija(15, t=1), noche(), STATIC, noche(), CFG, cal=cal_sint())
    m = nu.mensaje([r], date(2026, 7, 1), CFG["mensaje"]["es"], "mié 01/07 15:00", calibrado=True)
    assert "Mínima esperada -1.0 °C, probable entre -2.9 y 0.9 °C." in m and "calibrado con estaciones" in m
    assert "%" not in m


def test_explicacion_distingue_helada_blanca_y_negra():
    cal = cal_sint()
    seca = nu.evaluar(parcela(), Y_fija(15, t=1, rh=30), noche(), STATIC, noche(), CFG, cal=cal)
    humeda = nu.evaluar(parcela(), Y_fija(15, t=1, rh=98), noche(), STATIC, noche(), CFG, cal=cal)
    assert any("helada negra" in x for x in seca.porque) and any("helada blanca" in x for x in humeda.porque)


# --- Coherencia de la calibración con la corrección de 00 UTC de la app
_CAL_REPO = cb.cargar()[0]


def _declara_00utc(c):
    m = c.metodo.lower().replace(" ", "")
    return "00utc" in m


@pytest.mark.skipif(_CAL_REPO is None, reason="no hay app/calibracion/calibracion_tmin.json")
@pytest.mark.xfail(_CAL_REPO is not None and _CAL_REPO.version == "1.0", strict=True,
                   reason="el JSON 1.0 se calculó sin la corrección de 00 UTC; la 1.1 debe declararla")
def test_calibracion_declara_correccion_00utc():
    """Si la app corrige la hora 00 UTC, el sesgo debe haberse estimado con la misma corrección."""
    if CFG["modelo"]["corregir_00utc"]:
        assert _declara_00utc(_CAL_REPO), "el 'metodo' del JSON no declara la corrección de 00 UTC"


# --- Robustez (P4)
def test_ventanas_por_hora_real_con_hueco():
    h = ["2026070100", "2026070101", "2026070103", "2026070104"]       # falta 02 UTC
    X = np.arange(4, dtype=float)[:, None, None, None] * np.ones((4, 17, 13, 4))
    W, t = nu.ventanas(X, h)
    assert list(t) == h and W.shape == (4, 3, 17, 13, 4)
    assert [W[2, j, 0, 0, 0] for j in range(3)] == [1, 2, 2]              # 03 UTC: t-2 = 01; t-1 falta -> t
    assert [W[0, j, 0, 0, 0] for j in range(3)] == [0, 0, 0]              # sin pasado: repite t
    assert [W[3, j, 0, 0, 0] for j in range(3)] == [2, 2, 3]              # 04 UTC: t-2 falta -> 03 (más cercana hacia t)


def test_ventanas_iguales_a_make_windows_si_no_hay_huecos():
    from gfs_forecast import make_windows
    h = [nu.clave_de(nu.utc_de("2026070100") + timedelta(hours=k)) for k in range(6)]
    X = np.random.default_rng(1).normal(size=(6, 17, 13, 4))
    assert np.array_equal(nu.ventanas(X, h)[0], make_windows(X, h)[0])


def test_ventanas_con_horas_futuras():
    h = [nu.clave_de(nu.utc_de("2026070100") + timedelta(hours=k)) for k in range(4)]
    X = np.arange(4, dtype=float)[:, None, None, None] * np.ones((4, 17, 13, 4))
    W, _ = nu.ventanas(X, h, lags=(1, 0, -1))
    assert [W[1, j, 0, 0, 0] for j in range(3)] == [0, 1, 2]
    assert [W[3, j, 0, 0, 0] for j in range(3)] == [2, 3, 3]              # sin futuro: repite t


def test_parcelas_danadas_se_respaldan(tmp_path):
    f = tmp_path / "parcelas.json"
    f.write_text("{ esto no es json", encoding="utf-8")
    lista, aviso = datos.leer_parcelas_seguro(f)
    assert lista and all(p["ejemplo"] for p in lista) and "No se pudo leer" in aviso
    assert not f.exists() and len(list(tmp_path.glob("parcelas.danado-*.json"))) == 1


def test_parcelas_invalidas_se_ignoran(tmp_path):
    f = tmp_path / "parcelas.json"
    buena = datos.nueva_parcela("Buena", -9.5, -77.5)
    f.write_text(_json.dumps([buena, {"id": "x", "nombre": "Mala", "lat": "abc", "lon": -77}, {"nombre": "Sin id"}]),
                 encoding="utf-8")
    lista, aviso = datos.leer_parcelas_seguro(f)
    assert lista == [buena] and "2 parcelas" in aviso


def test_pesos_danados_dan_error_claro(tmp_path):
    f = tmp_path / "danado.pt"
    f.write_bytes(b"no es un archivo de pesos")
    with pytest.raises(modelo.ModeloNoDisponible, match="dañados o no coinciden"):
        modelo.predecir(np.zeros((1, 3, 17, 13, 4), np.float32), ["2026070100"], STATIC, ruta=f)


def test_static_desde_los_pesos(tmp_path):
    import torch
    f = tmp_path / "pesos.pt"
    torch.save({"config": {}, "pesos": [], "norm": {},
                "static": {k: torch.tensor(np.asarray(STATIC[k], np.float32)) for k in modelo.CLAVES_STATIC}}, f)
    s = modelo.static_de_pesos(f)
    assert s is not None and s["dem"].shape == (70, 35) and np.allclose(s["wrf_lats"], STATIC["wrf_lats"], atol=1e-4)
    st = datos.cargar_static(tmp_path / "no_hay_static.npz", pesos=f)          # sin data/static.npz
    assert st["dem"].shape == (70, 35)
    torch.save({"config": {}, "pesos": [], "norm": {}}, tmp_path / "sin.pt")   # pesos sin relieve
    assert modelo.static_de_pesos(tmp_path / "sin.pt") is None
    with pytest.raises(FileNotFoundError):
        datos.cargar_static(tmp_path / "no_hay_static.npz", pesos=tmp_path / "sin.pt")


def test_bordes_zona_calibrada():
    lats, lons = np.array([0.0, 1.0, 2.0]), np.array([10.0, 11.0, 12.0])
    m = np.zeros((3, 3), bool)
    m[1, 1] = True                                       # una celda aislada: 4 lados
    seg = nu.bordes_zona(m, lats, lons)
    assert sorted(seg) == sorted([(10.5, 0.5, 11.5, 0.5), (10.5, 1.5, 11.5, 1.5), (10.5, 0.5, 10.5, 1.5),
                                  (11.5, 0.5, 11.5, 1.5)])
    m[1, 2] = True                                       # dos celdas vecinas: el lado común no se dibuja
    seg = nu.bordes_zona(m, lats, lons)
    assert len(seg) == 6 and (11.5, 0.5, 11.5, 1.5) not in seg
    assert nu.bordes_zona(np.zeros((3, 3), bool), lats, lons) == []
    assert len(nu.bordes_zona(np.ones((3, 3), bool), lats, lons)) == 12   # solo el perímetro de la grilla


# --- Demo sin internet (P7)
def test_demo_sin_red_usa_gfs_guardado(tmp_path, monkeypatch):
    import gfs_forecast

    def sin_red(*a, **k):
        raise ConnectionError("sin red")

    monkeypatch.setattr(datos, "CACHE", tmp_path)                    # sin caché
    monkeypatch.setattr(datos, "get_gfs_forecast", sin_red)          # red cortada
    monkeypatch.setattr(gfs_forecast.requests, "get", sin_red)
    casos, _ = datos.casos_demo()
    for f in casos:
        g = datos.gfs_noche_pasada(f, CFG | {"datos": CFG["datos"] | {"pausa_tras_fallo_s": 0}})
        assert g.origen == "sin_red" and "sin red" in g.error and g.X.shape[1:] == (17, 13, 4)
        assert set(nu.horas_noche(f, 18, 8)) <= set(g.times)          # toda la noche
        assert nu.utc_de(g.times[0]) <= nu.utc_de(nu.horas_noche(f, 18, 8)[0]) - timedelta(hours=2)   # ventana t-2
    with pytest.raises(ConnectionError):                              # una noche que no es caso: error claro
        datos.gfs_noche_pasada(date(2025, 6, 1), CFG | {"datos": CFG["datos"] | {"pausa_tras_fallo_s": 0}})


def test_archivo_demo_sin_red_pequeno_y_atribuido():
    d = _json.loads(datos.OFFLINE.read_text(encoding="utf-8"))
    assert datos.OFFLINE.stat().st_size < 1_000_000
    assert "Open-Meteo" in d["fuente"] and "CC BY 4.0" in d["fuente"] and "No es data de Kaggle" in d["fuente"]
    casos, _ = datos.casos_demo()
    assert sorted(d["noches"]) == sorted(c.isoformat() for c in casos)   # al día con los casos de demostración
    for n in d["noches"].values():
        assert set(n) == {"descargado", "times", "X"}                    # solo GFS de entrada, nada de WRF


def test_calibracion_de_otro_modelo_no_se_aplica():
    c = cal_sint()
    c.modelo = "unet_global_s01234"
    assert cb.para_estos_pesos(c, "gfs_global_s01234.pt")[0] is None
    assert "unet_global_s01234" in cb.para_estos_pesos(c, "gfs_global_s01234.pt")[1]
    c.modelo = "gfs_global_s01234"
    assert cb.para_estos_pesos(c, "models/gfs_global_s01234.pt")[0] is c


def test_app_sin_pesos_dice_que_faltan(monkeypatch, tmp_path):
    from streamlit.testing.v1 import AppTest
    monkeypatch.setattr(modelo, "RUTA", tmp_path / "gfs_global_s01234.pt")      # pesos ausentes
    at = AppTest.from_file(str(Path(modelo.__file__).with_name("streamlit_app.py")), default_timeout=60).run()
    assert not at.exception
    assert any(e.value.startswith("Falta `") and "gfs_global_s01234.pt" in e.value and "README" in e.value
               for e in at.error)
    assert not any("static.npz" in e.value for e in at.error)


def test_app_pesos_danados_sin_static_no_pide_static(monkeypatch, tmp_path):
    from streamlit.testing.v1 import AppTest
    f = tmp_path / "gfs_global_s01234.pt"
    f.write_bytes(b"pesos truncados")
    monkeypatch.setattr(modelo, "RUTA", f)
    monkeypatch.setattr(datos, "STATIC", tmp_path / "no_hay_static.npz")
    at = AppTest.from_file(str(Path(modelo.__file__).with_name("streamlit_app.py")), default_timeout=60).run()
    assert not at.exception
    assert any("dañados" in e.value for e in at.error) and not any("static.npz" in e.value for e in at.error)


def test_app_pesos_sin_relieve_pide_static(monkeypatch, tmp_path):
    import torch
    from streamlit.testing.v1 import AppTest
    f = tmp_path / "antiguos.pt"
    torch.save({"config": {}, "pesos": [], "norm": {}}, f)          # legibles, sin "static"
    monkeypatch.setattr(modelo, "RUTA", f)
    monkeypatch.setattr(datos, "STATIC", tmp_path / "no_hay_static.npz")
    at = AppTest.from_file(str(Path(modelo.__file__).with_name("streamlit_app.py")), default_timeout=60).run()
    assert not at.exception and any("static.npz" in e.value for e in at.error)


def test_pesos_sin_redes_dan_error_claro(tmp_path):
    import torch
    f = tmp_path / "vacio.pt"
    torch.save({"config": {}, "pesos": [], "norm": {}}, f)
    with pytest.raises(modelo.ModeloNoDisponible, match="ninguna red"):
        modelo.predecir(np.zeros((1, 3, 17, 13, 4), np.float32), ["2026070100"], STATIC, ruta=f)


# --- Sierra Clara: comparar pueblos y texto para voz
def test_km_h_desde_u_v():
    assert nu.km_h(3.0, 4.0) == pytest.approx(18.0)


def test_comparar_dos_lugares_traza_la_salida_del_modelo():
    claves = noche()
    Y = Y_fija(len(claves), t=5.0, rh=60.0, u=3.0, v=4.0)
    Y[:, 40:, :, 1] = 273.15 - 1.0                       # zona alta más fría
    a, b = parcela(nombre="Valle", lat=WLAT[10]), parcela(nombre="Alta", lat=WLAT[50])
    c = nu.comparar(a, b, Y, claves, STATIC, claves[10])
    va, vb = c["lugares"]
    assert va["t"] == pytest.approx(5.0) and vb["t"] == pytest.approx(-1.0)
    assert va["viento"] == pytest.approx(18.0) and va["rh"] == pytest.approx(60.0)
    assert c["diferencia"] == pytest.approx(6.0) and c["hora"] == nu.a_lima(claves[10])
    txt = nu.texto_comparacion(c)
    assert "Valle: 5.0 °C, viento de 18 km/h" in txt and "más frío en Alta" in txt
    assert f"{c['hora']:%H}:00 (hora de Perú)" in txt
    assert nu.comparar(a, b, Y, claves, STATIC, "2030010100") is None
    fuera = nu.comparar(a, parcela(nombre="Lejos", lat=0.0), Y, claves, STATIC, claves[0])
    assert fuera["diferencia"] is None and "fuera de la zona" in nu.texto_comparacion(fuera)


def test_texto_para_voz_sin_simbolos():
    v = nu.texto_para_voz("*Alta*: -1.5 °C · viento 8 km/h, humedad 60 %")
    assert v == "Alta : -1,5 grados viento 8 kilómetros por hora, humedad 60 por ciento"
