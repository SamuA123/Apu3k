# Guion del video pitch (≤ 4:30)

> **Borrador con marcadores.** Cada `[CIFRA: …]` se llena con lo que muestran la app, `docs/calibracion.md` o el leaderboard **después** de integrar los pesos finales y la calibración 1.2. No se graba hasta que no quede ningún marcador. La rúbrica pide "menos diapositivas, más demo": la mitad del tiempo es la app funcionando.

**Reglas al grabar:** no decir que la app acierta en cada parcela, que es exacta, que es la primera de su tipo ni que el GFS "se equivoca" en un caso concreto. Decir "pronóstico" y "probable". Las parcelas del caso son de ejemplo.

| Tramo | Duración | Escena (ver storyboard) |
|---|---|---|
| 1. El problema | 0:00–0:30 | E1–E2 |
| 2. La idea y el modelo | 0:30–1:05 | E3–E4 |
| 3. Demo en el celular | 1:05–2:50 | E5–E11 |
| 4. ¿Se puede confiar? | 2:50–3:40 | E12–E14 |
| 5. Por qué es distinto | 3:40–4:05 | E15 |
| 6. Límites y cierre | 4:05–4:30 | E16 |

## 1. El problema (0:00–0:30)

> En la Cordillera Blanca, una sola helada puede quemar una campaña de papa. El promotor agrario que acompaña a varias comunidades decide cada tarde a quién avisar. Pero el pronóstico gratuito que todos usan, el GFS, mira la sierra en cuadros de 27 kilómetros: un solo número para el valle, la ladera y la puna.

## 2. La idea y el modelo (0:30–1:05)

> Entrenamos un modelo de inteligencia artificial que convierte ese pronóstico de 27 kilómetros en mapas de 3 kilómetros, usando el relieve. Aprende de las simulaciones del modelo físico WRF del proyecto AIRE-ANDINO de la PUCP, solo con la data oficial de la competencia. En Kaggle mejora la referencia [CIFRA: score público final] frente a [CIFRA: baseline del starter, 0.428 público]. Y corre en segundos en una computadora común.

## 3. Demo en el celular (1:05–2:50)

> Esta es la app: "¿Protejo esta noche?". El promotor registra sus parcelas una vez. Para mostrarla usamos una noche pasada del invierno de 2026, con tres parcelas de ejemplo cerca de estaciones del SENAMHI.

> Arriba, la respuesta: [CIFRA: resumen, p. ej. "Sí, proteger: 2 de 3 parcelas"]. La primera: [CIFRA: parcela], proteger de [CIFRA: horario]. Mínima esperada [CIFRA] °C, probable entre [CIFRA] y [CIFRA].

> ¿Por qué? Abrimos el detalle: la temperatura del modelo se corrigió con la estación de [CIFRA: estación], a [CIFRA] km. La humedad y el viento del modelo dicen si sería helada blanca o negra, y si el aire está calmado.

> El valle, en cambio, no necesita protección: [CIFRA] °C. Con el pronóstico global habría salido bajo cero, [CIFRA] °C. Avisarle a todos todas las noches hace que nadie crea el aviso.

> Con un toque, el mensaje queda listo para reenviar por WhatsApp, con el rango y la palabra "probable", sin porcentajes engañosos. Y puede mirar las próximas tres noches.

## 4. ¿Se puede confiar? (2:50–3:40)

> Lo comprobamos con [CIFRA: noches] mínimas reales de [CIFRA: 13] estaciones. Sin calibrar, el modelo no detectaba las heladas. Calibrado cerca de una estación, y probado en un año que no vio, detecta [CIFRA: aciertos] de [CIFRA: heladas] con [CIFRA: falsas alarmas] falsas alarmas; el GFS calibrado, [CIFRA] con [CIFRA]. Menos alarmas falsas, con algo menos de aciertos.

> Lejos de las estaciones, la corrección no funciona, y la app lo dice. En el mapa, la línea encierra la zona con una estación cerca, y cada estación muestra cuánto se desvía allí el modelo. Ahí no damos probabilidades: usamos una regla prudente y avisamos que el valor puede desviarse varios grados.

## 5. Por qué es distinto (3:40–4:05)

> No es otro mapa del clima: responde qué parcela proteger y hasta qué hora, explica por qué, dice cuánto confiar y prepara el aviso. Funciona en el celular, y si internet falla usa la última descarga.

## 6. Límites y cierre (4:05–4:30)

> Nos falta validarlo con agrónomos y con los propios promotores, sumar estaciones y llevar el mensaje al quechua de Áncash con hablantes. El código, el modelo y la validación están en nuestro repositorio. Somos Apu3k: [CIFRA: integrantes].

## Antes de grabar

- [ ] Pesos finales y calibración 1.2 integrados; pruebas en verde.
- [ ] Caso de demostración elegido y verificado en la app (P2); cifras copiadas de la pantalla.
- [ ] Cifras de validación copiadas de `docs/calibracion.md` sin redondear a favor.
- [ ] Lectura en voz alta cronometrada: ≤ 4:30, con margen para el límite de 5:00.
- [ ] Capturas regeneradas con `docs/video/capturas.py`.
