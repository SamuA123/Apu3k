package pe.apu3k.sierraclara;

import android.Manifest;
import android.app.Activity;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.os.Build;
import android.os.Bundle;
import android.text.Html;
import android.view.Menu;
import android.view.MenuItem;
import android.webkit.WebResourceError;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;

/** La app Streamlit de Sierra Clara a pantalla completa; la dirección se cambia en Ajustes, sin recompilar. */
public class MainActivity extends Activity {
    private WebView web;
    private String cargada;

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
                if (u.startsWith(Alerta.sinBarra(Alerta.get(MainActivity.this, Alerta.URL_APP)))) return false;
                try { startActivity(new Intent(Intent.ACTION_VIEW, r.getUrl())); } catch (Exception ignorada) { }
                return true;   // enlaces externos (p. ej. avisos de SENAMHI) en el navegador
            }

            @Override
            public void onReceivedError(WebView v, WebResourceRequest r, WebResourceError e) {
                if (r.isForMainFrame()) sinConexion(String.valueOf(e.getDescription()));
            }
        });
        setContentView(web);
        Alerta.canal(this);
        Alerta.programar(this);
        if (Build.VERSION.SDK_INT >= 33
                && checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED) {
            requestPermissions(new String[]{Manifest.permission.POST_NOTIFICATIONS}, 1);
        }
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
                + "dirección en <b>Menú → Ajustes</b>.</p><p>La <b>última alerta</b> guardada se puede ver sin señal "
                + "desde el menú.</p></body></html>";
        web.loadDataWithBaseURL(null, html, "text/html", "UTF-8", null);
    }

    @Override
    public boolean onCreateOptionsMenu(Menu m) {
        m.add(0, 1, 0, "Recargar");
        m.add(0, 2, 1, "Última alerta");
        m.add(0, 3, 2, "Ajustes");
        return true;
    }

    @Override
    public boolean onOptionsItemSelected(MenuItem i) {
        switch (i.getItemId()) {
            case 1: cargada = Alerta.get(this, Alerta.URL_APP); web.loadUrl(cargada); return true;
            case 2: startActivity(new Intent(this, AlertaActivity.class)); return true;
            case 3: startActivity(new Intent(this, AjustesActivity.class)); return true;
        }
        return super.onOptionsItemSelected(i);
    }

    @Override
    public void onBackPressed() {
        if (web.canGoBack()) web.goBack(); else super.onBackPressed();
    }
}
