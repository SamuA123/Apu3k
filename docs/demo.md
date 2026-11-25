# Recorrido de 90 segundos para el video

Caso de demostración **mar 16/06/2026**, con las parcelas de ejemplo de `app/casos_demo.json`. Todas las cifras salen de la app (pesos `unet_global_s012`, GFS archivado de Open-Meteo). Si cambian los pesos o los umbrales, vuelva a anotarlas.

> No decir: que la app "acierta" o que el GFS "se equivoca", que es la primera de su tipo, ni cifras de precisión que no estén en el reporte. Las parcelas son ejemplos, no lugares reales.

| Tiempo | Pantalla y clic | Qué decir |
|---|---|---|
| 0:00–0:10 | Abrir la app en el celular (390 px). Se ve **¿Protejo esta noche?** | "Un promotor agrario avisa a varios productores. Cada tarde decide qué parcelas proteger de la helada y hasta qué hora." |
| 0:10–0:20 | Tocar **Fecha pasada** y luego el caso **mar 16/06**. Aparece el aviso azul "Caso de demostración". | "Para mostrarlo usamos una noche pasada de junio de 2026 con tres parcelas de ejemplo." |
| 0:20–0:35 | Señalar el resumen rojo **Sí, proteger: 2 de 3 parcelas** y la tarjeta **EJEMPLO A (zona alta, este): Proteger, de 21:00 a 07:00**, mínima **0.7 °C**. | "La respuesta es directa: proteger dos parcelas, desde las nueve de la noche hasta las siete de la mañana." |
| 0:35–0:50 | Abrir **Por qué y hora por hora** de EJEMPLO A. Leer: punto de rocío **-11.5 °C**, humedad **39 %**, viento calmado **1.9 m/s**, "sube a Proteger porque el aire está frío, calmado y seco". | "No llega a 0 °C, pero el aire está seco y calmado. Usa las cuatro salidas del modelo: temperatura, humedad y las dos componentes del viento. Estos umbrales aún deben revisarlos agrónomos." |
| 0:50–1:10 | Bajar y abrir **GFS grueso y modelo de 3 km: cambia en 3 de 3**. Leer la tabla: EJEMPLO A, GFS **5.1 °C · Sin alerta** frente a 3 km **0.7 °C · Proteger**; EJEMPLO C (valle), GFS **-2.4 °C · Proteger** frente a 3 km **7.7 °C · Sin alerta**. | "Con el pronóstico global de 27 km la decisión sería otra en las tres parcelas. Nuestro modelo baja a 3 km con el relieve: la zona alta sale más fría y el valle, más templado. Que difieran no prueba cuál acierta; para eso falta compararlo con estaciones." |
| 1:10–1:25 | Subir y abrir **Compartir por WhatsApp**. Mostrar el texto: "EJEMPLO A (zona alta, este): PROTEGER, de 21:00 a 07:00. Mínima cerca de 0.7 °C." Tocar el ícono de copiar. | "El mensaje queda listo para reenviar a los productores, con la fuente y el aviso de que es un pronóstico." |
| 1:25–1:30 | Tocar la pestaña **3 noches** (con **Esta noche** activo). | "Y puede mirar las próximas noches, sabiendo que la confianza baja con el plazo." |

## Otros casos

Si se prefiere otra noche, en la app están estas (mismas parcelas de ejemplo):

| Noche | EJEMPLO A (zona alta, este) | EJEMPLO B (zona alta, oeste) | EJEMPLO C (valle) |
|---|---|---|---|
| mar 16/06 | GFS 5.1 °C Sin alerta · 3 km 0.7 °C Proteger, de 21:00 a 07:00 | GFS 5.9 Sin alerta · 3 km 1.2 Proteger, de 23:00 a 07:00 | GFS -2.4 Proteger · 3 km 7.7 Sin alerta |
| sáb 20/06 | GFS 5.6 Sin alerta · 3 km 0.8 Proteger, de 21:00 a 03:00 | GFS 5.7 Sin alerta · 3 km 0.5 Proteger, de 22:00 a 07:00 | GFS -1.3 Proteger · 3 km 8.2 Sin alerta |
| jue 06/08 | GFS 5.8 Sin alerta · 3 km 1.1 Proteger, de 22:00 a 07:00 | GFS 5.6 Sin alerta · 3 km 1.7 Proteger, de 02:00 a 07:00 | GFS -1.1 Proteger · 3 km 8.0 Sin alerta |

En las tres noches, "Proteger" se activa por la regla de aire frío, calmado y seco (mínima entre 0.5 y 1.7 °C), no porque baje de 0 °C.
