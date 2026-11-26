# Guion del video pitch (≤ 4:30)

> **Cifras verificadas** con los pesos `gfs_global_s01234`, la calibración 1.2 y el caso de demostración **lun 20/07/2026** (ver `docs/demo.md`). Validación: `docs/calibracion.md`. Kaggle: leaderboard **público**; el privado se conoce al cierre. Queda un solo marcador: integrantes. La rúbrica pide "menos diapositivas, más demo": la mitad del tiempo es la app funcionando.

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

> Entrenamos un modelo de inteligencia artificial que convierte ese pronóstico de 27 kilómetros en mapas de 3 kilómetros, usando el relieve. Aprende de las simulaciones del modelo físico WRF del proyecto AIRE-ANDINO de la PUCP, solo con la data oficial de la competencia. En el leaderboard público de Kaggle obtiene 0.493, es decir, 49 % menos error que la climatología; el modelo de partida de los organizadores obtiene 0.428. Y corre en segundos en una computadora común, sin tarjeta gráfica.

## 3. Demo en el celular (1:05–2:50)

> Esta es la app: "¿Protejo esta noche?". El promotor registra sus parcelas una vez. Para mostrarla usamos una noche pasada del invierno de 2026, con tres parcelas de ejemplo cerca de estaciones del SENAMHI.

> Arriba, la respuesta: "Sí, proteger: 2 de 3 parcelas". La primera, en la zona alta: proteger de 2 a 8 de la mañana. Mínima esperada: menos 0.9 grados, probable entre menos 3.9 y 2.1.

> ¿Por qué? Abrimos el detalle: aquí el modelo suele salir 2.7 grados más cálido, y se corrigió con la estación de Pachacoto, a 7 kilómetros. La humedad y el viento del modelo dicen si sería helada blanca o negra: esta noche, aire calmado y casi saturado, probable helada blanca.

> El valle, en cambio, no necesita protección: mínima esperada 6.4 grados. Con el pronóstico global habría que protegerlo también. En la estación de Anta, en ese valle, no se registró ninguna helada en 122 noches de invierno. Avisarle a todos todas las noches hace que nadie crea el aviso.

> Con un toque, el mensaje queda listo para reenviar por WhatsApp, con el rango y la palabra "probable", sin porcentajes engañosos. Y puede mirar las próximas tres noches.

## 4. ¿Se puede confiar? (2:50–3:40)

> Lo comprobamos con 1349 mínimas reales de 13 estaciones del SENAMHI y del aeropuerto de Anta. Sin calibrar, el modelo no detectaba ninguna de las 158 heladas. Calibrado cerca de una estación, y probado en un año que no vio, detecta 111 de 158 con 16 falsas alarmas; el GFS calibrado, 124 con 79. Unas cinco veces menos alarmas falsas, a cambio de un diez por ciento menos de aciertos.

> Lejos de las estaciones, la corrección no funciona, y la app lo dice. En el mapa, la línea encierra la zona con una estación cerca, y cada estación muestra cuánto se desvía allí el modelo. Ahí no damos probabilidades: usamos una regla prudente y avisamos que el valor puede desviarse varios grados.

## 5. Por qué es distinto (3:40–4:05)

> No es otro mapa del clima: responde qué parcela proteger y hasta qué hora, explica por qué, dice cuánto confiar y prepara el aviso. Funciona en el celular, y si internet falla usa la última descarga.

## 6. Límites y cierre (4:05–4:30)

> Nos falta validarlo con agrónomos y con los propios promotores, sumar estaciones y llevar el mensaje al quechua de Áncash con hablantes. El código, el modelo y la validación están en nuestro repositorio. Somos Apu3k: [PENDIENTE: integrantes].

## Antes de grabar

- [x] Pesos finales y calibración 1.2 integrados; pruebas en verde.
- [x] Caso de demostración elegido y verificado en la app (P2); cifras copiadas de la pantalla.
- [x] Cifras de validación copiadas de `docs/calibracion.md` sin redondear a favor.
- [ ] Integrantes.
- [ ] Lectura en voz alta cronometrada: ≤ 4:30, con margen para el límite de 5:00.
- [ ] Capturas regeneradas con `docs/video/capturas.py`.
