# Sierra Clara para Android

APK que abre la app Streamlit de Sierra Clara a pantalla completa y avisa cada día por notificación con la alerta de
helada de su comunidad.

- **Primer uso:** «¿Dónde está su chacra?», con los 13 pueblos en botones grandes (un toque). Después pide el
  permiso de avisos con una frase clara.
- **Inicio:** una tarjeta grande con color, ícono y palabras: rojo «ESTA NOCHE HIELA · Proteja sus plantas», ámbar
  «PUEDE HELAR · Esté atento», verde «NO HIELA · Noche tranquila» y gris «Sin datos». Debajo, «Lo más frío: 2 grados,
  a las 5 de la mañana» y, si corresponde, «Helada probable», sin decimales ni porcentajes. Tiene selector
  «Esta noche | Mañana». Hay tres botones grandes:
  - **Escuchar:** usa el TextToSpeech de Android en español, que funciona sin internet.
  - **Enviar por WhatsApp.**
  - **Actualizar.**
  Usa los campos simples de `/api/alerta` (`titulo_simple`, `accion_simple`, `frase_simple`, `tmin_palabras`,
  `hora_palabras`, `probabilidad_palabras`, `dia_palabras`, `color`). Si no vienen, los calcula con las mismas reglas.
- **Sin señal:** muestra el último dato guardado de esa noche con la franja «Dato guardado de hoy 5:30 p. m. — sin
  señal». Si tiene más de 12 h, avisa que es un dato antiguo.
- **Ver más detalles (mapa y horas):** la app Streamlit en un WebView (por defecto `http://192.168.18.87:8501`).
- **Opciones** (abajo y en el menú): dirección de la app, dirección de la API (`http://192.168.18.87:8502`), hora del
  aviso diario (17:30, Lima) y «Probar notificación», con un ejemplo marcado como tal. El pueblo se cambia con el
  botón visible «Cambiar pueblo».
- **Aviso diario:** a la hora elegida consulta `GET {API}/api/alerta?lugar=<id>&noche=hoy` y notifica con palabras
  simples, por ejemplo «Sierra Clara: ESTA NOCHE HIELA en Recuay — Lo más frío: 1 grado a las 5 de la mañana. Proteja
  sus plantas.». Vuelve a programarse al reiniciar el celular.
- Los textos usan sp, así que respetan el tamaño de letra del sistema. El texto base es de 20 sp o más, el estado de
  40 sp y los botones miden 64–72 dp.
- **Sin dependencias:** Java y el framework de Android, sin AndroidX ni Gradle. Mínimo Android 8.0 (API 26). En
  Android 13 o más pide el permiso de notificaciones.

## Compilar

Requiere el JDK 17 o más y el Android SDK (build-tools y `platforms/android-34`). No descarga nada.

```
python movil/compilar.py
python movil/compilar.py --sdk "%LOCALAPPDATA%\Android\Sdk" --jdk "C:\Program Files\Eclipse Adoptium\jdk-21.0.4.7-hotspot"
```

Genera `movil/salida/sierra-clara.apk`, firmada con la llave debug de `~/.android/debug.keystore`; si falta, la crea.
`build/` y `salida/` no se suben a git.

## Instalar y probar

```
adb install -r movil/salida/sierra-clara.apk
```

En la PC, levante la app y la API para que el celular las vea en la misma red Wi-Fi:

```
streamlit run app/streamlit_app.py --server.address 0.0.0.0 --server.port 8501
# API de alertas (sesion2apu): puerto 8502 con --host 0.0.0.0
```

Si el firewall de Windows pregunta, permita Python en redes privadas.

La app permite HTTP sin cifrar (`usesCleartextTraffic`), porque la demo usa una IP de la red local. Para publicarla,
use HTTPS (túnel o VPS) y quite ese permiso.
