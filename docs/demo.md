# Recorrido de 90 segundos para el video

> **ESTRUCTURA, SIN CIFRAS.** Cada `[CIFRA: …]` se llena con lo que muestre la app cuando llegue la calibración 1.1 (calculada con la corrección de 00 UTC). Antes de grabar hay que volver a buscar y verificar las noches en la app; las fechas de abajo son provisionales.

**Caso:** el primero de los "Casos de demostración" de `app/casos_demo.json`, con parcelas de EJEMPLO (no son lugares reales) cerca de estaciones con muchas noches observadas: dos en zona alta junto a Pachacoto y una en el valle junto a Anta. Fechas provisionales: 22/06, 02/08 y 06/08/2026.

**Mensaje central:** cerca de una estación, la alerta calibrada usa el modelo de 3 km y, en la validación con años nuevos, da [CIFRA: falsas alarmas U-Net calibrada] falsas alarmas de helada frente a [CIFRA: falsas alarmas GFS calibrado] del GFS calibrado, con [CIFRA: aciertos U-Net] aciertos frente a [CIFRA: aciertos GFS] (de [CIFRA: heladas observadas]). Lejos de las estaciones no se calibra, y la app lo dice.

> No decir: que acierta en cada parcela, que es exacta, que el GFS "se equivoca" en un caso concreto, que es la primera de su tipo, ni cifras que no estén en la app o en `docs/calibracion.md`.

| Tiempo | Pantalla y toque | Qué decir |
|---|---|---|
| 0:00–0:10 | Abrir la app en el celular (390 px): **¿Protejo esta noche?** | "Un promotor agrario avisa a varios productores. Cada tarde decide qué parcelas proteger de la helada y hasta qué hora." |
| 0:10–0:20 | **Fecha pasada** → caso [CIFRA: fecha]. Aparece la etiqueta "Caso de demostración". | "Usamos una noche pasada del invierno de 2026 y tres parcelas de ejemplo." |
| 0:20–0:35 | Resumen **[CIFRA: resumen]** y la primera tarjeta: **[CIFRA: parcela, nivel, horario]**, "Mínima esperada [CIFRA] °C", "Probable entre [CIFRA] y [CIFRA] °C". | "La respuesta es directa: qué parcelas proteger y entre qué horas. Y no da una cifra falsa de exactitud: da un rango probable." |
| 0:35–0:50 | Abrir **Por qué y hora por hora**: "Calibrado con la estación [CIFRA: estación], a [CIFRA] km", punto de rocío, viento, helada blanca o negra. | "La temperatura del modelo de 3 km se corrige con la estación más cercana del SENAMHI. La humedad y el viento del modelo dicen si sería helada blanca o negra." |
| 0:50–1:05 | Abrir **GFS grueso y modelo de 3 km**: columnas "GFS" y "3 km calibrado". Señalar el valle: GFS [CIFRA] °C frente a 3 km calibrado [CIFRA] °C. | "Con el pronóstico global de 27 km, el valle sale bajo cero; el modelo calibrado no. En la validación, cerca de las estaciones, la alerta calibrada dio [CIFRA] falsas alarmas frente a [CIFRA] del GFS, con algo menos de aciertos. Esa es la apuesta: menos alarmas falsas, para que el aviso se siga creyendo." |
| 1:05–1:15 | Pestaña **Mapa**: la línea encierra la zona con estación cercana; cada estación muestra su sesgo. | "Solo calibramos cerca de una estación. En el resto, que es más de la mitad de la zona agrícola, la app lo avisa y usa una regla prudente." |
| 1:15–1:25 | Volver a **Decisión** → **Compartir por WhatsApp** → copiar. | "El mensaje queda listo para reenviar, con el rango y la palabra probable, sin porcentajes." |
| 1:25–1:30 | Pestaña **3 noches** (con **Esta noche** activo). | "Y puede mirar las próximas noches, sabiendo que la confianza baja con el plazo." |

## Para llenar antes de grabar

1. Traer la calibración 1.1 y correr `python -m pytest app/tests -q`: la prueba de la corrección de 00 UTC debe pasar.
2. Repetir la búsqueda de noches cerca de Pachacoto y Anta y verificar cada caso en la app (AppTest o navegador).
3. Copiar las cifras de la app y de `docs/calibracion.md` sin redondear a favor.
