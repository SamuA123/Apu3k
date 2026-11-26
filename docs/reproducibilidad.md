# Reproducir el entrenamiento (probado desde un clon limpio)

Prueba hecha como la haría un evaluador: clon nuevo del repositorio, entorno virtual nuevo, data oficial copiada a
`data/` y `train/submission_notebook.ipynb` ejecutado con `QUICK=1` de principio a fin. Windows 11, Python 3.11, solo CPU
(Intel Core i5-13400F), 25/11/2026, rama `modelo-unet` en 989b36e.

## Pasos que funcionaron

```powershell
git clone <url-del-repo> Apu3k          # en una carpeta de ruta corta (ver "Rutas largas en Windows")
cd Apu3k
python -m venv .venv
.venv\Scripts\python -m pip install --upgrade pip
.venv\Scripts\python -m pip install torch==2.14.1 --index-url https://download.pytorch.org/whl/cpu   # o la rueda CUDA
.venv\Scripts\python -m pip install "numpy>=1.24" "pandas>=2.0" "matplotlib>=3.7" "requests>=2.31" "jupyter>=1.0"
# copiar train.npz, test.npz, static.npz y sample_submission.csv de Kaggle a data\
cd train
$env:QUICK = "1"                         # prueba rápida: 1 semilla, 2 épocas; sin QUICK se entrena la versión final
..\.venv\Scripts\jupyter nbconvert --to notebook --execute --output ejecutado.ipynb submission_notebook.ipynb
```

Resultado de la prueba: instalación en 186 s; notebook en 170 s, de ellos 151 s de entrenamiento. Genera
`train/submission_quick.csv` (646 800 filas) y `models/gfs_global_s0_quick.pt` (6.9 MB). La celda final recarga los
pesos y reproduce la predicción con una diferencia máxima de 3e-5. Sin `QUICK`, el notebook entrena 5 semillas de 30
épocas: conviene una GPU (Kaggle o Colab).

## Rutas largas en Windows

Si Windows no tiene activado "Long Paths", que es lo predeterminado, la instalación falla cuando la carpeta del
repositorio tiene una ruta larga:

```
OSError: [WinError 206] El nombre del archivo o la extensión es demasiado largo: ...\.venv\Lib\site-packages\torch-2.14.1+cpu.dist-info\licenses\third_party\flash-attention\...
```

Ocurre con torch 2.14.1 y 2.15.0, y también con jupyterlab, porque algunos archivos que instalan tienen hasta 137
caracteres de ruta dentro de `site-packages`. Con el límite de 260 de Windows, **la ruta de la carpeta del repositorio
debe tener como máximo unos 95 caracteres**. Por ejemplo, `C:\Users\Nombre\Desktop\Apu3k` tiene 29 y funciona. Si la
ruta es más larga, se puede clonar en una carpeta más corta o activar "Long Paths" en Windows; esto último requiere
permisos de administrador.

## Observaciones de la prueba

- `requirements.txt` sin versiones fijas instala la última versión de torch. Conviene fijar las versiones usadas.
- Las celdas del notebook no tienen el campo `id`. nbconvert lo acepta con un aviso, pero nbformat anuncia que será un
  error en versiones futuras. Se corrige en `train/hacer_notebook.py`.
