package pe.apu3k.sierraclara;

import android.app.ActionBar;
import android.app.Activity;
import android.content.Context;
import android.graphics.Canvas;
import android.graphics.ColorFilter;
import android.graphics.Paint;
import android.graphics.Path;
import android.graphics.PixelFormat;
import android.graphics.RectF;
import android.graphics.Typeface;
import android.graphics.drawable.ColorDrawable;
import android.graphics.drawable.Drawable;
import android.view.Gravity;
import android.view.View;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.TextView;

/** Identidad visual andina y sobria: paleta, barra superior con logo, franja textil (tocapu) y fondo de tarjetas. */
final class Marca {
    static final int AZUL = 0xFF14213D, GLACIAR = 0xFFF7F9FC, OCRE = 0xFFC8873A, PUNA = 0xFF2F6B3A,
            ROJO = 0xFFB3261E, AMBAR = 0xFFE0A100;

    private Marca() {}

    /** Barra superior: logo + «Sierra Clara» + «Alerta de heladas · Cordillera Blanca». */
    static void barra(Activity a) {
        a.getWindow().setStatusBarColor(AZUL);
        ActionBar ab = a.getActionBar();
        if (ab == null) return;
        ab.setBackgroundDrawable(new ColorDrawable(AZUL));
        ab.setDisplayShowTitleEnabled(false);
        ab.setDisplayShowCustomEnabled(true);
        LinearLayout fila = new LinearLayout(a);
        fila.setOrientation(LinearLayout.HORIZONTAL);
        fila.setGravity(Gravity.CENTER_VERTICAL);
        ImageView logo = new ImageView(a);
        logo.setImageResource(R.drawable.ic_logo);
        logo.setContentDescription(null);
        fila.addView(logo, new LinearLayout.LayoutParams(Ui.dp(a, 36), Ui.dp(a, 36)));
        LinearLayout textos = new LinearLayout(a);
        textos.setOrientation(LinearLayout.VERTICAL);
        textos.setPadding(Ui.dp(a, 10), 0, 0, 0);
        TextView t = new TextView(a);
        t.setText("Sierra Clara");
        t.setTextSize(21);
        t.setTypeface(Typeface.DEFAULT_BOLD);
        t.setTextColor(0xFFFFFFFF);
        TextView s = new TextView(a);
        s.setText("Alerta de heladas · Cordillera Blanca");
        s.setTextSize(13);
        s.setTextColor(0xFFF0DCC0);                 // ocre muy claro: contraste AA sobre el azul noche
        textos.addView(t);
        textos.addView(s);
        fila.addView(textos);
        ab.setCustomView(fila);
    }

    /** Franja delgada con rombos escalonados (tipo tocapu) en ocre sobre azul. */
    static View franja(Context c) {
        View v = new View(c) {
            final Paint p = new Paint(Paint.ANTI_ALIAS_FLAG);

            @Override
            protected void onDraw(Canvas cv) {
                int w = getWidth(), h = getHeight();
                cv.drawColor(AZUL);
                float paso = h * 2f;
                p.setColor(OCRE);
                for (float x = 0; x < w + paso; x += paso) {
                    Path r = new Path();
                    r.moveTo(x, h * 0.5f);
                    r.lineTo(x + h * 0.5f, 0);
                    r.lineTo(x + h, h * 0.5f);
                    r.lineTo(x + h * 0.5f, h);
                    r.close();
                    cv.drawPath(r, p);
                    p.setColor(GLACIAR);
                    cv.drawRect(x + h * 1.35f, h * 0.35f, x + h * 1.65f, h * 0.65f, p);
                    p.setColor(OCRE);
                }
            }
        };
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(-1, Ui.dp(c, 8));
        v.setLayoutParams(lp);
        v.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);
        return v;
    }

    /** Fondo de la tarjeta de estado: esquinas de 24 dp, silueta de montaña tenue y, si hiela, un copo grande. */
    static Drawable tarjeta(Context c, int color, boolean copo) {
        final float radio = Ui.dp(c, 24);
        return new Drawable() {
            final Paint p = new Paint(Paint.ANTI_ALIAS_FLAG);

            @Override
            public void draw(Canvas cv) {
                RectF r = new RectF(getBounds());
                p.setStyle(Paint.Style.FILL);
                p.setColor(color);
                cv.drawRoundRect(r, radio, radio, p);
                cv.save();
                Path borde = new Path();
                borde.addRoundRect(r, radio, radio, Path.Direction.CW);
                cv.clipPath(borde);
                float w = r.width(), h = r.height();
                Path m = new Path();
                m.moveTo(r.left, r.bottom);
                m.lineTo(r.left + w * 0.30f, r.top + h * 0.55f);
                m.lineTo(r.left + w * 0.46f, r.top + h * 0.72f);
                m.lineTo(r.left + w * 0.66f, r.top + h * 0.48f);
                m.lineTo(r.right, r.bottom);
                m.close();
                p.setColor(0x1FFFFFFF);
                cv.drawPath(m, p);
                if (copo) {
                    float cx = r.right - w * 0.17f, cy = r.top + h * 0.24f, rr = Math.min(w, h) * 0.2f;
                    p.setStyle(Paint.Style.STROKE);
                    p.setStrokeWidth(Ui.dp(c, 5));
                    p.setStrokeCap(Paint.Cap.ROUND);
                    p.setColor(0x26FFFFFF);
                    for (int i = 0; i < 3; i++) {
                        double t = Math.PI * i / 3;
                        float dx = (float) (rr * Math.cos(t)), dy = (float) (rr * Math.sin(t));
                        cv.drawLine(cx - dx, cy - dy, cx + dx, cy + dy, p);
                    }
                }
                cv.restore();
            }

            @Override public void setAlpha(int a) { }
            @Override public void setColorFilter(ColorFilter f) { }
            @Override public int getOpacity() { return PixelFormat.TRANSLUCENT; }
        };
    }
}
