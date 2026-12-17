"""Interfaccia degli aggiornamenti: controllo in background e finestra di aggiornamento."""
from tkpdf.errori import motivo_errore
import html
import os
import time

from PySide6.QtCore import QThread, QTimer, Qt, Signal
from PySide6.QtWidgets import (
    QApplication, QDialog, QHBoxLayout, QLabel, QMessageBox, QProgressBar, QPushButton, QVBoxLayout,
)

from tkpdf import APP_TITLE, VERSION
from tkpdf.updater import (
    CHECK_INTERVAL, MANIFEST_URL, apply_update, asset_for, download, download_dir, fetch_manifest,
    install_kind, is_newer,
)
from tkpdf.store import da_store
from tkpdf.util import human_size
from tkpdf.lingua import T


class CheckThread(QThread):
    checked = Signal(object, str)

    def __init__(self, url=MANIFEST_URL, parent=None):
        super().__init__(parent)
        self.url = url

    def run(self):
        try:
            self.checked.emit(fetch_manifest(self.url), "")
        except Exception as exc:
            self.checked.emit(None, motivo_errore(exc))


# barra di avanzamento ben visibile: binario grigio chiaro, riempimento nel colore di tk-pdf
BAR_CSS = ("QProgressBar { background:#e2e8f0; border:0; border-radius:4px; }"
           "QProgressBar::chunk { background:#e11d48; border-radius:4px; }")


class DownloadThread(QThread):
    progress = Signal(float, float)
    ok = Signal(str)
    failed = Signal(str)

    def __init__(self, url, dest, sha256, parent=None):
        super().__init__(parent)
        self.url, self.dest, self.sha256 = url, dest, sha256
        self._cancel = False

    def cancel(self):
        self._cancel = True

    def run(self):
        try:
            download(self.url, self.dest, self.sha256, lambda d, t: self.progress.emit(float(d), float(t)),
                     lambda: self._cancel)
            self.ok.emit(self.dest)
        except InterruptedError:
            self.failed.emit("")
        except Exception as exc:
            self.failed.emit(motivo_errore(exc))


