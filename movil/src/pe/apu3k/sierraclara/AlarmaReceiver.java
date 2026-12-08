package pe.apu3k.sierraclara;

import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;

/** Aviso diario: consulta /api/alerta, notifica y programa el día siguiente. */
public class AlarmaReceiver extends BroadcastReceiver {
    @Override
    public void onReceive(Context context, Intent intent) {
        final Context c = context.getApplicationContext();
        final PendingResult pr = goAsync();
        new Thread(() -> {
            try {
                Alerta.consultarYNotificar(c);
            } finally {
                Alerta.programar(c);
                pr.finish();
            }
        }).start();
    }
}
