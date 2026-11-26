# Final en vivo (sábado 12 de diciembre, auditorio de FACI)

Guía para el pitch en vivo ante el jurado de IA-PUCP. Usa solo material del repositorio y cifras de `docs/`. Si una cifra
cambia en `docs/`, cámbiela aquí también.

## 1. Recorrido de 3 minutos

Pantalla de la laptop proyectada; app abierta en el navegador con el ancho de un celular (o en el celular, duplicado).

| Tiempo | Qué abrir o tocar | Qué decir (cifra y fuente) |
|---|---|---|
| 0:00–0:20 | `docs/figuras/1_27km_vs_3km.png` | "El pronóstico global ve la Cordillera Blanca en celdas de 27 km. Nuestro modelo la baja a 3 km, valle por valle, en menos de un segundo en una CPU." (*docs/modelo.md §6*) |
| 0:20–0:30 | App → **Fecha pasada** → caso **lun 20/07** (etiqueta "Caso de demostración") | "Un promotor agrario decide cada tarde qué parcelas proteger. Esta es una noche real del invierno de 2026 con tres parcelas de ejemplo." |
| 0:30–0:50 | Resumen **Sí, proteger: 2 de 3 parcelas** y primera tarjeta: EJEMPLO B, Proteger de 02:00 a 08:00, mínima esperada −0.9 °C, probable entre −3.9 y 2.1 °C | "Responde qué proteger y entre qué horas, con un rango probable, no con una cifra falsa de exactitud." (*docs/demo.md*) |
| 0:50–1:10 | **Por qué y hora por hora** | "Aquí el modelo suele salir 2.7 °C más cálido: se corrige con la estación Pachacoto, a 7 km. Humedad y viento dicen si sería helada blanca o negra." (*docs/demo.md*) |
| 1:10–1:30 | **GFS grueso y modelo de 3 km**: valle, GFS 1.3 °C Proteger frente a 6.4 °C Sin alerta | "Con el pronóstico global habría que proteger también el valle. En la estación de Anta no hubo ninguna helada en 122 noches de invierno." (*docs/demo.md*) |
| 1:30–1:50 | `docs/figuras/2_validacion_heladas.png` | "Lo validamos con 1349 noches de 13 estaciones, en un año que el modelo no vio: 111 de 158 heladas detectadas con 16 falsas alarmas; el GFS calibrado, 124 con 79. Unas cinco veces menos falsas alarmas." (*docs/calibracion.md*) |
| 1:50–2:10 | App → pestaña **Mapa**, o `docs/figuras/3_cobertura.png` | "Solo calibramos a menos de 15 km de una estación: el 44 % de la franja agrícola. Más lejos, la app lo dice, no da probabilidad y aplica una regla prudente." (*docs/regla_sin_estacion.md*) |
| 2:10–2:30 | App → **Compartir por WhatsApp** | "El aviso sale listo para reenviar, con el rango y la palabra probable." |
| 2:30–2:50 | Sin pantalla nueva (o `docs/modelo.md` §3) | "El modelo corrige al pronóstico global en vez de partir de cero: así resiste el cambio de estación. Kaggle público: 0.49324, desde 0.42784 del modelo de partida." (*docs/modelo.md §3 y §5*) |
| 2:50–3:00 | — | "Falta validarlo con agrónomos y promotores, sumar estaciones y llevarlo al quechua de Áncash con hablantes." (*REPORTE_PRODUCTO.md §6*) |

No decir: que acierta en cada parcela, que es exacta, que es la primera de su tipo, ni cifras que no estén en `docs/`.

## 2. Plan B

| Falla | Qué hacer |
|---|---|
| **Sin internet** | La app sigue funcionando con los casos de **Fecha pasada** (lun 20/07, lun 06/07, sáb 27/06): su GFS está guardado en `app/demo_offline/`. El recorrido de arriba no necesita red. Solo "esta noche" la necesita. |
| **Open-Meteo lento o caído** | Igual que sin internet: usar los casos de demostración; la app avisa y usa el respaldo si existe. |
| **La app no abre** (error de Python o de pesos) | Mostrar `docs/img/app_decision.png` y `docs/img/app_contraste.png` (capturas reales de la app) y seguir con las figuras de `docs/figuras/`. |
| **La laptop falla** | Llevar en una USB y en el celular: las 4 figuras de `docs/figuras/`, las 2 capturas de `docs/img/` y `docs/calibracion_confiabilidad.png`, más un PDF con las mismas imágenes en orden. Presentar desde otra computadora o desde el celular. |
| **Se acaba el tiempo** | Saltar de 1:30 a 2:50: la cifra clave es 16 frente a 79 falsas alarmas. |

