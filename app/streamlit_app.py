"""Sierra Clara: ¿protejo esta noche? Asistente local de heladas para promotores agrarios de Áncash.

Ejecutar desde la raíz del repositorio:  streamlit run app/streamlit_app.py
"""
import json
from datetime import date, datetime, timedelta, timezone

import altair as alt
import numpy as np
import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

import calibracion as cb
import datos
import modelo
import nucleo as nu

st.set_page_config(page_title="Sierra Clara · alerta de heladas", page_icon=":material/ac_unit:", layout="centered")

TITULOS = {nu.PROTEGER: "Proteger", nu.VIGILAR: "Vigilar", nu.SIN_ALERTA: "Sin alerta",
           nu.SIN_DATOS: "Sin datos suficientes", nu.FUERA: "Fuera de la zona"}
ICONOS = {nu.PROTEGER: ":material/ac_unit:", nu.VIGILAR: ":material/visibility:",
          nu.SIN_ALERTA: ":material/check_circle:", nu.SIN_DATOS: ":material/help:",
          nu.FUERA: ":material/location_off:"}
COLORES = {nu.PROTEGER: "red", nu.VIGILAR: "orange", nu.SIN_ALERTA: "green", nu.SIN_DATOS: "gray", nu.FUERA: "gray"}
HOY, MANANA, PASADA = "Esta noche", "Mañana", "Fecha pasada"
AVISOS_SENAMHI = "https://www.senamhi.gob.pe/?p=aviso-meteorologico"


def ruta_pesos():
    r = modelo.RUTA
    return r.relative_to(modelo.RAIZ).as_posix() if r.is_relative_to(modelo.RAIZ) else str(r)


@st.cache_resource(show_spinner=False)
def static_cargado(mtime, mtime_pesos):
    return datos.cargar_static()


@st.cache_resource(show_spinner=False)
def calibracion_cargada(mtime):
    return cb.cargar()


@st.cache_resource(show_spinner=False)
def referencia_cargada(mtime, percentil):
    return cb.cargar_referencia(percentil)


@st.cache_data(show_spinner="Calculando mapas de 3 km…", max_entries=6)
def mapas(clave, modelo_version, _gfs, _static):
    """Las 4 salidas del modelo para todas las horas descargadas."""
    Xw, times = nu.ventanas(_gfs.X, _gfs.times, modelo.lags(_static))
    return modelo.predecir(Xw, times, _static), times


def grafico_parcela(r, um):
    horas = [nu.a_lima(k).replace(tzinfo=None) for k in r.claves]
    df = pd.DataFrame({"hora": horas, "Temperatura": r.serie["t"], "Punto de rocío": r.serie["rocio"]})
    largo = df.melt("hora", var_name="serie", value_name="valor")
    x = alt.X("hora:T", title=None, axis=alt.Axis(format="%H:00", labelOverlap=True))
    lineas = alt.Chart(largo).mark_line(point=True).encode(
        x=x, y=alt.Y("valor:Q", title="°C", scale=alt.Scale(zero=False)),
        color=alt.Color("serie:N", title=None, scale=alt.Scale(range=["#D1495B", "#3E7CB1"],
                        domain=["Temperatura", "Punto de rocío"]), legend=alt.Legend(orient="top")),
        tooltip=[alt.Tooltip("hora:T", format="%H:00", title="Hora"), "serie:N",
                 alt.Tooltip("valor:Q", format=".1f", title="°C")])
    regla = alt.Chart(pd.DataFrame({"y": [um["t_proteger_c"]]})).mark_rule(strokeDash=[5, 4], color="#8A97A6", strokeWidth=2).encode(y="y:Q")
    return (lineas + regla).properties(height=220)


def contraste(resultados, gruesos, calibrado):
    filas, cambian = [], 0
    for r in resultados:
        g = gruesos[r.parcela["id"]]
        if r.serie is None:
            continue
        cambia = g.nivel != r.nivel
        cambian += cambia
        col = "3 km calibrado" if calibrado else "3 km"
        filas.append({"Parcela": r.parcela["nombre"], "GFS": f"{g.tmin:.1f} °C · {TITULOS[g.nivel]}",
                      col: f"{r.tmin:.1f} °C · {TITULOS[r.nivel]}", "¿Cambia?": "Sí" if cambia else "No"})
    if not filas:
        return
    with st.expander(f"GFS grueso y modelo de 3 km: cambia en {cambian} de {len(filas)}",
                     icon=":material/compare_arrows:"):
        st.table(pd.DataFrame(filas).set_index("Parcela"), alt="Mínima y decisión con GFS y con el modelo de 3 km")
        st.caption("Referencia: GFS de Open-Meteo en bilineal, sin corrección nuestra por altura (Open-Meteo ya ajusta "
                   "cada punto a su altura) y sin calibrar. Que difieran no demuestra cuál acierta.")
        if calibrado:
            st.caption("Lo calibrado con estaciones es la salida del modelo de 3 km (su temperatura). La humedad y el "
                       "viento siguen saliendo del modelo y sirven para distinguir helada blanca o negra.")


