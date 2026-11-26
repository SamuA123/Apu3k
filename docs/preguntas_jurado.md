# Preguntas difíciles del jurado (con respuestas cortas y fuentes)

Para el video y la final en vivo. Cada respuesta cita su fuente en el repositorio. Si algo no lo sabemos, lo decimos y
explicamos cómo lo averiguaríamos. Las cifras de heladas son de 1349 noches de 13 estaciones, junio–agosto de 2024–2026.

---

**1. ¿Por qué corregir al GFS y no predecir desde la climatología?**
Porque el test es julio–agosto y entrenamos con febrero–junio. Si el modelo parte de la climatología de train, arrastra
una estación que no es la del test; si parte del GFS de esa misma hora, solo aprende la corrección local. En el corte
que simula ese salto (entrenar hasta mediados de mayo y evaluar fines de junio), el skill sube de 0.287 a 0.342 (+0.055);
en junio, +0.022, y en mayo, +0.016. En Kaggle público pasamos de 0.48648 a 0.49324.
*Fuente: docs/modelo.md §3 y §5.*

**2. ¿Cómo saben que no hay fuga de datos?**
- **Validación:** siempre con cortes temporales, nunca aleatorios. Cada corte entrena solo con el pasado y deja 24 h
  de separación; solo puntúan las horas que evalúa Kaggle.
- **Entrenamiento:** 30 épocas fijas, sin elegir la época mirando la validación.
- **Kaggle:** el modelo usa solo la data oficial; el test entra únicamente como entrada GFS.
- **Calibración:** las estaciones nunca se usan para entrenar ni para Kaggle. Sus parámetros se eligen con validación
  anidada: nada mira la estación o el año que se evalúa.

*Fuente: docs/modelo.md §1–2; docs/calibracion.md, "Método".*

**3. ¿Qué tan bueno es frente al WRF?**
En junio (1 semilla), el error frente al WRF es 0.85 °C en temperatura, 9.4 % en humedad y 1.6 y 1.5 m/s en las
componentes del viento: un 37 % menos error que la climatología (skill 0.375). En Kaggle público, 0.49324. El
leaderboard privado (70 % del test) no lo conocemos hasta el cierre.
*Fuente: docs/modelo.md §3 y §5.*

**4. ¿Por qué el viento sale peor?**
Porque depende del relieve fino y de fenómenos que el GFS de 27 km no ve. En junio, el skill es 0.58 en
temperatura y 0.44 en humedad, pero 0.28 y 0.20 en las dos componentes del viento. Probamos más peso al viento, un
especialista solo de viento y más capacidad: ninguno llegó a +0.01.
*Fuente: docs/modelo.md §3.*

**5. ¿Por qué 5 semillas?**
Promediar redes entrenadas con semillas distintas reduce la varianza. En validación, con `unet_global`, de 1 a 3 semillas
junio pasa de 0.359 a 0.372, y de 3 a 5, a 0.374. Más allá la ganancia es menor que el ruido entre semillas (0.001–0.006). En Kaggle público,
×3 y ×5 dieron casi lo mismo (0.48648 y 0.48547); elegimos 5 por la validación, no por el leaderboard público.
*Fuente: docs/modelo.md §2–3 y §5.*

**6. ¿Es reproducible?**
- El notebook entrena solo con la data oficial, con semillas fijas y el modo determinista de PyTorch.
- Las interpolaciones de la red son matrices fijas, para que el gradiente no dependa del orden de las operaciones en la GPU.
- Dos entrenamientos con la misma semilla dan pesos idénticos.
- Entre GPU y CPU, o entre GPUs distintas, queda una diferencia del orden de 1e-2.

*Fuente: docs/modelo.md §4; train/submission_notebook.ipynb.*

**7. ¿Por qué no detectan todas las heladas?**
- **Sin calibrar:** el modelo no detecta ninguna de las 158 noches con helada (≤0 °C). Es 1.4 °C más cálido en promedio
  que las estaciones, y hasta 5–7 °C en algunas de las que hielan; ver la pregunta 11.
- **Calibrado, cerca de una estación:** detecta 111 con 16 falsas alarmas.
- **Por qué quedan pérdidas:**
  - Una celda de 3 km no es un punto.
  - El error típico de la mínima calibrada es de ~2 °C.
  - Pocas falsas alarmas implica perder algunas heladas.
- **Con la regla de la app,** que usa probabilidades, el 88 % de las heladas recibe "Proteger" y el 99 % alguna alerta.

*Fuente: docs/calibracion.md, tablas de resultados y de frecuencia de alertas; docs/figuras/2_validacion_heladas.png.*

