"""Pruebas de train/obs (solo biblioteca estándar + numpy/pandas; no necesitan datos de estaciones).

Uso (desde la raíz):  python -I -m unittest discover -s train/obs -p "test_*.py" -v
La prueba del contrato usa app/calibracion/calibracion_tmin.json si existe y data/static.npz si existe.
"""
import json
import math
import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parents[1]
sys.path[:0] = [str(AQUI), str(RAIZ / "train"), str(RAIZ / "app")]

import leer_obs  # noqa: E402
import ocr_dz4  # noqa: E402
import validar_obs  # noqa: E402


class LecturaBoletin(unittest.TestCase):
    def test_fila_con_valores_y_sin_dato(self):
        r = leer_obs.FILA.match("RECUAY -9.7293 -77.4537 3431 21.9 -1.8")
        self.assertEqual((r[1], leer_obs.num(r[2]), leer_obs.num(r[6])), ("RECUAY", -9.7293, -1.8))
        r = leer_obs.FILA.match("CABANA -8.3906 -78.0046 3364 - -")
        self.assertIsNone(leer_obs.num(r[6]))

    def test_nombre_compuesto_y_coma_decimal(self):
        r = leer_obs.FILA.match("PISCOBAMBA II -8,8704 -77,3507 3290 20,2 4,2")
        self.assertEqual(r[1], "PISCOBAMBA II")
        self.assertAlmostEqual(leer_obs.num(r[6]), 4.2)

    def test_codigos_faltantes(self):
        self.assertIsNone(leer_obs.num("-999.0"))
        self.assertIsNone(leer_obs.num("-888"))

    def test_dominio(self):
        self.assertTrue(leer_obs.dentro(-9.7293, -77.4537))      # Recuay
        self.assertFalse(leer_obs.dentro(-9.4337, -78.2083))     # Buenavista, en la costa
        self.assertFalse(leer_obs.dentro(-11.06, -77.55))        # Lima


class Plausibilidad(unittest.TestCase):
    def test_descarta_solo_lo_evidente(self):
        f = [dict(estacion="Pariacoto", tmin_c=v) for v in (11.0, 12.0, 11.5, 12.5, -0.9)]
        f += [dict(estacion="Pomabamba", tmin_c=v) for v in (6.0, 7.0, 6.5, -2.8)]
        ok, fuera = leer_obs.plausibles(f)
        self.assertEqual([(r["estacion"], r["tmin_c"]) for r in fuera], [("Pariacoto", -0.9)])
        self.assertEqual(len(ok), len(f) - 1)


class OCR(unittest.TestCase):
    CAT = {"Aija": dict(lat=-9.7816, lon=-77.6067, alt_m=3508), "Recuay": dict(lat=-9.7293, lon=-77.4537, alt_m=3431)}

    def test_identifica_por_coordenadas_aunque_el_nombre_falle(self):
        p = ocr_dz4.parsear(["HUARAZ", "AUA", "-9.7816", "-77.6067", "3508", "17.3", "1.3"], self.CAT)
        self.assertEqual((p["estacion"], p["tmax_c"], p["tmin_c"]), ("Aija", 17.3, 1.3))

    def test_descarta_si_falta_un_valor(self):
        self.assertIsNone(ocr_dz4.parsear(["RECUAY", "-9.7293", "-77.4537", "3431", "18.9"], self.CAT))

    def test_descarta_altura_distinta(self):
        self.assertIsNone(ocr_dz4.parsear(["RECUAY", "-9.7293", "-77.4537", "3430", "18.9", "3.5"], self.CAT))


