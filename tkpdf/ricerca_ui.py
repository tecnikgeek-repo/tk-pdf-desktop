"""Finestra «Cerca nei file»: trova i PDF per nome e per parole scritte dentro, anche nelle scansioni."""
# Copyright (C) 2026 Pietro De Filippis (TecnikGeek) — AGPL-3.0-or-later, vedi COPYING
import html
import os
import time

from PySide6.QtCore import QSize, Qt, QTimer
from PySide6.QtWidgets import (
    QDialog, QFileDialog, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem, QProgressBar, QPushButton,
    QVBoxLayout,
)

from tkpdf import ricerca
from tkpdf.lingua import T


class CercaFileDialog(QDialog):
    def __init__(self, parent, settings, recenti, indice=None):
        super().__init__(parent)
        self.setWindowTitle(T("Cerca nei file"))
        self.resize(760, 580)
        self.settings = settings
        self.recenti = recenti
        self.indice = indice or ricerca.Indice()
        self.scelto = None
        self.file = []
        self.testi = {}
        self._passi = None
        self._chiusa = False
        docs = os.path.join(os.path.expanduser("~"), "Documents")
        self.cartella = settings.value("ricerca/cartella", "") or (docs if os.path.isdir(docs) else os.path.expanduser("~"))

        v = QVBoxLayout(self)
        v.setContentsMargins(20, 18, 20, 18)
        v.setSpacing(10)
        self.campo = QLineEdit()
        self.campo.setPlaceholderText(T("Nome del file o parole scritte dentro"))
        self.campo.setMinimumHeight(38)
        self.campo.setClearButtonEnabled(True)
        v.addWidget(self.campo)
        riga = QHBoxLayout()
        self.dove = QLabel()
        self.dove.setStyleSheet("color:#64748b;")
        riga.addWidget(self.dove, 1)
        cambia = QPushButton(T("Cambia cartella…"))
        cambia.setAutoDefault(False)
        cambia.clicked.connect(self._cambia)
        riga.addWidget(cambia)
        v.addLayout(riga)
        self.barra = QProgressBar()
        self.barra.setTextVisible(False)
        self.barra.setMaximumHeight(8)
        v.addWidget(self.barra)
        self.stato = QLabel()
        self.stato.setStyleSheet("color:#64748b;")
        self.stato.setWordWrap(True)
        v.addWidget(self.stato)
        self.lista = QListWidget()
        self.lista.setObjectName("tkRecent")
        self.lista.setCursor(Qt.CursorShape.PointingHandCursor)
        self.lista.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.lista.setVerticalScrollMode(QListWidget.ScrollMode.ScrollPerPixel)
        self.lista.itemClicked.connect(self._apri)
        self.lista.itemActivated.connect(self._apri)
        v.addWidget(self.lista, 1)

        self._attesa = QTimer(self)
        self._attesa.setSingleShot(True)
        self._attesa.timeout.connect(self.cerca)
        self.campo.textChanged.connect(lambda: self._attesa.start(250))
        self.campo.returnPressed.connect(self.cerca)
        self._lavoro = QTimer(self)
        self._lavoro.timeout.connect(self._avanza)
        self._avvia()

    # ------------------------------------------------------------ lettura
    def _avvia(self):
        self.dove.setText(T("Nei file recenti e in: {0}", self.cartella))
        self.dove.setToolTip(self.cartella)
        self.file, self.testi = [], {}
        self._passi = self._leggi_tutto()
        self.barra.setRange(0, 0)
        self.barra.show()
        self._lavoro.start(15)
        self._mostra()

    def _leggi_tutto(self):
        self._fatti = 0
        for p in ricerca.elenco_pdf([self.cartella], self.recenti):
            if p:
                self.file.append(p)
            yield
        da_leggere = []
        for p in self.file:
            noto = self.indice.noto(p)
            if noto is None:
                da_leggere.append(p)
            else:
                self.testi[p] = noto
        self._fatti = len(self.file) - len(da_leggere)
        self.barra.setRange(0, max(1, len(self.file)))
        self._mostra()
        for n, p in enumerate(da_leggere):
            yield from self.indice.leggi(p, lambda: self._chiusa)
            voce = self.indice.voci.get(p)
            if voce:
                self.testi[p] = voce["pagine"]
            self._fatti += 1
            if n % 25 == 24:
                self.indice.salva()
            self._mostra()

    def _avanza(self):
        fine = time.monotonic() + 0.03
        try:
            while time.monotonic() < fine:
                next(self._passi)
                if self.barra.maximum() and self._fatti < len(self.file):
                    break
        except StopIteration:
            self._lavoro.stop()
            self.barra.hide()
            self.indice.salva()
            self._passi = None
            self._mostra()

    def _cambia(self):
        c = QFileDialog.getExistingDirectory(self, T("In quale cartella vuoi cercare?"), self.cartella)
        if c:
            self._ferma()
            self.cartella = os.path.normpath(c)
            self.settings.setValue("ricerca/cartella", self.cartella)
            self._chiusa = False
            self._avvia()

    def _ferma(self):
        self._lavoro.stop()
        if self._passi is not None:
            self._passi.close()
            self._passi = None
        self._chiusa = True
        self.indice.salva()

    def done(self, r):
        self._ferma()
        super().done(r)

    # ------------------------------------------------------------ risultati
    def cerca(self):
        self._attesa.stop()
        self._mostra()

    def _mostra(self):
        testo = self.campo.text().strip()
        trovati = [t for t in (ricerca.cerca_nel_documento(p, self.testi.get(p, []), testo) for p in self.file) if t]
        trovati.sort(key=lambda t: not t["nel_nome"])
        chiavi = [(t["path"], t["pagina"], t["frase"], testo) for t in trovati]
        if chiavi != getattr(self, "_chiavi", None):  # si ridisegna solo se cambia qualcosa
            self._chiavi = chiavi
            scorri = self.lista.verticalScrollBar().value()
            self.lista.clear()
            for t in trovati:
                self._aggiungi(t, testo)
            self.lista.verticalScrollBar().setValue(scorri)
        if self._passi is not None:
            if self.barra.maximum():
                self.barra.setValue(self._fatti)
                lettura = T("Leggo i documenti: {0} di {1}", self._fatti, len(self.file))
            else:
                lettura = T("Cerco i file PDF…")
        else:
            lettura = T("{0} PDF letti", len(self.file))
        if not testo:
            esito = T("scrivi una parola da cercare, anche quelle dentro le scansioni")
        elif trovati:
            esito = T("1 trovato") if len(trovati) == 1 else T("{0} trovati", len(trovati))
        else:
            esito = T("ancora niente") if self._passi is not None else T("nessun documento con «{0}»", testo)
        self.stato.setText(f"{lettura} · {esito}")

    def _aggiungi(self, t, testo):
        dove = T("Trovato nel nome del file") if t["pagina"] is None else T("Pagina {0}", t['pagina'] + 1)
        righe = [f"<b style='font-size:14px'>{self._risalto(os.path.basename(t['path']), testo)}</b>",
                 f"<span style='color:#64748b'>{dove} · {html.escape(os.path.dirname(t['path']))}</span>"]
        if t["frase"]:
            righe.append(self._risalto(t["frase"], t["evidenza"]))
        et = QLabel("<br>".join(righe))
        et.setTextFormat(Qt.TextFormat.RichText)
        et.setWordWrap(True)
        et.setContentsMargins(10, 8, 10, 8)
        et.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        it = QListWidgetItem()
        it.setData(Qt.ItemDataRole.UserRole, (t["path"], -1 if t["pagina"] is None else t["pagina"], t["evidenza"]))
        it.setToolTip(t["path"])
        self.lista.addItem(it)
        self.lista.setItemWidget(it, et)
        self._altezza(it, et)

    def _altezza(self, it, et):
        et.ensurePolished()
        # 60 = margini e bordi della riga, con un po' di agio: la frase non si taglia mai
        largo = max(300, self.lista.viewport().width() - 60)
        it.setSizeHint(QSize(200, et.heightForWidth(largo) + 24))

    def resizeEvent(self, e):
        super().resizeEvent(e)
        for n in range(self.lista.count()):
            it = self.lista.item(n)
            if self.lista.itemWidget(it):
                self._altezza(it, self.lista.itemWidget(it))

    @staticmethod
    def _risalto(testo, cercato):
        s = ricerca.schema(cercato)
        m = s.search(testo) if s else None
        if not m:
            return html.escape(testo)
        return (html.escape(testo[:m.start()]) + "<span style='background:#fde68a'>" + html.escape(m.group(0)) +
                "</span>" + html.escape(testo[m.end():]))

    def _apri(self, it):
        if self.scelto is None:  # clic e Invio arrivano insieme
            self.scelto = tuple(it.data(Qt.ItemDataRole.UserRole))
            self.accept()
