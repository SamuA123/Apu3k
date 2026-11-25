# Validación de la Tmin nocturna contra estaciones (generado por train/obs/validar_obs.py)

Solo para el producto y el reporte: estas observaciones no se usan para entrenar ni para Kaggle.

**Fuentes.** SENAMHI, *Reporte meteorológico DZ4* (boletines diarios publicados en gob.pe; Tmin de 07:00 a 07:00 hora local; datos preliminares, sin control de calidad propio; en muchos boletines de 2024 la tabla es una imagen y esos días faltan). NOAA ISD, estación 84542099999 (SPHZ, Anta, 2750 m): solo la mínima del parte SYNOP de 12 UTC (KA1, 12 h), porque el aeropuerto no reporta de noche. Meses: jul–ago 2024, jun–ago 2025 y jun–ago 2026 (SPHZ sin datos en 2026).

**Comparación.** U-Net `unet_global_s012` en la celda WRF de 3 km más cercana, con GFS histórico de Open-Meteo; GFS = interpolación bilineal de la grilla de entrada. Corrección por altura (análisis aparte): −6.5 °C/km por la diferencia entre la estación y la altura de la celda (U-Net) o la altura que Open-Meteo asignó al punto GFS.

Métricas en °C (sesgo = predicción − observación). Helada: Tmin ≤ 0 °C y ≤ 3 °C; acierto/falsa/perdida = aciertos, falsas alarmas y eventos no detectados.

## Por fuente

| grupo | fuente | n | sesgo | mae | r | obs<=0 | acierto<=0 | falsa<=0 | perdida<=0 | obs<=3 | acierto<=3 | falsa<=3 | perdida<=3 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| todas | U-Net | 1133 | 1.38 | 3.77 | 0.41 | 126 | 0 | 4 | 126 | 322 | 79 | 146 | 243 |
| todas | GFS interpolado | 1133 | -1.25 | 3.48 | 0.45 | 126 | 44 | 177 | 82 | 322 | 236 | 351 | 86 |
| todas | U-Net + corr. altura | 1133 | 2.95 | 3.56 | 0.65 | 126 | 0 | 0 | 126 | 322 | 18 | 0 | 304 |
| todas | GFS + corr. altura | 1133 | 4.36 | 4.51 | 0.64 | 126 | 0 | 0 | 126 | 322 | 2 | 0 | 320 |
| 2024 | U-Net | 224 | 1.99 | 4.06 | 0.48 | 33 | 0 | 4 | 33 | 84 | 25 | 30 | 59 |
| 2024 | GFS interpolado | 224 | -1.04 | 3.2 | 0.54 | 33 | 11 | 45 | 22 | 84 | 59 | 70 | 25 |
| 2024 | U-Net + corr. altura | 224 | 3.53 | 4.18 | 0.65 | 33 | 0 | 0 | 33 | 84 | 8 | 0 | 76 |
| 2024 | GFS + corr. altura | 224 | 5.05 | 5.25 | 0.67 | 33 | 0 | 0 | 33 | 84 | 1 | 0 | 83 |
| 2025 | U-Net | 441 | 1.14 | 3.42 | 0.41 | 35 | 0 | 0 | 35 | 102 | 35 | 63 | 67 |
| 2025 | GFS interpolado | 441 | -1.89 | 3.63 | 0.41 | 35 | 16 | 80 | 19 | 102 | 74 | 177 | 28 |
| 2025 | U-Net + corr. altura | 441 | 2.66 | 3.24 | 0.64 | 35 | 0 | 0 | 35 | 102 | 8 | 0 | 94 |
| 2025 | GFS + corr. altura | 441 | 4.18 | 4.29 | 0.62 | 35 | 0 | 0 | 35 | 102 | 0 | 0 | 102 |
| 2026 | U-Net | 468 | 1.32 | 3.95 | 0.38 | 58 | 0 | 0 | 58 | 136 | 19 | 53 | 117 |
| 2026 | GFS interpolado | 468 | -0.74 | 3.46 | 0.45 | 58 | 17 | 52 | 41 | 136 | 103 | 104 | 33 |
| 2026 | U-Net + corr. altura | 468 | 2.94 | 3.57 | 0.67 | 58 | 0 | 0 | 58 | 136 | 2 | 0 | 134 |
| 2026 | GFS + corr. altura | 468 | 4.21 | 4.36 | 0.64 | 58 | 0 | 0 | 58 | 136 | 1 | 0 | 135 |

