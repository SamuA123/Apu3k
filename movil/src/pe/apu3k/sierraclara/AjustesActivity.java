package pe.apu3k.sierraclara;

import android.Manifest;
import android.app.Activity;
import android.app.AlertDialog;
import android.app.TimePickerDialog;
import android.content.pm.PackageManager;
import android.os.Build;
import android.os.Bundle;
import android.text.InputType;
import android.widget.Button;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;
import android.widget.Toast;

import org.json.JSONObject;

import java.util.Locale;

/** Direcciones del servidor, comunidad y hora del aviso diario. Se guardan en SharedPreferences. */
public class AjustesActivity extends Activity {
    private EditText urlApp, urlApi, lugar;
    private TextView hora;
    private TextView estado;

    @Override
    protected void onCreate(Bundle b) {
        super.onCreate(b);
        Marca.barra(this);
        LinearLayout col = Ui.columna(this);

        col.addView(Ui.texto(this, "Pueblo (id; mejor use «Cambiar pueblo» en el inicio)", 16, true));
        lugar = campo(Alerta.get(this, Alerta.LUGAR), "Nombre, id o lat,lon (p. ej. -9.72,-77.46)");
        col.addView(lugar);
        Button lista = Ui.boton(this, "Elegir de la lista del servidor");
        lista.setOnClickListener(v -> elegirLugar());
        col.addView(lista);

        col.addView(Ui.texto(this, "Hora del aviso diario (hora de Lima)", 16, true));
        hora = Ui.texto(this, Alerta.get(this, Alerta.HORA), 22, false);
        hora.setOnClickListener(v -> {
            int[] hm = Alerta.horaMinuto(hora.getText().toString());
            new TimePickerDialog(this, (p, h, m) -> hora.setText(String.format(Locale.US, "%02d:%02d", h, m)),
                    hm[0], hm[1], true).show();
        });
        col.addView(hora);
        col.addView(Ui.texto(this, "Toque la hora para cambiarla.", 13, false));

        col.addView(Ui.texto(this, "Dirección de la app (Streamlit)", 16, true));
        urlApp = campo(Alerta.get(this, Alerta.URL_APP), Alerta.DEF_APP);
        urlApp.setInputType(InputType.TYPE_TEXT_VARIATION_URI);
        col.addView(urlApp);
        col.addView(Ui.texto(this, "Dirección del servicio de alertas (API)", 16, true));
        urlApi = campo(Alerta.get(this, Alerta.URL_API), Alerta.DEF_API);
        urlApi.setInputType(InputType.TYPE_TEXT_VARIATION_URI);
        col.addView(urlApi);

        Button guardar = Ui.boton(this, "Guardar");
        guardar.setOnClickListener(v -> { guardar(); Toast.makeText(this, "Guardado. Aviso diario a las "
                + hora.getText(), Toast.LENGTH_LONG).show(); });
        col.addView(guardar);
        Button ahora = Ui.boton(this, "Consultar ahora");
        ahora.setOnClickListener(v -> consultarAhora());
        col.addView(ahora);
        Button prueba = Ui.boton(this, "Probar notificación");
        prueba.setOnClickListener(v -> probar());
        col.addView(prueba);
        estado = Ui.texto(this, "", 14, false);
        col.addView(estado);

        ScrollView sv = new ScrollView(this);
        sv.addView(col);
        setContentView(sv);
    }

    private EditText campo(String valor, String pista) {
        EditText e = new EditText(this);
        e.setText(valor);
        e.setHint(pista);
        e.setSingleLine(true);
        e.setTextSize(17);
        return e;
    }

    private void guardar() {
        Alerta.prefs(this).edit()
                .putString(Alerta.LUGAR, lugar.getText().toString().trim())
                .putString(Alerta.HORA, hora.getText().toString().trim())
                .putString(Alerta.URL_APP, Alerta.sinBarra(urlApp.getText().toString()))
                .putString(Alerta.URL_API, Alerta.sinBarra(urlApi.getText().toString()))
                .apply();
        Alerta.programar(this);
    }

    private boolean pedirPermiso() {
        if (Build.VERSION.SDK_INT >= 33
                && checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED) {
            requestPermissions(new String[]{Manifest.permission.POST_NOTIFICATIONS}, 1);
            Toast.makeText(this, "Permita las notificaciones y vuelva a tocar el botón.", Toast.LENGTH_LONG).show();
            return false;
        }
        return true;
    }

    /** Notificación de ejemplo, marcada como tal: sirve para comprobar que el celular la muestra. */
    private void probar() {
        if (!pedirPermiso()) return;
        String l = lugar.getText().toString().trim();
        Alerta.notificar(this, "Sierra Clara (prueba): ESTA NOCHE HIELA en " + (l.isEmpty() ? "su pueblo" : l),
                "Lo más frío: 1 grado a las 5 de la mañana. Proteja sus plantas.",
                "Es un ejemplo para probar los avisos. El aviso de verdad llega cada día a las " + hora.getText()
                        + ".", 2, Marca.ROJO);
    }

    private void consultarAhora() {
        guardar();
        pedirPermiso();
        estado.setText("Consultando…");
        new Thread(() -> {
            String r;
            try {
                JSONObject j = Alerta.consultar(this);
                Alerta.notificarSimple(this, j);
                r = Simple.mensaje(j, false);
            } catch (Exception e) {
                r = "No se pudo consultar: " + e.getMessage();
            }
            final String fin = r;
            runOnUiThread(() -> estado.setText(fin));
        }).start();
    }

    private void elegirLugar() {
        Alerta.prefs(this).edit().putString(Alerta.URL_API, Alerta.sinBarra(urlApi.getText().toString())).apply();
        estado.setText("Buscando lugares…");
        new Thread(() -> {
            try {
                String[][] ls = Alerta.lugares(this);
                String[] nombres = new String[ls.length];
                for (int i = 0; i < ls.length; i++) nombres[i] = ls[i][1];
                runOnUiThread(() -> {
                    estado.setText("");
                    new AlertDialog.Builder(this).setTitle("Elija su comunidad")
                            .setItems(nombres, (d, i) -> lugar.setText(ls[i][0])).show();
                });
            } catch (Exception e) {
                runOnUiThread(() -> estado.setText("No se pudo leer la lista: " + e.getMessage()
                        + ". Puede escribir el nombre a mano."));
            }
        }).start();
    }
}