class UpdateDialog(QDialog):
    def __init__(self, window, manifest):
        super().__init__(window)
        self.window = window
        self.manifest = manifest
        self.asset = asset_for(manifest)
        self.thread = None
        new = manifest["version"]
        self.setWindowTitle(T("Aggiornamento disponibile"))
        self.setMinimumWidth(460)

        lay = QVBoxLayout(self)
        lay.setSpacing(10)
        title = QLabel("<div style='font-size:17px;font-weight:800'>"
                       + T("È disponibile tk-pdf {0}", html.escape(new)) + "</div>"
                       "<div style='color:#64748b'>" + T("Stai usando la versione {0}", VERSION)
                       + (T(" · pubblicata il {0}", html.escape(manifest['date'])) if manifest.get("date") else "")
                       + "</div>")
        lay.addWidget(title)

        notes = manifest.get("notes") or []
        if notes:
            items = "".join(f"<li>{html.escape(str(n))}</li>" for n in notes)
            box = QLabel("<b>" + T("Novità") + f"</b><ul style='margin-left:-18px'>{items}</ul>")
            box.setWordWrap(True)
            box.setStyleSheet("background:#f8fafc; border:1px solid #e2e8f0; border-radius:8px; padding:10px;")
            lay.addWidget(box)

        self.bar = QProgressBar()
        self.bar.setTextVisible(False)
        self.bar.setFixedHeight(8)
        self.bar.setStyleSheet(BAR_CSS)
        self.bar.hide()
        lay.addWidget(self.bar)
        self.status = QLabel("")
        self.status.setStyleSheet("color:#64748b;")
        lay.addWidget(self.status)

        row = QHBoxLayout()
        self.skip_btn = QPushButton(T("Salta questa versione"))
        self.later_btn = QPushButton(T("Più tardi"))
        self.update_btn = QPushButton(T("Aggiorna ora"))
        self.update_btn.setObjectName("accent")
        self.update_btn.setDefault(True)
        row.addWidget(self.skip_btn)
        row.addStretch(1)
        row.addWidget(self.later_btn)
        row.addWidget(self.update_btn)
        lay.addLayout(row)

        self.skip_btn.clicked.connect(self._skip)
        self.later_btn.clicked.connect(self._later)
        self.update_btn.clicked.connect(self._start)
        if self.asset is None:
            self.update_btn.setEnabled(False)
            self.status.setText(T("Questa versione non è ancora disponibile per il tuo sistema."))

    def _skip(self):
        self.window.settings.setValue("update/skip_version", self.manifest["version"])
        self.reject()

    def _later(self):
        if self.thread is not None:
            self.thread.cancel()
            self.thread.wait(3000)
        self.reject()

    def _start(self):
        if install_kind() is None:
            QMessageBox.information(self, APP_TITLE,
                                    "Stai usando la versione di sviluppo di tk-pdf: l'aggiornamento automatico "
                                    "funziona solo con la versione installata.\n\nUsa l'installer nella cartella "
                                    "Dropbox «tk-pdf/installer».")
            return
        if not self.window.maybe_save():
            return
        self.update_btn.setEnabled(False)
        self.skip_btn.setEnabled(False)
        self.later_btn.setText(T("Annulla"))
        self.bar.show()
        self.bar.setRange(0, 0)
        self.status.setText(T("Download in corso…"))
        name = os.path.basename(self.asset["url"].split("?")[0])
        dest = os.path.join(download_dir(), name)
        self.thread = DownloadThread(self.asset["url"], dest, self.asset.get("sha256"), self)
        self.thread.progress.connect(self._progress)
        self.thread.ok.connect(self._downloaded)
        self.thread.failed.connect(self._failed)
        self.thread.start()

    def _progress(self, done, total):
        if total > 0:
            self.bar.setRange(0, 1000)
            self.bar.setValue(int(done * 1000 / total))
            self.status.setText(T("Download in corso… {0} di {1}", human_size(done), human_size(total)))
        else:
            self.status.setText(T("Download in corso… {0}", human_size(done)))

    def _downloaded(self, path):
        self.status.setText(T("Installazione dell'aggiornamento…"))
        self.later_btn.setEnabled(False)
        try:
            apply_update(path, new_version=self.manifest["version"])
        except Exception as exc:
            self._failed(motivo_errore(exc))
            return
        self.window.closing_for_update = True
        QTimer.singleShot(300, QApplication.instance().quit)

    def _failed(self, message):
        self.bar.hide()
        self.update_btn.setEnabled(True)
        self.skip_btn.setEnabled(True)
        self.later_btn.setEnabled(True)
        self.later_btn.setText(T("Più tardi"))
        self.thread = None
        if message:
            self.status.setText("")
            QMessageBox.warning(self, APP_TITLE, T("Aggiornamento non riuscito:\n{0}", message))
        else:
            self.status.setText(T("Download annullato."))


class UpdateManager:
    """Collega il controllo aggiornamenti alla finestra principale."""

    def __init__(self, window):
        self.window = window
        self.thread = None
        self.manifest = None

    def check(self, manual=False):
        if da_store():
            return  # la versione dello Store la aggiorna Windows
        settings = self.window.settings
        if not manual:
            last = settings.value("update/last_check", 0, type=float)
            if time.time() - last < CHECK_INTERVAL:
                cached = settings.value("update/available", "", type=str)
                if cached and is_newer(cached):
                    self.window.show_update_button(cached)
                return
        if self.thread is not None and self.thread.isRunning():
            return
        self.thread = CheckThread(parent=self.window)
        self.thread.checked.connect(lambda m, err: self._checked(m, err, manual))
        if manual:
            self.window.show_message(T("Controllo aggiornamenti…"))
        self.thread.start()

    def _checked(self, manifest, error, manual):
        settings = self.window.settings
        if manifest is None:
            if manual:
                QMessageBox.warning(self.window, APP_TITLE,
                                    T("Impossibile controllare gli aggiornamenti.\nVerifica la connessione a internet.\n\n{0}", error))
            return
        settings.setValue("update/last_check", time.time())
        version = str(manifest["version"])
        if not is_newer(version):
            settings.setValue("update/available", "")
            self.window.show_update_button(None)
            if manual:
                QMessageBox.information(self.window, APP_TITLE, T("Hai già l'ultima versione di tk-pdf ({0}).", VERSION))
            return
        self.manifest = manifest
        settings.setValue("update/available", version)
        self.window.show_update_button(version)
        skipped = settings.value("update/skip_version", "", type=str) == version
        busy = QApplication.activeModalWidget() is not None
        if manual or (not skipped and not busy):
            self.show_dialog()
        else:
            self.window.show_message(T("È disponibile tk-pdf {0}: clicca «Aggiorna» in alto", version))

    def show_dialog(self):
        if self.manifest is None:
            self.check(manual=True)
            return
        UpdateDialog(self.window, self.manifest).exec()
