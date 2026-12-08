"""Segunda submission final: gfs_global x10 (Kaggle público 0.49522).

Pasos, desde la raíz del repo, con la data oficial en data/:
  1. Ejecutar train/submission_notebook.ipynb  -> train/submission.csv (semillas 0-4, primera final)
  2. python train/generar_submission.py gfs_global --semillas 5 6 7 8 9
       -> salidas/submission_gfs_global_s56789.csv y models/gfs_global_s56789.pt
  3. python train/promediar_x10.py  -> salidas/submission_gfs_global_x10.csv

Promedia los dos CSV tal como se leen del disco y redondea a 3 decimales (así se generó el envío).
Comprobado en RTX 3060: los pesos s56789 y el CSV x10 salen idénticos bit a bit a los enviados.
"""
import sys
import pandas as pd

a_ruta = sys.argv[1] if len(sys.argv) > 1 else "train/submission.csv"
b_ruta = sys.argv[2] if len(sys.argv) > 2 else "salidas/submission_gfs_global_s56789.csv"
a, b = pd.read_csv(a_ruta), pd.read_csv(b_ruta)
assert (a["id"] == b["id"]).all()
V = ["RH", "T", "U", "V"]
c = a.copy()
c[V] = ((a[V].values + b[V].values) / 2).round(3)
c.to_csv("salidas/submission_gfs_global_x10.csv", index=False)
print("salidas/submission_gfs_global_x10.csv", c.shape)
