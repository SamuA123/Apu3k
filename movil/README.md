# Sierra Clara para Android

App para personas de la sierra con poca costumbre tecnológica: dice en grande y con palabras simples si esta noche
hiela en su pueblo, lo lee en voz alta y avisa cada tarde por notificación. El detalle (mapa y horas) abre la app web.

- **Primer uso:** «¿Dónde está su chacra?». Arriba está el botón «📍 Usar mi ubicación (estoy en mi chacra)»:
  - Toma una sola lectura de ubicación, con 20 s como máximo.
  - La guarda como `lugar="lat,lon"` con el nombre «Mi chacra».
  - Si queda fuera de la zona (la API responde 422), lo explica y pide elegir el pueblo más cercano.

  Debajo están los 13 pueblos en botones grandes, que se eligen con un toque. Después pide el permiso de avisos con
  una frase clara. Lo mismo aparece en «Cambiar pueblo».
- Si el lugar está lejos de una estación (`calibrado=false`), la tarjeta agrega «Lejos de una estación del SENAMHI:
  dato menos seguro.».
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
- **Ver más detalles (mapa y horas):** la app Streamlit en un WebView (por defecto https://sierraclara.45-66-136-7.sslip.io).
- **Opciones** (abajo y en el menú): dirección de la app, dirección de la API (por defecto el mismo https://sierraclara.45-66-136-7.sslip.io), hora del
  aviso diario (17:30, Lima) y «Probar notificación», con un ejemplo marcado como tal. El pueblo se cambia con el
  botón visible «Cambiar pueblo».
- **Aviso diario:** a la hora elegida consulta `GET {API}/api/alerta?lugar=<id>&noche=hoy` y notifica con palabras
  simples, por ejemplo «Sierra Clara: ESTA NOCHE HIELA en Recuay — Lo más frío: 1 grado a las 5 de la mañana. Proteja
  sus plantas.». Vuelve a programarse al reiniciar el celular.
- **Identidad visual:**
  - Paleta andina sobria: azul noche `#14213D`, blanco glaciar `#F7F9FC`, ocre `#C8873A`, verde puna `#2F6B3A`, rojo
    helada `#B3261E` y ámbar `#E0A100` (con letra oscura).
  - Barra superior con el logo (montaña nevada de dos picos con estrella), «Sierra Clara» y «Alerta de heladas ·
    Cordillera Blanca». Debajo, una franja textil de rombos tipo tocapu.
  - Tarjetas con esquinas de 24 dp, silueta de montaña tenue y, en rojo, un copo tenue.
  - Ícono adaptable y notificación con ícono propio (`res/drawable/ic_notif.xml`) y color según el nivel.
- Los textos usan sp, así que respetan el tamaño de letra del sistema. El texto base es de 20 sp o más, el estado de
  40 sp y los botones miden 64–72 dp.
- **Sin dependencias:** Java y el framework de Android, sin AndroidX ni Gradle. Mínimo Android 8.0 (API 26). En
  Android 13 o más pide el permiso de notificaciones.

## Descargar e instalar

- APK: https://sierraclara.45-66-136-7.sslip.io/descargar/sierra-clara.apk
- App web (la misma de «Ver más detalles»): https://sierraclara.45-66-136-7.sslip.io

1. En el celular Android, abra https://sierraclara.45-66-136-7.sslip.io/descargar/sierra-clara.apk y descargue el archivo.
2. Ábralo desde las notificaciones o desde **Archivos → Descargas**.
3. Si Android avisa que no puede instalar apps de origen desconocido, toque **Configuración** y active
   **Permitir de esta fuente** para el navegador o la app de Archivos. Vuelva atrás y toque **Instalar**.
4. Abra **Sierra Clara**, elija su pueblo y toque **Permitir** cuando pida mostrar avisos.

Necesita Android 8.0 o más. Es una APK de prueba firmada con llave debug: Play Protect puede advertir que la app es
desconocida; toque **Instalar de todas formas**.

Por defecto la app usa el servidor del VPS (https://sierraclara.45-66-136-7.sslip.io): la app web en `/` y la API en `/api/alerta`, `/api/lugares` y
`/salud`. Funciona en cualquier celular con internet, sin configurar nada. En **Opciones** se puede apuntar a otro
servidor, por ejemplo una PC de la red local (`http://192.168.x.x:8501` y `:8502`).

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

Por defecto usa HTTPS. Se mantiene `usesCleartextTraffic` solo para poder probar contra una PC de la red local (`http://192.168.x.x`).
