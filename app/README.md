# ¿Protejo esta noche?

Asistente local para promotores agrarios de Áncash: qué parcelas proteger de la helada y hasta qué hora.

> **PROVISIONAL.** `modelo.py` usa todavía el relleno de ejemplo, no los pesos de Kaggle, y los umbrales de
> `config.toml` están **pendientes de revisión agronómica**. No sirve aún para decidir.

## Ejecutar (Python 3.11 o superior, desde la raíz del repositorio)

1. Descargue `static.npz` de la pestaña *Data* de la competencia y póngalo en `data/`. No se puede redistribuir.
2. Instale y ejecute:

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r app/requirements.txt
.venv\Scripts\python -m streamlit run app/streamlit_app.py
```

En Linux o macOS use `.venv/bin/python`. Para abrirlo en un celular de la misma red Wi-Fi, agregue
`--server.address=0.0.0.0` y entre a `http://IP-de-la-PC:8501`. No tiene contraseña: solo en redes de confianza.

Pruebas: `.venv\Scripts\python -m pytest app/tests -q`

## Cómo decide

GFS de Open-Meteo → ventanas t-2…t → `modelo.predecir` (3 km) → celda de cada parcela → nivel por hora.

| Salida | Uso |
|---|---|
| Temperatura | Umbrales de Proteger y Vigilar |
| Humedad | Punto de rocío: aire seco y posible escarcha |
| Viento U y V | Aire calmado o no, y de dónde viene |

Frío, calmado y seco a la vez sube de Vigilar a Proteger. Si faltan horas, nunca dice "Sin alerta".
No corrige la temperatura por la altura de la parcela: avisa la diferencia. No muestra probabilidades.

## Archivos

- `modelo.py`: contrato `predecir(Xw, times, static)`. Para integrar los pesos: reemplazar `_calcular`, `NOMBRE` y `PROVISIONAL`.
- `nucleo.py`: horas, celdas y decisión. `datos.py`: GFS, caché, respaldo y parcelas.
- `config.toml`: noche, umbrales y textos. `parcelas_ejemplo.json`: ejemplos, no lugares reales.
- `parcelas.json` y `cache/`: se crean al usarlo y git los ignora.

Datos: GFS de NOAA mediante [Open-Meteo.com](https://open-meteo.com/) (CC BY 4.0).
