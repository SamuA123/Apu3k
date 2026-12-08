# Calibración de la Tmin nocturna con estaciones (generado por train/obs/calibrar.py)

**Solo posproceso del producto.** Las observaciones no se usan para entrenar la U-Net ni para Kaggle: la
calibración se aplica a la salida del modelo `gfs_global_s01234`. En el repositorio solo hay estadísticas derivadas
(sesgos y sigmas) y metadatos públicos de las estaciones; los datos crudos no se suben.

## Fuentes y uso
- SENAMHI, Dirección Zonal 4: 'Reporte meteorológico DZ4' (boletines diarios publicados en gob.pe, https://www.gob.pe/institucion/senamhi/informes-publicaciones). Datos preliminares; solo se usan estadísticas derivadas.
- NOAA NCEI, Integrated Surface Database (ISD), estación 84542099999 (SPHZ, Anta): mínima del SYNOP de 12 UTC (KA1).
- Periodo: jul–ago 2024, jun–ago 2025 y jun–ago 2026 (SPHZ: 2024–2025). Tmin de 07:00 a 07:00 hora local (SPHZ: 19:00–07:00).
- Términos: los boletines de SENAMHI se publican en gob.pe como información pública ("el SENAMHI pone a
  disposición…"); no encontramos términos que prohíban el uso derivado, y SENAMHI pide citarlo como fuente.
  Los términos del portal de descarga de SENAMHI (con registro) no aplican: no lo usamos.

## Método
1. Sesgo por estación = media de (Tmin_modelo − Tmin_obs) en la celda WRF más cercana.
2. Extensión a la grilla: media + regresión opcional (covariables: `alt` altura de la celda, `rel` altura
   relativa al promedio de 11×11 celdas, `dz` celda − estación; en la grilla dz = 0) + interpolación del
   residuo con pesos exp(−d/L − |Δz|/H) y peso w0 hacia la regresión. Candidatos: 114.
3. Elección por validación cruzada interna dejando una estación fuera (LOSO), anidada en la evaluación.
   Elegido con todas las estaciones: **('rel', 15, 1500, 0.05)**.
4. σ(d) = sqrt(s0² + (k·d)²), d = distancia a la estación más cercana (km), ajustado por máxima
   verosimilitud con los residuos de la validación: s0 = 2.05 °C, k = 0.156 °C/km.
   P(Tmin ≤ u) = Φ((u − Tcal)/σ). En la evaluación, σ se ajusta sin la estación evaluada.
5. Aplicación en el producto: Tcal = Tmin_modelo − sesgo_c[celda]; la T horaria de esa noche se desplaza
   en la misma cantidad (aproximación: el sesgo se estimó para la mínima, no para cada hora).

## Resultados (LOSO = parcela sin estación; LOYO = año nuevo en zonas con estación)
| fuente | esquema | version | n | sesgo | mae | ≤0: obs/acierto/falsa/perdida | ≤3: obs/acierto/falsa/perdida |
| --- | --- | --- | --- | --- | --- | --- | --- |
| U-Net | LOSO | sin calibrar | 1349 | 1.42 | 3.84 | 158/0/8/158 | 399/111/174/288 |
| U-Net | LOSO | calibrada | 1349 | -1.36 | 3.6 | 158/20/164/138 | 399/292/320/107 |
| U-Net | LOYO | sin calibrar | 1349 | 1.42 | 3.84 | 158/0/8/158 | 399/111/174/288 |
| U-Net | LOYO | calibrada | 1349 | -0.18 | 1.62 | 158/111/16/47 | 399/296/61/103 |
| GFS interpolado | LOSO | sin calibrar | 1349 | -1.14 | 3.45 | 158/56/202/102 | 399/293/401/106 |
| GFS interpolado | LOSO | calibrada | 1349 | -1.57 | 4.17 | 158/41/398/117 | 399/293/425/106 |
| GFS interpolado | LOYO | sin calibrar | 1349 | -1.14 | 3.45 | 158/56/202/102 | 399/293/401/106 |
| GFS interpolado | LOYO | calibrada | 1349 | -0.94 | 2.11 | 158/124/79/34 | 399/322/175/77 |

## Probabilidades (dejar una estación fuera; climatología = frecuencia en las otras estaciones)
| fuente | esquema | brier≤0 | BSS≤0 | P≥0.5 ≤0: acierto/falsa/perdida | brier≤3 | BSS≤3 | P≥0.5 ≤3: acierto/falsa/perdida |
| --- | --- | --- | --- | --- | --- | --- | --- |
| U-Net | LOSO | 0.138 | -0.171 | 20/164/138 | 0.234 | -0.003 | 292/320/107 |
| U-Net | LOYO | 0.039 | 0.67 | 111/16/47 | 0.095 | 0.591 | 296/61/103 |
| GFS interpolado | LOSO | 0.179 | -0.52 | 41/398/117 | 0.245 | -0.053 | 293/425/106 |
| GFS interpolado | LOYO | 0.061 | 0.486 | 124/79/34 | 0.136 | 0.417 | 322/175/77 |

**Ajuste de probabilidades (`prob_ajuste`).** Brier medio de ≤0 y ≤3 °C con validación anidada dejando una
estación fuera: ninguno 0.1859, normal_sigma_escalada 0.2028, isotonica 0.2291. Elegido: **ninguno**
 (solo si mejora el Brier en ≥ 0.002).

![Diagrama de confiabilidad](calibracion_confiabilidad.png)

## Frecuencia de alertas de la app frente a heladas observadas (validación dejando un año fuera)
Regla de la app (app/config.toml, pendiente de revisión agronómica): Proteger si P(≤0 °C) ≥ 0.3;
Vigilar si P(≤0 °C) ≥ 0.1 o P(≤3 °C) ≥ 0.5. Una alerta frecuente donde hiela casi todas las
noches es correcta; la fatiga aparece si la alerta supera mucho a la frecuencia observada.

| estacion | noches | obs ≤0 % | obs ≤3 % | Proteger % | Vigilar % | heladas ≤0 con Proteger % | heladas ≤0 con alguna alerta % | Proteger con obs ≤0 % | alertas con obs ≤3 % |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Aija | 20 | 45 | 100 | 45 | 55 | 56.0 | 100.0 | 56.0 | 100.0 |
| Anta (SPHZ) | 122 | 0 | 3 | 0 | 2 |  |  |  | 0.0 |
| Chamana | 22 | 0 | 0 | 0 | 0 |  |  |  |  |
| Chavin | 129 | 0 | 3 | 0 | 0 |  |  |  |  |
| Chiquian | 75 | 0 | 45 | 0 | 59 |  |  |  | 48.0 |
| Malvas | 130 | 0 | 0 | 0 | 0 |  |  |  |  |
| Pachacoto | 132 | 86 | 96 | 99 | 1 | 99.0 | 100.0 | 85.0 | 96.0 |
| Pariacoto | 86 | 0 | 0 | 0 | 0 |  |  |  |  |
| Piscobamba | 123 | 1 | 23 | 0 | 7 | 0.0 | 100.0 |  | 100.0 |
| Pomabamba | 128 | 2 | 22 | 0 | 3 | 0.0 | 33.0 |  | 100.0 |
| Recuay | 136 | 24 | 84 | 39 | 60 | 69.0 | 100.0 | 42.0 | 84.0 |
| Sihuas | 116 | 0 | 1 | 0 | 0 |  |  |  |  |
| Yungay | 130 | 0 | 30 | 0 | 8 |  |  |  | 20.0 |
| TODAS | 1349 | 12 | 30 | 14 | 12 | 88.0 | 99.0 | 72.0 | 83.0 |

## Estabilidad del sesgo entre años
¿Es estable el sesgo de cada estación? Si lo es, corregirlo con años anteriores es defendible.

- **U-Net**: r(2024,2025) = 0.95 (n=11, |dif| media 1.03 °C); r(2024,2026) = 0.94 (n=9, |dif| media 1.06 °C); r(2025,2026) = 0.99 (n=9, |dif| media 0.53 °C). Varianza del sesgo entre estaciones 16.69 °C² frente a 0.56 °C² de variación año a año dentro de cada estación (11 estaciones).
- **GFS interpolado**: r(2024,2025) = 0.94 (n=11, |dif| media 1.08 °C); r(2024,2026) = 0.91 (n=9, |dif| media 1.16 °C); r(2025,2026) = 0.99 (n=9, |dif| media 0.63 °C). Varianza del sesgo entre estaciones 15.58 °C² frente a 0.62 °C² de variación año a año dentro de cada estación (11 estaciones).

Sesgo medio de la U-Net por estación y año (°C, estación-años con ≥ 8 noches):

| estacion | 2024 | 2025 | 2026 |
| --- | --- | --- | --- |
| Aija | 3.84 |  |  |
| Anta (SPHZ) | 4.2 | 2.97 |  |
| Chamana | 2.27 |  |  |
| Chavin | -6.24 | -6.14 | -5.96 |
| Chiquian | -1.71 | -1.63 |  |
| Malvas | -2.73 | -0.63 | -0.17 |
| Pachacoto | 5.69 | 4.25 | 5.5 |
| Pariacoto | 4.18 | 3.68 | 3.6 |
| Piscobamba | 1.9 | 1.77 | 1.68 |
| Pomabamba | 3.83 | 0.45 | 0.02 |
| Recuay | 4.89 | 2.98 | 4.41 |
| Sihuas | -3.49 | -3.97 | -4.58 |
| Yungay | 7.06 | 7.08 | 7.34 |

## Noches de 2024 leídas por OCR
Boletines DZ4 de 2024 con la tabla en imagen, leídos con train/obs/ocr_dz4.py (RapidOCR). Verificación: 847 de 847 Tmin iguales al texto donde hay ambos, y 20 de 20 valores (Tmax y Tmin) revisados a mano contra el PDF. Control de plausibilidad para todas las filas: fuera la Tmin que se aleja más de 10 °C de la mediana de su estación (descarta 1: el boletín del 24/07/2024 repite en Pariacoto la Tmin de Aija). Con la U-Net unet_global, sumar esas 216 noches dejó el MAE LOYO calibrado en 1.74 °C (antes 1.72), con el criterio de elección de la versión 1.1.

## Comparación con la calibración anterior
Antes: unet_global_s01234 (calibración 1.1); después: gfs_global_s01234 (calibración 1.2). Mismas noches y mismo método de elección.

| caso | n antes | n después | MAE antes | MAE después | ≤0 antes (obs/acierto/falsa/perdida) | ≤0 después | BSS≤0 antes | BSS≤0 después |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| U-Net · LOYO · calibrada | 1349 | 1349 | 1.62 | 1.62 | 158/104/14/54 | 158/111/16/47 | 0.672 | 0.67 |
| U-Net · LOSO · calibrada | 1349 | 1349 | 3.63 | 3.6 | 158/8/165/150 | 158/20/164/138 | -0.187 | -0.171 |
| GFS interpolado · LOYO · calibrada | 1349 | 1349 | 2.11 | 2.11 | 158/124/79/34 | 158/124/79/34 | 0.486 | 0.486 |

## Prueba con boletines no usados al calibrar (21 jul 2025 y 6–8 ago 2024)
Script: `docs/validacion_boletines.py`. Figura: [figuras/5_boletines_nuevos.png](figuras/5_boletines_nuevos.png).
Se usó la misma cadena que la app: GFS histórico de Open-Meteo, gfs_global_s01234, corrección de 00 UTC, Tmin de 07:00 a 07:00 y la calibración 1.2. Se marca como helada detectada una noche con P(Tmin ≤ 0) ≥ 0.3, que es el nivel "Proteger" de la app.
- **Noche del 20 al 21 jul 2025:** boletín DZ04 N° 138. Ese PDF no estaba entre las 1349 noches de la calibración, así que es una noche nueva para las 9 estaciones con dato. "Con su estación" usa el sesgo y la σ del JSON en su celda. "Sin su estación" usa el sesgo de la validación que deja esa estación fuera: equivale a una parcela situada a d km de la estación calibrada más cercana.
- **Noches 6–8 ago 2024:** ya estaban en la calibración. Por eso se usan las filas que dejan fuera el año 2024 o la estación (validación cruzada).

| caso | n | sesgo °C | MAE °C | heladas obs. | detectadas | falsas alarmas |
|---|---|---|---|---|---|---|
| 21 jul 2025, GFS interpolado (sin calibrar) | 9 | −0.84 | 3.75 | 2 | — | — |
| 21 jul 2025, modelo sin calibrar | 9 | +1.72 | 4.01 | 2 | — | — |
| 21 jul 2025, calibrado con su estación | 9 | +0.78 | **1.81** | 2 | 1 | 0 |
| 21 jul 2025, sin su estación, d ≤ 15 km | 4 | +3.42 | 3.42 | 2 | 1 | 0 |
| 21 jul 2025, sin su estación, d > 15 km | 5 | −3.83 | 4.34 | 0 | 0 | 3 |
| 6–8 ago 2024, dejando 2024 fuera | 21 | +1.27 | **2.20** | 4 | 4 | 1 |
| 6–8 ago 2024, sin su estación, d ≤ 15 km | 8 | +3.37 | 3.37 | 4 | 4 | 0 |
| 6–8 ago 2024, sin su estación, d > 15 km | 13 | −1.99 | 4.00 | 0 | 0 | 5 |

- **21 jul 2025:** la calibración baja el MAE de 4.0 a 1.8 °C. Detecta la helada de Pachacoto (−3.4 °C observado; P = 0.71). La de Recuay (−1.8 °C; P = 0.19) queda en "Vigilar", no en "Proteger".
- **Informe nacional de heladas de agosto 2024:** Recuay tuvo 6 días con helada y su mínima fue −2.8 °C el 7/08. Con el sesgo estimado sin 2024, el modelo ubica la noche más fría del mes en el 7/08, pero con Tcal = +0.1 °C. Ninguna noche queda en Tcal ≤ 0, aunque la suma de las probabilidades da 8.0 días esperados frente a los 6 observados. La temperatura central es alta en las noches más frías; la probabilidad compensa ese sesgo.
- **Coincide con lo anterior:** cerca de una estación, sin la propia (d ≤ 15 km), se detectan las heladas, pero con un sesgo cálido de unos +3.4 °C. Más lejos, el error se invierte y aparecen falsas alarmas. Son pocas noches (9 + 21), así que estas cifras ilustran el comportamiento, no lo miden.
- **Nota de datos:** el boletín DZ04 del 03/07/2025 tiene impresa la fecha 02/07/2025, así que validar_obs.py lo descarta como duplicado del 02/07 (se queda el primero, que es el correcto). En la calibración 1.2 solo falta esa noche; no hay valores mal fechados.

## Conclusión
- **Donde hay estación** (LOYO: el sesgo se estima con otros años y se aplica a uno nuevo), la U-Net calibrada
  es útil y algo mejor que el GFS calibrado: menor MAE, menos falsas alarmas de helada y mejor Brier (ver tablas).
  Sus probabilidades son conservadoras: σ (ajustado con residuos LOSO y LOYO juntos) es algo grande cerca de las
  estaciones, así que una P de 0.5 corresponde a una frecuencia observada mayor (ver el diagrama).
- **Donde no hay estación** (LOSO), el sesgo no se transfiere: varía de una estación a otra (de −6 a +5 °C) y
  ni la distancia ni el relieve lo explican con 13 estaciones. La calibración no mejora la Tmin, y las
  probabilidades son peores que la climatología (BSS < 0) y sobreconfiadas. Ningún ajuste global
  (σ escalada o isotónica) lo corrige con validación anidada; por eso `prob_ajuste` = ninguno.
- Para el producto: confiar en la alerta calibrada cerca de una estación (σ pequeño), y lejos de ellas mostrar
  la incertidumbre (σ crece con la distancia) sin presentar la probabilidad como precisa.

## Por estación
| estacion | alt_m | n_noches | sesgo_unet | sesgo_gfs | sesgo_unet_loso | eleccion_interna |
| --- | --- | --- | --- | --- | --- | --- |
| Aija | 3508 | 20 | 3.91 | 2.12 | 1.25 | dz+rel, L=0, H=0, w0=0 |
| Anta (SPHZ) | 2750 | 122 | 3.39 | -3.74 | 4.92 | rel, L=15, H=1500, w0=0.05 |
| Chamana | 1228 | 22 | 2.53 | 0.2 | 3.58 | rel, L=15, H=1500, w0=0.05 |
| Chavin | 3140 | 129 | -6.09 | -8.1 | 4.09 | alt+rel, L=15, H=500, w0=0.05 |
| Chiquian | 3386 | 75 | -1.67 | -4.23 | 1.62 | rel, L=15, H=500, w0=0.05 |
| Malvas | 3009 | 130 | -1.07 | 1.22 | 2.83 | dz+rel, L=15, H=500, w0=0.05 |
| Pachacoto | 3723 | 132 | 5.2 | 2.87 | 2.12 | rel, L=15, H=1500, w0=0.05 |
| Pariacoto | 1312 | 86 | 3.78 | -0.31 | 4.92 | rel, L=15, H=1500, w0=0.05 |
| Piscobamba | 3290 | 123 | 1.77 | 2.96 | -0.54 | rel, L=15, H=1500, w0=0.05 |
| Pomabamba | 2985 | 128 | 1.33 | 0.6 | 2.27 | rel, L=15, H=1500, w0=0.05 |
| Recuay | 3431 | 136 | 4.15 | -0.28 | 3.23 | rel, L=15, H=500, w0=0.05 |
| Sihuas | 2716 | 116 | -4.09 | -7.73 | 1.58 | dz+rel, L=0, H=0, w0=0 |
| Yungay | 2466 | 130 | 7.18 | 1.67 | 3.72 | rel, L=15, H=1500, w0=0.05 |

## Limitaciones
- 13 estaciones y 3 temporadas secas; el sesgo de una parcela lejos de toda estación es incierto (σ crece con d).
- Una celda de 3 km frente a un punto; los datos de SENAMHI son preliminares; en 2024 faltan muchos días.
- El sesgo se supone constante en la temporada y entre años; no se validó fuera de junio–agosto.
- La corrección de la T horaria con el sesgo de la mínima es una aproximación.
