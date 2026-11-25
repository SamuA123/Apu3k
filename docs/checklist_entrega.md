# Lista de entrega · Hackathon IA PUCP 2026

Cierre de Kaggle y del formulario de entregables: **martes 8 de diciembre de 2026, 23:59 (hora de Lima)**. No se aceptan entregas posteriores. Fuentes: bases v1.3, Guía del participante v1.0 y respuestas de los organizadores. Responsable sugerido: **M** modelo, **P** producto, **D** datos y repositorio, **U** usuario y video. [PENDIENTE: asignar personas]

## Filtros previos (sin ellos, el equipo no pasa a la preselección)

- [ ] Los 4 entregables registrados en el formulario antes del cierre. **Todos**
- [ ] Score del leaderboard **privado** mayor que 0 (mejor que la climatología). **M**
- [ ] El producto usa como núcleo el modelo de Kaggle (no es decorativo). **P**
- [ ] Repositorio y video accesibles sin pedir permiso. **D, U**

## A · Kaggle

- [ ] Equipo de Kaggle con el nombre **idéntico** al del formulario de registro ("Apu3k" u otro: verificar mayúsculas y espacios). **D**
- [ ] Todos los integrantes unidos al equipo en Kaggle. **Todos**
- [ ] 2 submissions finales elegidas antes del cierre (cuenta el leaderboard privado, no el público). **M**
- [ ] Solo data oficial para entrenar y predecir; sin otros datasets. **M**

## B · Repositorio (GitHub)

- [ ] **Público antes del cierre** (hoy es privado). **D**
- [ ] `README.md` con qué hace y para quién, instalación y ejecución en pocos pasos, enlace al video e integrantes. **P**
- [ ] `train/submission_notebook.ipynb`: reproducible de principio a fin solo con la data oficial, semillas fijas, rutas relativas y salidas guardadas; genera el `submission.csv` final. **M**
- [ ] Pesos en `models/`: solo pesos (sin optimizador), **< 100 MB** (`unet_global_s01234.pt` pesa ~30 MB). Si se pasan, enlace público en el README. **M**
- [ ] README y REPORTE indican **qué submission final usa el producto** (un ensamble vale si generó esa submission). **M, P**
- [ ] `app/` carga esos mismos pesos (`app/modelo.py`). **P**
- [ ] `requirements.txt` con versiones. **P**
- [ ] Ninguna clave de API ni `kaggle.json` en el repositorio. **D**
- [ ] Sin data de la competencia (prohibido redistribuirla) ni datos crudos de estaciones. **D**
- [ ] `REPORTE_PRODUCTO.md` completo (6 preguntas, sin [PENDIENTE]). **P, M**
- [ ] `LICENSE` MIT. **D**
- [ ] Alguien que no es del equipo clonó el repositorio y ejecutó el producto siguiendo solo el README. **U**

## C · Producto

- [ ] Funciona de punta a punta con el GFS **actual** de Open-Meteo (y fechas pasadas). **P**
- [ ] En local con el README (el despliegue es opcional; si se despliega, su disponibilidad es responsabilidad del equipo). **P**
- [ ] Caché y respaldo si Open-Meteo falla en la demo. **P**
- [ ] Calibración con SENAMHI solo en el producto (no en Kaggle). **P**

## D · Video pitch

- [ ] Máximo 5 minutos; más demo que diapositivas. **U**
- [ ] Enlace público que se abre sin pedir permiso. **U**
- [ ] Cifras solo de la app y de los documentos; sin afirmar exactitud por parcela. **U, P**

## Antes de enviar

- [ ] Registrar los 4 entregables en el formulario (lo comparte el grupo de participantes). **Todos**
- [ ] Revisar que la versión del repositorio enlazada es la final (commit o etiqueta). **D**