## 3. Lista de verificación de la noche anterior

- [ ] Clonar el repositorio en una **ruta corta**, por ejemplo `C:\apu3k`, porque las rutas largas hacen fallar la instalación en Windows (*docs/reproducibilidad.md*).
- [ ] Crear el entorno e instalar según el README: `python -m venv .venv` y `.venv\Scripts\python -m pip install -r requirements.txt`.
- [ ] Comprobar que está `models/gfs_global_s01234.pt` (~31 MB).
- [ ] Ejecutar las pruebas: `.venv\Scripts\python -m pytest app/tests -q`.
- [ ] Abrir la app: `.venv\Scripts\python -m streamlit run app/streamlit_app.py` y recorrer los 3 minutos completos con cronómetro.
- [ ] **Desconectar el Wi-Fi** y repetir el recorrido con el caso lun 20/07, para confirmar que la demo sin red funciona.
- [ ] Confirmar que las cifras en pantalla coinciden con `docs/demo.md`. Si cambiaron los pesos o la calibración, actualizar el guion.
- [ ] Preparar la USB y el celular con las figuras, las capturas y el PDF del plan B.
- [ ] En la laptop: cerrar otras aplicaciones, desactivar notificaciones y actualizaciones automáticas, cargar la batería y llevar el cargador. Probar la resolución del proyector y el zoom del navegador.
- [ ] Dejar abiertos de antemano: la app en el caso de demostración, `docs/figuras/` y `docs/preguntas_jurado.md`.
- [ ] Repartir roles: quién presenta, quién maneja la app y quién responde cada bloque de preguntas.

## 4. Preguntas del jurado → qué mostrar

Las respuestas están en `docs/preguntas_jurado.md`. Esta tabla dice qué abrir para apoyarlas.

| Pregunta | Mostrar |
|---|---|
| 1. ¿Por qué corregir al GFS? | `docs/modelo.md` §3, tabla "Base GFS frente a climatología" (lejano 0.287 → 0.342) |
| 2. ¿Fuga de datos? | `docs/modelo.md` §2, tabla de cortes; `docs/calibracion.md`, "Método" |
| 3. ¿Qué tan bueno frente al WRF? | `docs/modelo.md` §3, tabla de RMSE en unidades físicas |
| 4. ¿Por qué el viento sale peor? | `docs/modelo.md` §3; detalle en `docs/experimentos.md` |
| 5. ¿Por qué 5 semillas? | `docs/modelo.md` §3, tabla de ensambles; `docs/experimentos.md`, mezclas |
| 6. ¿Es reproducible? | `docs/reproducibilidad.md`; `train/submission_notebook.ipynb` |
| 7. ¿Por qué no detectan todas las heladas? | `docs/figuras/2_validacion_heladas.png`; en la app, **Por qué y hora por hora** |
| 8. ¿Calibrar no es trampa? | `docs/figuras/2_validacion_heladas.png` (16 frente a 79); en la app, **GFS grueso y modelo de 3 km** |
| 9. ¿Y lejos de una estación? | `docs/figuras/3_cobertura.png`; en la app, pestaña **Mapa** |
| 10. ¿El sesgo cambia entre años? | `docs/calibracion.md`, "Estabilidad del sesgo entre años" |
| 11. ¿Por qué sesgos de −6 a +7 °C? | `docs/calibracion.md`, "Por estación"; en la app, pestaña **Mapa** (sesgo de cada estación) |
| 12. ¿Costo y escalabilidad? | `docs/modelo.md` §6 |
| 13. ¿Por qué no un LLM? | En la app, **Compartir por WhatsApp** (plantilla fija con las cifras del modelo) |
| 14. ¿Las probabilidades son confiables? | `docs/calibracion_confiabilidad.png` |
| 15. ¿La alerta cansará al agricultor? | `docs/calibracion.md`, "Frecuencia de alertas"; `docs/frecuencia_alertas.png` |
| 16. ¿Qué falta? | `REPORTE_PRODUCTO.md` §6 |
