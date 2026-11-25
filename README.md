# ¿Protejo esta noche? · Apu3k

Asistente para **promotores agrarios de Áncash**: dice qué parcelas proteger de la helada y hasta qué hora, con mapas de 3 km obtenidos del pronóstico GFS con un modelo de downscaling. Hackathon IA PUCP 2026.

> **BORRADOR.** Los umbrales están pendientes de revisión agronómica y el modelo final aún no está decidido.

- **Video pitch:** [PENDIENTE]
- **Integrantes:** [PENDIENTE]
- **Reporte:** [REPORTE_PRODUCTO.md](REPORTE_PRODUCTO.md)

## Ejecutar el producto

Requiere Python 3.11 e internet para descargar el pronóstico.

1. **Baje la data** de la [competencia en Kaggle](https://www.kaggle.com/competitions/hackathon-ia-pucp-2026): acepte las reglas, abra la pestaña *Data* y pulse *Download All*. Descomprima el zip (queda en su carpeta de descargas) y copie `static.npz` a la carpeta `data/` de este repositorio; el producto no necesita los demás archivos. Los pesos van en `models/unet_global_s01234.pt` [PENDIENTE: publicar el archivo]. La data no se incluye aquí porque las reglas prohíben redistribuirla.

2. **Instale y ejecute** (Windows):

   ```powershell
   python -m venv .venv
   .venv\Scripts\python -m pip install -r requirements.txt
   .venv\Scripts\python -m streamlit run app/streamlit_app.py
   ```

   En Linux o macOS use `.venv/bin/python`. Se abre en `http://localhost:8501`. La instalación descarga unos cientos de MB y tarda varios minutos.

   En Windows, clone el repositorio en una ruta corta (por ejemplo `C:\apu3k`): PyTorch trae archivos con rutas largas y `pip` falla con `OSError: [Errno 2] No such file or directory` si la carpeta está muy anidada.

Detalle del producto y de sus archivos: [app/README.md](app/README.md).

## Reproducir el modelo

Baje toda la data a `data/` (`train.npz`, `test.npz`, `static.npz`, `sample_submission.csv`) y ejecute de principio a fin `train/submission_notebook.ipynb` [PENDIENTE]. Pesos en `models/` [PENDIENTE]. Score: [PENDIENTE].

## Pruebas

```powershell
.venv\Scripts\python -m pytest app/tests -q
```

## Créditos

- Pronóstico: GFS de NOAA mediante [Open-Meteo.com](https://open-meteo.com/), licencia [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
- Data de la competencia: proyecto AIRE-ANDINO (PUCP). Carhuancho, C., Villanueva, E., Yarlequé, C., Principe, R. E., & Castromonte, M. (2025). *Generating high-resolution climate data in the Andes using artificial intelligence: A lightweight alternative to the WRF model.* Artificial Intelligence in Geosciences, 6, 100143. https://doi.org/10.1016/j.aiig.2025.100143
