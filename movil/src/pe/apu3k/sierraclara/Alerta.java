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
    static final String ULTIMA_JSON = "ultima_json", ULTIMA_TS = "ultima_ts";
    static final String DEF_APP = "http://192.168.18.87:8501", DEF_API = "http://192.168.18.87:8502";
    static final String DEF_LUGAR = "recuay", DEF_HORA = "17:30";
    static final String CANAL = "alertas";
    static final TimeZone LIMA = TimeZone.getTimeZone("America/Lima");

    private Alerta() {}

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
                throw new Exception(detalle);
            }
            return leer(con.getInputStream());
        } finally {
            con.disconnect();
        }
    }

    /** Consulta la alerta de esta noche y la guarda (JSON y hora de la consulta). */
    static JSONObject consultar(Context c) throws Exception {
        String url = sinBarra(get(c, URL_API)) + "/api/alerta?lugar=" + URLEncoder.encode(get(c, LUGAR).trim(), "UTF-8");
        String cuerpo = get(url);
        JSONObject j = new JSONObject(cuerpo);
        prefs(c).edit().putString(ULTIMA_JSON, cuerpo).putLong(ULTIMA_TS, System.currentTimeMillis()).apply();
        return j;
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
        canal(c);
        Intent abrir = new Intent(c, AlertaActivity.class).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
        PendingIntent pi = PendingIntent.getActivity(c, id, abrir,
                PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);
        Notification n = new Notification.Builder(c, CANAL)
                .setSmallIcon(android.R.drawable.stat_sys_warning)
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
            JSONObject j = consultar(c);
            notificar(c, titulo(j), linea(j), j.optString("mensaje", ""), 1);
        } catch (Exception e) {
            notificar(c, "Sierra Clara: no se pudo consultar", "Sin datos nuevos (" + e.getMessage() + ")",
                    "Abra la app para ver la última alerta guardada y su fecha.", 1);
        }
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
