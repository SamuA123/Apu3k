package pe.apu3k.sierraclara;

import android.app.Activity;
import android.content.ActivityNotFoundException;
import android.content.Intent;
import android.os.Bundle;
import android.speech.tts.TextToSpeech;
import android.view.Gravity;
import android.view.Menu;
import android.view.MenuItem;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;
import android.widget.Toast;

import org.json.JSONObject;

import java.util.Locale;

/** Pantalla de inicio: una tarjeta grande con color, ícono y palabras simples, y tres botones (Escuchar, WhatsApp,
 *  Actualizar). Sin señal muestra el último dato guardado y lo dice. */
public class InicioActivity extends Activity implements TextToSpeech.OnInitListener {
    private String noche = Alerta.HOY;
    private JSONObject actual;
    private boolean deCache, cargando, fallo;
    private long ts;
    private String lugarMostrado;
    private TextToSpeech tts;
    private boolean vozLista;
    private LinearLayout col;

    @Override
    protected void onCreate(Bundle b) {
        super.onCreate(b);
        if (!Alerta.prefs(this).getBoolean(Alerta.ELEGIDO, false)) {
            startActivity(new Intent(this, PuebloActivity.class));
            finish();
            return;
        }
        Marca.barra(this);
        Alerta.canal(this);
        Alerta.programar(this);
        tts = new TextToSpeech(this, this);
        col = Ui.columna(this);
        ScrollView sv = new ScrollView(this);
        sv.addView(col);
        LinearLayout raiz = new LinearLayout(this);
        raiz.setOrientation(LinearLayout.VERTICAL);
        raiz.setBackgroundColor(Marca.GLACIAR);
        raiz.addView(Marca.franja(this));
        raiz.addView(sv, new LinearLayout.LayoutParams(-1, 0, 1));
        setContentView(raiz);
    }

    @Override
    protected void onResume() {
        super.onResume();
        if (col == null) return;
        String lugar = Alerta.get(this, Alerta.LUGAR);
        if (!lugar.equals(lugarMostrado)) {
            lugarMostrado = lugar;
            cargarGuardada();
            actualizar();
        }
    }

    @Override
    protected void onDestroy() {
        if (tts != null) tts.shutdown();
        super.onDestroy();
    }

    @Override
    public void onInit(int estado) {
        if (estado != TextToSpeech.SUCCESS) return;
        for (Locale l : new Locale[]{new Locale("es", "PE"), new Locale("es", "US"), new Locale("es", "ES"), new Locale("es")}) {
            int r = tts.setLanguage(l);
            if (r != TextToSpeech.LANG_MISSING_DATA && r != TextToSpeech.LANG_NOT_SUPPORTED) {
                vozLista = true;
                break;
            }
        }
        tts.setSpeechRate(0.9f);
    }

    // --- Datos -------------------------------------------------------------------------------------
    private void cargarGuardada() {
        actual = Alerta.guardada(this, noche);
        ts = Alerta.guardadaTs(this, noche);
        deCache = actual != null;
        fallo = false;
        dibujar();
    }

    private void actualizar() {
        cargando = true;
        dibujar();
        final String pedida = noche;
        new Thread(() -> {
            JSONObject j = null;
            try {
                j = Alerta.consultar(this, pedida);
            } catch (Exception e) {
                j = null;
            }
            final JSONObject r = j;
            runOnUiThread(() -> {
                if (!pedida.equals(noche)) return;           // cambió de noche mientras cargaba
                cargando = false;
                if (r != null) {
                    actual = r;
                    deCache = false;
                    fallo = false;
                    ts = System.currentTimeMillis();
                } else {
                    actual = Alerta.guardada(this, noche);
                    ts = Alerta.guardadaTs(this, noche);
                    deCache = actual != null;
                    fallo = true;
                }
                dibujar();
            });
        }).start();
    }

    private void cambiarNoche(String n) {
        if (n.equals(noche)) return;
        noche = n;
        cargarGuardada();
        actualizar();
    }

    // --- Pantalla ----------------------------------------------------------------------------------
    private String nombrePueblo() {
        return Alerta.nombreVisible(this);
    }