class SerieNocturna(unittest.TestCase):
    def setUp(self):
        self.h = pd.date_range("2026-07-01 12:00", periods=26, freq="h")   # 12 UTC del 1 a 13 UTC del 2
        self.T = np.full(len(self.h), 10.0)

    def test_corregir_00utc_igual_que_la_app(self):
        T = self.T.copy()
        i = int(np.where(self.h.hour == 0)[0][0])
        T[i - 1], T[i], T[i + 1] = 4.0, -3.0, 6.0
        Z = validar_obs.corregir_00utc(T, self.h)
        self.assertEqual(Z[i], 5.0)
        self.assertEqual(T[i], -3.0)                                   # no modifica la entrada

    def test_corregir_00utc_sin_vecina_no_cambia(self):
        h = self.h.delete(int(np.where(self.h.hour == 23)[0][0]))     # falta 23 UTC
        T = np.arange(len(h), dtype=float)
        i = int(np.where(h.hour == 0)[0][0])
        self.assertEqual(validar_obs.corregir_00utc(T, h)[i], T[i])

    def test_ventanas(self):
        T = self.T.copy()
        T[np.where(self.h == pd.Timestamp("2026-07-02 11:00"))[0][0]] = -2.0   # 06:00 Lima
        self.assertEqual(validar_obs.tmin_noche(T, self.h, "2026-07-02", "SENAMHI"), -2.0)
        self.assertEqual(validar_obs.tmin_noche(T, self.h, "2026-07-02", "NOAA ISD KA1"), -2.0)
        self.assertEqual(validar_obs.tmin_app(T, self.h, "2026-07-02"), -2.0)

    def test_ventana_incompleta_da_nan(self):
        self.assertTrue(math.isnan(validar_obs.tmin_noche(self.T[:10], self.h[:10], "2026-07-02", "SENAMHI")))

    def test_bilineal_en_un_nodo(self):
        from gfs_forecast import LATS, LONS
        campo = np.arange(17 * 13, dtype=float).reshape(17, 13)
        self.assertAlmostEqual(validar_obs.bilineal(campo, LATS[5], LONS[7]), campo[5, 7])


class Calibracion(unittest.TestCase):
    def test_pav_es_creciente(self):
        import calibrar
        x, y = calibrar.pav(np.array([0.1, 0.2, 0.3, 0.4]), np.array([1.0, 0.0, 1.0, 1.0]))
        self.assertTrue(np.all(np.diff(y) >= 0))

    def test_phi(self):
        import calibrar
        self.assertAlmostEqual(float(calibrar.phi(0.0)), 0.5)
        self.assertAlmostEqual(float(calibrar.phi(1.2816)), 0.9, places=3)


class ContratoJSON(unittest.TestCase):
    RUTA = RAIZ / "app" / "calibracion" / "calibracion_tmin.json"
    CLAVES = {"version", "creado", "modelo", "fuente", "periodo", "ventana_tmin", "grilla", "sesgo_c", "sigma_c",
              "dist_estacion_km", "estaciones", "metodo", "metricas_cv", "prob_ajuste"}

    @unittest.skipUnless(RUTA.exists(), "no hay calibracion_tmin.json")
    def test_contrato_v1(self):
        j = json.loads(self.RUTA.read_text(encoding="utf8"))
        self.assertTrue(self.CLAVES <= set(j), self.CLAVES - set(j))
        self.assertEqual(j["version"].split(".")[0], "1")
        self.assertEqual(j["grilla"], "WRF 70x35, fila 0 = sur")
        for k in ("sesgo_c", "sigma_c", "dist_estacion_km"):
            a = np.array(j[k], dtype=float)
            self.assertEqual(a.shape, (70, 35), k)
            self.assertTrue(np.isfinite(a).all(), k)
        self.assertTrue((np.array(j["sigma_c"]) > 0).all())
        self.assertTrue((np.array(j["dist_estacion_km"]) >= 0).all())
        self.assertIn(j["prob_ajuste"]["tipo"], ("ninguno", "normal_sigma_escalada", "isotonica"))
        if j["prob_ajuste"]["tipo"] == "isotonica":
            self.assertTrue(np.all(np.diff(j["prob_ajuste"]["y"]) >= 0))

    @unittest.skipUnless(RUTA.exists(), "no hay calibracion_tmin.json")
    def test_sin_datos_crudos(self):
        """Solo metadatos públicos y estadísticas derivadas por estación (regla de datos)."""
        j = json.loads(self.RUTA.read_text(encoding="utf8"))
        for e in j["estaciones"]:
            self.assertEqual(set(e), {"nombre", "lat", "lon", "alt_m", "n_noches", "sesgo_c"})
        texto = self.RUTA.read_text(encoding="utf8")
        self.assertNotIn("tmin_c", texto)
        self.assertNotIn("\"obs\"", texto)

    @unittest.skipUnless(RUTA.exists() and (RAIZ / "data" / "static.npz").exists(), "faltan archivos")
    def test_distancia_cero_en_las_estaciones(self):
        j = json.loads(self.RUTA.read_text(encoding="utf8"))
        st = np.load(RAIZ / "data" / "static.npz")
        D = np.array(j["dist_estacion_km"])
        for e in j["estaciones"]:
            f, c = np.abs(st["wrf_lats"] - e["lat"]).argmin(), np.abs(st["wrf_lons"] - e["lon"]).argmin()
            self.assertLess(D[f, c], 3.0, e["nombre"])                   # la celda de la estación está a < 3 km


if __name__ == "__main__":
    unittest.main()
