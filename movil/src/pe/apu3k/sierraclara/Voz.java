package pe.apu3k.sierraclara;

import android.content.Context;
import android.speech.tts.TextToSpeech;
import android.webkit.JavascriptInterface;

import java.util.Locale;

/** Voz nativa (TextToSpeech es-PE, o es) para la pantalla de inicio y, como puente `SierraClaraVoz`, para los botones
 *  «Escuchar resumen» de la app web: el WebView de Android no implementa window.speechSynthesis. */
final class Voz implements TextToSpeech.OnInitListener {
    private final TextToSpeech tts;
    private volatile boolean lista;

    Voz(Context c) {
        tts = new TextToSpeech(c.getApplicationContext(), this);
    }

    @Override
    public void onInit(int estado) {
        if (estado != TextToSpeech.SUCCESS) return;
        for (Locale l : new Locale[]{new Locale("es", "PE"), new Locale("es", "US"), new Locale("es", "ES"), new Locale("es")}) {
            int r = tts.setLanguage(l);
            if (r != TextToSpeech.LANG_MISSING_DATA && r != TextToSpeech.LANG_NOT_SUPPORTED) {
                lista = true;
                break;
            }
        }
        tts.setSpeechRate(0.9f);
    }

    boolean lista() {
        return lista;
    }

    @JavascriptInterface
    public boolean hablar(String texto) {
        if (!lista || texto == null) return false;
        tts.speak(texto, TextToSpeech.QUEUE_FLUSH, null, "sierra");
        return true;
    }

    @JavascriptInterface
    public void callar() {
        tts.stop();
    }

    @JavascriptInterface
    public boolean hablando() {
        return tts.isSpeaking();
    }

    void liberar() {
        tts.shutdown();
    }
}