def tarjeta(r, cfg):
    with st.container(border=True):
        with st.container(horizontal=True, vertical_alignment="center", horizontal_alignment="distribute"):
            st.markdown(f"**{r.parcela['nombre']}**")
            st.badge(TITULOS[r.nivel], icon=ICONOS[r.nivel], color=COLORES[r.nivel])
        if r.periodos:
            per = nu.texto_periodo(r)
            st.subheader(per[0].upper() + per[1:] if per.startswith("desde") else f"De {per}", anchor=False)
            if len(r.periodos) > 1:
                st.caption(f"Con pausas. Horas de riesgo: {nu.texto_tramos(r)}.")
        st.markdown(cfg["textos"][r.nivel])
        if r.nivel == nu.FUERA:
            return
        if r.faltan:
            st.caption(f":material/warning: Faltan {r.faltan} horas de esta noche en el pronóstico.")
        for a in r.avisos:
            st.warning(a, icon=":material/terrain:")
        if r.serie is None:
            return
        i = r.i_min
        with st.container(horizontal=True):
            etiqueta = ("Mínima esperada" if r.cal["confiable"] else "Mínima del modelo") if r.cal else "Mínima"
            st.metric(etiqueta, f"{r.tmin:.1f} °C", width="content")
            st.metric("Humedad", f"{r.serie['rh'][i]:.0f} %", width="content")
            st.metric("Punto de rocío", f"{r.serie['rocio'][i]:.1f} °C", width="content")
            st.metric("Viento", f"{r.serie['viento'][i]:.1f} m/s", width="content")
        if r.cal and r.cal["confiable"]:
            st.markdown(f"Probable entre **{nu.texto_t(r.cal['bajo'])} y {nu.texto_t(r.cal['alto'])} °C**. "
                        f"Probabilidad de helada: {nu.texto_prob(r.cal['p0'])}.")
        st.caption(f"Valores a la hora más fría ({nu.texto_hora(nu.a_lima(r.claves[i]))}). "
                   f"Viento desde el {nu.rumbo(r.serie['u'][i], r.serie['v'][i])}."
                   + (f" Calibrado con la estación {r.cal['estacion']}, a {r.cal['km']:.0f} km."
                      if r.cal and r.cal["confiable"] else ""))
        with st.expander("Por qué y hora por hora", icon=":material/query_stats:"):
            for p in r.porque:
                st.markdown(f"- {p}")
            st.altair_chart(grafico_parcela(r, cfg["umbrales"]),
                            alt=f"Temperatura y punto de rocío por hora en {r.parcela['nombre']}")
            st.caption(f"Celda de 3 km a {r.altura_celda:.0f} m. Línea punteada: 0 °C."
                       + (" Temperatura calibrada con estaciones." if r.cal else ""))


