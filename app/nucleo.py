"""Lógica de decisión, sin interfaz: horas, celdas, punto de rocío y niveles."""
from __future__ import annotations

import tomllib
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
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


def evaluar(parcela, Y, times, static, esperadas, cfg, desde=None):
    """Evalúa una parcela en las horas `esperadas` (UTC). `desde` omite las horas ya pasadas."""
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
    r.n = niveles(r.serie, um)
    r.i_min = int(r.serie["t"].argmin())
    # Con horas faltantes solo se afirma el riesgo que sí se ve; nunca se descarta la helada.
    nivel = int(r.n.max())
    r.nivel = PROTEGER if nivel == 2 else SIN_DATOS if r.faltan else VIGILAR if nivel == 1 else SIN_ALERTA
    if nivel:
        r.periodos = periodos_riesgo(r.claves, r.n == nivel)
    _explicar(r, um)
    return r


def _explicar(r, um):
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
    campos = dict(nombre=r.parcela["nombre"], horario=horario(r) if r.periodos else "",
                  tmin=texto_t(r.tmin))
    return plantillas[r.nivel].format(**campos)


def mensaje(resultados, fecha, plantillas, descarga, notas=()) -> str:
    """Texto para reenviar: encabezado, una línea por parcela, notas de estado y fuente."""
    out = [plantillas["encabezado"].format(fecha=texto_dia(fecha))]
    out += [linea(r, plantillas) for r in resultados]
    out += ["", *notas, plantillas["pie"].format(descarga=descarga)]
    return "\n".join(out)


def noches(desde_fecha: date, n: int) -> list[date]:
    return [desde_fecha + timedelta(days=k) for k in range(n)]
