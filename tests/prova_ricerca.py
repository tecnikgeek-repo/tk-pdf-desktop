"""Prova della ricerca: scansione cercabile, pagine ruotate, finestra «Cerca nei file». Usa l'OCR vero del sistema."""
import os
import sys
import tempfile
import time

os.environ["QT_QPA_PLATFORM"] = os.environ.get("QT_QPA_PLATFORM", "offscreen")
if sys.platform == "win32":
    os.environ["QT_QPA_FONTDIR"] = r"C:\Windows\Fonts"
TMP = tempfile.mkdtemp()
os.environ["TKPDF_DATI"] = os.path.join(TMP, "dati")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import pymupdf as fitz
from PySide6.QtCore import QSettings
from PySide6.QtGui import QImage
from PySide6.QtWidgets import QApplication

from tkpdf import mainwindow as MW, ocr, ricerca, scan
from tkpdf.ricerca_ui import CercaFileDialog
from tkpdf.style import QSS

app = QApplication(sys.argv)
app.setStyle("Fusion")
app.setStyleSheet(QSS)

assert ricerca.schema("perche").search("PERCHÉ") and ricerca.schema("mario rossi").search("Mario\n Rossi")
d = ricerca.cerca_nel_documento("/a/Bolletta.pdf", ["uno", "Mario Rossi paga"], "rossi bolletta")
assert d["pagina"] == 1
assert ricerca.cerca_nel_documento("/a/x.pdf", ["uno"], "uno due") is None

foto = os.path.join(ROOT, "tests", "ocr.png")
img = QImage(foto)
parole = [w for riga in ocr.recognize([img])[0] for w, _ in riga]
print("parole lette:", parole[:12])
parola = max((w for w in parole if w.isalpha()), key=len)
pg = dict(image=img, corners=scan.full_corners(), filter="original")
doc = fitz.open(stream=scan.build_pdf([pg]), filetype="pdf")
hit = doc[0].search_for(parola)
assert hit, "la scansione deve contenere le parole"
print("trovata:", parola, hit[0])

# vecchia scansione senza testo, dritta e ruotata: stesso punto della pagina che si vede
for rot in (0, 90, 180, 270):
    v = fitz.open()
    p = v.new_page(width=595, height=842) if rot in (0, 180) else v.new_page(width=842, height=595)
    p.insert_image(p.rect, filename=foto, rotate=rot, keep_proportion=True)
    p.set_rotation(rot)
    assert ricerca.pagina_senza_testo(p)
    i = ricerca.immagine_pagina(p)
    prima = p.get_pixmap().samples
    righe = ocr.recognize([i])[0]
    ricerca.scrivi_strato(p, righe, i.width(), i.height())
    assert p.get_pixmap().samples == prima, "il testo nascosto non si deve vedere"
    r = next((r for riga in righe for w, r in riga if w == parola), None)
    trovata = p.search_for(parola)
    print("rot", rot, "parola", bool(r), trovata[:1])
    assert r is not None or rot == 180
    if r is not None:
        assert trovata
        c = fitz.Rect(trovata[0]) * p.rotation_matrix
        k = p.rect.width / i.width()
        assert abs((c.x0 + c.x1) / 2 - r.center().x() * k) < 12 and abs((c.y0 + c.y1) / 2 - r.center().y() * k) < 12
        if rot == 0:
            v.save(os.path.join(TMP, "Scansione vecchia.pdf"))
v2 = fitz.open()
p = v2.new_page()
p.insert_image(p.rect, filename=foto)
v2.save(os.path.join(TMP, "Solo foto.pdf"))
open(os.path.join(TMP, parola + " rovinato.pdf"), "wb").write(b"non sono un pdf")

imp = QSettings(os.path.join(TMP, "prova.ini"), QSettings.Format.IniFormat)
imp.setValue("ricerca/cartella", TMP)
dlg = CercaFileDialog(None, imp, [])
dlg.show()
dlg.campo.setText(parola.lower())
fine = time.time() + 90
while dlg._passi is not None and time.time() < fine:
    app.processEvents()
    time.sleep(0.005)
dlg.cerca()
app.processEvents()
trovati = [dlg.lista.item(n).data(0x100) for n in range(dlg.lista.count())]
print(dlg.stato.text(), trovati)
assert len(trovati) == 3 and trovati[0][1] == -1
if len(sys.argv) > 1:
    dlg.grab().save(sys.argv[1])
indice = dlg.indice
dlg.reject()
assert ricerca.Indice().noto(os.path.join(TMP, "Solo foto.pdf")), "l'elenco resta salvato"

w = MW.MainWindow()
w.settings = imp
w.resize(1300, 850)
w.show()
if len(sys.argv) > 2:
    w.grab().save(sys.argv[2])
w.open_path(os.path.join(TMP, "Solo foto.pdf"))
w.show_search()
assert w.search_ocr.isVisibleTo(w)
w.search_edit.setText(parola)
w.make_searchable()
assert w.view.search_hits and not w.search_ocr.isVisibleTo(w) and w.pdf.dirty
# aperta da «Cerca nei file»: la parola si evidenzia anche se nella foto non c'è testo, e il file non cambia
w._undo()
w.hide_search()
w.show_search()
w.search_edit.setText(parola)
w._search_timer.stop()
w._run_search()
assert not w.view.search_hits
w._highlight_photo(0, parola)
print("evidenziata:", w.view.search_hits, w.search_count.text())
assert len(w.view.search_hits[0]) == 1 and w.search_count.text() == "1 di 1" and not w.pdf.dirty
w.make_searchable()
w.view.set_tool(MW.Tool.EDIT_TEXT)
assert not w.view.text_lines(0), "le parole nascoste non si modificano"
w._undo()
assert not w.pdf.dirty
w.pdf.close()
print("TUTTO OK")
