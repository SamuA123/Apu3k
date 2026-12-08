"""Lógica de decisión, sin interfaz: horas, celdas, punto de rocío y niveles."""
from __future__ import annotations

import tomllib
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
import re
from pathlib import Path

import numpy as np

APP = Path(__file__).resolve().parent
LIMA = timezone(timedelta(hours=-5))          # Perú no usa horario de verano
PROTEGER, VIGILAR, SIN_ALERTA, SIN_DATOS, FUERA = "proteger", "vigilar", "sin_alerta", "sin_datos", "fuera"
ORDEN = {PROTEGER: 0, SIN_DATOS: 1, VIGILAR: 2, SIN_ALERTA: 3, FUERA: 4}
DIAS = ["lun", "mar", "mié", "jue", "vie", "sáb", "dom"]


def cargar_config(ruta=APP / "config.toml"):
    with open(ruta, "rb") as f:
        return tomllib.load(f)


# --- Horas -----------------------------------------------------------------
def utc_de(clave: str) -> datetime:
    return datetime.strptime(str(clave), "%Y%m%d%H").replace(tzinfo=timezone.utc)


def clave_de(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).strftime("%Y%m%d%H")


def a_lima(clave: str) -> datetime:
    return utc_de(clave).astimezone(LIMA)


def texto_dia(d) -> str:
    return f"{DIAS[d.weekday()]} {d.day:02d}/{d.month:02d}"


def texto_hora(dt: datetime) -> str:
    return f"{texto_dia(dt)} {dt.hour:02d}:00"


def noche_actual(ahora: datetime, fin: int) -> date:
    """Fecha en que empezó la noche. Antes de la hora de fin, sigue siendo la de ayer."""
    local = ahora.astimezone(LIMA)
    return local.date() - timedelta(days=1) if local.hour < fin else local.date()