## Con sesgo por estación corregido (validación cruzada por año)

| fuente | n | sesgo | mae | r | obs<=0 | acierto<=0 | falsa<=0 | perdida<=0 | obs<=3 | acierto<=3 | falsa<=3 | perdida<=3 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| U-Net con sesgo por estación (CV por año) | 1112 | -0.04 | 1.44 | 0.88 | 120 | 99 | 21 | 21 | 312 | 229 | 46 | 83 |
| GFS interpolado con sesgo por estación (CV por año) | 1112 | -0.04 | 1.51 | 0.87 | 120 | 103 | 29 | 17 | 312 | 227 | 81 | 85 |

## Por estación (sin corrección por altura; r_anom = correlación de anomalías)

| estacion | alt_m | alt_celda | alt_gfs | noches | obs_media | mae_unet | mae_gfs | sesgo_unet | sesgo_gfs | r_unet | r_gfs | r_anom_unet | r_anom_gfs |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Aija | 3508 | 3759 | 4163 | 12 | 0.0 | 4.14 | 2.44 | 4.14 | 2.44 | 0.54 | 0.57 | 0.54 | 0.57 |
| Anta (SPHZ) | 2750 | 2860 | 4170 | 122 | 5.4 | 3.37 | 3.74 | 3.29 | -3.74 | 0.45 | 0.52 | 0.45 | 0.52 |
| Chamana | 1228 | 1615 | 2450 | 14 | 11.1 | 2.73 | 2.41 | 2.58 | -0.01 | -0.39 | -0.41 | -0.39 | -0.41 |
| Chavin | 3140 | 3703 | 4508 | 109 | 7.5 | 6.05 | 8.09 | -6.05 | -8.09 | 0.46 | 0.57 | 0.46 | 0.57 |
| Chiquian | 3386 | 3742 | 4629 | 56 | 3.3 | 1.77 | 4.3 | -1.63 | -4.3 | -0.06 | 0.06 | -0.06 | 0.06 |
| Malvas | 3009 | 3289 | 2958 | 108 | 6.8 | 1.15 | 1.75 | -0.85 | 1.51 | 0.13 | 0.33 | 0.13 | 0.33 |
| Pachacoto | 3723 | 3819 | 4433 | 111 | -2.1 | 5.35 | 3.27 | 5.28 | 2.82 | 0.52 | 0.37 | 0.52 | 0.37 |
| Pariacoto | 1312 | 1293 | 2051 | 72 | 11.9 | 3.5 | 0.95 | 3.5 | -0.15 | 0.06 | 0.29 | 0.06 | 0.29 |
| Piscobamba | 3290 | 3268 | 3271 | 105 | 4.1 | 1.82 | 2.89 | 1.71 | 2.88 | 0.65 | 0.64 | 0.65 | 0.64 |
| Pomabamba | 2985 | 3308 | 3424 | 106 | 6.1 | 1.92 | 1.97 | 0.76 | -0.02 | 0.53 | 0.4 | 0.53 | 0.4 |
| Recuay | 3431 | 3533 | 4422 | 113 | 1.1 | 4.1 | 1.69 | 4.0 | -0.45 | 0.44 | 0.34 | 0.44 | 0.34 |
| Sihuas | 2716 | 3611 | 4253 | 97 | 8.6 | 4.18 | 7.84 | -4.13 | -7.84 | 0.46 | 0.43 | 0.46 | 0.43 |
| Yungay | 2466 | 2461 | 3662 | 108 | 3.8 | 7.18 | 1.97 | 7.18 | 1.67 | 0.22 | 0.36 | 0.22 | 0.36 |