    private void dibujar() {
        col.removeAllViews();
        boolean manana = Alerta.MANANA.equals(noche);

        col.addView(Ui.texto(this, Simple.pueblo(actual, nombrePueblo()), 30, true));
        col.addView(Ui.texto(this, actual != null ? Simple.cuando(actual, manana)
                : manana ? "Mañana en la noche" : "Esta noche", 22, false));

        LinearLayout fila = new LinearLayout(this);
        fila.setOrientation(LinearLayout.HORIZONTAL);
        fila.addView(botonNoche("Esta noche", Alerta.HOY), new LinearLayout.LayoutParams(0, -2, 1));
        fila.addView(botonNoche("Mañana", Alerta.MANANA), new LinearLayout.LayoutParams(0, -2, 1));
        col.addView(fila);

        // Tarjeta
        LinearLayout tarjeta = new LinearLayout(this);
        tarjeta.setOrientation(LinearLayout.VERTICAL);
        tarjeta.setGravity(Gravity.CENTER);
        int p = Ui.dp(this, 20);
        tarjeta.setPadding(p, p, p, p);
        tarjeta.setMinimumHeight(Ui.dp(this, 280));
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(-1, -2);
        lp.topMargin = Ui.dp(this, 14);
        tarjeta.setLayoutParams(lp);
        if (actual != null) {
            int fondo = Simple.fondo(actual), letra = Simple.letra(actual);
            tarjeta.setBackground(Marca.tarjeta(this, fondo, Simple.ROJO.equals(Simple.color(actual))));
            tarjeta.addView(centrado(Simple.icono(actual), 64, true, letra));
            tarjeta.addView(centrado(Simple.titulo(actual, manana), 40, true, letra));
            tarjeta.addView(centrado(Simple.consejo(actual), 28, false, letra));
            tarjeta.setContentDescription(Simple.titulo(actual, manana) + ". " + Simple.consejo(actual));
        } else {
            tarjeta.setBackground(Marca.tarjeta(this, 0xFF546E7A, false));
            tarjeta.addView(centrado(cargando ? "…" : "?", 64, true, 0xFFFFFFFF));
            tarjeta.addView(centrado(cargando ? "Buscando el pronóstico" : "SIN DATOS", 34, true, 0xFFFFFFFF));
            if (!cargando) tarjeta.addView(centrado("No hay señal. Toque «Actualizar» cuando tenga señal.", 22,
                    false, 0xFFFFFFFF));
        }
        col.addView(tarjeta);

        if (actual != null) {
            String fr = Simple.frio(actual);
            if (!fr.isEmpty()) col.addView(Ui.texto(this, fr, 28, true));
            String pr = Simple.probabilidad(actual);
            if (!pr.isEmpty()) col.addView(Ui.texto(this, pr, 24, false));
            String nt = Simple.nota(actual);
            if (!nt.isEmpty()) col.addView(Ui.texto(this, nt, 20, false));
        }

        if (deCache && actual != null) {
            boolean viejo = System.currentTimeMillis() - ts > 12 * 3600000L;
            String t = viejo ? "Dato antiguo (" + Simple.momento(ts) + "). Actualice cuando tenga señal."
                    : "Dato guardado de " + Simple.momento(ts) + (fallo ? " — sin señal" : "");
            TextView franja = Ui.texto(this, t, 20, true);
            int q = Ui.dp(this, 12);
            franja.setPadding(q, q, q, q);
            franja.setBackground(Ui.redondo(this, viejo ? 0xFFFFCDD2 : 0xFFFFF3CD, 0));
            col.addView(franja);
        }
        if (cargando) col.addView(Ui.texto(this, "Actualizando…", 20, false));

        Button escuchar = Ui.boton(this, "🔊  Escuchar", 72, Ui.TINTA, 0xFFFFFFFF, 24);
        escuchar.setOnClickListener(v -> escuchar());
        col.addView(escuchar);
        Button enviar = Ui.boton(this, "📤  Enviar por WhatsApp", 72, Marca.PUNA, 0xFFFFFFFF, 24);
        enviar.setOnClickListener(v -> enviar());
        col.addView(enviar);
        Button act = Ui.boton(this, "🔄  Actualizar", 72, Ui.SUAVE, Ui.TINTA, 24);
        act.setEnabled(!cargando);
        act.setOnClickListener(v -> actualizar());
        col.addView(act);

        Button pueblo = Ui.boton(this, "📍  Cambiar pueblo", 64, Ui.FONDO, Ui.TINTA, 22);
        pueblo.setOnClickListener(v -> startActivity(new Intent(this, PuebloActivity.class)));
        col.addView(pueblo);
        Button mas = Ui.boton(this, "Ver más detalles (mapa y horas)", 64, Ui.FONDO, Ui.TINTA, 20);
        mas.setOnClickListener(v -> startActivity(new Intent(this, WebActivity.class)));
        col.addView(mas);
        Button opciones = Ui.boton(this, "Opciones", 56, Ui.FONDO, 0xFF546E7A, 18);
        opciones.setBackground(null);
        opciones.setOnClickListener(v -> startActivity(new Intent(this, AjustesActivity.class)));
        col.addView(opciones);
    }