def horas_noche(fecha: date, inicio: int, fin: int) -> list[str]:
    """Claves UTC de la noche que empieza en `fecha` (Lima) y termina a las `fin` del día siguiente."""
    a = datetime(fecha.year, fecha.month, fecha.day, inicio, tzinfo=LIMA)
    b = datetime(fecha.year, fecha.month, fecha.day, fin, tzinfo=LIMA) + timedelta(days=1)
    return [clave_de(a + timedelta(hours=k)) for k in range(int((b - a).total_seconds() // 3600) + 1)]


def ventanas(X, times, lags=(2, 1, 0)):
    """Ventanas del modelo por hora real, no por posición: (N, len(lags), 17, 13, 4).

    Para la hora t y cada desfase L usa la hora t-L (L negativo = hora futura). Si falta, usa la hora
    disponible más cercana a t-L yendo hacia t, como `ventanas` de train/validacion.py. Así un hueco
    del GFS no mezcla horas equivocadas."""
    X, times = np.asarray(X), np.asarray(times).astype(str)
    pos = {k: i for i, k in enumerate(times)}
    out = np.empty((len(X), len(lags)) + X.shape[1:], X.dtype)
    for i, k in enumerate(times):
        t = utc_de(k)
        for j, lag in enumerate(lags):
            paso = -1 if lag > 0 else 1
            for q in range(lag, 0 if lag > 0 else 1, paso) if lag != 0 else ():
                c = clave_de(t - timedelta(hours=q))
                if c in pos:
                    out[i, j] = X[pos[c]]
                    break
            else:
                out[i, j] = X[i]
    return out, times


# --- Espacio ---------------------------------------------------------------
def celda(lat, lon, lats, lons):
    """(fila, columna) de la celda más cercana, o None si cae fuera. Fila 0 = sur."""
    lats, lons = np.asarray(lats), np.asarray(lons)
    if not (np.isfinite(lat) and np.isfinite(lon)):
        return None
    for v, eje in ((lat, lats), (lon, lons)):
        medio = abs(eje[1] - eje[0]) / 2
        if not eje.min() - medio <= v <= eje.max() + medio:
            return None
    return int(np.abs(lats - lat).argmin()), int(np.abs(lons - lon).argmin())


def bordes_zona(mascara, lats, lons):
    """Segmentos (lon1, lat1, lon2, lat2) del contorno de las celdas True: cada lado que separa una celda
    True de una False o del borde de la grilla. Fila 0 = sur."""
    m = np.asarray(mascara, bool)
    lats, lons = np.asarray(lats, float), np.asarray(lons, float)
    dla, dlo = np.diff(lats).mean() / 2, np.diff(lons).mean() / 2
    seg = []
    nf, nc = m.shape
    for i, j in np.argwhere(m):
        la0, la1, lo0, lo1 = lats[i] - dla, lats[i] + dla, lons[j] - dlo, lons[j] + dlo
        if i == 0 or not m[i - 1, j]:
            seg.append((lo0, la0, lo1, la0))          # lado sur
        if i == nf - 1 or not m[i + 1, j]:
            seg.append((lo0, la1, lo1, la1))          # lado norte
        if j == 0 or not m[i, j - 1]:
            seg.append((lo0, la0, lo0, la1))          # lado oeste
        if j == nc - 1 or not m[i, j + 1]:
            seg.append((lo1, la0, lo1, la1))          # lado este
    return seg


# --- Física ----------------------------------------------------------------
def punto_rocio(t_c, rh):
    """Magnus (a = 17.625, b = 243.04 °C), T en °C y RH en %."""
    t_c, rh = np.asarray(t_c, float), np.clip(np.asarray(rh, float), 1, 100)
    g = np.log(rh / 100) + 17.625 * t_c / (243.04 + t_c)
    return 243.04 * g / (17.625 - g)


def rumbo(u, v) -> str:
    """De dónde viene el viento."""
    ang = (np.degrees(np.arctan2(-u, -v)) + 360) % 360
    nombres = ["norte", "noreste", "este", "sureste", "sur", "suroeste", "oeste", "noroeste"]
    return nombres[int((ang + 22.5) // 45) % 8]


def serie_celda(Y, fila, col):
    """Series horarias de una celda a partir de las 4 salidas del modelo."""
    rh, t, u, v = (np.asarray(Y[:, fila, col, k], float) for k in range(4))
    rh, t = np.clip(rh, 0, 100), t - 273.15
    return dict(t=t, rh=rh, rocio=punto_rocio(t, rh), viento=np.hypot(u, v), u=u, v=v)


# --- Decisión --------------------------------------------------------------
def calibrar_serie(s, sesgo):
    """Desplaza la T horaria en -sesgo. Conserva la humedad del aire (punto de rocío) y recalcula la RH;
    si el rocío queda sobre la nueva T, el aire está saturado (RH 100 %, rocío = T)."""
    a, b = 17.625, 243.04
    t = s["t"] - sesgo
    td = np.minimum(s["rocio"], t)
    rh = np.clip(100 * np.exp(a * td / (b + td) - a * t / (b + t)), 0, 100)
    return dict(s, t=t, rocio=td, rh=rh)


def niveles_prob(s, sigma, um, pc):
    """0 sin alerta, 1 vigilar, 2 proteger, por probabilidad de helada en cada hora (Normal(T, sigma)).
    Como la probabilidad crece al bajar T, el nivel de la noche es el de su hora más fría."""
    from calibracion import prob_bajo
    p0 = prob_bajo(um["t_proteger_c"], s["t"], sigma)
    pu = prob_bajo(um["t_vigilar_c"], s["t"], sigma)
    n = np.where((p0 >= pc["vigilar_p_helada"]) | (pu >= pc["vigilar_p_umbral"]), 1, 0)
    n[p0 >= pc["proteger_p_helada"]] = 2
    return n


def niveles(s, um):
    """0 sin alerta, 1 vigilar, 2 proteger. El aire calmado y seco sube de vigilar a proteger."""
    frio = s["t"] <= um["t_vigilar_c"]
    calma_seco = (s["viento"] < um["viento_calma_ms"]) & (s["rocio"] <= um["rocio_seco_c"])
    n = np.where(frio, 1, 0)
    n[frio & calma_seco] = 2
    n[s["t"] <= um["t_proteger_c"]] = 2
    return n


@dataclass
class Resultado:
    parcela: dict
    nivel: str
    celda: tuple | None = None
    altura_celda: float | None = None
    claves: list = field(default_factory=list)      # horas evaluadas, UTC
    serie: dict | None = None
    n: np.ndarray | None = None
    faltan: int = 0
    i_min: int | None = None
    avisos: list = field(default_factory=list)
    porque: list = field(default_factory=list)
    periodos: list = field(default_factory=list)    # [(inicio, fin, sigue)] en hora de Lima
    cal: dict | None = None                         # calibración aplicada (sesgo, sigma, p0, pu, rango, estación)

    @property
    def tmin(self):
        return None if self.i_min is None else float(self.serie["t"][self.i_min])


def periodos_riesgo(claves, marca):
    """Tramos contiguos con riesgo. `sigue` = después ya no hay dato que muestre el final."""
    h, out, ini = [utc_de(k) for k in claves], [], None
    for i, m in enumerate(marca):
        if not m:
            continue
        ini = i if ini is None else ini
        ultimo = i == len(h) - 1
        salto = not ultimo and h[i + 1] - h[i] > timedelta(hours=1)
        if ultimo or salto or not marca[i + 1]:
            sigue = ultimo or salto
            fin = h[i] if sigue else h[i + 1]
            out.append((h[ini].astimezone(LIMA), fin.astimezone(LIMA), sigue))
            ini = None
    return out


def niveles_lejos(s, um, ref_celda):
    """Regla prudente sin estación cercana (PENDIENTE): la T del modelo sin calibrar puede desviarse varios
    grados, así que se usa para comparar noches. Proteger si llega a t_proteger_c; Vigilar si llega a
    t_vigilar_c o si la noche está entre las más frías de esa celda (ref_celda = percentil de referencia)."""
    n = np.where(s["t"] <= um["t_vigilar_c"], 1, 0)
    if ref_celda is not None:
        n[s["t"] <= ref_celda] = 1
    n[s["t"] <= um["t_proteger_c"]] = 2
    return n


def evaluar(parcela, Y, times, static, esperadas, cfg, desde=None, cal=None, ref=None):
    """Evalúa una parcela en las horas `esperadas` (UTC). `desde` omite las horas ya pasadas.
    Con `cal` (Calibracion): cerca de una estación corrige la T y decide por probabilidad; lejos, usa la T sin
    calibrar con la regla prudente `niveles_lejos` (`ref`: rejilla 70x35 de la Tmin de referencia del modelo)."""
    um = cfg["umbrales"]
    c = celda(parcela["lat"], parcela["lon"], static["wrf_lats"], static["wrf_lons"])
    if c is None:
        return Resultado(parcela, FUERA)
    r = Resultado(parcela, SIN_DATOS, c, float(static["dem"][c]))
    alt = parcela.get("altura")
    if alt is not None and abs(alt - r.altura_celda) >= um["dif_altura_m"]:
        mas = "más alta" if r.altura_celda > alt else "más baja"
        r.avisos.append(f"La celda de 3 km está {abs(alt - r.altura_celda):.0f} m {mas} que la parcela "
                        f"({r.altura_celda:.0f} m frente a {alt:.0f} m): la temperatura real puede diferir.")
    if desde is not None:
        esperadas = [k for k in esperadas if utc_de(k) >= desde]
    pos = {k: i for i, k in enumerate(np.asarray(times).astype(str))}
    r.claves = [k for k in esperadas if k in pos]
    r.faltan = len(esperadas) - len(r.claves)
    if not r.claves:
        return r
    r.serie = serie_celda(Y[[pos[k] for k in r.claves]], *c)
    if cal is None:
        r.n = niveles(r.serie, um)
    else:
        from calibracion import estacion_cercana, prob_bajo, z_central
        pc = cfg["probabilidad"]
        nombre, km_est = estacion_cercana(cal, parcela["lat"], parcela["lon"])
        dist = float(cal.dist[c])          # distancia de la celda, la misma que define la zona calibrada del mapa
        # La validación dejando una estación fuera muestra que el sesgo no se transfiere: solo se calibra cerca.
        if dist < pc["max_km_confiable"] and cal.prob_valida:
            sesgo, sigma = float(cal.sesgo[c]), float(cal.sigma[c])
            r.serie = calibrar_serie(r.serie, sesgo)
            r.n = niveles_prob(r.serie, sigma, um, pc)
            tmin, z = float(r.serie["t"].min()), z_central(pc["intervalo"])
            r.cal = dict(confiable=True, sesgo=sesgo, sigma=sigma, bajo=tmin - z * sigma, alto=tmin + z * sigma,
                         p0=float(prob_bajo(um["t_proteger_c"], tmin, sigma)),
                         pu=float(prob_bajo(um["t_vigilar_c"], tmin, sigma)), estacion=nombre, km=km_est)
        else:
            refc = None if ref is None else float(ref[c])
            r.n = niveles_lejos(r.serie, um, refc)
            r.cal = dict(confiable=False, estacion=nombre, km=km_est, ref=refc)
            r.avisos.append(cfg["textos"]["sin_estacion"].format(estacion=nombre, km=f"{km_est:.0f}"))
    r.i_min = int(r.serie["t"].argmin())
    # Con horas faltantes solo se afirma el riesgo que sí se ve; nunca se descarta la helada.
    nivel = int(r.n.max())
    r.nivel = PROTEGER if nivel == 2 else SIN_DATOS if r.faltan else VIGILAR if nivel == 1 else SIN_ALERTA
    if nivel:
        r.periodos = periodos_riesgo(r.claves, r.n == nivel)
    _explicar(r, um)
    return r


def _explicar(r, um):
    if r.cal and r.cal["confiable"]:
        return _explicar_cal(r, um)
    if r.cal:
        return _explicar_lejos(r, um)
    s, i = r.serie, r.i_min
    t, td, w = s["t"][i], s["rocio"][i], s["viento"][i]
    r.porque.append(f"Mínima de {t:.1f} °C a las {a_lima(r.claves[i]):%H}:00, en la celda de 3 km.")
    if t <= um["t_vigilar_c"]:
        if t - td <= um["brecha_escarcha_c"]:
            r.porque.append(f"Punto de rocío de {td:.1f} °C, casi igual a la temperatura (humedad {s['rh'][i]:.0f} %): "
                            "si hiela, puede verse escarcha.")
        else:
            r.porque.append(f"Punto de rocío de {td:.1f} °C, {t - td:.1f} °C bajo la temperatura "
                            f"(humedad {s['rh'][i]:.0f} %): si hiela, podría no verse escarcha.")
        if w < um["viento_calma_ms"]:
            r.porque.append(f"Viento calmado ({w:.1f} m/s): sin viento que mezcle el aire, el frío se acumula cerca del suelo.")
        else:
            r.porque.append(f"Viento de {w:.1f} m/s desde el {rumbo(s['u'][i], s['v'][i])}: el aire se mezcla más.")
    if (r.n == 2).any() and not (s["t"] <= um["t_proteger_c"]).any():
        r.porque.append("No llega al umbral de helada, pero sube a Proteger porque el aire está frío, calmado y seco.")


def texto_prob(p) -> str:
    """Probabilidad redondeada a decenas, sin 0 % ni 100 %: es una estimación, no una certeza."""
    return "menos de 10 %" if p < 0.1 else "más de 90 %" if p > 0.9 else f"alrededor de {round(p * 10) * 10} %"


def _explicar_lejos(r, um):
    s, i, k = r.serie, r.i_min, r.cal
    t = s["t"][i]
    r.porque.append(f"Mínima del modelo sin calibrar: {texto_t(t)} °C a las {a_lima(r.claves[i]):%H}:00. Sin estación "
                    "cercana no se puede corregir: úsela para comparar noches y zonas, no como valor exacto.")
    if k.get("ref") is not None:
        fria = t <= k["ref"]
        r.porque.append(f"En el invierno de 2026, una de cada cuatro noches de esta celda bajó de {texto_t(k['ref'])} °C "
                        f"según el modelo: esta noche {'está' if fria else 'no está'} entre las más frías.")
    if t <= um["t_vigilar_c"]:
        brecha = t - s["rocio"][i]
        r.porque.append("Aire cerca de saturarse: si hiela, probable helada blanca (con escarcha)."
                        if brecha <= um["brecha_escarcha_c"] else
                        "Aire seco: si hiela, probable helada negra (sin escarcha visible), que también daña.")
    w = s["viento"][i]
    if w < um["viento_calma_ms"]:
        r.porque.append(f"Viento calmado ({w:.1f} m/s): sin viento que mezcle el aire, el frío se acumula cerca del suelo.")
    r.porque.append(f"Estación más cercana: {k['estacion']}, a {k['km']:.0f} km: demasiado lejos para calibrar.")


def _explicar_cal(r, um):
    s, i, k = r.serie, r.i_min, r.cal
    t, td, w = s["t"][i], s["rocio"][i], s["viento"][i]
    direccion = "más cálido" if k["sesgo"] > 0 else "más frío"
    r.porque.append(f"Mínima esperada {texto_t(t)} °C a las {a_lima(r.claves[i]):%H}:00 (probable entre "
                    f"{texto_t(k['bajo'])} y {texto_t(k['alto'])} °C). Es la salida del modelo de 3 km corregida con "
                    f"estaciones: aquí el modelo suele salir {abs(k['sesgo']):.1f} °C {direccion}.")
    r.porque.append(f"Probabilidad estimada de helada (0 °C o menos): {texto_prob(k['p0'])}.")
    if t - td <= um["brecha_escarcha_c"]:
        r.porque.append(f"Punto de rocío de {texto_t(td)} °C, cerca de la temperatura: si hiela, probable helada "
                        "blanca (con escarcha).")
    else:
        r.porque.append(f"Punto de rocío de {texto_t(td)} °C, {t - td:.1f} °C bajo la temperatura: aire seco. Si hiela, "
                        "probable helada negra (sin escarcha visible), que también daña.")
    if w < um["viento_calma_ms"]:
        r.porque.append(f"Viento calmado ({w:.1f} m/s): sin viento que mezcle el aire, el frío se acumula cerca del suelo.")
    else:
        r.porque.append(f"Viento de {w:.1f} m/s desde el {rumbo(s['u'][i], s['v'][i])}: el aire se mezcla más.")
    r.porque.append(f"Calibrado con la estación {k['estacion']}, a {k['km']:.0f} km.")


def texto_periodo(r) -> str:
    """Primera y última hora de riesgo, en hora de Lima."""
    a, (_, b, sigue) = r.periodos[0][0], r.periodos[-1]
    if a == b:
        return f"desde las {a:%H}:00"
    return f"{a:%H}:00 a al menos {b:%H}:00" if sigue else f"{a:%H}:00 a {b:%H}:00"


def texto_tramos(r) -> str:
    """Detalle cuando el riesgo se interrumpe dentro de la noche."""
    return "; ".join(f"{a:%H}:00" if a == b else f"{a:%H}:00 a {b:%H}:00" for a, b, _ in r.periodos)


def corregir_00utc(Y, times):
    """Reemplaza cada hora 00 UTC por el promedio de 23 y 01 UTC (las 4 variables).

    Devuelve (Y corregido, horas 00 UTC que no se pudieron corregir por faltar una vecina).
    No modifica Y."""
    times = np.asarray(times).astype(str)
    pos = {k: i for i, k in enumerate(times)}
    Y, sin_corregir = np.array(Y, copy=True), []
    for i, k in enumerate(times):
        if not k.endswith("00"):
            continue
        t = utc_de(k)
        a, b = pos.get(clave_de(t - timedelta(hours=1))), pos.get(clave_de(t + timedelta(hours=1)))
        if a is None or b is None:
            sin_corregir.append(k)
        else:
            Y[i] = (Y[a] + Y[b]) / 2
    return Y, sin_corregir


def gfs_grueso(X, static):
    """GFS en bilineal a la grilla de 3 km, sin usar el relieve ni el modelo. Solo referencia."""
    from ejemplo_producto import _interpolar_a_wrf
    return _interpolar_a_wrf(np.asarray(X, np.float32), static["wrf_lats"], static["wrf_lons"])


def idiomas(cfg) -> dict:
    """Idiomas del mensaje con todas sus plantillas completas."""
    nombres = {"es": "Español", "qu": "Quechua"}
    return {k: nombres.get(k, k) for k, v in cfg["mensaje"].items()
            if isinstance(v, dict) and all(str(x).strip() for x in v.values())}


def horario(r) -> str:
    """Horario para el mensaje: 'de 01:00 a 06:00', 'de 01:00 hasta al menos 08:00' o 'desde las 01:00'."""
    a, (_, b, sigue) = r.periodos[0][0], r.periodos[-1]
    if a == b:
        return f"desde las {a:%H}:00"
    return f"de {a:%H}:00 hasta al menos {b:%H}:00" if sigue else f"de {a:%H}:00 a {b:%H}:00"


def texto_t(t) -> str:
    """Un decimal, sin '-0.0': la cifra nunca contradice un umbral entero."""
    return "" if t is None else f"{round(t, 1) + 0.0:.1f}"


def linea(r, plantillas) -> str:
    if r.tmin is None:
        minima = ""
    elif r.cal and r.cal["confiable"]:
        minima = plantillas["minima_cal"].format(tmin=texto_t(r.tmin), bajo=texto_t(r.cal["bajo"]),
                                                 alto=texto_t(r.cal["alto"]))
    elif r.cal:
        minima = plantillas["minima_lejos"].format(tmin=texto_t(r.tmin))
    else:
        minima = plantillas["minima"].format(tmin=texto_t(r.tmin))
    campos = dict(nombre=r.parcela["nombre"], horario=horario(r) if r.periodos else "", minima=minima)
    return plantillas[r.nivel].format(**campos)


def mensaje(resultados, fecha, plantillas, descarga, notas=(), calibrado=False) -> str:
    """Texto para reenviar: encabezado, una línea por parcela, notas de estado y fuente."""
    out = [plantillas["encabezado"].format(fecha=texto_dia(fecha))]
    out += [linea(r, plantillas) for r in resultados]
    pie = plantillas["pie_cal" if calibrado else "pie"].format(descarga=descarga)
    out += ["", *notas, pie]
    return "\n".join(out)


def notas_estado(cfg, pasada, origen, calibrado) -> list[str]:
    """Notas de estado del mensaje (las mismas en la app Streamlit y en api_alerta.py)."""
    notas = [] if calibrado else ["Sin calibrar con estaciones: la mínima puede estar varios grados desviada."]
    if cfg["revision_agronomica"] == "PENDIENTE":
        notas.append("Umbrales pendientes de revisión agronómica.")
    if pasada:
        notas.append("Noche pasada, solo de demostración.")
        if origen == "sin_red":
            notas.append("Sin conexión: datos guardados del caso.")
    elif origen == "respaldo":
        notas.append("Con datos de respaldo: el pronóstico no es el más reciente.")
    return notas


# --- Lenguaje simple (app móvil, voz y notificación) -------------------------
# Sin jerga: nada de umbral, calibrado, GFS ni porcentajes. Mismo texto en la API y en cualquier cliente.
DIAS_LARGOS = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre",
         "noviembre", "diciembre"]
COLOR = {PROTEGER: "rojo", VIGILAR: "ambar", SIN_ALERTA: "verde", SIN_DATOS: "gris", FUERA: "gris"}
ACCION = {PROTEGER: "Proteja sus plantas", VIGILAR: "Esté atento", SIN_ALERTA: "Noche tranquila",
          SIN_DATOS: "No se sabe si helará. Esté atento", FUERA: "Este lugar está fuera de la zona"}


def entero(t) -> int:
    """Redondeo a entero con las mitades hacia arriba (−0.4 → 0, −0.5 → 0, −0.6 → −1, 2.5 → 3)."""
    import math
    return int(math.floor(float(t) + 0.5))


def grados_palabras(t):
    """'2 grados', '1 grado', '0 grados', '1 grado bajo cero', '3 grados bajo cero' (o None)."""
    if t is None:
        return None
    n = entero(t)
    base = f"{abs(n)} grado" + ("" if abs(n) == 1 else "s")
    return base + (" bajo cero" if n < 0 else "")


def hora_palabras(dt: datetime) -> str:
    """Hora local en palabras: 'a la medianoche', 'a la 1 de la mañana', 'a las 5 de la mañana', 'al mediodía',
    'a las 3 de la tarde', 'a las 11 de la noche'. Mañana 1–11, tarde 13–18, noche 19–23."""
    h = dt.hour
    if h == 0:
        return "a la medianoche"
    if h == 12:
        return "al mediodía"
    parte = "de la mañana" if h < 12 else "de la tarde" if h <= 18 else "de la noche"
    h12 = h if h < 12 else h - 12
    return f"{'a la' if h12 == 1 else 'a las'} {h12} {parte}"


def probabilidad_palabras(p, cfg):
    if p is None:
        return None
    c = cfg["simple"]
    return "poco probable" if p < c["poco_hasta"] else "probable" if p < c["probable_hasta"] else "muy probable"


def dia_palabras(fecha: date, cuando: str) -> str:
    """cuando: 'hoy' -> 'esta noche, martes 8 de diciembre'; 'manana' -> 'mañana en la noche, miércoles 9 de
    diciembre'; otro (noche pasada) -> 'la noche del lunes 6 de julio'."""
    d = f"{DIAS_LARGOS[fecha.weekday()]} {fecha.day} de {MESES[fecha.month - 1]}"
    return {"hoy": f"esta noche, {d}", "manana": f"mañana en la noche, {d}"}.get(cuando, f"la noche del {d}")


def textos_simples(r, fecha: date, cuando: str, cfg) -> dict:
    """Campos en lenguaje simple para un Resultado (ver dia_palabras para `cuando`)."""
    p = r.cal["p0"] if r.cal and r.cal.get("confiable") else None
    prob = probabilidad_palabras(p, cfg)
    cuando_corto = {"hoy": "esta noche", "manana": "mañana en la noche"}.get(cuando, dia_palabras(fecha, cuando))
    prefijo = {"hoy": "ESTA NOCHE ", "manana": "MAÑANA EN LA NOCHE "}.get(cuando, "")
    titulo = {PROTEGER: prefijo + "HIELA", VIGILAR: "PUEDE HELAR", SIN_ALERTA: "NO HIELA",
              SIN_DATOS: "SIN DATOS", FUERA: "FUERA DE LA ZONA"}[r.nivel]
    hora = None if r.i_min is None else hora_palabras(a_lima(r.claves[r.i_min]))
    tmin = grados_palabras(r.tmin)
    lugar = r.parcela["nombre"]
    # Lo que se afirma depende de la probabilidad cuando la hay; sin ella, solo "puede helar".
    extra = ""
    if r.nivel == PROTEGER:
        que = ("es muy probable que hiele" if prob == "muy probable" else
               "es probable que hiele" if prob == "probable" else "puede helar")
    elif r.nivel == VIGILAR:
        que = "puede helar"
        extra = ", aunque es poco probable" if prob == "poco probable" else ""
    elif r.nivel == SIN_ALERTA:
        que = "no se espera helada"
    elif r.nivel == SIN_DATOS:
        que = "faltan datos para saber si hiela"
    else:
        que = "no hay pronóstico porque está fuera de la zona"
    frase = f"Sierra Clara: {cuando_corto} {que} en {lugar}{extra}."
    if tmin and hora and r.nivel != FUERA:
        frase += f" Lo más frío será {tmin}, {hora}."
    frase += f" {ACCION[r.nivel]}."
    return dict(titulo_simple=titulo, accion_simple=ACCION[r.nivel], color=COLOR[r.nivel], hora_palabras=hora,
                tmin_palabras=tmin, probabilidad_palabras=prob, dia_palabras=dia_palabras(fecha, cuando),
                frase_simple=frase)


def noches(desde_fecha: date, n: int) -> list[date]:
    return [desde_fecha + timedelta(days=k) for k in range(n)]


# --- Comparar dos pueblos (vista "Comparar") -------------------------------
def km_h(u, v) -> float:
    """Velocidad del viento en km/h a partir de U y V en m/s: 3,6 · √(U² + V²)."""
    return float(3.6 * np.hypot(u, v))


def comparar(pa, pb, Y, times, static, clave):
    """Valores del modelo (sin calibrar) de dos lugares a la misma hora UTC `clave`.
    Devuelve None si la hora no está; un lugar fuera de la rejilla queda con valores None."""
    pos = {k: i for i, k in enumerate(np.asarray(times).astype(str))}
    if clave not in pos:
        return None
    out = {"clave": clave, "hora": a_lima(clave), "lugares": []}
    for p in (pa, pb):
        c = celda(p["lat"], p["lon"], static["wrf_lats"], static["wrf_lons"])
        d = {"nombre": p["nombre"], "celda": c, "t": None, "rh": None, "viento": None}
        if c is not None:
            rh, t, u, v = (float(Y[pos[clave], c[0], c[1], k]) for k in range(4))
            d.update(t=t - 273.15, rh=float(np.clip(rh, 0, 100)), viento=km_h(u, v),
                     altura=float(static["dem"][c]))
        out["lugares"].append(d)
    a, b = out["lugares"]
    out["diferencia"] = None if a["t"] is None or b["t"] is None else abs(a["t"] - b["t"])
    return out


def texto_comparacion(c) -> str:
    """Frase para compartir; cada número sale de la salida del modelo (T − 273,15; hora UTC−5)."""
    h = c["hora"]
    partes = []
    for d in c["lugares"]:
        if d["t"] is None:
            partes.append(f"{d['nombre']}: fuera de la zona del modelo")
        else:
            partes.append(f"{d['nombre']}: {texto_t(d['t'])} °C, viento de {d['viento']:.0f} km/h, "
                          f"humedad {d['rh']:.0f} %")
    out = [f"El {texto_dia(h)}, a las {h.hour:02d}:00 (hora de Perú), el modelo de 3 km estima:", *partes]
    if c["diferencia"] is not None:
        a, b = c["lugares"]
        frio = a if a["t"] < b["t"] else b
        out.append(f"Diferencia estimada: {texto_t(c['diferencia'])} °C"
                   + ("." if c["diferencia"] < 0.05 else f"; más frío en {frio['nombre']}."))
    out.append("Modelo Apu3k sin calibrar con estaciones (GFS de Open-Meteo).")
    return "\n".join(out)


def texto_para_voz(texto: str) -> str:
    """El mismo texto, sin símbolos que el lector de voz pronuncia mal."""
    t = texto.replace("°C", " grados").replace("km/h", " kilómetros por hora").replace("%", " por ciento")
    for s in ("*", "_", "`", "·"):
        t = t.replace(s, " ")
    t = re.sub(r"(\d)\.(\d)", r"\1,\2", t)
    return " ".join(t.split())
