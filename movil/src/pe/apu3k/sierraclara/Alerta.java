package pe.apu3k.sierraclara;

import android.app.AlarmManager;
import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.net.URLEncoder;
import java.util.Calendar;
import java.util.Locale;
import java.util.TimeZone;

/** Ajustes guardados, consulta a /api/alerta, notificación y aviso diario (AlarmManager). */
public final class Alerta {
    static final String PREFS = "sierra_clara";
    static final String URL_APP = "url_app", URL_API = "url_api", LUGAR = "lugar", HORA = "hora";
    static final String ULTIMA_JSON = "ultima_json", ULTIMA_TS = "ultima_ts", ELEGIDO = "pueblo_elegido";
    static final String HOY = "hoy", MANANA = "manana";
    static final String DEF_APP = "https://sierraclara.45-66-136-7.sslip.io", DEF_API = "https://sierraclara.45-66-136-7.sslip.io";
    static final String DEF_LUGAR = "recuay", DEF_HORA = "17:30";
    static final String CANAL = "alertas";
    static final TimeZone LIMA = TimeZone.getTimeZone("America/Lima");

    private Alerta() {}

    /** Error HTTP de la API, con su código (422 = fuera de la zona del modelo). */
    static final class ErrorApi extends Exception {
        final int codigo;

        ErrorApi(int codigo, String detalle) {
            super(detalle);
            this.codigo = codigo;
        }
    }

    static final String NOMBRE = "nombre_lugar";

    static boolean esCoordenada(String lugar) {
        if (lugar == null) return false;
        String[] p = lugar.split(",");
        if (p.length != 2) return false;
        try {
            Double.parseDouble(p[0].trim());
            Double.parseDouble(p[1].trim());
            return true;
        } catch (NumberFormatException e) {
            return false;
        }
    }

    /** Nombre para mostrar: «Mi chacra» si se guardó una ubicación; si no, el nombre del pueblo. */
    static String nombreVisible(Context c) {
        String l = get(c, LUGAR);
        if (esCoordenada(l)) return prefs(c).getString(NOMBRE, "Mi chacra");
        for (String[] p : Simple.PUEBLOS) if (p[0].equals(l)) return p[1];
        return l;
    }

    static SharedPreferences prefs(Context c) {
        return c.getSharedPreferences(PREFS, Context.MODE_PRIVATE);
    }

    static String get(Context c, String clave) {
        String def = URL_APP.equals(clave) ? DEF_APP : URL_API.equals(clave) ? DEF_API
                : HORA.equals(clave) ? DEF_HORA : DEF_LUGAR;
        return prefs(c).getString(clave, def);
    }

    static String sinBarra(String u) {
        u = u.trim();
        while (u.endsWith("/")) u = u.substring(0, u.length() - 1);
        return u;
    }

    // --- Red -----------------------------------------------------------------------------------
    static String leer(InputStream in) throws Exception {
        if (in == null) return "";
        ByteArrayOutputStream out = new ByteArrayOutputStream();
        byte[] b = new byte[8192];
        int n;
        while ((n = in.read(b)) > 0) out.write(b, 0, n);
        in.close();
        return out.toString("UTF-8");
    }

    static String get(String url) throws Exception {
        HttpURLConnection con = (HttpURLConnection) new URL(url).openConnection();
        con.setConnectTimeout(15000);
        con.setReadTimeout(60000);
        con.setRequestProperty("Accept", "application/json");
        try {
            int code = con.getResponseCode();
            if (code >= 400) {
                String cuerpo = leer(con.getErrorStream());
                String detalle = "error HTTP " + code;
                try {
                    JSONObject e = new JSONObject(cuerpo);
                    detalle = e.optString("detalle", e.optString("error", detalle));
                } catch (Exception ignorada) { }
                throw new ErrorApi(code, detalle);
            }
            return leer(con.getInputStream());
        } finally {
            con.disconnect();
        }
    }

    /** Consulta la alerta de esta noche y la guarda (JSON y hora de la consulta). */
    static JSONObject consultar(Context c) throws Exception {
        return consultar(c, HOY);
    }

    /** Consulta la noche pedida ("hoy" o "manana") y la guarda por separado, con la hora de la consulta. */
    static JSONObject consultar(Context c, String noche) throws Exception {
        String url = sinBarra(get(c, URL_API)) + "/api/alerta?lugar=" + URLEncoder.encode(get(c, LUGAR).trim(), "UTF-8")
                + "&noche=" + noche;
        String cuerpo = get(url);
        JSONObject j = new JSONObject(cuerpo);
        String k = HOY.equals(noche) ? "" : "_" + noche;
        prefs(c).edit().putString(ULTIMA_JSON + k, cuerpo).putLong(ULTIMA_TS + k, System.currentTimeMillis())
                .putString(ULTIMA_JSON + k + "_lugar", get(c, LUGAR)).apply();
        return j;
    }

    /** Última respuesta guardada de esa noche para el pueblo actual, o null. */
    static JSONObject guardada(Context c, String noche) {
        String k = HOY.equals(noche) ? "" : "_" + noche;
        String cuerpo = prefs(c).getString(ULTIMA_JSON + k, null);
        String lugar = prefs(c).getString(ULTIMA_JSON + k + "_lugar", get(c, LUGAR));
        if (cuerpo == null || !lugar.equals(get(c, LUGAR))) return null;
        try { return new JSONObject(cuerpo); } catch (Exception e) { return null; }
    }

    static long guardadaTs(Context c, String noche) {
        return prefs(c).getLong(ULTIMA_TS + (HOY.equals(noche) ? "" : "_" + noche), 0);
    }

