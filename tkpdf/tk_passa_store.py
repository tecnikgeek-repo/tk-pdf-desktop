"""Passaggio dalla versione scaricata dal sito a quella del Microsoft Store (solo Windows).

Copia IDENTICA in ogni software TK pubblicato nello Store (originale in Dropbox\\CLAUDE\\tk-software\\librerie).
All'avvio della versione del sito una finestra propone di passare allo Store: il programma lo installa con winget
(niente account, niente Store da aprire), se winget manca o non riesce apre la pagina dello Store e aspetta;
appena il pacchetto c'è apre la versione dello Store (che al primo avvio riprende da sola i dati della versione del
sito) e toglie questa copia con la funzione «disinstalla» del programma, che non deve MAI cancellare i dati.
«Più tardi» rimanda di un giorno: non c'è «non chiedere più», da qui in avanti gli aggiornamenti arrivano dallo Store.

Uso (nel programma, dopo che la finestra principale è aperta):
    from <pacchetto> import tk_passa_store
    tk_passa_store.proponi(finestra, settings, nome="tk-pdf", id_store="9NN83MWKJVG9", app_id="TkPdf",
                           colore="#e11d48", disinstalla=funzione, portatile=False, prima_di_uscire=None)
"""
import html
import os
import shutil
import subprocess
import sys
import time

from PySide6.QtCore import QThread, QTimer, Signal
from PySide6.QtWidgets import QApplication, QDialog, QHBoxLayout, QLabel, QProgressBar, QPushButton, QVBoxLayout

EDITORE = "gw7h2gwdznjpm"   # parte fissa del nome di famiglia dei pacchetti TecnikGeek
RIMANDA = 24 * 3600          # «Più tardi»: la finestra torna dopo un giorno
SENZA_FINESTRA = 0x08000000  # CREATE_NO_WINDOW
CHIAVE = "store/rimanda_fino"


def _powershell(comando, timeout=40):
    try:
        r = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", comando],
                           capture_output=True, text=True, timeout=timeout, creationflags=SENZA_FINESTRA)
        return r.stdout or ""
    except Exception:
        return ""


def nello_store(nome):
    """True se la versione dello Store (pacchetto TecnikGeek.<nome>) è installata per questo utente."""
    return f"TecnikGeek.{nome}_{EDITORE}".lower() in _powershell(
        f"(Get-AppxPackage -Name 'TecnikGeek.{nome}').PackageFamilyName").lower()


def apri_store_app(nome, app_id):
    destinazione = f"shell:AppsFolder\\TecnikGeek.{nome}_{EDITORE}!{app_id}"
    try:
        os.startfile(destinazione)
    except OSError:
        subprocess.Popen(["explorer.exe", destinazione], creationflags=SENZA_FINESTRA, close_fds=True)


def apri_pagina(id_store):
    try:
        os.startfile(f"ms-windows-store://pdp/?productid={id_store}")
    except OSError:
        os.startfile(f"https://apps.microsoft.com/detail/{id_store}")


def _winget():
    trovato = shutil.which("winget")
    if trovato:
        return trovato
    p = os.path.join(os.environ.get("LOCALAPPDATA", ""), "Microsoft", "WindowsApps", "winget.exe")
    return p if os.path.exists(p) else ""


def installa_con_winget(id_store):
    """Installa dallo Store senza finestre. False se winget manca o non ci riesce."""
    w = _winget()
    if not w:
        return False
    try:
        # --force: winget scambia la copia del sito (voce in «App installate» con lo stesso nome) per la versione
        # dello Store e senza --force risponde «già installato» (uscita 43) senza installare niente
        r = subprocess.run([w, "install", "--id", id_store, "--source", "msstore", "--silent", "--force",
                            "--accept-package-agreements", "--accept-source-agreements", "--disable-interactivity"],
                           capture_output=True, timeout=900, creationflags=SENZA_FINESTRA)
        return r.returncode == 0
    except Exception:
        return False


class _Lavoro(QThread):
    finito = Signal(bool)

    def __init__(self, funzione, parent=None):
        super().__init__(parent)
        self.funzione = funzione

    def run(self):
        try:
            self.finito.emit(bool(self.funzione()))
        except Exception:
            self.finito.emit(False)


