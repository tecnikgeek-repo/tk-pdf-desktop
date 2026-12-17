"""Modificare più volte la stessa riga, anche dopo aver salvato e riaperto, non deve dare quadratini.

Uso: python tests/prova_font_ripetuto.py [immagine.png]"""
import os, sys, tempfile
os.environ["QT_QPA_PLATFORM"] = "offscreen"
if sys.platform == "win32":
    os.environ["QT_QPA_FONTDIR"] = r"C:\Windows\Fonts"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import pymupdf as fitz
from PySide6.QtCore import QPointF
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QApplication
from tkpdf import mainwindow as MW, viewer as V

app = QApplication(sys.argv)
V.webfonts.ask_consent = lambda parent=None: False


class Finta:
    testo, famiglia = "", "original"
    def __init__(self, *a, **k): self.k = k
    def exec(self): return True
    def values(self):
        return dict(text=Finta.testo, family=Finta.famiglia, fallback_family=self.k.get("family", "serif"),
                    size=self.k.get("size", 12), bold=False, italic=False, color=QColor("#000000"))


V.TextDialog = Finta
percorso = os.path.join(tempfile.mkdtemp(), "data.pdf")
d = fitz.open(); d.new_page().insert_text((72, 100), "Napoli, 01/01/2020 ", fontname="tiro", fontsize=12)
d.save(percorso); d.close()
win = MW.MainWindow(); win.show(); app.processEvents()
win.open_path(percorso); app.processEvents()
v, pdf = win.view, win.view.pdf


def riga(inizio):
    for l in v.text_lines(0):
        if l["text"].replace("\xa0", " ").startswith(inizio):
            return l
    raise SystemExit(f"ERRORE: riga «{inizio}» non trovata: {pdf.doc[0].get_text()!r}")


def controlla(atteso):
    t = pdf.doc[0].get_text().replace("\xa0", " ")
    if atteso not in t or "\x00" in t or "\ufffd" in t:
        raise SystemExit(f"ERRORE: atteso «{atteso}», nella pagina c'è {t!r}")
    print("ok:", atteso)


for passo, data in enumerate(("20/11/2026", "17/12/2026", "18/12/2026", "03/04/2027", "25/06/2028")):
    Finta.testo = f"Napoli, {data} "
    v.edit_line(0, riga("Napoli")); controlla(f"Napoli, {data}")
    if passo != 2:              # una volta due modifiche di fila senza salvare
        pdf.save(percorso)
    if passo % 2 == 0 and passo != 2:   # con e senza riapertura del file
        win.open_path(percorso); app.processEvents(); pdf = v.pdf
        controlla(f"Napoli, {data}")
v.move_line(0, riga("Napoli"), QPointF(0, 40)); controlla("Napoli, 25/06/2028")
pdf.save(percorso)
Finta.testo, Finta.famiglia = "Quota € 30,00 àèìòù", "serif"
v._add_text(0, QPointF(72, 250)); controlla("Quota € 30,00 àèìòù")
controlla("Napoli, 25/06/2028")
if len(sys.argv) > 1:
    pdf.doc[0].get_pixmap(dpi=110, clip=fitz.Rect(50, 80, 400, 300)).save(sys.argv[1])
pdf._clean_len = len(pdf._undo)
print("TUTTO OK")
