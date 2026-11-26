# Validación de la Tmin nocturna contra estaciones (generado por train/obs/validar_obs.py)

Solo para el producto y el reporte: estas observaciones no se usan para entrenar ni para Kaggle.

**Fuentes.** SENAMHI, *Reporte meteorológico DZ4* (boletines diarios publicados en gob.pe; Tmin de 07:00 a 07:00 hora local; datos preliminares, sin control de calidad propio; en muchos boletines de 2024 la tabla es una imagen y esos días faltan). NOAA ISD, estación 84542099999 (SPHZ, Anta, 2750 m): solo la mínima del parte SYNOP de 12 UTC (KA1, 12 h), porque el aeropuerto no reporta de noche. Meses: jul–ago 2024, jun–ago 2025 y jun–ago 2026 (SPHZ sin datos en 2026).

**Comparación.** U-Net `gfs_global_s01234` en la celda WRF de 3 km más cercana, con GFS histórico de Open-Meteo; GFS = interpolación bilineal de la grilla de entrada. Corrección por altura (análisis aparte): −6.5 °C/km por la diferencia entre la estación y la altura de la celda (U-Net) o la altura que Open-Meteo asignó al punto GFS.

Métricas en °C (sesgo = predicción − observación). Helada: Tmin ≤ 0 °C y ≤ 3 °C; acierto/falsa/perdida = aciertos, falsas alarmas y eventos no detectados.

## Por fuente

| grupo | fuente | n | sesgo | mae | r | obs<=0 | acierto<=0 | falsa<=0 | perdida<=0 | obs<=3 | acierto<=3 | falsa<=3 | perdida<=3 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| todas | U-Net | 1349 | 1.42 | 3.84 | 0.42 | 158 | 0 | 8 | 158 | 399 | 111 | 174 | 288 |
| todas | GFS interpolado | 1349 | -1.14 | 3.45 | 0.46 | 158 | 56 | 202 | 102 | 399 | 293 | 401 | 106 |
| todas | U-Net + corr. altura | 1349 | 3.01 | 3.64 | 0.66 | 158 | 0 | 0 | 158 | 399 | 41 | 1 | 358 |
| todas | GFS + corr. altura | 1349 | 4.43 | 4.58 | 0.64 | 158 | 0 | 0 | 158 | 399 | 2 | 0 | 397 |
| 2024 | U-Net | 440 | 1.76 | 4.14 | 0.46 | 65 | 0 | 3 | 65 | 161 | 51 | 60 | 110 |
| 2024 | GFS interpolado | 440 | -0.81 | 3.25 | 0.52 | 65 | 23 | 70 | 42 | 161 | 116 | 120 | 45 |
| 2024 | U-Net + corr. altura | 440 | 3.38 | 4.07 | 0.65 | 65 | 0 | 0 | 65 | 161 | 22 | 1 | 139 |
| 2024 | GFS + corr. altura | 440 | 4.92 | 5.1 | 0.66 | 65 | 0 | 0 | 65 | 161 | 1 | 0 | 160 |
| 2025 | U-Net | 441 | 1.2 | 3.43 | 0.42 | 35 | 0 | 5 | 35 | 102 | 33 | 63 | 69 |
| 2025 | GFS interpolado | 441 | -1.89 | 3.63 | 0.41 | 35 | 16 | 80 | 19 | 102 | 74 | 177 | 28 |
| 2025 | U-Net + corr. altura | 441 | 2.71 | 3.27 | 0.65 | 35 | 0 | 0 | 35 | 102 | 10 | 0 | 92 |
| 2025 | GFS + corr. altura | 441 | 4.18 | 4.29 | 0.62 | 35 | 0 | 0 | 35 | 102 | 0 | 0 | 102 |
| 2026 | U-Net | 468 | 1.32 | 3.95 | 0.39 | 58 | 0 | 0 | 58 | 136 | 27 | 51 | 109 |
| 2026 | GFS interpolado | 468 | -0.74 | 3.46 | 0.45 | 58 | 17 | 52 | 41 | 136 | 103 | 104 | 33 |
| 2026 | U-Net + corr. altura | 468 | 2.94 | 3.57 | 0.68 | 58 | 0 | 0 | 58 | 136 | 9 | 0 | 127 |
| 2026 | GFS + corr. altura | 468 | 4.21 | 4.36 | 0.64 | 58 | 0 | 0 | 58 | 136 | 1 | 0 | 135 |