def mapa_minima(Y, times, claves, static, parcelas, cfg, cal=None):
    """Tmin del modelo SIN calibrar en todo el dominio (sin saltos), con el contorno de la zona calibrada y las
    estaciones rotuladas con su sesgo. La Tmin calibrada se muestra solo en las tarjetas de las parcelas."""
    pos = {k: i for i, k in enumerate(times)}
    idx = [pos[k] for k in claves if k in pos]
    if not idx:
        st.info("No hay horas de esta noche en los datos descargados.")
        return
    tmin = Y[idx][..., 1].min(0) - 273.15
    km = cfg["probabilidad"]["max_km_confiable"]
    cerca = (cal.dist < km) if cal is not None and cal.prob_valida else np.zeros_like(tmin, bool)
    LA, LO = np.meshgrid(static["wrf_lats"], static["wrf_lons"], indexing="ij")
    dla, dlo = (np.diff(static[k]).mean() / 2 for k in ("wrf_lats", "wrf_lons"))
    df = pd.DataFrame({"lat": (LA - dla).ravel(), "lat2": (LA + dla).ravel(), "lon": (LO - dlo).ravel(),
                       "lon2": (LO + dlo).ravel(), "t": tmin.ravel().round(1), "alt": static["dem"].ravel().round(),
                       "zona": np.where(cerca.ravel(), f"con estación a menos de {km:.0f} km", "sin estación cercana")})
    ex, ey = alt.Scale(zero=False, nice=False), alt.Scale(zero=False, nice=False)
    capas = alt.Chart(df).mark_rect().encode(
        x=alt.X("lon:Q", scale=ex, title="Longitud"), x2="lon2:Q", y=alt.Y("lat:Q", scale=ey, title="Latitud"),
        y2="lat2:Q", color=alt.Color("t:Q", title="°C (modelo sin calibrar)",
                                     scale=alt.Scale(scheme="redblue", reverse=True, domainMid=0),
                                     legend=alt.Legend(orient="top")),
        tooltip=[alt.Tooltip("t:Q", title="Mínima del modelo °C"), alt.Tooltip("alt:Q", title="Altura m"),
                 alt.Tooltip("zona:N", title="Zona")])
    if cal is not None and cerca.any():
        bordes = pd.DataFrame(nu.bordes_zona(cerca, static["wrf_lats"], static["wrf_lons"]),
                              columns=["lon", "lat", "lon2", "lat2"])
        contorno = alt.Chart(bordes).mark_rule(color="#2b2b2b", strokeWidth=1.6).encode(
            x="lon:Q", y="lat:Q", x2="lon2:Q", y2="lat2:Q")
        est = pd.DataFrame(cal.estaciones)
        est["etiqueta"] = est["sesgo_c"].map(lambda v: f"{v:+.1f}")
        est["lectura"] = est["sesgo_c"].map(lambda v: f"el modelo sale {abs(v):.1f} °C "
                                                      f"{'más cálido' if v > 0 else 'más frío'} que la estación")
        marcas = alt.Chart(est).mark_point(shape="triangle-up", filled=True, size=110, color="#5b2a86",
                                           stroke="white", strokeWidth=1.5, opacity=1).encode(
            x="lon:Q", y="lat:Q", tooltip=[alt.Tooltip("nombre:N", title="Estación"),
                                           alt.Tooltip("lectura:N", title="Sesgo")])
        rotulos = alt.Chart(est).mark_text(dy=-13, fontSize=11, fontWeight="bold", color="#1f1f1f").encode(
            x="lon:Q", y="lat:Q", text="etiqueta:N")
        capas = capas + contorno + marcas + rotulos
    dentro = [p for p in parcelas if nu.celda(p["lat"], p["lon"], static["wrf_lats"], static["wrf_lons"])]
    if dentro:
        pts = alt.Chart(pd.DataFrame(dentro)).mark_point(filled=True, size=90, color="black", stroke="white",
                                                          strokeWidth=2, opacity=1).encode(
            x="lon:Q", y="lat:Q", tooltip=[alt.Tooltip("nombre:N", title="Parcela")])
        capas = capas + pts
    bajo0 = int((tmin <= 0).sum())
    resumen = (f"Mínima de la noche del modelo sin calibrar, por celda de 3 km: de {nu.texto_t(tmin.min())} a "
               f"{nu.texto_t(tmin.max())} °C; {bajo0} de {tmin.size} celdas a 0 °C o menos")
    st.altair_chart(capas.properties(height=640), alt=resumen)
    zonas = (f" La línea encierra la zona con una estación a menos de {km:.0f} km ({int(cerca.sum())} de {cerca.size} "
             "celdas), donde las tarjetas calibran la mínima. Triángulos: estaciones, con el sesgo del modelo en °C "
             "(+ = el modelo sale más cálido que la estación)." if cal is not None and cerca.any() else "")
    st.caption(f"{resumen}.{zonas} El mapa sirve para comparar zonas; la mínima calibrada de cada parcela está en su "
               "tarjeta. Rojo: más cálido; azul: más frío. Puntos negros: sus parcelas; toque una celda para ver su valor.")


def notas_estado(cfg, modo, gfs, calibrado):
    return nu.notas_estado(cfg, modo == PASADA, gfs.origen, calibrado)


def compartir(resultados, fecha, cfg, descarga, notas, calibrado):
    with st.expander("Compartir por WhatsApp", icon=":material/share:"):
        langs = nu.idiomas(cfg)
        idioma = "es"
        if len(langs) > 1:
            idioma = st.segmented_control("Idioma", list(langs), format_func=langs.get, default="es",
                                          required=True, key="idioma")
        nombres = ["Todas las parcelas"] + [r.parcela["nombre"] for r in resultados]
        para = st.selectbox("Mensaje para", range(len(nombres)), format_func=lambda i: nombres[i], key="para")
        elegidas = resultados if para == 0 else [resultados[para - 1]]
        texto = nu.mensaje(elegidas, fecha, cfg["mensaje"][idioma], descarga, notas, calibrado)
        if idioma == "es":
            escuchar(texto)
        st.code(texto, language=None, wrap_lines=True)
        st.caption("Toque el ícono de copiar del recuadro y péguelo en WhatsApp.")


