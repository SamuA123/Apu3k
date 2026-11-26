# Frecuencia de alertas: junio a agosto de 2026

**Pregunta:** con las reglas actuales, ¿cuántas noches recibiría una alerta una parcela típica? Si son casi todas sin motivo, el usuario deja de creerle.

**Cómo se calculó** (`docs/frecuencia_alertas.py`): se usó el GFS archivado de Open-Meteo, del 1 de junio al 31 de agosto de 2026 (92 noches completas, de 18:00 a 08:00 en hora de Lima), solo para el producto. Cada una de las 910 celdas de 3000–4100 m (franja agrícola supuesta) se evaluó como si fuera una parcela, **con la lógica de la app** (`nucleo.evaluar`). Configuración: pesos `gfs_global_s01234`, corrección de 00 UTC, calibración 1.2 a menos de 15 km de una estación (400 celdas) y regla prudente más lejos (510 celdas). Como referencia, se aplicaron al GFS interpolado las reglas fijas sin calibrar. Los umbrales están en `app/config.toml` y siguen **pendientes de revisión agronómica**.

## Noches por celda (p10 / p50 / p90, de 92)

**App, celdas con estación cercana (calibradas)**

| Franja | Celdas | Proteger | Vigilar | Cualquier alerta |
|---|---|---|---|---|
| 3000–3300 m | 91 | 0 / 0 / 0 | 0 / 0 / 25 | 0 / 0 / 25 |
| 3300–3600 m | 101 | 0 / 0 / 8 | 0 / 2 / 71 | 0 / 2 / 81 |
| 3600–3900 m | 111 | 0 / 0 / 53 | 0 / 4 / 68 | 0 / 7 / 92 |
| 3900–4100 m | 97 | 0 / 0 / 91 | 0 / 2 / 66 | 0 / 34 / 92 |
| Toda la franja | 400 | 0 / 0 / 50 | 0 / 1 / 68 | 0 / 2 / 92 |

**App, celdas sin estación cercana (regla prudente)**

| Franja | Celdas | Proteger | Vigilar | Cualquier alerta |
|---|---|---|---|---|
| 3000–3300 m | 110 | 0 / 0 / 0 | 23 / 23 / 24 | 23 / 23 / 24 |
| 3300–3600 m | 127 | 0 / 0 / 0 | 23 / 23 / 27 | 23 / 23 / 27 |
| 3600–3900 m | 144 | 0 / 0 / 0 | 23 / 23 / 40 | 23 / 23 / 40 |
| 3900–4100 m | 129 | 0 / 0 / 1 | 23 / 31 / 88 | 23 / 31 / 91 |
| Toda la franja | 510 | 0 / 0 / 0 | 23 / 23 / 49 | 23 / 23 / 49 |

**GFS interpolado con reglas fijas (referencia)**

| Franja | Celdas | Proteger | Vigilar | Cualquier alerta |
|---|---|---|---|---|
| 3000–3300 m | 201 | 0 / 0 / 52 | 0 / 1 / 32 | 0 / 1 / 84 |
| 3300–3600 m | 228 | 0 / 2 / 71 | 0 / 1 / 33 | 0 / 3 / 90 |
| 3600–3900 m | 255 | 0 / 3 / 75 | 0 / 4 / 36 | 0 / 12 / 90 |
| 3900–4100 m | 226 | 0 / 10 / 82 | 0 / 5 / 42 | 0 / 28 / 92 |
| Toda la franja | 910 | 0 / 3 / 72 | 0 / 2 / 37 | 0 / 7 / 90 |

| Celdas de la franja (910) | App | GFS |
|---|---|---|
| Proteger en ≥ 50 % de las noches | 43 | 175 |
| Proteger en ≥ 80 % de las noches | 26 | 88 |
| Ninguna noche con Proteger | 770 | 366 |

![Noches con «Proteger» por celda: app frente a GFS](frecuencia_alertas.png)

## Qué dicen los números

1. **Cerca de una estación, las alertas se concentran donde hiela.** La celda mediana no recibe ningún Proteger, pero el 10 % más frío de 3900–4100 m lo recibe en 91 de 92 noches. Es la zona de Pachacoto, donde la mínima observada bajó de 0 °C en el 86 % de las noches de invierno. Allí, una alerta casi diaria es en gran parte correcta. Una comparación por estación con las heladas observadas está en `docs/calibracion.md` ("Frecuencia de alertas de la app frente a heladas observadas").
2. **Sin estación cercana, la regla prudente casi no da Proteger y da Vigilar en ~1 de cada 4 noches.** Ese 25 % sale de cómo se construyó la regla, con el percentil 25 de la misma temporada, no de una helada comprobada. Sin calibración, el modelo rara vez llega a 0 °C, así que Proteger casi no aparece en esas zonas, aunque allí también pueda helar. Es la principal limitación de la app fuera de la zona calibrada.
3. **El GFS con reglas fijas avisaría mucho más y en otros lugares:** 175 celdas con Proteger en la mitad de las noches o más, frente a 43 con la app. Que difieran no indica por sí solo cuál acierta. Lo que sí está medido, cerca de las estaciones y con años nuevos, es que la alerta calibrada tuvo 16 falsas alarmas frente a 79 del GFS calibrado, con 111 aciertos frente a 124, de 158 heladas (`docs/calibracion.md`).

## Opciones para el equipo (sin elegir)

- **A.** Separar "helada del aire" (mínima ≤ 0 °C) de "helada de suelo probable" (aire frío, calmado y seco).
- **B.** Lejos de las estaciones, cambiar el criterio relativo (p25) por uno validado contra estaciones, usando cada estación como si no existiera.
- **C.** Umbrales por cultivo o fase del cultivo.
- **D.** Mostrar cuántas noches avisó la app en las últimas 30, para que el usuario calibre su confianza.
- **E.** Más estaciones, para agrandar la zona calibrada (hoy, el 44 % de la franja agrícola).

## Cómo reproducirlo

Desde la raíz, con los pesos en `models/`:

```powershell
.venv\Scripts\python docs/frecuencia_alertas.py
```

La primera ejecución baja el GFS archivado en una sola consulta por rangos (unas 1 500 llamadas del plan gratis de Open-Meteo) y la guarda en `app/cache/`, que git ignora. Luego evalúa 910 celdas × 92 noches con la lógica de la app (unos 5 minutos en CPU), imprime estas tablas y regenera la figura. Las cifras cambian si cambian los pesos, la calibración o los umbrales.
