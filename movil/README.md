# Sierra Clara para Android

APK que abre la app Streamlit de Sierra Clara a pantalla completa y avisa cada día por notificación con la alerta de
helada de su comunidad.

- **Pantalla principal:** la app Streamlit en un WebView. Por defecto abre `http://192.168.18.87:8501`, la PC en la
  red local. Se cambia en **Menú → Ajustes**, sin recompilar. Los enlaces externos, como los avisos de SENAMHI, se abren
  en el navegador.
- **Ajustes:** comunidad o lugar (por defecto `recuay`; id, nombre o `lat,lon`, o elegido de `GET /api/lugares`, que guarda el id), hora del aviso diario
  (17:30, hora de Lima, por defecto), dirección de la app y dirección de la API (por defecto
  `http://192.168.18.87:8502`). Botones **Consultar ahora** y **Probar notificación**. La notificación de prueba usa
  valores de ejemplo y lo dice.
- **Aviso diario:** a la hora elegida, un `AlarmManager` del sistema llama a `GET {API}/api/alerta?lugar=<lugar>` y
  notifica: «Sierra Clara: <nivel> esta noche en <lugar> — mínima <tmin> °C a las <hora>». Vuelve a programarse al
  reiniciar el celular.
- **Última alerta:** guarda el último JSON y lo muestra sin señal, con la fecha de la consulta. Si tiene más de 12 h,
  avisa que puede no valer para esta noche.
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