def escuchar(texto, alto=56):
    """Botón «Escuchar resumen»: lee en voz alta el mismo texto con la voz del navegador (es-PE), sin servicios
    externos ni claves. Dentro de la APK usa la voz nativa de Android (puente `SierraClaraVoz`). Si el teléfono no tiene voz en español, el texto escrito sigue visible."""
    dato = json.dumps(nu.texto_para_voz(texto)).replace("</", "<\\/")
    components.html(f"""
<button id="b" style="width:100%;padding:12px;font-size:17px;border-radius:10px;border:1px solid #9ab;
 background:#eef5fb;color:#123;cursor:pointer">&#128264; Escuchar resumen</button>
<script>
const t = {dato}, b = document.getElementById("b");
function puente() {{
  // App Android de Sierra Clara: el WebView no tiene speechSynthesis; la APK expone su voz nativa.
  for (const w of [window, window.parent, window.top]) {{
    try {{ if (w && w.SierraClaraVoz) return w.SierraClaraVoz; }} catch (e) {{ }}
  }}
  return null;
}}
b.onclick = () => {{
  const nativo = puente();
  if (nativo) {{
    try {{
      if (nativo.hablando()) {{ nativo.callar(); b.innerHTML = "&#128264; Escuchar resumen"; return; }}
      nativo.hablar(t);
      b.innerHTML = "&#128264; Volver a escuchar";
      return;
    }} catch (e) {{ }}
  }}
  const s = window.speechSynthesis;
  if (!s) {{ b.textContent = "Este navegador no puede leer en voz alta"; return; }}
  if (s.speaking) {{ s.cancel(); b.innerHTML = "&#128264; Escuchar resumen"; return; }}
  const u = new SpeechSynthesisUtterance(t);
  u.lang = "es-PE"; u.rate = 0.95;
  const vs = s.getVoices(), v = vs.find(x => x.lang === "es-PE") || vs.find(x => x.lang.startsWith("es"));
  if (v) u.voice = v;
  u.onend = () => {{ b.innerHTML = "&#128264; Volver a escuchar"; }};
  b.textContent = "Leyendo… (toque para detener)";
  s.speak(u);
}};
</script>""", height=alto)


