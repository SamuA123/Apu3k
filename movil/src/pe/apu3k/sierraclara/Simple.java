package pe.apu3k.sierraclara;

import org.json.JSONObject;

import java.util.Calendar;
import java.util.Locale;

/** Palabras simples a partir del JSON de /api/alerta. Usa los campos *_simple del servidor si vienen; si no, los deriva
 *  con las mismas reglas (sin decimales, sin porcentajes, hora en palabras). */
final class Simple {
    static final String ROJO = "rojo", AMBAR = "ambar", VERDE = "verde", GRIS = "gris";
    static final String[] DIAS = {"domingo", "lunes", "martes", "miércoles", "jueves", "viernes", "sábado"};

    /** Los 13 pueblos (id, nombre) por si no hay señal en el primer uso; el orden es el de /api/lugares. */
    static final String[][] PUEBLOS = {
            {"recuay", "Recuay"}, {"catac", "Cátac"}, {"pachacoto", "Pachacoto (Cátac)"}, {"huaraz", "Huaraz"},
            {"carhuaz", "Carhuaz"}, {"yungay", "Yungay"}, {"caraz", "Caraz"}, {"chavin", "Chavín de Huántar"},
            {"chiquian", "Chiquián"}, {"aija", "Aija"}, {"pomabamba", "Pomabamba"}, {"piscobamba", "Piscobamba"},
            {"sihuas", "Sihuas"}};

    private Simple() {}

    static String s(JSONObject j, String k) {
        return j == null || j.isNull(k) ? "" : j.optString(k, "").trim();
    }

    static String color(JSONObject j) {
        String c = s(j, "color");
        if (!c.isEmpty()) return c.replace("á", "a");
        switch (s(j, "nivel")) {
            case "Proteger": return ROJO;
            case "Vigilar": return AMBAR;
            case "Tranquilo": return VERDE;
            default: return GRIS;
        }
    }

    static String titulo(JSONObject j, boolean manana) {
        String t = s(j, "titulo_simple");
        if (!t.isEmpty()) return t;                        // el servidor ya lo ajusta a hoy / mañana / demo
        {
            switch (color(j)) {
                case ROJO: t = "ESTA NOCHE HIELA"; break;
                case AMBAR: t = "PUEDE HELAR"; break;
                case VERDE: t = "NO HIELA"; break;
                default: t = "SIN DATOS";
            }
        }
        return manana ? t.replace("ESTA NOCHE", "MAÑANA EN LA NOCHE") : t;
    }

    static String consejo(JSONObject j) {
        String f = s(j, "accion_simple");
        if (!f.isEmpty()) return f;
        switch (color(j)) {
            case ROJO: return "Proteja sus plantas";
            case AMBAR: return "Esté atento";
            case VERDE: return "Noche tranquila";
            default: return "No se sabe si helará. Esté atento";
        }
    }

    static int icono(JSONObject j) {
        switch (color(j)) {
            case ROJO: return R.drawable.ic_estado_hiela;
            case AMBAR: return R.drawable.ic_estado_puede;
            case VERDE: return R.drawable.ic_estado_tranquilo;
            default: return R.drawable.ic_estado_sin_datos;
        }
    }

    static int fondo(JSONObject j) {
        switch (color(j)) {
            case ROJO: return Marca.ROJO;
            case AMBAR: return Marca.AMBAR;
            case VERDE: return Marca.PUNA;
            default: return 0xFF546E7A;
        }
    }

    static int letra(JSONObject j) {
        return AMBAR.equals(color(j)) ? 0xFF1A1A1A : 0xFFFFFFFF;    // ámbar con letra oscura: alto contraste
    }

    static String grados(JSONObject j) {
        String g = s(j, "tmin_palabras");
        if (!g.isEmpty()) return g;
        if (j == null || j.isNull("tmin_c") || !j.has("tmin_c")) return "";
        long n = (long) Math.floor(j.optDouble("tmin_c") + 0.5);       // mitades hacia arriba, como el servidor
        return Math.abs(n) + (Math.abs(n) == 1 ? " grado" : " grados") + (n < 0 ? " bajo cero" : "");
    }

    static String hora(JSONObject j) {
        String h = s(j, "hora_palabras");
        if (!h.isEmpty()) return h;
        String hm = s(j, "hora_min");
        if (hm.isEmpty()) return "";
        int x;
        try { x = Integer.parseInt(hm.split(":")[0]); } catch (Exception e) { return ""; }
        if (x == 0) return "a la medianoche";
        if (x == 12) return "al mediodía";
        int h12 = x > 12 ? x - 12 : x;
        String parte = x < 12 ? "de la mañana" : x <= 18 ? "de la tarde" : "de la noche";
        return (h12 == 1 ? "a la 1 " : "a las " + h12 + " ") + parte;
    }