**8. ¿Calibrar con estaciones no es trampa?**
No. Las bases permiten integrar cualquier dato alrededor del núcleo del producto, y el núcleo sigue siendo nuestro modelo
de Kaggle alimentado con el GFS. Las observaciones solo corrigen la salida en el producto: nunca entrenan la red ni tocan
la submission. Está permitido según la respuesta de la organización al equipo (25/11/2026). Sin el modelo no hay mapa de 3 km que calibrar.
Además, el modelo calibrado da 16 falsas alarmas frente a 79 del GFS calibrado de la misma forma.
*Fuente: Bases, regla 7d; docs/calibracion.md.*

**9. ¿Y lejos de una estación?**
Ahí la calibración no funciona: si dejamos fuera cada estación, la mínima calibrada no mejora (error de 3.6 °C) y la
probabilidad sale peor que usar la frecuencia histórica. Por eso la app solo calibra a menos de 15 km de una estación,
el 44 % de la franja agrícola de 3000–4100 m. Más lejos, muestra la temperatura del modelo sin calibrar, sin
probabilidad y con un aviso de que puede desviarse varios grados.
*Fuente: docs/calibracion.md, "Conclusión"; docs/regla_sin_estacion.md; docs/figuras/3_cobertura.png.*

**10. ¿El sesgo de una estación cambia de un año a otro?**
Casi no. Entre 2024, 2025 y 2026 la correlación del sesgo por estación va de 0.94 a 0.99, y la variación entre estaciones
es unas 30 veces mayor que la de un año a otro. Por eso corregir con años anteriores es defendible.
*Fuente: docs/calibracion.md, "Estabilidad del sesgo entre años".*

**11. ¿Por qué el modelo tiene sesgos de −6 a +7 °C según la estación?**
No lo sabemos con certeza. Las posibilidades son tres: la diferencia entre un punto y una celda de 3 km, que en valles
estrechos puede ser de cientos de metros de altura; el propio WRF, que es lo que el modelo imita; y la ubicación de cada
estación. Como el sesgo es estable entre años, parece sistemático. Lo averiguaríamos comparando el WRF directamente con
las estaciones en los mismos días, pero no tenemos el WRF de esas fechas.
*Fuente: docs/calibracion.md, "Por estación"; docs/validacion_observaciones.md.*

**12. ¿Cuánto cuesta y escala?**
- **Tamaño:** cada red tiene 1.47 millones de parámetros; las 5 pesan 30.8 MB en total.
- **Velocidad:** predecir 24 horas toma menos de 1 segundo en una CPU de escritorio, frente a horas de cómputo de una corrida del WRF.
- **Datos:** el GFS es gratuito (Open-Meteo).
- **Límite para escalar:** el modelo solo sirve para este dominio. Para otra región harían falta simulaciones WRF de esa
  región para entrenarlo, y estaciones para calibrar.

*Fuente: docs/modelo.md §6.*

**13. ¿Por qué no usan un LLM?**
Porque el problema es numérico: mapas de temperatura, humedad y viento hora por hora. Un LLM no mejora el downscaling,
y en los avisos podría inventar cifras. Los mensajes de la app salen de plantillas fijas con los números del modelo.
El quechua solo se activa cuando un hablante de Áncash completa y revisa esas plantillas; no usamos traducción automática.
*Fuente: app/README.md; app/config.toml.*

**14. ¿Las probabilidades son confiables?**
Cerca de las estaciones, sí, y algo conservadoras: cuando la probabilidad de helada está entre 40 y 60 %, la helada
ocurre el 67 % de las veces (57 noches). El índice de Brier mejora un 67 % frente a la climatología para heladas ≤0 °C. Lejos de las estaciones son sobreconfiadas y no se
muestran. Ningún ajuste global (escalar la incertidumbre o una curva isotónica) las mejoró en validación anidada.
*Fuente: docs/calibracion.md, "Probabilidades" y diagrama de confiabilidad.*

**15. ¿La alerta no cansará al agricultor?**
Depende del lugar. En Pachacoto (3723 m) hiela el 86 % de las noches de invierno y la app dice "Proteger" el 99 %: ahí
avisar casi siempre es correcto. En Chiquián, "Vigilar" sale el 59 % de las noches, pero ≤3 °C ocurre el 45 %: ahí sí
hay algo de sobrealerta. Los umbrales están pendientes de revisión agronómica.
*Fuente: docs/calibracion.md, "Frecuencia de alertas".*

**16. ¿Qué falta para usarlo de verdad?**
- Revisión agronómica de los umbrales por cultivo y fase.
- Pruebas con promotores y agricultores cerca de las estaciones; aún no las hemos hecho.
- Más estaciones para ampliar la cobertura calibrada, por ejemplo las automáticas de SENAMHI con registro o por convenio.
- Un hablante de quechua de Áncash.
- Validar fuera del invierno.
- Volver a calibrar cada temporada.

*Fuente: docs/regla_sin_estacion.md, "Para decidir"; docs/calibracion.md, "Limitaciones".*