def comparar_pueblos(Y, times, claves, static, lugares):
    st.caption("Dos lugares a la misma hora, con la salida del modelo de 3 km: temperatura (T − 273,15), "
               "viento en km/h (3,6·√(U²+V²)) y humedad. Hora de Perú (UTC−5).")
    if len(lugares) < 2:
        st.info("Agregue al menos dos lugares en la pestaña Parcelas.")
        return
    disp = [k for k in claves if k in set(np.asarray(times).astype(str))]
    if not disp:
        st.info("No hay horas del pronóstico para esta noche.")
        return
    nombres = [p["nombre"] for p in lugares]
    c1, c2 = st.columns(2)
    ia = c1.selectbox("Primer lugar", range(len(lugares)), format_func=nombres.__getitem__, key="cmp_a")
    ib = c2.selectbox("Segundo lugar", range(len(lugares)), format_func=nombres.__getitem__,
                      index=min(1, len(lugares) - 1), key="cmp_b")
    por_defecto = next((k for k in disp if nu.a_lima(k).hour == 5), disp[len(disp) // 2])
    hora = st.select_slider("Hora", disp, value=por_defecto, key="cmp_h",
                            format_func=lambda k: f"{nu.texto_dia(nu.a_lima(k))} {nu.a_lima(k):%H}:00")
    if ia == ib:
        st.info("Elija dos lugares distintos.")
        return
    c = nu.comparar(lugares[ia], lugares[ib], Y, times, static, hora)
    if c is None:
        st.info("Sin dato para esta hora.")
        return
    cols = st.columns(2)
    for col, d in zip(cols, c["lugares"]):
        with col.container(border=True):
            st.markdown(f"**{d['nombre']}**")
            if d["t"] is None:
                st.caption("Fuera de la zona del modelo.")
                continue
            st.metric("Temperatura", f"{nu.texto_t(d['t'])} °C")
            st.markdown(f":material/air: Viento {d['viento']:.0f} km/h  \n:material/water_drop: Humedad {d['rh']:.0f} %")
            st.caption(f"Celda de 3 km a {d['altura']:.0f} m")
    if c["diferencia"] is not None:
        st.markdown(f"**Diferencia estimada: {nu.texto_t(c['diferencia'])} °C** entre ambos lugares.")
    texto = nu.texto_comparacion(c)
    escuchar(texto)
    st.code(texto, language=None, wrap_lines=True)
    st.caption("Toque el ícono de copiar del recuadro y péguelo en WhatsApp. Es la temperatura del modelo **sin "
               "calibrar**: la decisión de helada, calibrada con estaciones, está en la pestaña Decisión.")


def avisos():
    st.markdown("Los avisos meteorológicos oficiales (heladas, friaje, lluvias) los emite **SENAMHI**. Esta app no "
                "los copia ni los resume: ábralos en la fuente para ver el texto vigente para su provincia.")
    st.link_button("Avisos meteorológicos de SENAMHI", AVISOS_SENAMHI, icon=":material/campaign:", width="stretch")
    st.caption("El pronóstico de Sierra Clara es una estimación del modelo Apu3k; ante un aviso oficial, siga el aviso.")


def tres_noches(Y, times, static, cfg, primera, ahora, parcelas, cal=None):
    fechas = nu.noches(primera, cfg["mensaje"]["noches_adelante"])
    st.caption("La confianza del pronóstico baja con el plazo: la última noche es la menos segura. "
               "Revise de nuevo cada tarde.")
    desde = ahora.replace(minute=0, second=0, microsecond=0)
    filas = []
    for p in parcelas:
        fila = {"Parcela": p["nombre"]}
        for k, f in enumerate(fechas):
            r = nu.evaluar(p, Y, times, static, nu.horas_noche(f, cfg["noche"]["inicio"], cfg["noche"]["fin"]),
                           cfg, desde if k == 0 else None, cal, REF)
            t = "" if r.tmin is None or r.nivel in (nu.SIN_DATOS, nu.FUERA) else f" · {nu.texto_t(r.tmin)} °C"
            fila[nu.texto_dia(f)] = TITULOS[r.nivel] + t
        filas.append(fila)
    st.table(pd.DataFrame(filas).set_index("Parcela"), alt="Decisión y mínima por parcela en las próximas noches")
    st.caption("Mínima redondeada de la celda de 3 km. Cada noche va de 18:00 a 08:00, hora de Lima.")


def pagina_parcelas(static):
    lista = st.session_state.parcelas
    la, lo = static["wrf_lats"], static["wrf_lons"]
    if st.session_state.get("caso"):
        st.info("Está viendo un caso de demostración con parcelas de ejemplo. Estas son sus parcelas, "
                "que no cambian.", icon=":material/info:")
    st.caption(f"Zona cubierta: latitud {la.min():.2f} a {la.max():.2f}, longitud {lo.min():.2f} a {lo.max():.2f}.")
    if any(p.get("ejemplo") for p in lista):
        st.info("Hay lugares precargados (pueblos de la zona: la celda de 3 km del pueblo, no la de su chacra). "
                "Agregue sus parcelas y elimine estos.", icon=":material/info:")
    for p in lista:
        with st.container(border=True):
            c = nu.celda(p["lat"], p["lon"], la, lo)
            st.markdown(f"**{p['nombre']}**")
            altura = "sin altura" if p.get("altura") is None else f"{p['altura']:.0f} m"
            st.caption(f"{p['lat']:.4f}, {p['lon']:.4f} · {altura}"
                       + (f" · celda a {static['dem'][c]:.0f} m" if c else " · :red[fuera de la zona]"))
            with st.container(horizontal=True):
                if st.button("Editar", key=f"ed_{p['id']}", icon=":material/edit:"):
                    st.session_state.editando = p["id"]
                    st.rerun()
                if st.button("Eliminar", key=f"del_{p['id']}", icon=":material/delete:"):
                    guardar([q for q in lista if q["id"] != p["id"]])
                    st.rerun()

    ed = next((p for p in lista if p["id"] == st.session_state.editando), None)
    st.subheader(f"Editar {ed['nombre']}" if ed else "Agregar parcela", anchor=False)
    suf = ed["id"] if ed else f"nueva{st.session_state.n_form}"
    with st.form(f"form_{suf}"):
        nombre = st.text_input("Nombre", value=ed["nombre"] if ed else "", key=f"nom_{suf}", max_chars=60)
        lat = st.number_input("Latitud (negativa, en grados decimales)", value=ed["lat"] if ed else None,
                              format="%.5f", key=f"lat_{suf}", placeholder="-9.53000")
        lon = st.number_input("Longitud (negativa, en grados decimales)", value=ed["lon"] if ed else None,
                              format="%.5f", key=f"lon_{suf}", placeholder="-77.53000")
        alt_ini = float(ed["altura"]) if ed and ed.get("altura") is not None else None
        altura = st.number_input("Altura en metros (opcional)", value=alt_ini, format="%.0f", key=f"alt_{suf}")
        enviado = st.form_submit_button("Guardar", key=f"ok_{suf}", width="stretch",
                                        icon=":material/save:")
    if enviado:
        try:
            n = datos.nueva_parcela(nombre, lat, lon, altura)
        except ValueError as e:
            st.error(str(e))
            return
        if ed:
            n["id"] = ed["id"]
            guardar([n if p["id"] == ed["id"] else p for p in lista])
        else:
            guardar(lista + [n])
        st.session_state.editando = None
        st.session_state.n_form += 1
        st.toast("Parcela guardada", icon=":material/check:")
        st.rerun()
    if ed and st.button("Cancelar", key="cancelar", width="stretch"):
        st.session_state.editando = None
        st.rerun()


def guardar(lista):
    datos.guardar_parcelas(lista)
    st.session_state.parcelas = lista


# --- Estado y cabecera -------------------------------------------------------
cfg = nu.cargar_config()
if "parcelas" not in st.session_state:
    st.session_state.parcelas, aviso_parcelas = datos.leer_parcelas_seguro()
    if aviso_parcelas:
        st.toast(aviso_parcelas, icon=":material/warning:")
st.session_state.setdefault("editando", None)
st.session_state.setdefault("n_form", 0)

st.header("Sierra Clara", anchor=False)
st.caption("Alerta de heladas — modelo Apu3k · ¿protejo esta noche?")

if not modelo.RUTA.exists():
    st.error(f"Falta `{ruta_pesos()}` (ver README).",
             title="Faltan los pesos del modelo", icon=":material/error:")
    st.stop()

try:
    static = static_cargado(datos.STATIC.stat().st_mtime if datos.STATIC.exists() else None,
                            modelo.RUTA.stat().st_mtime if modelo.RUTA.exists() else None)
except FileNotFoundError:
    if not modelo.pesos_legibles():
        st.error(f"Los pesos `{ruta_pesos()}` están dañados o incompletos: vuelva a descargarlos (ver README).",
                 title="Pesos del modelo dañados", icon=":material/error:")
    else:   # pesos válidos pero sin la clave "static" (p. ej. pesos antiguos)
        st.error("Estos pesos no incluyen el relieve. Descargue `static.npz` de la pestaña Data de la competencia en "
                 "Kaggle y póngalo en la carpeta `data/`.", title="Falta data/static.npz")
    st.stop()

CAL, motivo_cal = calibracion_cargada(cb.RUTA.stat().st_mtime if cb.RUTA.exists() else None)
if CAL is not None:
    CAL, motivo_cal = cb.para_estos_pesos(CAL, modelo.RUTA.name)
REF = referencia_cargada(cb.REF.stat().st_mtime if cb.REF.exists() else None, cfg["lejos"]["percentil_vigilar"])
ahora = datetime.now(timezone.utc)
ini, fin = cfg["noche"]["inicio"], cfg["noche"]["fin"]
noche_hoy = nu.noche_actual(ahora, fin)
modo = st.segmented_control("Noche", [HOY, MANANA, PASADA], default=HOY, key="modo", required=True,
                            width="stretch", label_visibility="collapsed")
casos, parcelas_demo = datos.casos_demo()
caso = None
if modo == PASADA:
    tope = noche_hoy - timedelta(days=3)
    casos = [c for c in casos if c <= tope]
    st.session_state.setdefault("fecha", min(date(2026, 7, 15), tope))

    def elegir_caso():
        if st.session_state.caso is not None:
            st.session_state.fecha = st.session_state.caso

    fecha = st.date_input("Noche que empieza el", min_value=date(2024, 1, 1), max_value=tope, format="DD/MM/YYYY",
                          key="fecha", on_change=lambda: st.session_state.update(caso=None))
    if casos:
        st.pills("Casos de demostración (noches pasadas)", casos, format_func=nu.texto_dia, key="caso",
                 on_change=elegir_caso)
    if fecha is None:
        st.info("Elija una fecha.")
        st.stop()
    caso = st.session_state.get("caso")
    if caso is not None and caso != fecha:
        caso = None
else:
    st.session_state.pop("caso", None)
    fecha = noche_hoy + timedelta(days=1 if modo == MANANA else 0)
parcelas = parcelas_demo if caso else st.session_state.parcelas

try:
    with st.spinner("Buscando el pronóstico GFS…"):
        gfs = datos.gfs_noche_pasada(fecha, cfg) if modo == PASADA else datos.gfs_actual(cfg)
except Exception as e:
    st.error("No se pudo descargar el pronóstico y no hay respaldo guardado. Revise su conexión e intente otra vez. "
             "Sin internet funcionan los casos de demostración de «Fecha pasada».",
             title="Sin pronóstico", icon=":material/cloud_off:")
    st.caption(f"Detalle: {type(e).__name__}")
    st.stop()

try:
    version = f"{modelo.NOMBRE} {modelo.RUTA.stat().st_mtime}"
    Y, times = mapas((str(fecha) if modo == PASADA else "actual", gfs.descargado.isoformat()), version, gfs, static)
except (FileNotFoundError, modelo.ModeloNoDisponible):
    st.error(f"Copie el archivo de pesos en `{ruta_pesos()}` (ver README).",
             title="Faltan los pesos del modelo", icon=":material/error:")
    st.stop()
claves = nu.horas_noche(fecha, ini, fin)
sin_corregir = []
if cfg["modelo"]["corregir_00utc"]:
    Y, sin_corregir = nu.corregir_00utc(Y, times)
    sin_corregir = [k for k in sin_corregir if k in claves]
desde = ahora.replace(minute=0, second=0, microsecond=0) if modo == HOY else None
resultados = sorted((nu.evaluar(p, Y, times, static, claves, cfg, desde, CAL, REF) for p in parcelas),
                    key=lambda r: (nu.ORDEN[r.nivel], 99 if r.tmin is None else r.tmin))

bajado = gfs.descargado.astimezone(nu.LIMA)
descarga = ("archivo de una noche pasada" if modo == PASADA
            else f"descargado {nu.texto_dia(bajado)} {bajado:%H:%M}")
st.markdown(f"**Noche del {nu.texto_dia(fecha)}** · {ini}:00 a {fin:02d}:00, hora de Lima  \n"
            f":gray[GFS de Open-Meteo, {descarga}]")
if CAL is None:
    st.warning("Sin calibrar con estaciones: la mínima puede estar varios grados desviada.",
               icon=":material/thermostat:")
if gfs.origen == "sin_red":
    st.warning(f"Sin conexión con Open-Meteo: se usan los datos guardados de esta noche de demostración (GFS de "
               f"Open-Meteo, CC BY 4.0, descargados el {gfs.descargado.astimezone(nu.LIMA):%d/%m/%Y}).",
               icon=":material/cloud_off:")
if caso:
    st.markdown(":blue-badge[:material/history: Caso de demostración] :gray[noche pasada, parcelas de ejemplo "
                "(no son lugares reales)]")
elif modo == PASADA:
    st.caption("Noche pasada: pronóstico archivado, no una medición.")
elif gfs.origen == "respaldo":
    edad = (ahora - gfs.descargado).total_seconds() / 3600
    st.warning(f"Open-Meteo no respondió. Se usa la última descarga, de hace {edad:.0f} h.",
               title="Datos de respaldo", icon=":material/cloud_off:")

tab_dec, tab_cmp, tab_3n, tab_par, tab_map, tab_av, tab_inf = st.tabs(
    ["Decisión", "Comparar", "3 noches", "Parcelas", "Mapa", "Avisos", "Info"], on_change="rerun", key="tab")

with tab_dec:
    if not resultados:
        st.info("Agregue su primera parcela en la pestaña Parcelas.")
    else:
        n = sum(r.nivel == nu.PROTEGER for r in resultados)
        total = len(resultados)
        dudosas = sum(r.nivel == nu.SIN_DATOS for r in resultados)
        fuera = sum(r.nivel == nu.FUERA for r in resultados)
        if n:
            st.error(f"{n} de {total} parcelas. Empiece por las primeras de la lista.", title="Sí, proteger",
                     icon=":material/ac_unit:")
        elif any(r.nivel == nu.VIGILAR for r in resultados):
            st.warning("Ninguna llega a Proteger, pero hay parcelas cerca del umbral.", title="Vigilar",
                       icon=":material/visibility:")
        elif dudosas:
            st.warning("No se puede descartar la helada.", title="Sin datos suficientes", icon=":material/help:")
        elif fuera == total:
            st.warning("El modelo no cubre ninguna de sus parcelas.", title="Fuera de la zona",
                       icon=":material/location_off:")
        else:
            st.success("Ninguna parcela evaluada cruza los umbrales.", title="Sin alerta", icon=":material/check_circle:")
        compartir(resultados, fecha, cfg, descarga, notas_estado(cfg, modo, gfs, CAL is not None), CAL is not None)
        for k in sin_corregir:
            st.caption(f":material/warning: La hora {nu.a_lima(k):%H}:00 queda sin corregir (falta una hora vecina): "
                       "puede mostrar un salto que no es real.")
        if dudosas and n:
            st.caption(f"Sin datos suficientes: {dudosas}. Ahí no se puede descartar la helada.")
        if 0 < fuera < total:
            st.caption(f"Fuera de la zona, sin evaluar: {fuera}.")
        for r in resultados:
            tarjeta(r, cfg)
        G = nu.gfs_grueso(gfs.X, static)
        contraste(resultados, {p["id"]: nu.evaluar(p, G, gfs.times, static, claves, cfg, desde)
                               for p in parcelas}, CAL is not None)

with tab_cmp:
    if tab_cmp.open:
        comparar_pueblos(Y, times, claves, static, parcelas)

with tab_av:
    if tab_av.open:
        avisos()

with tab_3n:
    if tab_3n.open:
        if modo == PASADA:
            st.info("Disponible con el pronóstico actual. Elija «Esta noche» o «Mañana».")
        elif not parcelas:
            st.info("Agregue su primera parcela en la pestaña Parcelas.")
        else:
            tres_noches(Y, times, static, cfg, noche_hoy, ahora, parcelas, CAL)

with tab_par:
    if tab_par.open:
        pagina_parcelas(static)

with tab_map:
    if tab_map.open:
        mapa_minima(Y, times, claves, static, parcelas, cfg, CAL)

with tab_inf:
    um = cfg["umbrales"]
    st.warning("Los umbrales y consejos son valores de partida, sin validar para ningún cultivo.",
               title="Pendiente de revisión agronómica", icon=":material/pending:")
    if CAL is None:
        st.markdown(f"""
**Sin calibración, la decisión usa reglas fijas:**
- **Proteger:** {um['t_proteger_c']:.0f} °C o menos; o {um['t_vigilar_c']:.0f} °C o menos con aire calmado
  (menos de {um['viento_calma_ms']:.0f} m/s) y seco (punto de rocío de {um['rocio_seco_c']:.0f} °C o menos).
- **Vigilar:** {um['t_vigilar_c']:.0f} °C o menos.
- No se muestran probabilidades: sin calibración no son confiables.
- En el invierno de 2026, entre 3900 y 4100 m, estas reglas dieron aviso muchas noches, casi siempre por aire
  frío, calmado y seco y no por bajar de 0 °C.
""")
    st.markdown("""
- Es temperatura a 2 m, de una celda de 3 km, no la del cultivo. Cerca del suelo puede hacer más frío.
- El modelo de 3 km reproduce el WRF del proyecto de investigación. Comparado con estaciones de SENAMHI, sin
  calibrar sale más cálido en la puna y no detecta las heladas; por eso se calibra con estaciones.
- Sus parcelas se guardan solo en esta computadora (`app/parcelas.json`); la app no las envía a ningún servicio.
  A Open-Meteo solo se le pide el pronóstico de la zona, no la ubicación de sus parcelas.
""")
    st.subheader("Calibración con estaciones", anchor=False)
    if CAL is None:
        st.warning(f"Sin calibrar con estaciones ({motivo_cal}). La mínima del modelo puede estar varios grados "
                   "desviada: en la validación, sin calibrar, no detectó ninguna de las heladas observadas.",
                   icon=":material/thermostat:")
    else:
        pc = cfg["probabilidad"]
        st.markdown(f"""
- La **temperatura** del modelo de 3 km se corrige con el sesgo medido en {len(CAL.estaciones)} estaciones
  ({CAL.periodo}). La humedad y el viento siguen saliendo del modelo.
- La **probabilidad de helada** supone un error normal con la dispersión medida en cada zona. El rango
  "probable" contiene el {pc['intervalo']:.0%} central. Proteger desde {pc['proteger_p_helada']:.0%} de
  probabilidad de 0 °C o menos; Vigilar desde {pc['vigilar_p_helada']:.0%}, o con {pc['vigilar_p_umbral']:.0%}
  de bajar de {um['t_vigilar_c']:.0f} °C. **Niveles pendientes de revisión agronómica.**
- **Cerca de una estación** (a menos de {pc['max_km_confiable']:.0f} km) la corrección se comprobó con años nuevos.
  **Más lejos no funciona**: al dejar fuera cada estación, no mejoró la mínima y la probabilidad salió peor que la
  climatología. Ahí la app no muestra probabilidad: da la mínima del modelo **sin calibrar**, que puede desviarse
  varios grados (entre −6 y +7 °C según la estación), y una regla prudente (pendiente de revisión): Proteger si el modelo llega a
  {um['t_proteger_c']:.0f} °C; Vigilar si llega a {um['t_vigilar_c']:.0f} °C o si la noche está entre el 25 % más
  frío de esa zona en el invierno de 2026, según el mismo modelo.
- Fuentes: {'; '.join(CAL.fuente)}. Método: {CAL.metodo}.
- Límites: pocas estaciones y pocos inviernos; boletines preliminares sin control de calidad propio; la
  estación mide un punto y el modelo una celda de 3 km. La calibración es solo del producto: no cambia el
  modelo ni la submission de Kaggle.
""")
    if cfg["modelo"]["corregir_00utc"]:
        st.markdown("- La hora de las 19:00 (00 UTC) se reemplaza por el promedio de las 18:00 y las 20:00: el WRF "
                    "de entrenamiento tiene ahí un salto artificial que el modelo reproduce. Solo se hace en esta app.")
    st.caption(f"Modelo: {modelo.NOMBRE}. Datos: GFS de NOAA mediante [Open-Meteo.com](https://open-meteo.com/) (CC BY 4.0).")
