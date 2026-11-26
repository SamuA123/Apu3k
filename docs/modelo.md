# Modelo de downscaling de Apu3k

Sección técnica para la pregunta 1 del reporte y el pitch. Cifras tomadas de los registros de experimentos
(copiadas en [experimentos.md](experimentos.md) desde los registros de la rama `modelo-unet`), de sus mensajes de commit y del código (`train/red.py`,
`train/unet.py`, `train/validacion.py`). Lo no medido queda como **[PENDIENTE]**.

## 1. Arquitectura: `gfs_global`

Una red convolucional que **corrige al GFS interpolado a 3 km**, en vez de predecir desde cero.

- **Objetivo.** Para cada hora *t*: `Y = GFS(t) interpolado a 3 km + climatología horaria del residuo + red(x)·σ`.
  La red predice la anomalía normalizada (por variable) que queda tras esa base. La interpolación es bilineal y
  la climatología del residuo (por hora UTC y celda) se calcula con el train.
- **Entradas.** GFS en t−2, t−1 y t (17×13 celdas × 4 variables = 12 canales), normalizado con media y desviación del
  train; hora UTC como seno y coseno; relieve en 6 canales (altura, pendientes este-oeste y norte-sur, y altura
  relativa al promedio de 5, 11 y 21 celdas); 8 mapas aprendidos sobre la grilla GFS y 8 sobre la grilla de 3 km.
- **Cuerpo.**
  1. Codificador en la grilla GFS: 2 convoluciones 3×3, ancho 48.
  2. Paso a la grilla de 3 km con una matriz de interpolación fija; se concatena el GFS original.
  3. U-Net de 3 niveles: bloques residuales con convolución 3×3, GroupNorm, GELU y dropout 0.1; anchos 48, 96 y 96.
  4. Salida: convolución 1×1 a 4 variables.
- **Rama global.** Un perceptrón (14×221 → 128 → 48) mira todo el GFS y combina 48 mapas aprendidos de 70×35×4 que se
  suman a la salida: captura patrones de escala de dominio que una convolución no ve.
- **Entrenamiento.** Pérdida: media de la RMSE de cada variable normalizada, así las 4 pesan igual, como la métrica
  oficial. AdamW (lr 2e-3, decaimiento 1e-2), OneCycle, lotes de 32, recorte de gradiente 1.0 y **30 épocas fijas**:
  no se elige la época mirando la validación.
- **Ensamble.** 5 semillas (0–4) entrenadas con **todo el train**; se promedian, recortando RH a 0–100 en cada una.
- **Datos.** Solo la data oficial de la competencia (train.npz, test.npz, static.npz).

## 2. Validación

`train/validacion.py`. Corte temporal, nunca aleatorio; cada corte entrena solo con el pasado y deja **24 h de
separación** antes del tramo evaluado. Solo puntúan las horas 00, 03, …, 21 UTC, como en Kaggle. Métrica:
`skill = 1 − media de (RMSE / RMSE de la climatología)` por variable, con la climatología del tramo de entrenamiento.

| Corte | Entrena con | Evalúa |
|---|---|---|
| abril | 18/02 al 08/04 | 10–23 abril |
| mayo | 18/02 al 14/05 | 16–30 mayo |
| junio | 18/02 al 14/06 | 16–30 junio |
| lejano | 18/02 al 14/05 | 16–30 junio: simula el salto de estación del test (julio–agosto) |

Ruido entre semillas: 0.001–0.006 de skill. Por eso solo se considera mejora real una de **≥ 0.01**.

## 3. Experimentos (todos, incluidos los que no funcionaron)

Skill por corte. Salvo indicación, 1 semilla. Referencia del starter (promedio de 3 semillas, `train/validacion.py`):
abril 0.132 · mayo 0.301 · junio 0.334.

### Arquitectura y entrenamiento (referencia `unet_global`: mayo 0.329 · junio 0.359)
| Variante | Mayo | Junio | Resultado |
|---|---|---|---|
| `unet` (U-Net sin rama global, pérdida MSE)¹ | 0.313 | 0.349 | primera versión |
| `unet_rmse` (U-Net sin rama global, pérdida RMSE)¹ | 0.307 | 0.348 | igual |
| `unet_global` (U-Net + rama global, pérdida RMSE) | 0.329 | 0.359 | elegido como base |
| plano (sin U-Net) | 0.321 | 0.333 | peor |
| sin relieve | 0.299 | 0.347 | peor: el relieve ayuda |
| ruido en la entrada (0.15) | 0.255 | 0.314 | peor |
| más dropout (0.3) | 0.317 | 0.349 | peor |
| más angosta (w = 24) | 0.318 | 0.338 | peor |
| 15 épocas | 0.313 | 0.342 | peor |
| 60 épocas | 0.290 | 0.352 | peor (sobreajuste en mayo) |

¹ Registro de la sesión, sin archivo: la primera corrida se imprimió en la terminal y no quedó en `salidas/`.

