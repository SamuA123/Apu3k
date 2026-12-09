# Reporte del producto · Apu3k

**Integrantes:** Samuel Araujo (líder), Ariana G, Giselle Swayne, Hanna Marca
**Producto:** se ejecuta en local, ver [README](README.md) (no necesita descargar la data de Kaggle)
**Video pitch:** https://youtu.be/phsgyHS-efw
**Submission final que usa el producto:** la de `gfs_global_s01234` (Kaggle público 0.49324) · pesos `models/gfs_global_s01234.pt`. Las 2 finales: `gfs_global` x5 (0.49324, la del producto) y `gfs_global` x10 (0.49522).

**Producto en línea:** app web https://sierraclara.45-66-136-7.sslip.io · app Android (APK) https://sierraclara.45-66-136-7.sslip.io/descargar/sierra-clara.apk · API de alertas `/api/alerta?lugar=recuay`

---

## 1. ¿Qué modelo o arquitectura usaron?

Una U-Net que **corrige al GFS interpolado a 3 km** (`gfs_global`): para cada hora, salida = GFS interpolado + climatología horaria del residuo + corrección de la red. Entradas: GFS en t−2, t−1 y t (4 variables), hora UTC, 6 canales de relieve y mapas aprendidos. Tiene un codificador en la grilla GFS, una U-Net de 3 niveles en la grilla de 3 km y una rama global que mira todo el GFS. La pérdida es la media de la RMSE de cada variable normalizada, para que las 4 pesen igual, como en la métrica oficial. Se entrena 30 épocas fijas, con un ensamble de 5 semillas y solo la data oficial. Detalle y experimentos, incluidos los que no funcionaron: [docs/modelo.md](docs/modelo.md).

**Validación:** corte temporal, nunca aleatorio, con 24 h de separación y puntaje solo a las 00, 03, …, 21 UTC (`train/validacion.py`). El corte "lejano" entrena hasta el 14/05 y evalúa del 16 al 30/06, para simular el salto de estación del test (julio–agosto). Ahí está la mayor ganancia frente a corregir la climatología: 0.342 frente a 0.287.

| | |
|---|---|
| Arquitectura | U-Net residual + rama global, sobre la base GFS interpolada; ensamble de 5 semillas |
| Parámetros / tamaño de los pesos | 1 468 060 por red (7 340 300 en el ensamble); 30.8 MB con normalización y relieve |
| Score en el leaderboard público | 0.49324 la final que usa el producto (5 redes); 0.49522 la segunda final, x10 (starter: 0.42784) |
| Score en tu validación local | 1 semilla: lejano 0.342 · mayo 0.342 · junio 0.375 (starter, 3 semillas: mayo 0.301 · junio 0.334) |
| Tiempo de inferencia (24 horas de pronóstico) y hardware | 0.73–0.88 s en CPU (Intel Core i5-13400F), las 5 redes |

## 2. ¿Para quién es y qué problema le resuelve?

Para un **promotor agrario de Áncash** que avisa a varios productores. Su decisión de cada tarde: qué parcelas proteger de la helada, desde qué hora y hasta cuándo. Hoy cuenta con pronósticos gratuitos como el GFS, que da un solo valor por celda de ~27 km donde conviven valle, ladera y puna. Con la app recibe una respuesta por parcela: Proteger, Vigilar o Sin alerta, con horario, motivo y un rango probable de la mínima.

Uso real con usuarios: [PENDIENTE: entrevistas o pruebas con promotores].

## 3. ¿Cuál es la propuesta de valor del producto?

Decir a quién avisar esta noche **sin llenar de falsas alarmas al resto**. Cerca de una estación, comprobado con un año que el modelo no vio, la alerta calibrada de la app tuvo **16 falsas alarmas de helada frente a 79 del GFS calibrado**, con 111 aciertos frente a 124, de 158 heladas observadas. Son unas 5 veces menos falsas alarmas a cambio de ~10 % menos aciertos ([docs/calibracion.md](docs/calibracion.md)). El aviso sale listo para WhatsApp. Esa calibración cubre el 44 % de las celdas de 3000–4100 m. Beneficio medido con usuarios: [PENDIENTE].

## 4. ¿Por qué tu producto es diferente a algo usual?

- **Parte de la decisión, no del mapa:** ordena las parcelas por urgencia, dice hasta qué hora y por qué (mínima, helada blanca o negra, viento calmado).
- **Dice cuánto confiar:** calibra con estaciones solo donde la validación lo respalda (a menos de 15 km). Más lejos lo avisa, no muestra probabilidad y usa una regla prudente ([docs/regla_sin_estacion.md](docs/regla_sin_estacion.md)).
- **Muestra el efecto del modelo:** compara, parcela por parcela, la decisión con el GFS grueso y con el modelo de 3 km.
- **Funciona en el terreno:** pensada para celular, con caché y respaldo si Open-Meteo falla, y con los casos de demostración disponibles sin internet.

## 5. ¿Cómo usa el producto la salida de tu modelo?

