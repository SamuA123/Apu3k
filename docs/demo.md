# Recorrido de 90 segundos para el video

Caso de demostración **lun 20/07/2026** (`app/casos_demo.json`), con parcelas de EJEMPLO (no son lugares reales) cerca de estaciones con muchas noches observadas: dos en zona alta junto a Pachacoto y una en el valle junto a Anta. Todas las cifras salen de la app con los pesos `gfs_global_s01234` y la calibración 1.2. Funciona sin internet: el GFS de esas noches está guardado en `app/demo_offline/`. Si cambian los pesos o la calibración, hay que volver a anotar las cifras.

**Mensaje central:** cerca de una estación, la alerta calibrada usa el modelo de 3 km y, en la validación con años nuevos, dio **16 falsas alarmas de helada frente a 79 del GFS calibrado**, con **111 aciertos frente a 124**, de 158 heladas observadas (`docs/calibracion.md`). Son unas 5 veces menos falsas alarmas a cambio de ~10 % menos aciertos. Lejos de las estaciones no se calibra, y la app lo dice.

> No decir: que acierta en cada parcela, que es exacta, que el GFS "se equivoca" en este caso concreto, que es la primera de su tipo, ni cifras que no estén en la app o en `docs/`.

| Tiempo | Pantalla y toque | Qué decir |
|---|---|---|
| 0:00–0:10 | Abrir la app en el celular (390 px): **¿Protejo esta noche?** | "Un promotor agrario avisa a varios productores. Cada tarde decide qué parcelas proteger de la helada y hasta qué hora." |
| 0:10–0:20 | **Fecha pasada** → caso **lun 20/07**. Aparece la etiqueta "Caso de demostración". | "Usamos una noche pasada del invierno de 2026 y tres parcelas de ejemplo." |
| 0:20–0:35 | Resumen **Sí, proteger: 2 de 3 parcelas**. Primera tarjeta: **EJEMPLO B (zona alta, sureste), Proteger, de 02:00 a 08:00**, "Mínima esperada -0.9 °C", "Probable entre -3.9 y 2.1 °C". | "La respuesta es directa: qué parcelas proteger y entre qué horas. Y no da una cifra falsa de exactitud: da un rango probable." |
| 0:35–0:50 | Abrir **Por qué y hora por hora**: "aquí el modelo suele salir 2.7 °C más cálido", "Calibrado con la estación Pachacoto, a 7 km", punto de rocío -0.9 °C → helada blanca, viento calmado 1.0 m/s. | "La temperatura del modelo de 3 km se corrige con la estación del SENAMHI más cercana. La humedad y el viento del modelo dicen si sería helada blanca o negra." |
| 0:50–1:05 | Abrir **GFS grueso y modelo de 3 km: cambia en 3 de 3**. Valle: GFS **1.3 °C · Proteger** frente a 3 km calibrado **6.4 °C · Sin alerta**. | "Con el pronóstico global de 27 km habría que proteger también el valle. En la estación de Anta, en ese valle, no se registró ninguna helada en 122 noches de invierno. Cerca de las estaciones, la alerta calibrada dio 16 falsas alarmas frente a 79 del GFS, con algo menos de aciertos: 111 frente a 124. Esa es la apuesta: menos alarmas falsas, para que el aviso se siga creyendo." |
| 1:05–1:15 | Pestaña **Mapa**: la línea encierra la zona con estación cercana; cada estación muestra su sesgo. | "Solo calibramos cerca de una estación. En el resto, que es más de la mitad de la zona agrícola, la app lo avisa y usa una regla prudente." |
| 1:15–1:25 | Volver a **Decisión** → **Compartir por WhatsApp** → copiar. | "El mensaje queda listo para reenviar, con el rango y la palabra probable, sin porcentajes." |
| 1:25–1:30 | Pestaña **3 noches** (con **Esta noche** activo). | "Y puede mirar las próximas noches, sabiendo que la confianza baja con el plazo." |

## Cifras del caso (de la app)

| Parcela | Estación (distancia) | 3 km calibrado | Rango probable | Prob. helada | GFS |
|---|---|---|---|---|---|
| EJEMPLO B (zona alta, sureste) | Pachacoto (7 km) | -0.9 °C · Proteger, de 02:00 a 08:00 | -3.9 a 2.1 °C | alrededor de 70 % | 0.4 °C · Vigilar |
| EJEMPLO A (zona alta, sur) | Pachacoto (1 km) | -0.2 °C · Proteger, de 04:00 a 08:00 | -2.9 a 2.4 °C | alrededor de 50 % | 0.9 °C · Vigilar |
| EJEMPLO C (valle) | Anta (9 km) | 6.4 °C · Sin alerta | 3.2 a 9.6 °C | menos de 10 % | 1.3 °C · Proteger |

Otros casos en la app: **lun 06/07** (valle: GFS -1.5 °C · Proteger frente a 5.7 °C · Sin alerta) y **sáb 27/06** (valle: GFS -1.2 °C · Proteger frente a 6.0 °C · Sin alerta).

## Contexto honesto

- En invierno de 2026, con estas reglas, las parcelas altas de ejemplo tienen Proteger casi todas las noches (89 y 91 de 91). En la estación de Pachacoto la mínima bajó de 0 °C en el 86 % de las noches observadas, así que allí la alerta frecuente es en gran parte correcta (`docs/calibracion.md`, frecuencia de alertas).
- Con el GFS, el valle de ejemplo tendría Proteger 68 de 91 noches; con el modelo calibrado, ninguna.
