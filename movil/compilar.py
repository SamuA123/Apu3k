"""Compila la APK debug de Sierra Clara sin Gradle: aapt2 → javac → d8 → zipalign → apksigner.

Solo necesita el JDK (17 o más) y el Android SDK (build-tools y platforms). No descarga nada y usa poca memoria.
Uso, desde la raíz del repositorio:
    python movil/compilar.py
    python movil/compilar.py --sdk "%LOCALAPPDATA%/Android/Sdk" --jdk "C:/Program Files/Eclipse Adoptium/jdk-21.0.4.7-hotspot"
Salida: movil/salida/sierra-clara.apk (firmada con la llave debug de ~/.android/debug.keystore; la crea si falta).
"""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

AQUI = Path(__file__).resolve().parent
BUILD, SALIDA = AQUI / "build", AQUI / "salida"
MIN_SDK, TARGET_SDK = "26", "34"


def ultimo(carpeta: Path, prefijo=""):
    xs = sorted((p for p in carpeta.iterdir() if p.is_dir() and p.name.startswith(prefijo)),
                key=lambda p: [int(x) if x.isdigit() else 0 for x in p.name.replace("android-", "").split(".")])
    if not xs:
        sys.exit(f"No hay nada en {carpeta}")
    return xs[-1]


def run(cmd, env):
    print("  $", " ".join(str(c) for c in cmd)[:160])
    subprocess.run([str(c) for c in cmd], check=True, env=env)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sdk", default=os.environ.get("ANDROID_HOME")
                    or os.path.join(os.environ.get("LOCALAPPDATA", ""), "Android", "Sdk"))
    ap.add_argument("--jdk", default=os.environ.get("JAVA_HOME") or r"C:\Program Files\Eclipse Adoptium\jdk-21.0.4.7-hotspot")
    a = ap.parse_args()
    sdk, jdk = Path(a.sdk), Path(a.jdk)
    bt = ultimo(sdk / "build-tools")
    plataforma = sdk / "platforms" / f"android-{TARGET_SDK}"
    if not plataforma.exists():
        plataforma = ultimo(sdk / "platforms", "android-")
    android_jar = plataforma / "android.jar"
    win = os.name == "nt"
    exe = lambda n: bt / (n + (".exe" if win else ""))
    bat = lambda n: bt / (n + (".bat" if win else ""))
    javac, keytool = jdk / "bin" / ("javac.exe" if win else "javac"), jdk / "bin" / ("keytool.exe" if win else "keytool")
    env = {**os.environ, "JAVA_HOME": str(jdk), "ANDROID_HOME": str(sdk),
           "PATH": str(jdk / "bin") + os.pathsep + os.environ.get("PATH", "")}
    print(f"build-tools {bt.name}, {plataforma.name}, JDK {jdk}")

    shutil.rmtree(BUILD, ignore_errors=True)
    for d in ("res", "gen", "clases", "dex"):
        (BUILD / d).mkdir(parents=True)
    SALIDA.mkdir(exist_ok=True)

    print("1/5 Recursos (aapt2)")
    run([exe("aapt2"), "compile", "--dir", AQUI / "res", "-o", BUILD / "res.zip"], env)
    base = BUILD / "base.apk"
    run([exe("aapt2"), "link", "-I", android_jar, "--manifest", AQUI / "AndroidManifest.xml", "-o", base,
         "--java", BUILD / "gen", "--min-sdk-version", MIN_SDK, "--target-sdk-version", TARGET_SDK,
         "--auto-add-overlay", BUILD / "res.zip"], env)

    print("2/5 Java (javac)")
    fuentes = [str(p) for p in (AQUI / "src").rglob("*.java")] + [str(p) for p in (BUILD / "gen").rglob("*.java")]
    run([javac, "-J-Xmx512m", "-encoding", "UTF-8", "-source", "8", "-target", "8", "-Xlint:-options",
         "-bootclasspath", os.pathsep.join([str(android_jar), str(bt / "core-lambda-stubs.jar")]), "-d", BUILD / "clases", *fuentes], env)

    print("3/5 Dex (d8)")
    clases = [str(p) for p in (BUILD / "clases").rglob("*.class")]
    run([bat("d8"), "--release", "--min-api", MIN_SDK, "--lib", android_jar, "--output", BUILD / "dex", *clases], env)

    print("4/5 Empaquetar y alinear")
    sin_alinear = BUILD / "sin_alinear.apk"
    shutil.copy(base, sin_alinear)
    with zipfile.ZipFile(sin_alinear, "a", zipfile.ZIP_DEFLATED) as z:
        z.write(BUILD / "dex" / "classes.dex", "classes.dex")
    alineada = BUILD / "alineada.apk"
    run([exe("zipalign"), "-f", "-p", "4", sin_alinear, alineada], env)

    print("5/5 Firmar (llave debug)")
    ks = Path.home() / ".android" / "debug.keystore"
    if not ks.exists():
        ks.parent.mkdir(exist_ok=True)
        run([keytool, "-genkeypair", "-keystore", ks, "-storepass", "android", "-alias", "androiddebugkey",
             "-keypass", "android", "-keyalg", "RSA", "-keysize", "2048", "-validity", "10000",
             "-dname", "CN=Android Debug,O=Android,C=US"], env)
    apk = SALIDA / "sierra-clara.apk"
    run([bat("apksigner"), "sign", "--ks", ks, "--ks-pass", "pass:android", "--key-pass", "pass:android",
         "--ks-key-alias", "androiddebugkey", "--out", apk, alineada], env)
    run([bat("apksigner"), "verify", apk], env)
    print(f"Listo: {apk} ({apk.stat().st_size / 1024:.0f} KB)")


if __name__ == "__main__":
    main()
