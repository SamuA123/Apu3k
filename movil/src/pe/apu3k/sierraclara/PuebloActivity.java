package pe.apu3k.sierraclara;

import android.Manifest;
import android.app.Activity;
import android.app.AlertDialog;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.os.Build;
import android.os.Bundle;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.ScrollView;

/** «¿Dónde está su chacra?»: un toque elige el pueblo. Después pide el permiso de avisos con palabras claras. */
public class PuebloActivity extends Activity {
    @Override
    protected void onCreate(Bundle b) {
        super.onCreate(b);
        setTitle("Sierra Clara");
        LinearLayout col = Ui.columna(this);
        col.addView(Ui.texto(this, "¿Dónde está su chacra?", 32, true));
        col.addView(Ui.texto(this, "Toque el nombre de su pueblo.", 22, false));
        String actual = Alerta.get(this, Alerta.LUGAR);
        boolean yaEligio = Alerta.prefs(this).getBoolean(Alerta.ELEGIDO, false);
        for (String[] p : Simple.PUEBLOS) {
            boolean este = yaEligio && p[0].equals(actual);
            Button bt = Ui.boton(this, (este ? "✔  " : "") + p[1], 72, este ? Ui.TINTA : Ui.SUAVE,
                    este ? Ui.FONDO : Ui.TINTA, 24);
            bt.setOnClickListener(v -> elegir(p[0]));
            col.addView(bt);
        }
        ScrollView sv = new ScrollView(this);
        sv.addView(col);
        setContentView(sv);
    }

    private void elegir(String id) {
        Alerta.prefs(this).edit().putString(Alerta.LUGAR, id).putBoolean(Alerta.ELEGIDO, true).apply();
        if (Build.VERSION.SDK_INT >= 33
                && checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED) {
            AlertDialog d = new AlertDialog.Builder(this)
                    .setTitle("Avisos de helada")
                    .setMessage("Sierra Clara le avisará cada tarde si esta noche va a helar en su pueblo.\n\n"
                            + "En la pregunta que sigue, toque «Permitir».")
                    .setPositiveButton("Entendido", (x, y) ->
                            requestPermissions(new String[]{Manifest.permission.POST_NOTIFICATIONS}, 1))
                    .setCancelable(false)
                    .create();
            d.show();
            d.getButton(AlertDialog.BUTTON_POSITIVE).setTextSize(22);
        } else {
            irAInicio();
        }
    }

    @Override
    public void onRequestPermissionsResult(int codigo, String[] permisos, int[] resultados) {
        irAInicio();
    }

    private void irAInicio() {
        startActivity(new Intent(this, InicioActivity.class).addFlags(Intent.FLAG_ACTIVITY_CLEAR_TOP));
        finish();
    }
}
