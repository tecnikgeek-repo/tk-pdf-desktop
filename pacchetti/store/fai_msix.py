"""Dal programma compilato (pacchetti/nuitka/fai_nuitka.py) prepara il pacchetto MSIX per il Microsoft Store.

    python pacchetti/store/fai_msix.py [versione a tre numeri]

Nome ed editore definitivi li assegna il Partner Center: si passano con STORE_NOME, STORE_EDITORE, STORE_EDITORE_VISIBILE
e STORE_TITOLO. Senza, esce un pacchetto di prova che lo Store non accetta. Il file non è firmato: per lo Store va bene così.
"""
import glob, os, re, shutil, subprocess, sys
from xml.sax.saxutils import escape
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication, QImage, QPainter

QUI = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(QUI, "..", ".."))
M = os.path.join(ROOT, "msix"); DIST = os.path.join(ROOT, "dist"); RIS = os.path.join(ROOT, "msix-risorse")
v = sys.argv[1] if len(sys.argv) > 1 else re.search(r'VERSION = "(.+)"', open(os.path.join(ROOT, "tkpdf", "__init__.py"), encoding="utf-8").read())[1]
assert re.fullmatch(r"[1-9]\d*\.\d+\.\d+", v), v
valori = {"NOME": os.environ.get("STORE_NOME") or "TecnikGeek.tk-pdf.Prova", "EDITORE": os.environ.get("STORE_EDITORE") or "CN=tk-pdf Prova",
          "EDITORE_VISIBILE": os.environ.get("STORE_EDITORE_VISIBILE") or "TecnikGeek", "TITOLO": os.environ.get("STORE_TITOLO") or "tk-pdf (prova)",
          "VERSIONE": v + ".0"}  # lo Store vuole il quarto numero a zero


def sdk(nome):
    t = glob.glob(rf"C:\Program Files (x86)\Windows Kits\10\bin\10.*\x64\{nome}")
    if not t:
        sys.exit(f"Manca {nome}: serve il Windows SDK.")
    return max(t, key=lambda p: [int(x) for x in p.split("\\")[-3].split(".")])


for d in (M, RIS):
    shutil.rmtree(d, ignore_errors=True)
shutil.copytree(os.path.join(ROOT, "compilato", "tk-pdf"), M)

app = QGuiApplication([])
sys.path.insert(0, ROOT)
from tkpdf.icon import render_icon  # noqa: E402

logo = render_icon(512)


def disegna(nome, l, a, lato):
    x = logo
    while x.width() > lato * 2:
        x = x.scaled(x.width() // 2, x.height() // 2, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
    x = x.scaled(lato, lato, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
    t = QImage(l, a, QImage.Format_ARGB32); t.fill(Qt.transparent)
    p = QPainter(t); p.drawImage((l - lato) // 2, (a - lato) // 2, x); p.end()
    os.makedirs(os.path.join(RIS, "Store"), exist_ok=True)
    assert t.save(os.path.join(RIS, "Store", nome))


for s in (100, 125, 150, 200, 400):
    k = lambda n: round(n * s / 100)
    disegna(f"StoreLogo.scale-{s}.png", k(50), k(50), k(50))
    disegna(f"Square44x44Logo.scale-{s}.png", k(44), k(44), k(44))
    disegna(f"Square150x150Logo.scale-{s}.png", k(150), k(150), k(100))
    disegna(f"Wide310x150Logo.scale-{s}.png", k(310), k(150), k(100))
for n in (16, 20, 24, 30, 32, 36, 40, 44, 48, 60, 64, 72, 80, 96, 256):  # barra delle applicazioni: senza riquadro dietro
    for q in ("", "_altform-unplated", "_altform-lightunplated"):
        disegna(f"Square44x44Logo.targetsize-{n}{q}.png", n, n, n)

# descrizione e nome dei file .pdf nella lingua di Windows: dalle traduzioni del programma
from tkpdf.lingua import in_lingua  # noqa: E402

TESTI = {"Descrizione": "Lettore ed editor PDF: leggi, annota, firma e modifica i PDF.", "TipoFile": "Documento PDF"}
for tag in ("en-US", "fr-FR", "es-ES", "ru-RU", "zh-CN", "it-IT"):
    os.makedirs(os.path.join(RIS, "Strings", tag))
    with open(os.path.join(RIS, "Strings", tag, "Resources.resw"), "w", encoding="utf-8") as fh:
        fh.write('<?xml version="1.0" encoding="utf-8"?>\n<root>\n'
                 '<resheader name="resmimetype"><value>text/microsoft-resx</value></resheader>\n'
                 '<resheader name="version"><value>2.0</value></resheader>\n'
                 + "".join(f'<data name="{k}" xml:space="preserve"><value>{escape(in_lingua(x, tag[:2]))}</value></data>\n'
                           for k, x in TESTI.items()) + "</root>\n")

testo = open(os.path.join(QUI, "AppxManifest.xml"), encoding="utf-8").read()
for c, x in valori.items():
    testo = testo.replace(f"@{c}@", escape(x, {'"': "&quot;"}))
open(os.path.join(RIS, "AppxManifest.xml"), "w", encoding="utf-8").write(testo)
cf = os.path.join(ROOT, "msix-priconfig.xml")
subprocess.run([sdk("makepri.exe"), "createconfig", "/cf", cf, "/dq", "en-US", "/pv", "10.0.0", "/o"], check=True)
c = open(cf, encoding="utf-8-sig").read()
open(cf, "w", encoding="utf-8").write(re.sub(r"<packaging>.*?</packaging>", "", c, flags=re.S))  # un solo resources.pri, niente pezzi separati
subprocess.run([sdk("makepri.exe"), "new", "/pr", RIS, "/cf", cf, "/mn", os.path.join(RIS, "AppxManifest.xml"), "/of", os.path.join(M, "resources.pri"), "/o"], check=True)
shutil.copytree(os.path.join(RIS, "Store"), os.path.join(M, "Store")); shutil.copy(os.path.join(RIS, "AppxManifest.xml"), M)
fuori = os.path.join(DIST, f"tk-pdf-store-{v}.msix"); os.makedirs(DIST, exist_ok=True)
subprocess.run([sdk("makeappx.exe"), "pack", "/d", M, "/p", fuori, "/o"], check=True, stdout=subprocess.DEVNULL)
print("PACCHETTO", fuori, os.path.getsize(fuori) // 1048576, "MB")
