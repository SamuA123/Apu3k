# Sierra Clara · alerta de heladas — modelo Apu3k

Asistente de heladas para **promotores agrarios de Áncash** (Cordillera Blanca y Callejón de Huaylas). Cada tarde responde qué parcelas proteger, desde qué hora y hasta cuándo. Usa un modelo de IA que baja el pronóstico global GFS (~27 km) a mapas de 3 km. Cerca de una estación del SENAMHI, corrige la mínima con observaciones y da un rango probable; lejos de ellas, lo avisa y aplica una regla prudente. Hackathon IA PUCP 2026.

Vistas de la app: **Decisión** (¿protejo esta noche?, con «Escuchar resumen» y mensaje para WhatsApp), **Comparar** (dos lugares a la misma hora: temperatura, viento en km/h y humedad del modelo, y su diferencia), **3 noches**, **Parcelas**, **Mapa**, **Avisos** (enlace a los avisos oficiales de SENAMHI) e **Info**. La voz usa la del navegador (es-PE), sin claves ni servicios externos.

### Pruébalo

- **App web:** https://sierraclara.45-66-136-7.sslip.io (la misma app Streamlit, en el VPS con HTTPS).
- **App Android:** [descargar sierra-clara.apk](https://sierraclara.45-66-136-7.sslip.io/descargar/sierra-clara.apk). Tiene pantalla de inicio simple: tarjeta de color
  «ESTA NOCHE HIELA / PUEDE HELAR / NO HIELA», botones Escuchar, Enviar por WhatsApp y Actualizar, aviso diario por
  notificación y último dato guardado sin señal. «Ver más detalles» abre la app web. Código y compilación en
  [movil/](movil/README.md).

**Instalar la APK:**

1. En el celular Android, abra https://sierraclara.45-66-136-7.sslip.io/descargar/sierra-clara.apk y descargue el archivo.
2. Ábralo desde las notificaciones o desde **Archivos → Descargas**.
3. Si Android avisa que no puede instalar apps de origen desconocido, toque **Configuración** y active
   **Permitir de esta fuente** para el navegador o la app de Archivos. Vuelva atrás y toque **Instalar**.
4. Abra **Sierra Clara**, elija su pueblo y toque **Permitir** cuando pida mostrar avisos.

Necesita Android 8.0 o más. Es una APK de prueba firmada con llave debug: Play Protect puede advertir que la app es
desconocida; toque **Instalar de todas formas**.

- **Video pitch:** https://youtu.be/phsgyHS-efw
- **Integrantes:** Samuel Araujo (líder), Ariana G, Giselle Swayne, Hanna Marca
- **Reporte del producto:** [REPORTE_PRODUCTO.md](REPORTE_PRODUCTO.md)
- **Submission final que usa el producto:** la de `gfs_global_s01234` (Kaggle público 0.49324), generada por `train/submission_notebook.ipynb` con estos mismos pesos; la otra final es `gfs_global` x10 (0.49522) · pesos `models/gfs_global_s01234.pt` (U-Net que corrige al GFS interpolado, ensamble de 5 semillas; Kaggle público 0.49324)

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

1. **Pesos:** `models/gfs_global_s01234.pt` (~31 MB). Incluyen el relieve y las coordenadas de la grilla (permitido por los organizadores), así que **el producto no necesita descargar la data de Kaggle**.
2. *(Opcional)* Si existe `data/static.npz` de la [competencia](https://www.kaggle.com/competitions/hackathon-ia-pucp-2026), la app lo usa en lugar del relieve de los pesos.
3. **Instalar y ejecutar** (Windows):

   ```powershell
   python -m venv .venv
   .venv\Scripts\python -m pip install -r requirements.txt
   .venv\Scripts\python -m streamlit run app/streamlit_app.py
   ```

   En Linux o macOS use `.venv/bin/python`. Se abre en `http://localhost:8501`. La instalación descarga unos cientos de MB y tarda varios minutos.

   En Windows, clone el repositorio en una ruta corta (por ejemplo `C:\Apu3k`; la carpeta debe tener como máximo unos 95 caracteres) o active *Long Paths* (requiere administrador). Con rutas largas, `pip` falla al instalar torch o jupyterlab (`OSError: [WinError 206]` o `[Errno 2]`), porque algunos de sus archivos superan el límite de 260 caracteres de Windows. Detalle: [docs/reproducibilidad.md](docs/reproducibilidad.md).

Detalle del producto: [app/README.md](app/README.md).

**Pruebas:**

```powershell
.venv\Scripts\python -m pytest app/tests -q                                    # producto
.venv\Scripts\python -I -m unittest discover -s train/obs -p "test_*.py"       # lectura de observaciones
```

## Reproducir la submission

1. Baje toda la data de la [competencia](https://www.kaggle.com/competitions/hackathon-ia-pucp-2026) a `data/` (`train.npz`, `test.npz`, `static.npz`, `sample_submission.csv`). Se usa solo la data oficial.
2. Ejecute de principio a fin `train/submission_notebook.ipynb`. Entrena `gfs_global` (la U-Net que corrige al GFS interpolado) con todo el train y las semillas 0 a 4, en modo determinista (`torch.use_deterministic_algorithms`), y promedia las 5 redes. Escribe `train/submission.csv` (en la carpeta desde donde se ejecuta el notebook) y `models/gfs_global_s01234.pt`, los mismos pesos que carga la app.
   - Con GPU: ~20 minutos en una RTX 3060 (5 semillas, modo determinista; medido por el equipo). En Kaggle o Colab, active la GPU.
   - Prueba rápida en CPU: con la variable `QUICK=1` (1 semilla, 2 épocas) tarda ~3 minutos y escribe `train/submission_quick.csv` y `models/gfs_global_s0_quick.pt`:

     ```powershell
     cd train
     $env:QUICK = "1"
     ..\.venv\Scripts\jupyter nbconvert --to notebook --execute --output ejecutado.ipynb submission_notebook.ipynb
     ```
3. Score: leaderboard público **0.49324** (el privado se publica al cierre). Reproducibilidad comprobada: una corrida completa del notebook en GPU (RTX 3060, torch 2.14.1+cu126, ~20 min) generó un `submission.csv` y unos pesos **idénticos bit a bit** a los enviados.
4. **Segunda submission final, `gfs_global` x10** (leaderboard público **0.49522**): las mismas redes con las semillas 5 a 9, promediadas con la primera final. Pesos en `models/gfs_global_s56789.pt`. Para reproducirla, después del paso 2: `python train/generar_submission.py gfs_global --semillas 5 6 7 8 9` y luego `python train/promediar_x10.py`, que escribe `salidas/submission_gfs_global_x10.csv`. Comprobado en la misma GPU: pesos y CSV **idénticos bit a bit** a los enviados. El producto usa la primera final (5 redes).
5. La validación temporal (4 cortes: abril, mayo, junio y lejano) está en `train/validacion.py`; los experimentos, en [docs/modelo.md](docs/modelo.md) y [docs/experimentos.md](docs/experimentos.md).

El producto reproduce el `submission.csv` generado con esos pesos con diferencias máximas de 0.0098 en RH, 0.0015 en T, 0.0042 en U y 0.0033 en V (`app/tests`, en CPU). Un solo entorno (`requirements.txt`, torch 2.14.1, la versión de entrenamiento) sirve para la app y el notebook. En Windows, PyPI instala la versión para CPU; para GPU local use `train/requirements_entrenamiento.txt` (CUDA 12.6).

## Documentos

- [docs/modelo.md](docs/modelo.md) y [docs/experimentos.md](docs/experimentos.md): arquitectura, validación y todos los experimentos.
- [docs/reproducibilidad.md](docs/reproducibilidad.md): reproducción desde un clon limpio.
- [docs/validacion_observaciones.md](docs/validacion_observaciones.md): el modelo frente a estaciones.
- [docs/calibracion.md](docs/calibracion.md): calibración con estaciones y su validación (por año nuevo y dejando una estación fuera).
- [docs/figuras/](docs/figuras/): figuras para el reporte y el video.
- [docs/preguntas_jurado.md](docs/preguntas_jurado.md): preguntas probables del jurado.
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
