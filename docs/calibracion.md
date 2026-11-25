# Calibración de la Tmin nocturna con estaciones (generado por train/obs/calibrar.py)

**Solo posproceso del producto.** Las observaciones no se usan para entrenar la U-Net ni para Kaggle: la
calibración se aplica a la salida del modelo `unet_global_s01234`. En el repositorio solo hay estadísticas derivadas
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
   Elegido con todas las estaciones: **('rel', 15, 500, 0.3)**.
4. σ(d) = sqrt(s0² + (k·d)²), d = distancia a la estación más cercana (km), ajustado por máxima
   verosimilitud con los residuos de la validación: s0 = 2.25 °C, k = 0.140 °C/km.
   P(Tmin ≤ u) = Φ((u − Tcal)/σ). En la evaluación, σ se ajusta sin la estación evaluada.
5. Aplicación en el producto: Tcal = Tmin_modelo − sesgo_c[celda]; la T horaria de esa noche se desplaza
   en la misma cantidad (aproximación: el sesgo se estimó para la mínima, no para cada hora).

## Resultados (LOSO = parcela sin estación; LOYO = año nuevo en zonas con estación)
| fuente | esquema | version | n | sesgo | mae | ≤0: obs/acierto/falsa/perdida | ≤3: obs/acierto/falsa/perdida |
| --- | --- | --- | --- | --- | --- | --- | --- |
| U-Net | LOSO | sin calibrar | 1133 | 0.83 | 3.27 | 126/0/4/126 | 322/79/146/243 |
| U-Net | LOSO | calibrada | 1133 | -1.1 | 3.41 | 126/0/107/126 | 322/211/299/111 |
| U-Net | LOYO | sin calibrar | 1133 | 0.83 | 3.27 | 126/0/4/126 | 322/79/146/243 |
| U-Net | LOYO | calibrada | 1133 | -0.25 | 1.76 | 126/68/8/58 | 322/235/64/87 |
| GFS interpolado | LOSO | sin calibrar | 1133 | -1.25 | 3.48 | 126/44/177/82 | 322/236/351/86 |
| GFS interpolado | LOSO | calibrada | 1133 | -1.04 | 3.98 | 126/27/201/99 | 322/234/365/88 |
| GFS interpolado | LOYO | sin calibrar | 1133 | -1.25 | 3.48 | 126/44/177/82 | 322/236/351/86 |
| GFS interpolado | LOYO | calibrada | 1133 | -0.21 | 1.88 | 126/73/24/53 | 322/236/96/86 |

## Probabilidades (dejar una estación fuera; climatología = frecuencia en las otras estaciones)
| fuente | esquema | brier≤0 | BSS≤0 | P≥0.5 ≤0: acierto/falsa/perdida | brier≤3 | BSS≤3 | P≥0.5 ≤3: acierto/falsa/perdida |
| --- | --- | --- | --- | --- | --- | --- | --- |
| U-Net | LOSO | 0.129 | -0.143 | 0/107/126 | 0.237 | -0.041 | 211/299/111 |
| U-Net | LOYO | 0.042 | 0.628 | 68/8/58 | 0.102 | 0.553 | 235/64/87 |
| GFS interpolado | LOSO | 0.153 | -0.357 | 27/201/99 | 0.229 | -0.005 | 234/365/88 |
| GFS interpolado | LOYO | 0.05 | 0.555 | 73/24/53 | 0.11 | 0.517 | 236/96/86 |

**Ajuste de probabilidades (`prob_ajuste`).** Brier medio de ≤0 y ≤3 °C con validación anidada dejando una
estación fuera: ninguno 0.1831, normal_sigma_escalada 0.1930, isotonica 0.1991. Elegido: **ninguno**
 (solo si mejora el Brier en ≥ 0.002).

![Diagrama de confiabilidad](calibracion_confiabilidad.png)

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
| Aija | 3508 | 12 | 4.14 | 2.44 | 1.37 | rel, L=15, H=500, w0=0.3 |
| Anta (SPHZ) | 2750 | 122 | 1.02 | -3.74 | 2.93 | rel, L=15, H=500, w0=0.3 |
| Chamana | 1228 | 14 | 2.58 | -0.01 | 1.9 | rel, L=15, H=500, w0=0.3 |
| Chavin | 3140 | 109 | -6.05 | -8.09 | 2.63 | rel, L=15, H=500, w0=0.3 |
| Chiquian | 3386 | 56 | -1.63 | -4.3 | 1.04 | rel, L=15, H=500, w0=0.3 |
| Malvas | 3009 | 108 | -0.85 | 1.51 | 3.74 | alt, L=15, H=500, w0=0.05 |
| Pachacoto | 3723 | 111 | 5.28 | 2.82 | 1.56 | rel, L=15, H=500, w0=0.3 |
| Pariacoto | 1312 | 72 | 2.9 | -0.15 | 2.54 | rel, L=15, H=500, w0=0.3 |
| Piscobamba | 3290 | 105 | 1.71 | 2.88 | -0.43 | rel, L=15, H=500, w0=0.3 |
| Pomabamba | 2985 | 106 | 0.73 | -0.02 | 1.55 | rel, L=15, H=500, w0=0.3 |
| Recuay | 3431 | 113 | 3.95 | -0.45 | 2.35 | rel, L=15, H=500, w0=0.3 |
| Sihuas | 2716 | 97 | -4.13 | -7.84 | 0.77 | rel, L=15, H=500, w0=0.3 |
| Yungay | 2466 | 108 | 4.45 | 1.67 | 2.07 | rel, L=15, H=500, w0=0.3 |

## Limitaciones
- 13 estaciones y 3 temporadas secas; el sesgo de una parcela lejos de toda estación es incierto (σ crece con d).
- Una celda de 3 km frente a un punto; los datos de SENAMHI son preliminares; en 2024 faltan muchos días.
- El sesgo se supone constante en la temporada y entre años; no se validó fuera de junio–agosto.
- La corrección de la T horaria con el sesgo de la mínima es una aproximación.
