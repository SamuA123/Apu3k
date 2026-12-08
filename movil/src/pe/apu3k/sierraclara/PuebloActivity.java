package pe.apu3k.sierraclara;

import android.Manifest;
import android.app.Activity;
import android.app.AlertDialog;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.location.Location;
import android.location.LocationListener;
import android.location.LocationManager;
import android.os.Build;
import android.os.Bundle;
import android.os.CancellationSignal;
import android.os.Handler;
import android.os.Looper;
import android.provider.Settings;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;

import java.util.Locale;

/** «¿Dónde está su chacra?»: «Usar mi ubicación» o un toque en su pueblo. Después pide el permiso de avisos. */
public class PuebloActivity extends Activity {
    private static final int PERMISO_AVISOS = 1, PERMISO_UBICACION = 2;
    private static final long ESPERA_MS = 20000, RECIENTE_MS = 10 * 60000;

    private TextView estado;
    private final Handler h = new Handler(Looper.getMainLooper());
    private boolean buscando;
    private CancellationSignal cancelar;
    private LocationListener oyente;

    @Override
    protected void onCreate(Bundle b) {
        super.onCreate(b);
        Marca.barra(this);
        LinearLayout col = Ui.columna(this);
        android.widget.ImageView ilus = new android.widget.ImageView(this);
        ilus.setImageResource(R.drawable.ic_logo);
        ilus.setBackground(Marca.tarjeta(this, Marca.AZUL, false));
        int q = Ui.dp(this, 12);
        ilus.setPadding(q, q, q, q);
        ilus.setImportantForAccessibility(android.view.View.IMPORTANT_FOR_ACCESSIBILITY_NO);
        col.addView(ilus, new LinearLayout.LayoutParams(-1, Ui.dp(this, 120)));
        col.addView(Ui.texto(this, "¿Dónde está su chacra?", 32, true));

        String actual = Alerta.get(this, Alerta.LUGAR);
        boolean yaEligio = Alerta.prefs(this).getBoolean(Alerta.ELEGIDO, false);
        boolean esChacra = yaEligio && Alerta.esCoordenada(actual);
        Button ubicacion = Ui.boton(this, esChacra ? R.drawable.ic_check : R.drawable.ic_pin,
                "Usar mi ubicación (estoy en mi chacra)", 80, Marca.PUNA, 0xFFFFFFFF, 24);
        ubicacion.setOnClickListener(v -> usarUbicacion());
        col.addView(ubicacion);
        estado = Ui.texto(this, "", 20, true);
        col.addView(estado);

        col.addView(Ui.texto(this, "O toque el nombre de su pueblo:", 22, false));
        for (String[] p : Simple.PUEBLOS) {
            boolean este = yaEligio && p[0].equals(actual);
            Button bt = Ui.boton(this, este ? R.drawable.ic_check : R.drawable.ic_pin, p[1], 72,
                    este ? Ui.TINTA : Ui.SUAVE, este ? 0xFFFFFFFF : Ui.TINTA, 24);
            bt.setOnClickListener(v -> guardar(p[0], p[1]));
            col.addView(bt);
        }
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
    protected void onDestroy() {
        buscando = false;
        detener();
        super.onDestroy();
    }

    // --- Ubicación ----------------------------------------------------------------------------------
    private boolean conPermiso() {
        return checkSelfPermission(Manifest.permission.ACCESS_FINE_LOCATION) == PackageManager.PERMISSION_GRANTED
                || checkSelfPermission(Manifest.permission.ACCESS_COARSE_LOCATION) == PackageManager.PERMISSION_GRANTED;
    }

    private void usarUbicacion() {
        if (buscando) return;
        if (!conPermiso()) {
            dialogo("Su ubicación", "Para darle el pronóstico de su chacra, Sierra Clara necesita saber dónde está.\n\n"
                    + "En la pregunta que sigue, toque «Permitir».", "Entendido", () -> requestPermissions(
                    new String[]{Manifest.permission.ACCESS_FINE_LOCATION, Manifest.permission.ACCESS_COARSE_LOCATION},
                    PERMISO_UBICACION));
            return;
        }
        LocationManager lm = getSystemService(LocationManager.class);
        boolean gps = lm.isProviderEnabled(LocationManager.GPS_PROVIDER);
        boolean red = lm.isProviderEnabled(LocationManager.NETWORK_PROVIDER);
        if (!gps && !red) {
            dialogo("Ubicación apagada", "La ubicación del celular está apagada. Actívela y vuelva a tocar "
                    + "«Usar mi ubicación».", "Activar", () -> {
                try { startActivity(new Intent(Settings.ACTION_LOCATION_SOURCE_SETTINGS)); } catch (Exception ignorada) { }
            });
            return;
        }
        Location mejor = null;                       // última posición conocida, si es reciente
        try {
            for (String p : new String[]{LocationManager.GPS_PROVIDER, LocationManager.NETWORK_PROVIDER}) {
                Location l = lm.getLastKnownLocation(p);
                if (l != null && System.currentTimeMillis() - l.getTime() < RECIENTE_MS
                        && (mejor == null || l.getAccuracy() < mejor.getAccuracy())) mejor = l;
            }
        } catch (SecurityException ignorada) { }
        if (mejor != null) {
            listo(mejor);
            return;
        }
        buscando = true;
        estado.setText("Buscando su ubicación… (hasta 20 segundos)");
        String proveedor = gps ? LocationManager.GPS_PROVIDER : LocationManager.NETWORK_PROVIDER;
        try {
            if (Build.VERSION.SDK_INT >= 30) {
                cancelar = new CancellationSignal();
                lm.getCurrentLocation(proveedor, cancelar, getMainExecutor(), l -> {
                    if (!buscando) return;
                    if (l != null) listo(l);
                    else if (gps && red) unaLectura(lm, LocationManager.NETWORK_PROVIDER);
                });
            } else {
                unaLectura(lm, proveedor);
            }
        } catch (SecurityException e) {
            fallo("No se pudo leer la ubicación.");
            return;
        }
        h.postDelayed(() -> {
            if (buscando) fallo("No se encontró su ubicación. Salga a un lugar abierto y vuelva a intentar, o elija su "
                    + "pueblo en la lista.");
        }, ESPERA_MS);
    }

    @SuppressWarnings("deprecation")
    private void unaLectura(LocationManager lm, String proveedor) {
        oyente = new LocationListener() {
            @Override public void onLocationChanged(Location l) { if (buscando) listo(l); }
            @Override public void onStatusChanged(String p, int s, Bundle e) { }
            @Override public void onProviderEnabled(String p) { }
            @Override public void onProviderDisabled(String p) { }
        };
        try {
            lm.requestSingleUpdate(proveedor, oyente, Looper.getMainLooper());
        } catch (SecurityException e) {
            fallo("No se pudo leer la ubicación.");
        }
    }

    private void detener() {
        if (cancelar != null) cancelar.cancel();
        if (oyente != null) {
            try { getSystemService(LocationManager.class).removeUpdates(oyente); } catch (Exception ignorada) { }
        }
        cancelar = null;
        oyente = null;
    }

    private void fallo(String msg) {
        buscando = false;
        detener();
        estado.setText(msg);
    }

    /** Comprueba con la API que el punto esté en la zona del modelo y lo guarda como «Mi chacra». */
    private void listo(Location l) {
        if (isFinishing()) return;
        buscando = false;
        detener();
        final String lugar = String.format(Locale.US, "%.4f,%.4f", l.getLatitude(), l.getLongitude());
        estado.setText("Revisando su ubicación…");
        new Thread(() -> {
            int codigo = 0;
            try {
                Alerta.get(Alerta.sinBarra(Alerta.get(this, Alerta.URL_API)) + "/api/alerta?lugar=" + lugar);
            } catch (Alerta.ErrorApi e) {
                codigo = e.codigo;
            } catch (Exception sinSenal) {
                codigo = -1;
            }
            final int c = codigo;
            runOnUiThread(() -> {
                if (isFinishing()) return;
                if (c == 422) {
                    estado.setText("");
                    dialogo("Fuera de la zona", "Su ubicación está fuera de la zona que cubre Sierra Clara "
                            + "(Cordillera Blanca, Áncash). Elija el pueblo más cercano.", "Entendido", null);
                } else {
                    guardar(lugar, "Mi chacra");     // sin señal también se guarda: el pronóstico llega al actualizar
                }
            });
        }).start();
    }

    @Override
    public void onRequestPermissionsResult(int codigo, String[] permisos, int[] resultados) {
        if (codigo == PERMISO_UBICACION) {
            if (conPermiso()) usarUbicacion();
            else estado.setText("Sin permiso de ubicación. Puede elegir su pueblo en la lista.");
        } else {
            irAInicio();
        }
    }

    // --- Guardar y seguir ------------------------------------------------------------------------
    private void guardar(String lugar, String nombre) {
        Alerta.prefs(this).edit().putString(Alerta.LUGAR, lugar).putString(Alerta.NOMBRE, nombre)
                .putBoolean(Alerta.ELEGIDO, true).apply();
        if (Build.VERSION.SDK_INT >= 33
                && checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED) {
            dialogo("Avisos de helada", "Sierra Clara le avisará cada tarde si esta noche va a helar en "
                    + (Alerta.esCoordenada(lugar) ? "su chacra" : nombre) + ".\n\nEn la pregunta que sigue, toque «Permitir».",
                    "Entendido", () -> requestPermissions(new String[]{Manifest.permission.POST_NOTIFICATIONS}, PERMISO_AVISOS));
        } else {
            irAInicio();
        }
    }

    private void dialogo(String titulo, String texto, String boton, Runnable accion) {
        AlertDialog d = new AlertDialog.Builder(this).setTitle(titulo).setMessage(texto)
                .setPositiveButton(boton, (x, y) -> { if (accion != null) accion.run(); })
                .setCancelable(false).create();
        d.show();
        d.getButton(AlertDialog.BUTTON_POSITIVE).setTextSize(22);
        TextView m = d.findViewById(android.R.id.message);
        if (m != null) m.setTextSize(20);
    }

    private void irAInicio() {
        startActivity(new Intent(this, InicioActivity.class).addFlags(Intent.FLAG_ACTIVITY_CLEAR_TOP));
        finish();
    }
}
