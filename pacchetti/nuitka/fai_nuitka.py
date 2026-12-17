"""Windows: compila tk-pdf con Nuitka in una cartella (compilato/tk-pdf/tk-pdf.exe), base del pacchetto per lo Store.

    python -m pip install nuitka "pyside6-essentials==6.12.*" pymupdf certifi
    python pacchetti/nuitka/fai_nuitka.py
"""
import glob
import importlib.metadata as m
import os
import re
import shutil
import sqlite3
import ssl
import subprocess
import sys

import certifi  # noqa: F401 - se manca una libreria ci si ferma qui
import PySide6

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
FUORI = os.path.join(ROOT, "compilato")
v = re.search(r'VERSION = "(.+)"', open(os.path.join(ROOT, "tkpdf", "__init__.py"), encoding="utf-8").read())[1]
shutil.rmtree(FUORI, ignore_errors=True)
subprocess.run([
    sys.executable, "-m", "nuitka", "--standalone", "--msvc=latest", "--assume-yes-for-downloads",
    "--enable-plugin=pyside6", "--include-package=tkpdf",
    # il modulo generato da MuPDF è enorme: compilarlo non serve e blocca il compilatore
    "--noinclude-custom-mode=pymupdf.mupdf:bytecode",
    "--include-data-dir=assets=assets", "--include-data-dir=licenze=licenze",
    "--windows-console-mode=disable", "--windows-icon-from-ico=assets/tk-pdf.ico",
    "--company-name=TecnikGeek", "--product-name=tk-pdf", "--file-description=tk-pdf",
    "--copyright=Copyright (C) 2026 Pietro De Filippis (TecnikGeek), AGPL-3.0",
    f"--file-version={v}.0", f"--product-version={v}.0",
    "--output-filename=tk-pdf.exe", f"--output-dir={FUORI}", "run.py"], check=True, cwd=ROOT)
d = os.path.join(FUORI, "tk-pdf")
os.rename(os.path.join(FUORI, "run.dist"), d)
shutil.rmtree(os.path.join(FUORI, "run.build"), ignore_errors=True)
for c in ("it", "fr", "es", "ru", "zh_CN"):  # testi delle finestre standard di Qt
    shutil.copy(os.path.join(os.path.dirname(PySide6.__file__), "translations", f"qtbase_{c}.qm"), os.path.join(d, "assets"))

# licenze: testo del runtime Python e versioni esatte, come nel pacchetto ZIP
shutil.copy(os.path.join(sys.base_prefix, "LICENSE.txt"), os.path.join(d, "licenze", "Python-LICENSE.txt"))
with open(os.path.join(d, "licenze", "COMPONENTI.txt"), "a", encoding="utf-8") as f:
    f.write("\nVERSIONI ESATTE IN QUESTO PACCHETTO (Microsoft Store)\n")
    f.write(f"Python {sys.version.split()[0]}\n{ssl.OPENSSL_VERSION}\nSQLite {sqlite3.sqlite_version}\n")
    for n in ("pyside6_essentials", "shiboken6", "pymupdf", "certifi"):
        f.write(f"{n} {m.version(n)}\n")
    f.write(f"Compilato con Nuitka {m.version('nuitka')} (Apache-2.0, https://github.com/Nuitka/Nuitka).\n"
            "Le librerie Qt e PySide6 sono file separati nella cartella del programma.\n")

# Schermi ad alta risoluzione: Nuitka non lo dichiara nell'exe e la certificazione dello Store lo segnala.
exe = os.path.join(d, "tk-pdf.exe")
letto = os.path.join(FUORI, "letto.manifest")
mt = max(glob.glob(r"C:\Program Files (x86)\Windows Kits\10\bin\10.*\x64\mt.exe"),
         key=lambda p: [int(x) for x in p.split("\\")[-3].split(".")])
subprocess.run([mt, "-nologo", f"-inputresource:{exe};#1", "-manifest",
                os.path.join(ROOT, "pacchetti", "nuitka", "schermi.manifest"), f"-outputresource:{exe};#1"], check=True)
subprocess.run([mt, "-nologo", f"-inputresource:{exe};#1", f"-out:{letto}"], check=True)
testo = open(letto, encoding="utf-8-sig").read()
os.remove(letto)
assert "PerMonitorV2" in testo and "supportedOS" in testo, "dichiarazione per gli schermi non riuscita"
print("COMPILATO", v, sum(os.path.getsize(os.path.join(a, f)) for a, _, fs in os.walk(d) for f in fs) // 1048576, "MB")
