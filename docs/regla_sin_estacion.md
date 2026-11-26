# Regla sin estación cercana (PENDIENTE DE REVISIÓN)

**Estado:** propuesta del equipo, pendiente de revisión agronómica y de comparación con observaciones. Los valores están en `app/config.toml`, en `[umbrales]`, `[probabilidad]` y `[lejos]`.

## Por qué hace falta

La calibración con estaciones (`docs/calibracion.md`) solo funciona **cerca de una estación**. Si se deja fuera cada estación, que es lo que le pasa a una parcela sin estación, el sesgo no se transfiere: la mínima calibrada no mejora y su probabilidad sale peor que la climatología. Además, el sesgo del modelo cambia mucho de una estación a otra. En la calibración 1.2 va de −6.09 °C (Chavín) a +7.18 °C (Yungay) según la estación (`docs/calibracion.md`, "Por estación").

Por eso la app distingue dos zonas según `dist_estacion_km` de la celda de la parcela:

| Zona | Condición | Qué muestra |
|---|---|---|
| Con calibración | < `max_km_confiable` (15 km) | Mínima esperada calibrada, rango probable, probabilidad de helada y estación usada |
| Sin estación cercana | ≥ 15 km, o si `prob_ajuste` no es "ninguno" | Mínima del modelo **sin calibrar**, sin probabilidad, con el aviso de que puede desviarse varios grados (entre −6 y +7 °C según la estación) |

Cobertura: 851 de 2450 celdas (35 %) y 400 de las 910 celdas de 3000–4100 m (44 %) quedan a menos de 15 km de una estación. **Más de la mitad de la franja agrícola usa esta regla.**

## La regla

Se aplica a la temperatura horaria del modelo sin calibrar, después de corregir la hora 00 UTC:

- **Proteger:** alguna hora con T ≤ `t_proteger_c` (0 °C).
- **Vigilar:** alguna hora con T ≤ `t_vigilar_c` (3 °C), **o** una mínima entre las más frías de esa celda: T ≤ el percentil `percentil_vigilar` (p25) de la referencia.
- **Sin alerta:** en otro caso. La app no afirma que no helará: el aviso de la tarjeta lo recuerda.

**Referencia:** `app/calibracion/referencia_tmin_modelo.json`, generado con `docs/referencia_tmin.py`. Contiene p10, p25 y p50 de la Tmin nocturna (18:00–08:00, hora de Lima) **del mismo modelo sin calibrar**, por celda, en las 92 noches de junio a agosto de 2026, con los pesos del modelo cargado (hoy `gfs_global_s01234`) y el GFS archivado de Open-Meteo. Hay que regenerarla si cambian los pesos. En la franja agrícola sin estación, el p25 va de 2.2 a 8.0 °C (p10–p90; mediana 4.4 °C).

## Razones

1. **La mínima del modelo sirve para comparar, no como valor exacto.** Cuando dos noches o dos zonas difieren en el modelo, eso es información aunque el nivel absoluto esté desviado. Por eso se compara cada noche con las noches típicas de la misma celda, según el mismo modelo, y no con una cifra que el modelo podría errar por varios grados.
2. **Se mantienen los umbrales absolutos** (0 y 3 °C) porque, si el modelo ya marca frío absoluto, conviene no ignorarlo.
3. **No se muestra probabilidad**, porque la validación dejando fuera cada estación no la respalda.
4. **No se usa la regla de aire frío, calmado y seco** para subir a Proteger. Sin calibración, su base térmica es incierta y antes producía muchas alertas en la parte alta (`docs/frecuencia_alertas.md`). La humedad y el viento siguen apareciendo en la explicación (helada blanca o negra, aire calmado).

## Límites y efectos conocidos

- **Resultado en el invierno de 2026** (`docs/frecuencia_alertas.md`, lógica de la app): en las 510 celdas agrícolas sin estación, la regla da Vigilar en al menos 23 de 92 noches y Proteger casi nunca (p90 = 0), porque el modelo sin calibrar rara vez llega a 0 °C. Puede quedarse corta donde sí hiela: es la principal limitación fuera de la zona calibrada.
- **El 25 % es una frecuencia por construcción:** con la referencia de 2026, en el invierno de 2026 cada celda tiene Vigilar en al menos ~1 de cada 4 noches. Un año más frío daría más avisos y uno más cálido, menos. No se ha comprobado si esas noches coinciden con las heladas reales.
- **Una sola temporada de referencia.** La referencia depende de los pesos: si cambia el modelo, se regenera con `docs/referencia_tmin.py`.
- **En verano** casi ninguna noche está bajo el p25 de invierno, así que la regla dará pocos avisos, como corresponde a la temporada de lluvias.
- Si falta el archivo de referencia, solo quedan los umbrales absolutos.

## Para decidir (equipo y revisión agronómica)

- ¿El percentil adecuado es p25, p10 u otro? ¿Debe depender del cultivo o de su fase?
- ¿Conviene mostrar en estas zonas solo "noche fría / muy fría para su zona", sin cifra de temperatura?
- Con las estaciones, comparar la frecuencia de esta regla con la frecuencia observada de heladas en las estaciones, usando cada estación como si no existiera.
