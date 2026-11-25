# Frecuencia de alertas: junio a agosto de 2026

**Pregunta:** con los umbrales actuales, ¿cuántas noches recibiría una alerta una parcela típica? Si son casi todas, el usuario dejará de creerle.

**Datos:** GFS archivado de Open-Meteo, del 1 de junio al 31 de agosto de 2026 (92 noches completas, de 18:00 a 08:00 en hora de Lima). Se usa solo para el producto, no para entrenar. Se analizan las 910 celdas de 3 km entre 3000 y 4100 m (la franja agrícola supuesta). El modelo es `unet_global_s012` con la corrección de 00 UTC. El GFS se interpola de forma bilineal, sin relieve, y solo sirve de referencia. Los umbrales son los de `app/config.toml`, todavía **pendientes de revisión agronómica**:

- **Proteger:** alguna hora con T ≤ 0 °C, o con T ≤ 3 °C junto con viento < 2 m/s y punto de rocío ≤ 0 °C (frío + calma + seco).
- **Vigilar:** alguna hora con T ≤ 3 °C, sin llegar a Proteger.

## Noches por celda (p10 / p50 / p90, de 92)

**Modelo de 3 km**

| Franja | Celdas | Proteger | por T ≤ 0 | por frío + calma + seco | Vigilar | Cualquier alerta |
|---|---|---|---|---|---|---|
| 3000–3300 m | 201 | 0 / 0 / 2 | 0 / 0 / 0 | 0 / 0 / 2 | 0 / 0 / 1 | 0 / 0 / 5 |
| 3300–3600 m | 228 | 0 / 0 / 12 | 0 / 0 / 0 | 0 / 0 / 12 | 0 / 0 / 9 | 0 / 0 / 28 |
| 3600–3900 m | 255 | 0 / 1 / 29 | 0 / 0 / 0 | 0 / 1 / 29 | 0 / 0 / 22 | 0 / 2 / 49 |
| 3900–4100 m | 226 | 0 / 21 / 66 | 0 / 0 / 0 | 0 / 20 / 66 | 0 / 12 / 61 | 0 / 49 / 92 |
| Toda la franja | 910 | 0 / 0 / 35 | 0 / 0 / 0 | 0 / 0 / 35 | 0 / 0 / 30 | 0 / 0 / 71 |

**GFS interpolado (referencia)**

| Franja | Celdas | Proteger | por T ≤ 0 | por frío + calma + seco | Vigilar | Cualquier alerta |
|---|---|---|---|---|---|---|
| 3000–3300 m | 201 | 0 / 0 / 52 | 0 / 0 / 19 | 0 / 0 / 27 | 0 / 1 / 32 | 0 / 1 / 84 |
| 3300–3600 m | 228 | 0 / 2 / 71 | 0 / 0 / 29 | 0 / 2 / 31 | 0 / 1 / 33 | 0 / 3 / 90 |
| 3600–3900 m | 255 | 0 / 3 / 75 | 0 / 0 / 39 | 0 / 3 / 36 | 0 / 4 / 36 | 0 / 12 / 90 |
| 3900–4100 m | 226 | 0 / 10 / 82 | 0 / 0 / 49 | 0 / 7 / 37 | 0 / 5 / 42 | 0 / 28 / 92 |
| Toda la franja | 910 | 0 / 3 / 72 | 0 / 0 / 36 | 0 / 3 / 34 | 0 / 2 / 37 | 0 / 7 / 90 |

| Celdas de la franja (910) | Modelo | GFS |
|---|---|---|
| Proteger en ≥ 50 % de las noches | 56 | 175 |
| Proteger en ≥ 80 % de las noches | 18 | 88 |
| Ninguna noche con Proteger | 524 | 366 |

![Noches con «Proteger» por celda, modelo frente a GFS](frecuencia_alertas.png)

## Qué dicen los números

1. **En esta franja, el modelo nunca llega a T ≤ 0 °C en todo el invierno de 2026.** Todos sus "Proteger" salen de la regla frío + calma + seco. En esas noches, su mínima va de 1.1 a 2.8 °C (p10–p90; mediana 2.2 °C).
2. **Hay fatiga de alertas en la parte alta.** Entre 3900 y 4100 m, la celda mediana recibe Proteger 21 noches de 92 y alguna alerta 49 de 92. La del percentil 90 recibe alguna alerta las 92 noches. Por debajo de 3600 m, la celda mediana no recibe ninguna.
3. **Con el GFS interpolado habría más alertas y repartidas de otra forma**: 175 celdas con Proteger en la mitad de las noches o más, frente a 56 del modelo. Esto no indica cuál acierta. Lo dirá la comparación con estaciones que hace el equipo.
4. El modelo reproduce el WRF de la investigación, que en la puna podría marcar menos frío que el real (ver la sección 6 del reporte). Si eso se confirma, T ≤ 0 se activaría más y la regla frío + calma + seco pesaría menos.

## Opciones para el equipo (sin elegir)

La decisión corresponde al equipo, con la revisión agronómica y la comparación con estaciones.

- **A. Separar dos mensajes:** "helada del aire" (T ≤ 0 °C a 2 m) y "helada de suelo probable" (frío + calma + seco, cuando el suelo y las hojas pueden enfriarse por debajo del aire). Son dos niveles con textos y acciones distintos.
- **B. Exigir más condiciones para Proteger por la regla de aire seco:** por ejemplo, varias horas seguidas, o un rocío más bajo o un viento más calmado que los actuales. Hay que calibrarlo con observaciones y no ajustarlo para que "salgan menos alertas".
- **C. Umbrales por cultivo o por fase del cultivo:** la papa en emergencia no tolera lo mismo que en cosecha. Requiere que el usuario indique el cultivo.
- **D. Ajuste por parcela según su historia:** avisar cuando la noche es más fría de lo habitual para esa celda, en lugar de usar umbrales fijos. Requiere más historia que la que hoy se usa.
- **E. Mantener la regla y explicar la frecuencia:** mostrar "esta parcela tuvo aviso N de las últimas 30 noches" para que el usuario calibre su confianza.

## Cómo reproducirlo

Desde la raíz, con `data/static.npz` y los pesos en `models/`:

```powershell
.venv\Scripts\python docs/frecuencia_alertas.py
```

La primera ejecución baja el GFS archivado en una sola consulta por rangos (unas 1 500 llamadas del plan gratis de Open-Meteo) y la guarda en `app/cache/`, que git ignora. Luego aplica el modelo y las reglas de `app/nucleo.py`, imprime estas tablas y regenera la figura (unos 40 s en CPU con la caché). Las cifras cambian si cambian los pesos o los umbrales.