class FinestraPassaggio(QDialog):
    def __init__(self, finestra, settings, nome, id_store, app_id, colore, disinstalla, portatile, prima_di_uscire):
        super().__init__(finestra)
        self.settings, self.nome, self.id_store, self.app_id = settings, nome, id_store, app_id
        self.disinstalla, self.portatile, self.prima_di_uscire = disinstalla, portatile, prima_di_uscire
        self.lavoro = None
        self.attesa = QTimer(self)
        self.attesa.setInterval(4000)
        self.attesa.timeout.connect(self._controlla)
        self.inizio_attesa = 0.0
        n = html.escape(nome)
        self.setWindowTitle(f"{nome} nel Microsoft Store")
        self.setMinimumWidth(500)
        lay = QVBoxLayout(self)
        lay.setSpacing(12)
        titolo = QLabel(f"<div style='font-size:17px;font-weight:800'>{n} ora è nel Microsoft Store</div>")
        titolo.setWordWrap(True)
        lay.addWidget(titolo)
        resta = ("Questa copia portatile non la tocco: quando hai finito puoi cancellarne la cartella."
                 if portatile else "Questa copia poi la tolgo io.")
        self.testo = QLabel(
            f"Da adesso {n} si aggiorna dal Microsoft Store, come le altre app di Windows: questa copia scaricata "
            f"dal sito non riceverà più aggiornamenti.<br><br>Lo installo io, gratis e senza account. "
            f"Le tue impostazioni e i tuoi dati vengono con te. {resta}")
        self.testo.setWordWrap(True)
        lay.addWidget(self.testo)
        self.barra = QProgressBar()
        self.barra.setTextVisible(False)
        self.barra.setFixedHeight(8)
        self.barra.setRange(0, 0)
        self.barra.setStyleSheet("QProgressBar{background:#e2e8f0;border:0;border-radius:4px;}"
                                 f"QProgressBar::chunk{{background:{colore};border-radius:4px;}}")
        self.barra.hide()
        lay.addWidget(self.barra)
        self.stato = QLabel("")
        self.stato.setWordWrap(True)
        self.stato.setStyleSheet("color:#64748b;")
        lay.addWidget(self.stato)
        riga = QHBoxLayout()
        self.dopo = QPushButton("Più tardi")
        self.vai = QPushButton("Passa allo Store")
        self.vai.setDefault(True)
        self.vai.setStyleSheet(f"QPushButton{{background:{colore};color:#fff;border:0;border-radius:6px;"
                               "padding:8px 18px;font-weight:700;}QPushButton:disabled{background:#94a3b8;}")
        riga.addStretch(1)
        riga.addWidget(self.dopo)
        riga.addWidget(self.vai)
        lay.addLayout(riga)
        self.dopo.clicked.connect(self._dopo)
        self.vai.clicked.connect(self._vai)

    def _dopo(self):
        self.settings.setValue(CHIAVE, time.time() + RIMANDA)
        self.attesa.stop()
        self.reject()

    def _occupato(self, testo):
        self.vai.setEnabled(False)
        self.barra.show()
        self.stato.setText(testo)

    def _vai(self):
        if self.prima_di_uscire and not self.prima_di_uscire():
            return
        self._occupato(f"Controllo se {self.nome} dello Store c'è già…")
        self._avvia(lambda: nello_store(self.nome), self._dopo_controllo)

    def _avvia(self, funzione, poi):
        self.lavoro = _Lavoro(funzione, self)
        self.lavoro.finito.connect(poi)
        self.lavoro.start()

    def _dopo_controllo(self, c_e):
        if c_e:
            self._fatto()
            return
        self._occupato(f"Installo {self.nome} dal Microsoft Store… di solito ci vuole meno di un minuto.")
        self._avvia(lambda: installa_con_winget(self.id_store) and nello_store(self.nome), self._dopo_winget)

    def _dopo_winget(self, riuscito):
        if riuscito:
            self._fatto()
            return
        apri_pagina(self.id_store)
        self.stato.setText(f"Si è aperta la pagina di {self.nome} nel Microsoft Store: premi «Installa» (o «Ottieni»). "
                           "Appena ha finito continuo da solo.")
        self.inizio_attesa = time.time()
        self.attesa.start()

    def _controlla(self):
        if self.lavoro is not None and self.lavoro.isRunning():
            return
        if time.time() - self.inizio_attesa > 20 * 60:
            self.attesa.stop()
            self.barra.hide()
            self.vai.setEnabled(True)
            self.vai.setText("Riprova")
            self.stato.setText("Non vedo ancora la versione dello Store. Quando l'hai installata premi «Riprova».")
            return
        self._avvia(lambda: nello_store(self.nome), lambda c_e: c_e and self._fatto())

    def _fatto(self):
        self.attesa.stop()
        self.dopo.setEnabled(False)
        self.stato.setText(f"Fatto: apro {self.nome} dello Store." + ("" if self.portatile else
                           " Questa copia si chiude e si toglie da sola."))
        QTimer.singleShot(2500, self._chiudi)

    def _chiudi(self):
        apri_store_app(self.nome, self.app_id)
        if not self.portatile and self.disinstalla:
            try:
                self.disinstalla()
            except Exception:
                pass
        self.accept()
        app = QApplication.instance()
        QTimer.singleShot(300, app.quit)


def da_proporre(settings):
    if sys.platform != "win32":
        return False
    try:
        return float(settings.value(CHIAVE, 0) or 0) <= time.time()
    except (TypeError, ValueError):
        return True


def proponi(finestra, settings, nome, id_store, app_id, colore, disinstalla, portatile=False, prima_di_uscire=None,
            ritardo=2500):
    """Mostra la finestra qualche secondo dopo l'avvio (solo Windows, solo se «Più tardi» è scaduto)."""
    if not da_proporre(settings):
        return

    def mostra():
        if QApplication.activeModalWidget() is not None:  # un'altra finestra aperta: riprovo fra poco
            QTimer.singleShot(5000, mostra)
            return
        FinestraPassaggio(finestra, settings, nome, id_store, app_id, colore, disinstalla, portatile,
                          prima_di_uscire).exec()

    QTimer.singleShot(ritardo, mostra)