    /** [{id, nombre}] de /api/lugares, como pares {id, nombre}. */
    static String[][] lugares(Context c) throws Exception {
        JSONArray a = new JSONArray(get(sinBarra(get(c, URL_API)) + "/api/lugares"));
        String[][] out = new String[a.length()][2];
        for (int i = 0; i < a.length(); i++) {
            JSONObject o = a.getJSONObject(i);
            out[i][0] = o.optString("id", o.optString("nombre"));   // se envía el id
            out[i][1] = o.optString("nombre", out[i][0]);
        }
        return out;
    }

    // --- Textos (cada cifra sale tal cual del JSON del servidor) ---------------------------------
    static String txt(JSONObject j, String k) {
        return j.isNull(k) || j.optString(k).isEmpty() ? "—" : j.optString(k);
    }

    static String grados(JSONObject j, String k) {
        if (j.isNull(k) || !j.has(k)) return "—";
        return String.format(Locale.US, "%.1f", j.optDouble(k)).replace("-0.0", "0.0");
    }

    static String titulo(JSONObject j) {
        return "Sierra Clara: " + txt(j, "nivel") + " esta noche en " + txt(j, "lugar");
    }

    static String linea(JSONObject j) {
        return "mínima " + grados(j, "tmin_c") + " °C a las " + txt(j, "hora_min");
    }

    static String resumen(JSONObject j) {
        return titulo(j) + " — " + linea(j);
    }

    // --- Notificación ----------------------------------------------------------------------------
    static void canal(Context c) {
        NotificationManager nm = c.getSystemService(NotificationManager.class);
        if (nm.getNotificationChannel(CANAL) == null) {
            NotificationChannel ch = new NotificationChannel(CANAL, "Alertas de helada", NotificationManager.IMPORTANCE_HIGH);
            ch.setDescription("Aviso diario de Sierra Clara para su comunidad");
            nm.createNotificationChannel(ch);
        }
    }

    static void notificar(Context c, String titulo, String texto, String largo, int id) {
        notificar(c, titulo, texto, largo, id, Marca.AZUL);
    }

    static void notificar(Context c, String titulo, String texto, String largo, int id, int color) {
        canal(c);
        Intent abrir = new Intent(c, InicioActivity.class).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
        PendingIntent pi = PendingIntent.getActivity(c, id, abrir,
                PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);
        Notification n = new Notification.Builder(c, CANAL)
                .setSmallIcon(R.drawable.ic_notif)
                .setColor(color)
                .setLargeIcon(android.graphics.BitmapFactory.decodeResource(c.getResources(), R.mipmap.ic_launcher))
                .setContentTitle(titulo)
                .setContentText(texto)
                .setStyle(new Notification.BigTextStyle().bigText(largo == null || largo.isEmpty() ? texto : texto + "\n\n" + largo))
                .setContentIntent(pi)
                .setAutoCancel(true)
                .build();
        try {
            c.getSystemService(NotificationManager.class).notify(id, n);
        } catch (SecurityException sinPermiso) { /* el usuario no dio permiso de notificaciones */ }
    }

    /** Consulta y notifica; si falla, avisa que no hubo datos nuevos (y desde cuándo es la última). */
    static void consultarYNotificar(Context c) {
        try {
            notificarSimple(c, consultar(c, HOY));
        } catch (Exception e) {
            notificar(c, "Sierra Clara: sin señal", "No se pudo ver el pronóstico de esta noche.",
                    "Abra la app para ver el último dato guardado.", 1);
        }
    }

    /** "Sierra Clara: ESTA NOCHE HIELA en Recuay" + "Lo más frío: 1 grado a las 5 de la mañana. Proteja sus plantas." */
    static void notificarSimple(Context c, JSONObject j) {
        String fr = Simple.frio(j);
        String texto = (fr.isEmpty() ? "" : fr.replace(", a las", " a las").replace(", a la", " a la") + ". ")
                + Simple.consejo(j) + ".";
        notificar(c, "Sierra Clara: " + Simple.titulo(j, false) + " en " + Simple.pueblo(j, nombreVisible(c)), texto, null, 1,
                Simple.fondo(j));
    }

    // --- Aviso diario ----------------------------------------------------------------------------
    static int[] horaMinuto(String hhmm) {
        try {
            String[] p = hhmm.trim().split(":");
            int h = Integer.parseInt(p[0]), m = Integer.parseInt(p[1]);
            if (h >= 0 && h < 24 && m >= 0 && m < 60) return new int[]{h, m};
        } catch (Exception ignorada) { }
        return new int[]{17, 30};
    }

    static long proximo(String hhmm) {
        int[] hm = horaMinuto(hhmm);
        Calendar cal = Calendar.getInstance(LIMA);
        cal.set(Calendar.HOUR_OF_DAY, hm[0]);
        cal.set(Calendar.MINUTE, hm[1]);
        cal.set(Calendar.SECOND, 0);
        cal.set(Calendar.MILLISECOND, 0);
        if (cal.getTimeInMillis() <= System.currentTimeMillis() + 30000) cal.add(Calendar.DAY_OF_MONTH, 1);
        return cal.getTimeInMillis();
    }

    static void programar(Context c) {
        AlarmManager am = c.getSystemService(AlarmManager.class);
        PendingIntent pi = PendingIntent.getBroadcast(c, 0, new Intent(c, AlarmaReceiver.class),
                PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);
        am.cancel(pi);
        am.setAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, proximo(get(c, HORA)), pi);
    }
}