GFS actual de Open-Meteo (grilla 17 × 13) → ventanas t−2…t por hora real → **modelo de 3 km** (`app/modelo.py` carga los mismos pesos y la misma arquitectura, `train/red.py`, que generan la submission, en CPU) → mapas horarios de 70 × 35 de humedad, temperatura y viento → corrección de la hora 00 UTC → celda de cada parcela → calibración con estaciones → nivel por hora → tarjeta, mensaje y mapa.

- **Corrección de 00 UTC.** El WRF de entrenamiento salta a las 00 UTC (19:00 en Lima), probablemente por el reinicio diario de sus corridas, y el modelo lo reproduce. Para decidir, la app reemplaza esa hora por el promedio de 23 y 01 UTC. En Kaggle no se toca.
- **Calibración con estaciones (solo producto).** Fuentes: SENAMHI, Dirección Zonal 4, *Reporte meteorológico DZ4* (boletines diarios publicados en gob.pe; datos preliminares), y NOAA NCEI, Integrated Surface Database, estación 84542099999 (SPHZ, Anta). Son 1349 noches de 13 estaciones, en jul–ago 2024, jun–ago 2025 y jun–ago 2026; en el repositorio solo hay estadísticas derivadas. La app resta un sesgo por zona a la temperatura del modelo y estima P(Tmin ≤ u) con una normal de dispersión σ por zona. Resultados ([docs/calibracion.md](docs/calibracion.md)):

| Validación | Fuente | MAE (°C) | Heladas ≤ 0 °C: acierto / falsa / perdida (de 158) | BSS ≤ 0 °C |
|---|---|---|---|---|
| Año nuevo, con estación (LOYO) | Modelo 3 km calibrado | 1.62 | 111 / 16 / 47 | 0.67 |
| Año nuevo, con estación (LOYO) | GFS calibrado | 2.11 | 124 / 79 / 34 | 0.486 |
| Sin estación (LOSO) | Modelo 3 km calibrado | 3.60 | 20 / 164 / 138 | −0.171 |
| Sin estación (LOSO) | GFS calibrado | 4.17 | 41 / 398 / 117 | −0.52 |
| Cualquiera | Modelo 3 km sin calibrar | 3.84 | 0 / 8 / 158 | — |

  El sesgo de cada estación es estable entre años: r de 0.94 a 0.99 entre pares de años, y su variación año a año (0.56 °C²) es pequeña frente a la variación entre estaciones (16.69 °C²). Por eso corregir con años anteriores es defendible donde hay estación; donde no la hay, ninguna fuente sirve calibrada. Con las reglas actuales, en la validación por año, las noches con Proteger acompañaron al 88 % de las heladas observadas, y el 72 % de los Proteger coincidió con una helada observada.
- **Decisión.** Cerca de una estación (< 15 km): Proteger si P(Tmin ≤ 0 °C) ≥ 0.3; Vigilar si P(≤ 0 °C) ≥ 0.1 o P(≤ 3 °C) ≥ 0.5. Lejos: regla prudente sobre el modelo sin calibrar. Los niveles están en `app/config.toml` y quedan **pendientes de revisión agronómica**.
- **Humedad y viento** del modelo: conservando su punto de rocío, distinguen helada blanca (con escarcha) de negra (aire seco), y si el aire está calmado.
- **Alrededor:** mensaje para WhatsApp con el rango y la palabra "probable" (sin porcentajes), vista de 3 noches, mapa con la zona calibrada y el sesgo de cada estación, y casos de demostración que funcionan sin internet.

## 6. Limitaciones y próximos pasos

- **Niveles de alerta y consejos pendientes de revisión agronómica**, y sin prueba con promotores todavía.
- **Calibración:** 13 estaciones y 3 temporadas secas, con boletines preliminares (los de 2024 leídos por OCR y verificados). La estación mide un punto y el modelo una celda de 3 km: el sesgo mezcla el error del modelo con la diferencia de altura. Lejos de las estaciones el sesgo no se transfiere, y más de la mitad de la franja agrícola (56 % de las celdas de 3000–4100 m) usa la regla prudente sin calibrar.
- **Probabilidad:** normal con σ por zona; según el diagrama de confiabilidad es conservadora cerca de las estaciones (una P de 0.5 corresponde a una frecuencia observada mayor). Lejos de ellas no se muestra.
- **Frecuencia de alertas:** donde casi siempre hiela (en Pachacoto, el 86 % de las noches observadas) la app avisa casi todas las noches, lo que es en gran parte correcto pero puede cansar. Hay que revisar la regla con agrónomos.
- **Modelo:** imita al WRF (febrero–junio de 2024), no a mediciones; da temperatura del aire a 2 m en una celda de 3 km, no la del cultivo. No usa nubosidad ni humedad del suelo.
- **Producto:** corre en local; las parcelas se guardan en un archivo de esa computadora y no está listo para varios usuarios.
- **Próximos pasos:** revisión agronómica y prueba con promotores; más estaciones para extender la zona calibrada; mensajes en quechua de Áncash revisados por hablantes; despliegue con cuentas por usuario.