    /** "Lo más frío: 2 grados, a las 5 de la mañana". */
    static String frio(JSONObject j) {
        String g = grados(j), h = hora(j);
        if (g.isEmpty()) return "";
        return "Lo más frío: " + g + (h.isEmpty() ? "" : ", " + h);
    }

    static String probabilidad(JSONObject j) {
        if (VERDE.equals(color(j))) return "";
        String p = s(j, "probabilidad_palabras");
        if (p.isEmpty() && j != null && !j.isNull("p_helada") && j.has("p_helada")) {
            double v = j.optDouble("p_helada");
            p = v < 0.2 ? "poco probable" : v < 0.6 ? "probable" : "muy probable";
        }
        return p.isEmpty() ? "" : "Helada " + p;
    }

    /** "Esta noche, martes 8" a partir de la fecha de la noche (YYYY-MM-DD). */
    static String cuando(JSONObject j, boolean manana) {
        String d = s(j, "dia_palabras");
        if (!d.isEmpty()) return Character.toUpperCase(d.charAt(0)) + d.substring(1);
        String f = s(j, "fecha");
        String pre = manana ? "Mañana en la noche" : "Esta noche";
        try {
            String[] p = f.split("-");
            Calendar c = Calendar.getInstance(Alerta.LIMA);
            c.set(Integer.parseInt(p[0]), Integer.parseInt(p[1]) - 1, Integer.parseInt(p[2]), 12, 0, 0);
            return pre + ", " + DIAS[c.get(Calendar.DAY_OF_WEEK) - 1] + " " + Integer.parseInt(p[2]);
        } catch (Exception e) {
            return pre;
        }
    }

    /** El nombre del lugar; si el servidor devuelve coordenadas (ubicación de la chacra), usa `porDefecto`. */
    static String pueblo(JSONObject j, String porDefecto) {
        String l = s(j, "lugar");
        return l.isEmpty() || Alerta.esCoordenada(l) ? porDefecto : l;
    }

    /** Cambia las coordenadas que el servidor pone en sus frases por «su chacra». */
    static String limpiar(JSONObject j, String texto) {
        String l = s(j, "lugar");
        return !l.isEmpty() && Alerta.esCoordenada(l) ? texto.replace(l, "su chacra") : texto;
    }

    static String nota(JSONObject j) {
        return j != null && j.has("calibrado") && !j.optBoolean("calibrado", true)
                ? "Lejos de una estación del SENAMHI: dato menos seguro." : "";
    }

    /** Texto para leer en voz alta y para WhatsApp: corto, sin cifras raras. */
    static String mensaje(JSONObject j, boolean manana) {
        String fs = s(j, "frase_simple");
        if (!fs.isEmpty()) return limpiar(j, fs);
        StringBuilder b = new StringBuilder();
        b.append("Sierra Clara: ").append(titulo(j, manana)).append(" en ").append(pueblo(j, "su pueblo")).append(". ");
        String fr = frio(j);
        if (!fr.isEmpty()) b.append(fr).append(". ");
        String p = probabilidad(j);
        if (!p.isEmpty()) b.append(p).append(". ");
        b.append(consejo(j)).append(".");
        return b.toString();
    }

    /** "hoy 5:30 p. m." / "ayer 6:10 a. m." / "el 7/12 5:30 p. m.". */
    static String momento(long ts) {
        Calendar c = Calendar.getInstance(Alerta.LIMA), hoy = Calendar.getInstance(Alerta.LIMA);
        c.setTimeInMillis(ts);
        int h = c.get(Calendar.HOUR_OF_DAY), m = c.get(Calendar.MINUTE);
        String hora = String.format(Locale.US, "%d:%02d %s", h % 12 == 0 ? 12 : h % 12, m, h < 12 ? "a. m." : "p. m.");
        int dias = (int) Math.round((startOfDay(hoy) - startOfDay(c)) / 86400000.0);
        String dia = dias == 0 ? "hoy" : dias == 1 ? "ayer"
                : "el " + c.get(Calendar.DAY_OF_MONTH) + "/" + (c.get(Calendar.MONTH) + 1);
        return dia + " " + hora;
    }

    private static long startOfDay(Calendar x) {
        Calendar c = (Calendar) x.clone();
        c.set(Calendar.HOUR_OF_DAY, 0);
        c.set(Calendar.MINUTE, 0);
        c.set(Calendar.SECOND, 0);
        c.set(Calendar.MILLISECOND, 0);
        return c.getTimeInMillis();
    }
}