    private Button botonNoche(String texto, String valor) {
        boolean sel = valor.equals(noche);
        Button b = Ui.boton(this, texto, 60, sel ? Ui.TINTA : Ui.FONDO, sel ? Ui.FONDO : Ui.TINTA, 22);
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(0, -2, 1);
        lp.topMargin = Ui.dp(this, 10);
        lp.leftMargin = lp.rightMargin = Ui.dp(this, 4);
        b.setLayoutParams(lp);
        b.setOnClickListener(v -> cambiarNoche(valor));
        return b;
    }

    private TextView centrado(String s, int sp, boolean negrita, int color) {
        TextView t = Ui.texto(this, s, sp, negrita);
        t.setTextColor(color);
        t.setGravity(Gravity.CENTER);
        t.setLayoutParams(new LinearLayout.LayoutParams(-1, -2));
        return t;
    }

    // --- Acciones ----------------------------------------------------------------------------------
    private String paraLeer() {
        boolean manana = Alerta.MANANA.equals(noche);
        if (actual == null) return "No hay datos. Toque Actualizar cuando tenga señal.";
        StringBuilder b = new StringBuilder();
        String fs = Simple.s(actual, "frase_simple");
        if (!fs.isEmpty()) {
            b.append(Simple.cuando(actual, manana)).append(". ").append(Simple.limpiar(actual, fs).replaceFirst("^Sierra Clara: ", "")).append(" ");
        } else {
            b.append(Simple.pueblo(actual, nombrePueblo())).append(". ").append(Simple.cuando(actual, manana)).append(". ");
            b.append(Simple.titulo(actual, manana).toLowerCase(new Locale("es"))).append(". ");
            b.append(Simple.consejo(actual)).append(". ");
            String fr = Simple.frio(actual);
            if (!fr.isEmpty()) b.append(fr).append(". ");
            String pr = Simple.probabilidad(actual);
            if (!pr.isEmpty()) b.append(pr).append(". ");
        }
        if (deCache) b.append("Es un dato guardado de ").append(Simple.momento(ts).replace("a. m.", "de la mañana")
                .replace("p. m.", "de la tarde")).append(".");
        return b.toString();
    }

    private void escuchar() {
        if (tts == null || !vozLista) {
            Toast.makeText(this, "Este celular no tiene voz en español. Lea la pantalla.", Toast.LENGTH_LONG).show();
            return;
        }
        if (tts.isSpeaking()) {
            tts.stop();
            return;
        }
        tts.speak(paraLeer(), TextToSpeech.QUEUE_FLUSH, null, "sierra");
    }

    private void enviar() {
        String texto = actual == null ? "Sierra Clara: sin datos por ahora." :
                Simple.mensaje(actual, Alerta.MANANA.equals(noche)) + "\n" + Simple.cuando(actual, Alerta.MANANA.equals(noche))
                        + (deCache ? " (dato guardado de " + Simple.momento(ts) + ")" : "");
        Intent i = new Intent(Intent.ACTION_SEND).setType("text/plain").putExtra(Intent.EXTRA_TEXT, texto);
        try {
            startActivity(new Intent(i).setPackage("com.whatsapp"));
        } catch (ActivityNotFoundException e) {
            startActivity(Intent.createChooser(i, "Enviar con"));
        }
    }

    @Override
    public boolean onCreateOptionsMenu(Menu m) {
        m.add(0, 1, 0, "Opciones");
        return true;
    }

    @Override
    public boolean onOptionsItemSelected(MenuItem i) {
        if (i.getItemId() == 1) {
            startActivity(new Intent(this, AjustesActivity.class));
            return true;
        }
        return super.onOptionsItemSelected(i);
    }
}