### Capacidad, pérdida y datos (referencia `unet_global`: mayo 0.330 · junio 0.359)
| Variante | Abril | Mayo | Junio | Resultado |
|---|---|---|---|---|
| más peso al viento (0.8/0.8/1.2/1.2) | | 0.332 | 0.356 | sin mejora |
| rama global ×2 (96 mapas) | | 0.329 | 0.353 | sin mejora |
| más ancha (w = 64) | | 0.326 | 0.362 | sin mejora clara |
| 40 épocas | | 0.330 | 0.359 | igual |
| recencia τ = 20 días | 0.137 | 0.312 | 0.340 | peor |
| recencia τ = 45 días | 0.140 | 0.316 | 0.354 | peor |
| horas pasadas t−5…t | | 0.330 | 0.358 | igual |
| horas pasadas t−12…t | | 0.327 | 0.341 | peor |
| horas futuras t−2…t+3 | | 0.328 | 0.361 | sin mejora |
| red con atención (d = 128, 3 capas) | | 0.273 | 0.330 | peor |

### Ensambles y mezclas (referencia `unet_global` ×3: abril 0.161 · mayo 0.342 · junio 0.372)
| Mezcla | Abril | Mayo | Junio |
|---|---|---|---|
| `unet_global` ×1 | 0.148 | 0.330 | 0.359 |
| `unet_global` ×3 | 0.161 | 0.342 | 0.372 |
| `unet_global` ×5 | 0.164 | 0.346 | 0.374 |
| ancha (w = 64) ×3 | 0.161 | 0.344 | 0.374 |
| 8 redes (×5 + ancha ×3) | 0.167 | 0.348 | 0.376 |
| ×3 + kernel ridge RBF (0.7/0.3) | 0.175 | 0.341 | 0.376 |
| ×3 + especialista en viento al 50 % en U,V | | 0.345 | 0.377 |
| pseudoetiquetas del test ×1 | | 0.345 | 0.368 |
| ×3 + pseudoetiquetas (50/50) | | 0.346 | 0.373 |

Ninguna mezcla llega a +0.01 en junio sin empeorar mayo frente a ×5. Los modelos de control por CPU (kernel ridge,
ridge por píxel) se documentan en `train/control.py` y `train/krr.py`: solos no superan al starter.

### Base GFS frente a climatología (el cambio que sí funcionó)
| Modelo | Lejano | Mayo | Junio |
|---|---|---|---|
| `unet_global` (corrige a la climatología) | 0.287 | 0.326 | 0.353 |
| **`gfs_global`** (corrige al GFS interpolado) | **0.342** | **0.342** | **0.375** |
| diferencia | +0.055 | +0.016 | +0.022 |

Error frente al WRF en unidades físicas (RMSE, registro `base_gfs` de [experimentos.md](experimentos.md), 1 semilla):

| Modelo · corte | RH (%) | T (°C) | U (m/s) | V (m/s) |
|---|---|---|---|---|
| `gfs_global` · junio | 9.42 | 0.85 | 1.61 | 1.52 |
| `gfs_global` · lejano | 10.91 | 1.05 | 1.84 | 1.75 |
| `unet_global` · junio | 9.86 | 0.93 | 1.64 | 1.54 |
| `unet_global` · lejano | 11.96 | 1.41 | 1.84 | 1.78 |

La mayor ganancia está en el corte **lejano**, el que imita el test: al partir del GFS del día, el modelo depende
menos de la climatología de febrero–junio, que no representa julio–agosto. Por variable, en el corte lejano:
RH 0.483 frente a 0.433 y T 0.548 frente a 0.392; el viento casi no cambia (U 0.201 frente a 0.199, V 0.138 frente a 0.126).

## 4. Determinismo

- Las interpolaciones de la red (grilla GFS → 3 km y subidas de la U-Net) son **matrices fijas** equivalentes a
  `grid_sample`/`interpolate` (diferencia ≤ 2e-6). Así el gradiente no depende de operaciones atómicas de CUDA.
- Modo determinista de PyTorch: `torch.use_deterministic_algorithms(True)`, `CUBLAS_WORKSPACE_CONFIG=:4096:8`,
  `cudnn.deterministic=True`, semillas fijas. Dos entrenamientos con la misma semilla dan pesos idénticos bit a bit
  (commit 25eabe3).
- Entre GPU y CPU, o entre GPUs distintas, los resultados aún difieren en el orden de 1e-2.

## 5. Kaggle (leaderboard público, ~30 % de los días del test)

| Envío | Score público |
|---|---|
| starter del repositorio | 0.42784 |
| `unet_global` ×3 | 0.48648 |
| `unet_global` ×5 | 0.48547 |
| `gfs_global` ×5 | 0.49324 |

El ranking final usa el leaderboard privado (~70 %), que no se conoce hasta el cierre.

## 6. Tamaño y costo

| | |
|---|---|
| Parámetros por red (`red.construir` con `CONFIGS["gfs_global"]`) | 1 468 060 |
| Parámetros del ensamble de 5 semillas | 7 340 300 |
| Tamaño de los pesos `gfs_global_s01234.pt` (5 redes, normalización y relieve) | 30.8 MB |
| Inferencia de 24 h en CPU, 5 redes | 0.73–0.88 s con `gfs_global_s01234.pt` (Intel Core i5-13400F, 16 hilos, PyTorch 2.14, 5 repeticiones) |
| Entrenamiento en GPU (RTX 3060), 1 semilla | `unet_global`: 154 s para los cortes de mayo y junio juntos; `gfs_global` en modo determinista: 559 s para los cortes lejano, junio y mayo (registros de entrenamiento de la rama `modelo-unet`) |

Comparación de referencia: según la guía del participante, cada simulación del modelo físico WRF a 3 km tarda
horas de cómputo y requiere especialistas; el modelo produce las 24 horas en menos de un segundo en una CPU de escritorio.
