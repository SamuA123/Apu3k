package pe.apu3k.sierraclara;

import android.content.Context;
import android.graphics.Typeface;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.TextView;

/** Piezas de interfaz grandes y legibles, armadas en código (sin layouts XML). */
final class Ui {
    private Ui() {}

    static int dp(Context c, int v) {
        return Math.round(v * c.getResources().getDisplayMetrics().density);
    }

    static LinearLayout columna(Context c) {
        LinearLayout l = new LinearLayout(c);
        l.setOrientation(LinearLayout.VERTICAL);
        int p = dp(c, 20);
        l.setPadding(p, p, p, p);
        return l;
    }

    static TextView texto(Context c, String s, int sp, boolean negrita) {
        TextView t = new TextView(c);
        t.setText(s);
        t.setTextSize(sp);
        t.setTextColor(0xFF12263A);
        if (negrita) t.setTypeface(Typeface.DEFAULT_BOLD);
        t.setPadding(0, dp(c, 10), 0, dp(c, 2));
        return t;
    }

    static Button boton(Context c, String s) {
        Button b = new Button(c);
        b.setText(s);
        b.setTextSize(17);
        b.setAllCaps(false);
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, dp(c, 56));
        lp.topMargin = dp(c, 10);
        b.setLayoutParams(lp);
        return b;
    }
}
