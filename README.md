# ¿Protejo esta noche? · Apu3k

Asistente de heladas para **promotores agrarios de Áncash** (Cordillera Blanca y Callejón de Huaylas). Cada tarde responde qué parcelas proteger, desde qué hora y hasta cuándo. Usa un modelo de IA que baja el pronóstico global GFS (~27 km) a mapas de 3 km. Cerca de una estación del SENAMHI, corrige la mínima con observaciones y da un rango probable; lejos de ellas, lo avisa y aplica una regla prudente. Hackathon IA PUCP 2026.

- **Video pitch:** [PENDIENTE: enlace]
- **Integrantes:** [PENDIENTE]
- **Reporte del producto:** [REPORTE_PRODUCTO.md](REPORTE_PRODUCTO.md)
- **Submission final que usa el producto:** [PENDIENTE: cuál de las 2 finales] · pesos `models/gfs_global_s01234.pt` (U-Net que corrige al GFS interpolado, ensamble de 5 semillas; Kaggle público 0.49324)

> Los umbrales y niveles de alerta están **pendientes de revisión agronómica**. Es un pronóstico: puede fallar.

## Qué hace

| Decisión de la noche | GFS frente al modelo de 3 km |
|---|---|
| <img src="docs/img/app_decision.png" width="260" alt="Caso de demostración del 20/07/2026: Sí, proteger 2 de 3 parcelas"> | <img src="docs/img/app_contraste.png" width="260" alt="Tarjeta del valle sin alerta y tabla que compara la decisión del GFS con la del modelo calibrado"> |

*Caso de demostración (noche pasada, parcelas de ejemplo). Las cifras salen de la app; ver [docs/demo.md](docs/demo.md).*


1. Descarga el pronóstico GFS actual de Open-Meteo (con caché y respaldo si la API falla).
2. El modelo de downscaling (`train/red.py`, los mismos pesos de la submission) produce mapas horarios de 3 km de humedad, temperatura y viento.
3. Para cada parcela del usuario decide **Proteger, Vigilar o Sin alerta**, con horario en hora de Lima y explicación: mínima, punto de rocío (helada blanca o negra) y viento.
4. **Cerca de una estación** (< 15 km) corrige la mínima con el sesgo medido y muestra "mínima esperada X °C, probable entre a y b °C". **Lejos de ellas** muestra la mínima del modelo sin calibrar, sin probabilidad, con aviso y la regla de [docs/regla_sin_estacion.md](docs/regla_sin_estacion.md).
5. Prepara un mensaje para WhatsApp, muestra las próximas 3 noches y permite revisar noches pasadas y casos de demostración.

## Ejecutar el producto

Requiere Python 3.11 e internet para descargar el pronóstico.

1. **Pesos:** `models/gfs_global_s01234.pt` (~31 MB) [PENDIENTE: subir el archivo final al repositorio]. Incluyen el relieve y las coordenadas de la grilla (permitido por los organizadores), así que **el producto no necesita descargar la data de Kaggle**.
2. *(Opcional)* Si existe `data/static.npz` de la [competencia](https://www.kaggle.com/competitions/hackathon-ia-pucp-2026), la app lo usa en lugar del relieve de los pesos.
3. **Instalar y ejecutar** (Windows):

   ```powershell
   python -m venv .venv
   .venv\Scripts\python -m pip install -r requirements.txt
   .venv\Scripts\python -m streamlit run app/streamlit_app.py
   ```

   En Linux o macOS use `.venv/bin/python`. Se abre en `http://localhost:8501`. La instalación descarga unos cientos de MB y tarda varios minutos.

   En Windows, clone el repositorio en una ruta corta (por ejemplo `C:\apu3k`): PyTorch trae archivos con rutas largas y `pip` falla con `OSError: [Errno 2] No such file or directory` si la carpeta está muy anidada.

Detalle del producto: [app/README.md](app/README.md). Pruebas: `.venv\Scripts\python -m pytest app/tests -q`.

## Reproducir la submission

1. Baje toda la data a `data/` (`train.npz`, `test.npz`, `static.npz`, `sample_submission.csv`).
2. Ejecute de principio a fin `train/submission_notebook.ipynb` (solo data oficial; semillas fijas; pensado para Kaggle o Colab con GPU). Genera `submission.csv` y los pesos de `models/`. [PENDIENTE: score privado y commit final; público 0.49324]
3. La validación temporal (3 cortes) está en `train/validacion.py`.

El producto se probó con torch 2.15.0 en CPU y reproduce el `submission.csv` generado con esos pesos con diferencias máximas de 0.0098 en RH, 0.0015 en T, 0.0042 en U y 0.0033 en V (`app/tests`). La submission se generó con las versiones de `train/requirements_entrenamiento.txt` (torch 2.14.1 con CUDA 12.6); `requirements.txt` es para el producto.

## Documentos

- [docs/calibracion.md](docs/calibracion.md): calibración con estaciones y su validación (por año nuevo y dejando una estación fuera).
- [docs/regla_sin_estacion.md](docs/regla_sin_estacion.md): regla prudente lejos de las estaciones (PENDIENTE).
- [docs/frecuencia_alertas.md](docs/frecuencia_alertas.md): cuántas noches avisa la app.
- [docs/demo.md](docs/demo.md): recorrido para el video.
- [docs/checklist_entrega.md](docs/checklist_entrega.md): requisitos de entrega.

## Fuentes y citas

- **Data de la competencia** (Kaggle, Hackathon IA PUCP 2026): simulaciones WRF del proyecto AIRE-ANDINO (PUCP) y GFS. Carhuancho, C., Villanueva, E., Yarlequé, C., Principe, R. E., & Castromonte, M. (2025). *Generating high-resolution climate data in the Andes using artificial intelligence: A lightweight alternative to the WRF model.* Artificial Intelligence in Geosciences, 6, 100143. https://doi.org/10.1016/j.aiig.2025.100143
- **Pronóstico:** GFS de NOAA mediante [Open-Meteo.com](https://open-meteo.com/), licencia [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
- **Observaciones para la calibración** (solo producto; en el repositorio solo hay estadísticas derivadas):
  - SENAMHI, Dirección Zonal 4: *Reporte meteorológico DZ4* (boletines diarios publicados en gob.pe; datos preliminares).
  - NOAA NCEI, Integrated Surface Database (ISD), estación 84542099999 (SPHZ, Anta).

## Licencia

[MIT](LICENSE) © 2026 Equipo Apu3k. La data de la competencia y las observaciones tienen sus propios términos y no se redistribuyen.
