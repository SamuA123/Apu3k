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

GFS de Open-Meteo (grilla 17 × 13) → ventanas t-2…t → modelo → mapas de 70 × 35 celdas de 3 km → corrección de la hora 00 UTC → celda de cada parcela → **calibración con estaciones** → nivel por hora. `app/modelo.py` carga los mismos pesos y la misma arquitectura (`train/red.py`) que generan la submission, en CPU.

- **Calibración (posproceso del producto).** Sin calibrar, en 13 estaciones el modelo detectó 0 de 126 heladas de 0 °C o menos (docs/validacion_observaciones.md). La app resta a la temperatura del modelo un sesgo por zona (`sesgo_c`), estimado con estaciones (SENAMHI, boletines del Reporte meteorológico DZ4; NOAA ISD, estación SPHZ de Anta), y desplaza igual toda la noche. La calibración se validó de dos formas: con un año nuevo en zonas con estación, mejora claramente; dejando fuera cada estación (una parcela sin estación), no mejora la mínima y su probabilidad sale peor que la climatología [PENDIENTE: cifras del JSON final]. Por eso la app solo muestra la probabilidad cerca de una estación (límite configurable, hoy 10 km) y, más lejos, da la mínima con un rango amplio, marcada como poco confiable. Calibra solo la temperatura; no cambia el modelo ni la submission de Kaggle.
- **Probabilidad.** Con la dispersión del error en cada zona (`sigma_c`), la app estima la probabilidad de que la mínima baje de 0 °C y de 3 °C, muestra "mínima esperada X °C (probable entre a y b °C)" y decide Proteger o Vigilar con niveles de `app/config.toml` [PENDIENTE: revisión agronómica]. El mensaje de WhatsApp lleva el rango y la palabra "probable", sin porcentajes.
- **Humedad y viento** salen del modelo de 3 km: conservando su punto de rocío, distinguen si sería helada blanca (con escarcha) o negra (aire seco), y si el aire está calmado.
- Muestra la estación de referencia más cercana y su distancia; lejos de estaciones avisa y no muestra probabilidad.
- Si falta el archivo de calibración, la app sigue con reglas fijas y avisa que puede estar varios grados desviada.
- Alrededor hay caché y respaldo del GFS, mensaje para WhatsApp, vista de 3 noches y casos de demostración.

## 6. Limitaciones y próximos pasos

- Niveles de probabilidad y consejos **pendientes de revisión agronómica**.
- La calibración usa pocas estaciones (13) y pocos inviernos, con boletines preliminares sin control de calidad propio; en muchos boletines de 2024 la tabla es una imagen y esos días faltan. La estación mide un punto y el modelo una celda de 3 km: el sesgo mezcla el error del modelo con la diferencia de altura entre estación y celda. Lejos de las estaciones la corrección no se transfiere: con el borrador, solo ~18 % de las celdas está a 10 km o menos de una estación. Además, lejos de ellas la σ crece y la probabilidad de helada sube por incertidumbre, no por un frío más seguro: la regla de decisión debe revisarse con eso en cuenta.
- La probabilidad supone un error normal con la dispersión medida; no está validada como probabilidad (falta un diagrama de fiabilidad).
- Da temperatura del aire a 2 m, no la del cultivo. Cerca del suelo puede hacer más frío.
- El modelo se entrena con febrero–junio de 2024 y aprende a imitar el WRF, no mediciones; sin calibrar, sale más cálido en la puna.
- El WRF de entrenamiento salta a las 00 UTC (19:00 en Lima), probablemente por el reinicio diario de sus corridas: la temperatura de cada celda cambia de -4,4 a +4,7 °C (p5/p95) y el viento medio cae a menos de la mitad. El modelo lo reproduce y en Kaggle se mantiene; el producto reemplaza esa hora por el promedio de 23 y 01 UTC antes de decidir (configurable en `app/config.toml`).
- No usa nubosidad ni humedad del suelo.
- Las parcelas se guardan en un archivo local compartido: no está listo para varios usuarios.
- Próximos pasos: revisión agronómica, prueba con promotores, diagrama de fiabilidad de la probabilidad, más estaciones y quechua de Áncash revisado por hablantes.
