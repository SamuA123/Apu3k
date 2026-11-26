# Storyboard del video

Formato vertical de celular para la demo (390 × 844), con la voz del guion (`guion.md`). Las capturas `capturas/*.png` se generan con `python docs/video/capturas.py` (ver ese archivo) y **no se versionan** (`docs/video/.gitignore`): se regeneran antes de grabar para que coincidan con los pesos y la calibración del momento. Se pueden grabar en pantalla con el celular o con el navegador en modo celular.

| Escena | Tiempo | Imagen | Texto en pantalla | Captura |
|---|---|---|---|---|
| E1 | 0:00–0:15 | Foto o mapa de la Cordillera Blanca (usar solo imágenes propias o con licencia libre) | "Una helada, una campaña perdida" | — |
| E2 | 0:15–0:30 | Mapa del dominio: un cuadro de 27 km del GFS sobre valle, ladera y puna | "GFS: 1 número cada 27 km" | `mapa.png` (zoom) |
| E3 | 0:30–0:50 | Esquema: GFS 27 km + relieve → modelo → mapa 3 km | "De 27 km a 3 km" | `docs/figuras/1_27km_vs_3km.png` |
| E4 | 0:50–1:05 | Leaderboard o cifra grande | "0.493 en Kaggle (público)" | — |
| E5 | 1:05–1:20 | App: primera pantalla, "Esta noche" | "¿Protejo esta noche?" | `inicio.png` |
| E6 | 1:20–1:35 | Toque en "Fecha pasada" y en un caso de demostración | "Noche pasada · parcelas de ejemplo" | `caso.png` |
| E7 | 1:35–1:55 | Resumen y primera tarjeta | "Sí, proteger: 2 de 3 parcelas" | `caso.png` |
| E8 | 1:55–2:15 | "Por qué y hora por hora" abierto | "Calibrado con la estación Pachacoto, a 7 km" | `porque.png` |
| E9 | 2:15–2:30 | Tarjeta del valle y contraste GFS frente a 3 km | "Valle: 6.4 °C sin alerta · GFS: Proteger" | `contraste.png` |
| E10 | 2:30–2:42 | "Compartir por WhatsApp" con el texto | "Listo para reenviar" | `whatsapp.png` |
| E11 | 2:42–2:50 | Pestaña "3 noches" | "Próximas noches" | `tres_noches.png` |
| E12 | 2:50–3:15 | Figura de validación con estaciones (aciertos y falsas alarmas) | "16 frente a 79 falsas alarmas" | `docs/figuras/2_validacion_heladas.png` |
| E13 | 3:15–3:30 | Pestaña "Mapa": línea de la zona con estación cercana y estaciones con su sesgo | "Solo calibramos cerca de una estación" | `mapa.png` |
| E14 | 3:30–3:40 | Tarjeta de una parcela lejos de estaciones con su aviso | "Lejos: lo decimos" | `lejos.png` [PENDIENTE: elegir parcela] |
| E15 | 3:40–4:05 | Montaje rápido: decisión, explicación, mensaje y modo oscuro | "Decide · explica · avisa" | varias |
| E16 | 4:05–4:30 | Pantalla final: nombre del equipo y repositorio | "Apu3k · [PENDIENTE: integrantes]" | — |

## Notas

- Las cifras de las capturas deben coincidir con las del guion: generar ambas con los mismos pesos y la misma calibración.
- No mostrar ubicaciones reales de personas: usar solo las parcelas de ejemplo.
- Si se graba la app en vivo, conviene tener la caché del GFS ya descargada (si Open-Meteo falla, la app usa el respaldo).
