package pe.apu3k.sierraclara;

import android.app.Activity;
import android.os.Bundle;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.ScrollView;

import org.json.JSONObject;

import java.text.SimpleDateFormat;
import java.util.Date;
import java.util.Locale;

/** Última alerta guardada, visible sin señal, con la fecha de la consulta. */
public class AlertaActivity extends Activity {
    private LinearLayout col;

    @Override
    protected void onCreate(Bundle b) {
        super.onCreate(b);
        col = Ui.columna(this);
        ScrollView sv = new ScrollView(this);
        sv.addView(col);
        setContentView(sv);
        mostrar(null);
    }

    private void mostrar(String nota) {
        col.removeAllViews();
        String cuerpo = Alerta.prefs(this).getString(Alerta.ULTIMA_JSON, null);
        long ts = Alerta.prefs(this).getLong(Alerta.ULTIMA_TS, 0);
        if (cuerpo == null) {
            col.addView(Ui.texto(this, "Aún no hay alertas guardadas.", 18, true));
            col.addView(Ui.texto(this, "Toque «Consultar ahora» con señal, o espere el aviso diario.", 15, false));
        } else {
            try {
                JSONObject j = new JSONObject(cuerpo);
                SimpleDateFormat f = new SimpleDateFormat("dd/MM/yyyy HH:mm", Locale.US);
                f.setTimeZone(Alerta.LIMA);
                double horas = (System.currentTimeMillis() - ts) / 3600000.0;
                col.addView(Ui.texto(this, "Consultada el " + f.format(new Date(ts)) + " (hora de Lima)", 15, false));
                if (horas > 12) {
                    col.addView(Ui.texto(this, String.format(Locale.US, "⚠ Es de hace %.0f horas: puede no valer para "
                            + "esta noche. Consulte de nuevo cuando tenga señal.", horas), 16, true));
                }
                col.addView(Ui.texto(this, Alerta.txt(j, "nivel"), 30, true));
                col.addView(Ui.texto(this, "Noche del " + Alerta.txt(j, "fecha") + " en " + Alerta.txt(j, "lugar"), 17, false));
                col.addView(Ui.texto(this, "Mínima esperada: " + Alerta.grados(j, "tmin_c") + " °C a las "
                        + Alerta.txt(j, "hora_min"), 20, true));
                if (!j.isNull("p_helada") && j.has("p_helada")) {
                    col.addView(Ui.texto(this, String.format(Locale.US, "Probabilidad de helada: %.0f %%",
                            100 * j.optDouble("p_helada")), 17, false));
                }
                col.addView(Ui.texto(this, j.optBoolean("calibrado") ? "Calibrado con estaciones del SENAMHI"
                        : "Sin calibrar con estaciones: la mínima puede desviarse varios grados", 14, false));
                String m = j.optString("mensaje", "");
                if (!m.isEmpty()) col.addView(Ui.texto(this, m, 15, false));
            } catch (Exception e) {
                col.addView(Ui.texto(this, "La alerta guardada está dañada: consulte de nuevo.", 16, true));
            }
        }
        if (nota != null) col.addView(Ui.texto(this, nota, 15, true));
        Button ahora = Ui.boton(this, "Consultar ahora");
        ahora.setOnClickListener(v -> {
            ahora.setEnabled(false);
            ahora.setText("Consultando…");
            new Thread(() -> {
                String r = null;
                try {
                    Alerta.consultar(this);
                } catch (Exception e) {
                    r = "No se pudo consultar: " + e.getMessage();
                }
                final String fin = r;
                runOnUiThread(() -> mostrar(fin));
            }).start();
        });
        col.addView(ahora);
    }
}
