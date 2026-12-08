package pe.apu3k.sierraclara;

import android.content.Context;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.view.Gravity;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.TextView;

/** Piezas de interfaz grandes y de alto contraste, armadas en código. Los tamaños van en sp: respetan la letra del
 *  sistema. */
final class Ui {
    static final int TINTA = Marca.AZUL, FONDO = Marca.GLACIAR, SUAVE = 0xFFE4EAF3;

    private Ui() {}

    static int dp(Context c, int v) {
        return Math.round(v * c.getResources().getDisplayMetrics().density);
    }

    static LinearLayout columna(Context c) {
        LinearLayout l = new LinearLayout(c);
        l.setOrientation(LinearLayout.VERTICAL);
        int p = dp(c, 16);
        l.setPadding(p, p, p, dp(c, 32));
        l.setBackgroundColor(FONDO);
        return l;
    }

    static TextView texto(Context c, String s, int sp, boolean negrita) {
        TextView t = new TextView(c);
        t.setText(s);
        t.setTextSize(sp);
        t.setTextColor(TINTA);
        if (negrita) t.setTypeface(Typeface.DEFAULT_BOLD);
        t.setPadding(0, dp(c, 8), 0, dp(c, 2));
        return t;
    }

    static GradientDrawable redondo(Context c, int color, int borde) {
        GradientDrawable g = new GradientDrawable();
        g.setColor(color);
        g.setCornerRadius(dp(c, 18));
        if (borde != 0) g.setStroke(dp(c, 2), borde);
        return g;
    }

    /** Botón grande: alto mínimo `altoDp`, ancho completo, texto de 22 sp o más. */
    static Button boton(Context c, String s, int altoDp, int fondo, int letra, int sp) {
        Button b = new Button(c);
        b.setText(s);
        b.setTextSize(sp);
        b.setAllCaps(false);
        b.setTextColor(letra);
        b.setTypeface(Typeface.DEFAULT_BOLD);
        b.setBackground(redondo(c, fondo, fondo == FONDO ? Marca.OCRE : 0));
        b.setMinHeight(dp(c, altoDp));
        b.setGravity(Gravity.CENTER);
        int p = dp(c, 12);
        b.setPadding(p, p, p, p);
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT,
                LinearLayout.LayoutParams.WRAP_CONTENT);
        lp.topMargin = dp(c, 12);
        b.setLayoutParams(lp);
        return b;
    }

    /** Ícono del set propio (vector blanco) teñido de `color`, de `dp` de lado. */
    static android.graphics.drawable.Drawable icono(Context c, int res, int color, int dp) {
        android.graphics.drawable.Drawable d = c.getDrawable(res).mutate();
        d.setTint(color);
        int n = dp(c, dp);
        d.setBounds(0, 0, n, n);
        return d;
    }

    /** Botón grande con el ícono a la izquierda del texto (mismo color que el texto). */
    static Button boton(Context c, int res, String s, int altoDp, int fondo, int letra, int sp) {
        Button b = boton(c, s, altoDp, fondo, letra, sp);
        b.setCompoundDrawablesRelative(icono(c, res, letra, 30), null, null, null);
        b.setCompoundDrawablePadding(dp(c, 14));
        b.setGravity(Gravity.START | Gravity.CENTER_VERTICAL);
        b.setPaddingRelative(dp(c, 22), dp(c, 12), dp(c, 16), dp(c, 12));
        return b;
    }

    static Button boton(Context c, String s) {
        return boton(c, s, 64, TINTA, FONDO, 20);
    }
}
