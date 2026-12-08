package pe.apu3k.sierraclara;

import android.app.Activity;
import android.content.Intent;
import android.os.Bundle;
import android.text.Html;
import android.view.Menu;
import android.view.MenuItem;
import android.webkit.WebResourceError;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;

/** «Ver más detalles»: la app Streamlit (mapa y horas) a pantalla completa; la dirección se cambia en Ajustes, sin recompilar. */
public class WebActivity extends Activity {
    private WebView web;
    private String cargada;
    private Voz voz;

    @Override
    protected void onCreate(Bundle b) {
        super.onCreate(b);
        web = new WebView(this);
        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setMediaPlaybackRequiresUserGesture(false);
        s.setCacheMode(WebSettings.LOAD_DEFAULT);
        web.setWebViewClient(new WebViewClient() {
            @Override
            public boolean shouldOverrideUrlLoading(WebView v, WebResourceRequest r) {
                String u = r.getUrl().toString();
                if (u.startsWith(Alerta.sinBarra(Alerta.get(WebActivity.this, Alerta.URL_APP)))) return false;
                try { startActivity(new Intent(Intent.ACTION_VIEW, r.getUrl())); } catch (Exception ignorada) { }
                return true;   // enlaces externos (p. ej. avisos de SENAMHI) en el navegador
            }

            @Override
            public void onReceivedError(WebView v, WebResourceRequest r, WebResourceError e) {
                if (r.isForMainFrame()) sinConexion(String.valueOf(e.getDescription()));
            }
        });
        voz = new Voz(this);
        web.addJavascriptInterface(voz, "SierraClaraVoz");   // «Escuchar resumen» de la web usa la voz nativa
        setContentView(web);
        Marca.barra(this);
        if (getActionBar() != null) getActionBar().setDisplayHomeAsUpEnabled(true);
    }

    @Override
    protected void onResume() {
        super.onResume();
        String url = Alerta.get(this, Alerta.URL_APP);
        if (!url.equals(cargada)) {
            cargada = url;
            web.loadUrl(url);
        }
    }

    private void sinConexion(String motivo) {
        String url = Html.escapeHtml(Alerta.get(this, Alerta.URL_APP));
        String html = "<html><body style='font-family:sans-serif;padding:24px;color:#123'>"
                + "<h2>Sierra Clara</h2><p>No se pudo abrir <b>" + url + "</b> (" + Html.escapeHtml(motivo) + ").</p>"
                + "<p>Revise que el celular y la computadora con el servidor estén en la misma red, o cambie la "
                + "dirección en <b>Opciones</b>.</p><p>El aviso de esta noche se ve en la pantalla de inicio, "
                + "también sin señal.</p></body></html>";
        web.loadDataWithBaseURL(null, html, "text/html", "UTF-8", null);
    }

    @Override
    protected void onDestroy() {
        if (voz != null) voz.liberar();
        web.destroy();
        super.onDestroy();
    }

    @Override
    public boolean onCreateOptionsMenu(Menu m) {
        m.add(0, 1, 0, "Recargar");
        m.add(0, 3, 1, "Opciones");
        return true;
    }

    @Override
    public boolean onOptionsItemSelected(MenuItem i) {
        switch (i.getItemId()) {
            case 1: cargada = Alerta.get(this, Alerta.URL_APP); web.loadUrl(cargada); return true;
            case android.R.id.home: finish(); return true;
            case 3: startActivity(new Intent(this, AjustesActivity.class)); return true;
        }
        return super.onOptionsItemSelected(i);
    }

    @Override
    public void onBackPressed() {
        if (web.canGoBack()) web.goBack(); else super.onBackPressed();
    }
}
