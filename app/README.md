# ¿Protejo esta noche?

Asistente local para promotores agrarios de Áncash: qué parcelas proteger de la helada y hasta qué hora.

> Los umbrales de `config.toml` están **pendientes de revisión agronómica**.

## Ejecutar (Python 3.11 o superior, desde la raíz del repositorio)

1. Descargue `static.npz` de la pestaña *Data* de la competencia y póngalo en `data/`. No se puede redistribuir.
2. Instale y ejecute:

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m streamlit run app/streamlit_app.py
```

En Linux o macOS use `.venv/bin/python`. Para abrirlo en un celular de la misma red Wi-Fi, agregue
`--server.address=0.0.0.0` y entre a `http://IP-de-la-PC:8501`. No tiene contraseña: solo en redes de confianza.

Pruebas: `.venv\Scripts\python -m pytest app/tests -q`

API JSON para la app móvil (misma decisión y mismo mensaje que la app; solo biblioteca estándar):
`.venv\Scripts\python app/api_alerta.py --host 0.0.0.0` (puerto 8502; `--demo-offline` sin internet).
Rutas: `/api/alerta?lugar=<id, nombre o lat,lon>`, `/api/lugares`, `/salud`. Sin contraseña: solo en redes de confianza.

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

- `modelo.py`: contrato `predecir(Xw, times, static)`. Carga `models/gfs_global_s01234.pt` con la red de `train/red.py`, en CPU. Si falta `data/static.npz`, toma el relieve de los pesos. No aplica una calibración calculada para otro modelo.
- `nucleo.py`: horas, celdas y decisión. `datos.py`: GFS, caché, respaldo y parcelas.
- `config.toml`: noche, umbrales, textos y plantillas del mensaje de WhatsApp. La sección `[mensaje.qu]` está vacía a propósito: la app ofrece quechua solo cuando un hablante de Áncash completa todos sus campos.
- `parcelas_ejemplo.json`: ejemplos, no lugares reales.
- `casos_demo.json` y `demo_offline/gfs_casos_demo.json`: noches de demostración y su GFS de Open-Meteo (CC BY 4.0) guardado, para mostrar la app sin internet. Se regenera con `python docs/generar_demo_offline.py`.
- `parcelas.json` y `cache/`: se crean al usarlo y git los ignora.

Datos: GFS de NOAA mediante [Open-Meteo.com](https://open-meteo.com/) (CC BY 4.0).
