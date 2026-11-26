# models/

`gfs_global_s01234.pt` (30.8 MB): pesos finales, los mismos que generaron la submission de Kaggle
(leaderboard público 0.49324) y los que carga el producto (`app/modelo.py`).

- Se generan con `train/submission_notebook.ipynb` (5 semillas, entrenamiento determinista). Una corrida completa
  reprodujo bit a bit este archivo y el `submission.csv` enviado.
- Contenido (`torch.load(..., weights_only=True)`): `config` (incluye `base = "gfs"`), `semillas`, `pesos`
  (un `state_dict` por semilla), `norm` (normalización y climatología horaria del residuo, calculadas con train) y
  `static` (relieve y coordenadas de las grillas, de `static.npz`; permitido por la organización), para que el
  producto funcione sin descargar la data de Kaggle.
- Cargar y predecir: `train/red.py` → `cargar(ruta, static)` y `predecir(redes, norm, Xw, times)`.
