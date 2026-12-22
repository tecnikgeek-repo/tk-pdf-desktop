"""Collaudo della versione Store dentro il suo pacchetto: run.py --prova-store <prima|dopo> <cartella>.

Nella cartella servono prova.pdf e ocr.png; scrive <fase>.json. Lo usa .github/workflows/store-prova.yml."""
import json
import os
import sys
import traceback


def run(fase, cartella):
    from PySide6.QtCore import QSettings
    from PySide6.QtGui import QImage
    from PySide6.QtPrintSupport import QPrinterInfo
    import pymupdf
    from tkpdf import VERSION, ocr, store
    from tkpdf.app import runtime_check
    from tkpdf.document import PdfDocument
    from tkpdf.updater import _ssl_context
    from tkpdf.util import app_data_dir, signatures_dir
    esito = {"fase": fase, "versione": VERSION}

    def prova(nome, f):
        try:
            esito[nome] = f()
        except Exception:
            esito[nome] = "ERRORE " + traceback.format_exc()[-700:]

    prova("da_store", store.da_store)
    prova("id_app", store.id_app)
    prova("eseguibile", store.eseguibile)
    prova("runtime", runtime_check)
    prova("certificati", lambda: len(_ssl_context().get_ca_certs()) > 50)
    prova("stampanti", lambda: len(QPrinterInfo.availablePrinterNames()))
    s = QSettings("TecnikGeek", "tk-pdf")
    # dati di chi usava già la versione scaricata dal sito: li scrive il workflow prima di installare
    prova("firma_della_versione_zip", lambda: os.path.isfile(os.path.join(signatures_dir(), "prova-zip.png")))
    prova("impostazione_della_versione_zip", lambda: s.value("prova/zip", "") == "si")
    segno = os.path.join(app_data_dir(), "prova-store.txt")
    if fase == "prima":
        def scrivi():
            with open(segno, "w", encoding="utf-8") as fh:
                fh.write("àèìòù")
            s.setValue("prova/store", "si")
            s.sync()
            return os.path.isfile(segno)
        prova("scrive_dati", scrivi)
    else:
        prova("dati_conservati", lambda: open(segno, encoding="utf-8").read() == "àèìòù"
              and s.value("prova/store", "") == "si")

    def salva():
        """Modifica un PDF dell'utente, lo salva al suo posto e lo rilegge."""
        p = os.path.join(cartella, "prova.pdf")
        doc = PdfDocument()
        doc.open_file(p)
        doc.doc[0].insert_text((72, 60), f"Salvato da Store {fase}")
        doc.save(p)
        doc.close()
        with pymupdf.open(p) as d:
            return f"Salvato da Store {fase}" in d[0].get_text()
    prova("salva_pdf", salva)

    def icona():
        """Icona sul Desktop: l'identità c'è, il collegamento si crea (poi si cancella)."""
        from tkpdf import tk_icona_store
        if not tk_icona_store.id_app():
            return False
        percorso = tk_icona_store.crea("tk-pdf-prova", "prova")
        ok = os.path.isfile(percorso)
        if ok:
            os.remove(percorso)
        return ok
    prova("icona_desktop", icona)

    def leggi():
        righe = ocr.recognize([QImage(os.path.join(cartella, "ocr.png"))])[0]
        esito["ocr_testo"] = " ".join(t for r in righe for t, _ in r)[:200]
        return "OCR" in esito["ocr_testo"]
    prova("ocr", leggi)
    with open(os.path.join(cartella, fase + ".json"), "w", encoding="utf-8") as fh:
        json.dump(esito, fh, ensure_ascii=False, indent=1)
    sys.exit(0)
