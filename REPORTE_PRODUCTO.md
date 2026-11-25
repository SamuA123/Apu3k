# Reporte del producto · Apu3k

> **BORRADOR.** Los campos [PENDIENTE] se completan al congelar el modelo.

**Integrantes:** [PENDIENTE]
**Producto:** se ejecuta en local, ver [README](README.md)
**Video pitch:** [PENDIENTE]

---

## 1. ¿Qué modelo o arquitectura usaron?

[PENDIENTE: arquitectura, entradas y función de pérdida finales.] La validación usa tres cortes temporales (10–23 abr, 16–30 may y 16–30 jun de 2024): cada uno entrena solo con el pasado, deja 24 horas de separación y puntúa a las 00, 03, …, 21 UTC (`train/validacion.py`).

| | |
|---|---|
| Arquitectura | [PENDIENTE] |
| Parámetros / tamaño de los pesos | [PENDIENTE] |
| Score en el leaderboard público | [PENDIENTE] |
| Score en tu validación local | [PENDIENTE] |
| Tiempo de inferencia (24 horas de pronóstico) y hardware | [PENDIENTE] |

## 2. ¿Para quién es y qué problema le resuelve?

Para un promotor agrario de Áncash que avisa a varios productores. Su decisión de cada tarde: qué parcelas proteger de la helada, desde qué hora y hasta cuándo. Una celda de ~27 km da un solo valor donde puede haber valle, ladera y puna.

Uso real con usuarios: [PENDIENTE: entrevistas o pruebas].

## 3. ¿Cuál es la propuesta de valor del producto?

Una respuesta por parcela, con horas y motivo, lista para reenviar por WhatsApp, en lugar de un mapa que hay que interpretar. Beneficio medido: [PENDIENTE].

## 4. ¿Por qué tu producto es diferente a algo usual?

Parte de la decisión y no del mapa: ordena las parcelas por urgencia, dice hasta qué hora y explica por qué. Muestra además qué cambia entre el GFS y el mapa de 3 km en cada parcela. Es explícito con lo que no sabe: avisa si faltan horas, si la parcela está fuera de la zona o si su altura difiere de la celda, y no muestra probabilidades sin calibrar.

## 5. ¿Cómo usa el producto la salida de tu modelo?

GFS de Open-Meteo (grilla 17 × 13) → ventanas t-2…t → modelo → mapas de 70 × 35 celdas de 3 km → celda de cada parcela → nivel por hora. La temperatura fija el nivel; la humedad da el punto de rocío; U y V dan la calma y el rumbo del viento. Frío, calmado y seco a la vez sube de Vigilar a Proteger. Alrededor hay caché y respaldo del GFS. `app/modelo.py` carga los mismos pesos y la misma arquitectura (`train/red.py`) que generan la submission, en CPU.

## 6. Limitaciones y próximos pasos

- Umbrales y consejos **pendientes de revisión agronómica**.
- Da temperatura del aire a 2 m, promedio de 3 km, no la del cultivo. No corrige por la altura de la parcela.
- El modelo se entrena con febrero–junio de 2024 y aprende a imitar el WRF, no mediciones. Su error fuera de esos meses no está medido.
- No usa nubosidad ni humedad del suelo.
- El modelo reproduce el WRF del proyecto AIRE-ANDINO, sin calibrar contra estaciones: en la puna podría subestimar el frío. Comparación con estaciones de SENAMHI: [PENDIENTE].
- El WRF de entrenamiento salta a las 00 UTC (19:00 en Lima), probablemente por el reinicio diario de sus corridas: la temperatura de cada celda cambia de -4,4 a +4,7 °C (p5/p95) y el viento medio cae a menos de la mitad. El modelo lo reproduce y en Kaggle se mantiene; el producto reemplaza esa hora por el promedio de 23 y 01 UTC antes de decidir (configurable en `app/config.toml`).
- Las parcelas se guardan en un archivo local compartido: no está listo para varios usuarios.
- Zonas, variables y horas menos confiables: [PENDIENTE: errores del modelo final].
- Próximos pasos: revisión agronómica, prueba con promotores, probabilidades calibradas y quechua de Áncash revisado por hablantes.