## Con sesgo por estación corregido (validación cruzada por año)

| fuente | n | sesgo | mae | r | obs<=0 | acierto<=0 | falsa<=0 | perdida<=0 | obs<=3 | acierto<=3 | falsa<=3 | perdida<=3 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| U-Net con sesgo por estación (CV por año) | 1315 | -0.03 | 1.47 | 0.88 | 149 | 120 | 25 | 29 | 384 | 286 | 52 | 98 |
| GFS interpolado con sesgo por estación (CV por año) | 1315 | -0.03 | 1.56 | 0.87 | 149 | 125 | 35 | 24 | 384 | 281 | 93 | 103 |

## Por estación (sin corrección por altura; r_anom = correlación de anomalías)

| estacion | alt_m | alt_celda | alt_gfs | noches | obs_media | mae_unet | mae_gfs | sesgo_unet | sesgo_gfs | r_unet | r_gfs | r_anom_unet | r_anom_gfs |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Aija | 3508 | 3759 | 4163 | 20 | 0.1 | 3.91 | 2.12 | 3.91 | 2.12 | 0.53 | 0.6 | 0.53 | 0.6 |
| Anta (SPHZ) | 2750 | 2860 | 4170 | 122 | 5.4 | 3.46 | 3.74 | 3.39 | -3.74 | 0.45 | 0.52 | 0.45 | 0.52 |
| Chamana | 1228 | 1615 | 2450 | 22 | 11.0 | 2.76 | 2.14 | 2.53 | 0.2 | -0.37 | -0.41 | -0.37 | -0.41 |
| Chavin | 3140 | 3703 | 4508 | 129 | 7.5 | 6.09 | 8.1 | -6.09 | -8.1 | 0.5 | 0.58 | 0.5 | 0.58 |
| Chiquian | 3386 | 3742 | 4629 | 75 | 3.3 | 1.73 | 4.23 | -1.67 | -4.23 | 0.2 | 0.11 | 0.2 | 0.11 |
| Malvas | 3009 | 3289 | 2958 | 130 | 7.0 | 1.34 | 1.56 | -1.07 | 1.22 | 0.15 | 0.28 | 0.15 | 0.28 |
| Pachacoto | 3723 | 3819 | 4433 | 132 | -2.2 | 5.26 | 3.29 | 5.2 | 2.87 | 0.49 | 0.38 | 0.49 | 0.38 |
| Pariacoto | 1312 | 1293 | 2051 | 86 | 11.9 | 3.79 | 1.03 | 3.78 | -0.31 | 0.12 | 0.24 | 0.12 | 0.24 |
| Piscobamba | 3290 | 3268 | 3271 | 123 | 4.1 | 1.85 | 2.97 | 1.77 | 2.96 | 0.64 | 0.61 | 0.64 | 0.61 |
| Pomabamba | 2985 | 3308 | 3424 | 128 | 5.6 | 2.32 | 2.25 | 1.33 | 0.6 | 0.4 | 0.28 | 0.4 | 0.28 |
| Recuay | 3431 | 3533 | 4422 | 136 | 1.0 | 4.23 | 1.6 | 4.15 | -0.28 | 0.44 | 0.34 | 0.44 | 0.34 |
| Sihuas | 2716 | 3611 | 4253 | 116 | 8.5 | 4.12 | 7.73 | -4.09 | -7.73 | 0.46 | 0.41 | 0.46 | 0.41 |
| Yungay | 2466 | 2461 | 3662 | 130 | 3.9 | 7.18 | 1.92 | 7.18 | 1.67 | 0.25 | 0.32 | 0.25 | 0.32 |
