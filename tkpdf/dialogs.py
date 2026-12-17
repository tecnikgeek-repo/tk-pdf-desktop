"""Finestre di dialogo."""
import os
import re
import time

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import (
    QColor, QImage, QPainter, QPainterPath, QPen,
)
from PySide6.QtWidgets import (
    QButtonGroup, QCheckBox, QColorDialog, QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox,
    QFileDialog, QFormLayout, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem,
    QMessageBox, QPlainTextEdit, QPushButton, QRadioButton, QSpinBox, QVBoxLayout, QWidget,
)

from tkpdf import APP_TITLE
from tkpdf.icone import icona, pulsante
from tkpdf.util import FAMILY_LABELS, signatures_dir
from tkpdf.lingua import T, data


def _buttons(dialog, ok_text="OK"):
    box = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
    ok = box.button(QDialogButtonBox.StandardButton.Ok)
    ok.setText(ok_text)
    ok.setObjectName("primary")
    box.button(QDialogButtonBox.StandardButton.Cancel).setText(T("Annulla"))
    box.accepted.connect(dialog.accept)
    box.rejected.connect(dialog.reject)
    return box


class ColorButton(QPushButton):
    colorChanged = Signal(QColor)

    def __init__(self, color=QColor("black"), parent=None):
        super().__init__(parent)
        self.setFixedSize(QSize(46, 30))
        self.setToolTip(T("Scegli colore"))
        self._color = QColor(color)
        self.clicked.connect(self._pick)
        self._refresh()

    def color(self):
        return QColor(self._color)

    def setColor(self, color):
        self._color = QColor(color)
        self._refresh()

    def _refresh(self):
        self.setStyleSheet(
            f"QPushButton {{ background: {self._color.name()}; border: 2px solid #cbd5e1; border-radius: 6px; }}"
        )

    def _pick(self):
        c = QColorDialog.getColor(self._color, self, T("Scegli colore"))
        if c.isValid():
            self.setColor(c)
            self.colorChanged.emit(c)


# ====================================================================== testo
class TextDialog(QDialog):
    """Usato sia per 'Aggiungi testo' sia per 'Modifica testo esistente'."""

    def __init__(self, parent=None, title=T("Testo"), text="", family="sans", size=11.0, bold=False,
                 italic=False, color=QColor("black"), multiline=True, allow_original=False, note=""):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setMinimumWidth(460)
        lay = QVBoxLayout(self)

        if note:
            lab = QLabel(note)
            lab.setWordWrap(True)
            lab.setStyleSheet("color:#64748b;")
            lay.addWidget(lab)

        if multiline:
            self.edit = QPlainTextEdit(text)
            self.edit.setMinimumHeight(110)
        else:
            self.edit = QLineEdit(text)
            self.edit.selectAll()
        lay.addWidget(self.edit)

        form = QFormLayout()
        self.family = QComboBox()
        if allow_original:
            self.family.addItem(T("Stesso font del documento (incorporato o da Google Fonts)"), "original")
        for key, label in FAMILY_LABELS.items():
            self.family.addItem(label, key)
        idx = self.family.findData("original" if allow_original else family)
        self.family.setCurrentIndex(max(0, idx))
        self._fallback_family = family
        form.addRow(T("Carattere"), self.family)

        row = QHBoxLayout()
        self.size = QDoubleSpinBox()
        self.size.setRange(4, 200)
        self.size.setDecimals(1)
        self.size.setValue(size)
        self.size.setSuffix(" pt")
        self.bold = QCheckBox(T("Grassetto"))
        self.bold.setChecked(bold)
        self.italic = QCheckBox(T("Corsivo"))
        self.italic.setChecked(italic)
        self.color = ColorButton(color)
        row.addWidget(self.size)
        row.addWidget(self.bold)
        row.addWidget(self.italic)
        row.addStretch(1)
        row.addWidget(QLabel(T("Colore")))
        row.addWidget(self.color)
        form.addRow(T("Dimensione"), row)
        lay.addLayout(form)
        lay.addWidget(_buttons(self, T("Applica")))
        self.edit.setFocus()

    def values(self):
        text = self.edit.toPlainText() if isinstance(self.edit, QPlainTextEdit) else self.edit.text()
        return dict(text=text, family=self.family.currentData(), fallback_family=self._fallback_family,
                    size=self.size.value(), bold=self.bold.isChecked(), italic=self.italic.isChecked(),
                    color=self.color.color())


class NoteDialog(QDialog):
    def __init__(self, parent=None, title=T("Nota"), text=""):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setMinimumWidth(380)
        lay = QVBoxLayout(self)
        self.edit = QPlainTextEdit(text)
        self.edit.setMinimumHeight(120)
        lay.addWidget(self.edit)
        lay.addWidget(_buttons(self, T("Salva")))
        self.edit.setFocus()

    def text(self):
        return self.edit.toPlainText()


# ====================================================================== firma
class SignaturePad(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(560, 220)
        self.setCursor(Qt.CursorShape.CrossCursor)
        self.strokes = []
        self.pen_color = QColor("#0f172a")
        self.pen_width = 3.0
        self.image = None  # immagine caricata al posto del disegno

    def clear(self):
        self.strokes = []
        self.image = None
        self.update()

    def is_empty(self):
        return not self.strokes and self.image is None

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self.image = None
            self.strokes.append([e.position()])
            self.update()

    def mouseMoveEvent(self, e):
        if self.strokes and e.buttons() & Qt.MouseButton.LeftButton:
            self.strokes[-1].append(e.position())
            self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), QColor("white"))
        p.setPen(QPen(QColor("#e2e8f0"), 1, Qt.PenStyle.DashLine))
        base = self.height() * 0.72
        p.drawLine(24, int(base), self.width() - 24, int(base))
        p.setPen(QPen(QColor("#94a3b8")))
        if self.is_empty():
            p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, T("Firma qui con il mouse, la penna o il dito"))
        if self.image is not None:
            target = QRectF(self.rect()).adjusted(20, 20, -20, -20)
            img = self.image.scaled(target.size().toSize(), Qt.AspectRatioMode.KeepAspectRatio,
                                    Qt.TransformationMode.SmoothTransformation)
            p.drawImage(QPointF(target.center().x() - img.width() / 2, target.center().y() - img.height() / 2), img)
        self._draw_strokes(p, 1.0, QPointF(0, 0))

    def _draw_strokes(self, p, scale, offset):
        pen = QPen(self.pen_color, self.pen_width * scale, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
                   Qt.PenJoinStyle.RoundJoin)
        p.setPen(pen)
        for stroke in self.strokes:
            if len(stroke) == 1:
                p.drawPoint((stroke[0] - offset) * scale)
                continue
            path = QPainterPath((stroke[0] - offset) * scale)
            for i in range(1, len(stroke) - 1):
                mid = (stroke[i] + stroke[i + 1]) / 2
                path.quadTo((stroke[i] - offset) * scale, (mid - offset) * scale)
            path.lineTo((stroke[-1] - offset) * scale)
            p.drawPath(path)

    def to_image(self):
        """Immagine PNG trasparente ritagliata sul disegno."""
        if self.image is not None:
            return self.image
        if not self.strokes:
            return None
        xs = [pt.x() for s in self.strokes for pt in s]
        ys = [pt.y() for s in self.strokes for pt in s]
        margin = self.pen_width * 2
        left, top = min(xs) - margin, min(ys) - margin
        w, h = max(xs) - left + margin, max(ys) - top + margin
        scale = 4.0
        img = QImage(int(w * scale) + 1, int(h * scale) + 1, QImage.Format.Format_ARGB32)
        img.fill(Qt.GlobalColor.transparent)
        p = QPainter(img)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        self._draw_strokes(p, scale, QPointF(left, top))
        p.end()
        return img


SIGNATURE_NOTICE = (T("Questa è una <b>firma grafica</b> (un'immagine sulla pagina): non è una firma digitale "
                    "né qualificata e non ha valore dove serve la firma digitale."))


def signature_notice():
    lab = QLabel(SIGNATURE_NOTICE)
    lab.setWordWrap(True)
    lab.setTextFormat(Qt.TextFormat.RichText)
    lab.setStyleSheet("background:#fef3c7; color:#78350f; border:1px solid #fcd34d; border-radius:6px; padding:8px 10px;")
    return lab


class SignatureDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle(T("Nuova firma"))
        lay = QVBoxLayout(self)
        self.pad = SignaturePad()
        self.pad.setStyleSheet("border:1px solid #cbd5e1;")
        lay.addWidget(self.pad)

        row = QHBoxLayout()
        self.colors = QButtonGroup(self)
        for i, (name, hexc) in enumerate(((T("Nero"), "#0f172a"), (T("Blu"), "#1d4ed8"), (T("Rosso"), "#b91c1c"))):
            rb = QRadioButton(name)
            rb.setChecked(i == 0)
            rb.toggled.connect(lambda on, c=hexc: on and self._set_color(c))
            self.colors.addButton(rb)
            row.addWidget(rb)
        row.addSpacing(12)
        row.addWidget(QLabel(T("Spessore")))
        self.width_spin = QSpinBox()
        self.width_spin.setRange(1, 10)
        self.width_spin.setValue(3)
        self.width_spin.valueChanged.connect(self._set_width)
        row.addWidget(self.width_spin)
        row.addStretch(1)
        load = pulsante(T(":immagine: Carica immagine…"))
        load.clicked.connect(self._load)
        clear = pulsante(T(":gomma: Cancella"))
        clear.clicked.connect(self.pad.clear)
        row.addWidget(load)
        row.addWidget(clear)
        lay.addLayout(row)

        # spenta di default: la firma resta sul computer solo se lo chiedi
        self.save_it = QCheckBox(T("Salva questa firma su questo computer per usarla di nuovo"))
        self.save_it.setChecked(False)
        lay.addWidget(self.save_it)
        lay.addWidget(signature_notice())
        lay.addWidget(_buttons(self, T("Usa firma")))

    def _set_color(self, c):
        self.pad.pen_color = QColor(c)
        self.pad.update()

    def _set_width(self, v):
        self.pad.pen_width = float(v)
        self.pad.update()

    def _load(self):
        path, _ = QFileDialog.getOpenFileName(self, T("Immagine della firma"), "", T("Immagini (*.png *.jpg *.jpeg *.bmp *.webp)"))
        if path:
            img = QImage(path)
            if img.isNull():
                QMessageBox.warning(self, APP_TITLE, T("Immagine non valida."))
                return
            self.pad.strokes = []
            self.pad.image = img
            self.pad.update()

    def accept(self):
        if self.pad.is_empty():
            QMessageBox.information(self, APP_TITLE, T("Disegna la firma o carica un'immagine."))
            return
        super().accept()

    def result_image(self):
        img = self.pad.to_image()
        if img is not None and self.save_it.isChecked():
            path = os.path.join(signatures_dir(), f"firma-{int(time.time())}.png")
            img.save(path, "PNG")
        return img


def saved_signatures():
    d = signatures_dir()
    files = [os.path.join(d, f) for f in os.listdir(d) if f.lower().endswith(".png")]
    return sorted(files, key=os.path.getmtime, reverse=True)


# ====================================================================== timbri
STAMPS = [
    (T("APPROVATO"), "#15803d"), (T("RICEVUTO"), "#1d4ed8"), (T("PAGATO"), "#15803d"), (T("BOZZA"), "#64748b"),
    (T("CONFIDENZIALE"), "#b91c1c"), (T("RIFIUTATO"), "#b91c1c"), (T("COPIA"), "#64748b"), (T("URGENTE"), "#b91c1c"),
]


class StampDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle(T("Timbro personalizzato"))
        lay = QFormLayout(self)
        self.text = QLineEdit(T("VISTO"))
        self.color = ColorButton(QColor("#b91c1c"))
        self.date = QCheckBox(T("Aggiungi data di oggi"))
        self.date.setChecked(True)
        lay.addRow(T("Testo"), self.text)
        lay.addRow(T("Colore"), self.color)
        lay.addRow("", self.date)
        lay.addRow(_buttons(self, T("Usa timbro")))

    def values(self):
        text = self.text.text().strip() or T("VISTO")
        if self.date.isChecked():
            text += "\n" + data()
        return text, self.color.color()


# ====================================================================== unisci
OPEN_FILTER = T("PDF e immagini (*.pdf *.png *.jpg *.jpeg *.bmp *.gif *.tif *.tiff *.webp);;PDF (*.pdf);;Tutti i file (*.*)")


class MergeDialog(QDialog):
    def __init__(self, parent=None, files=None, title=T("Unisci PDF e immagini"), intro=""):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setMinimumSize(520, 380)
        lay = QVBoxLayout(self)
        lay.addWidget(QLabel(intro or T("Aggiungi i file e trascinali per scegliere l'ordine.")))
        body = QHBoxLayout()
        self.list = QListWidget()
        self.list.setDragDropMode(QListWidget.DragDropMode.InternalMove)
        self.list.setSelectionMode(QListWidget.SelectionMode.ExtendedSelection)
        body.addWidget(self.list, 1)
        side = QVBoxLayout()
        for text, slot in ((T(":piu: Aggiungi…"), self._add), (T(":su: Su"), lambda: self._move(-1)),
                           (T(":giu: Giù"), lambda: self._move(1)), (T(":cestino: Rimuovi"), self._remove)):
            b = pulsante(text)
            b.clicked.connect(slot)
            side.addWidget(b)
        side.addStretch(1)
        body.addLayout(side)
        lay.addLayout(body)
        lay.addWidget(_buttons(self, T("Unisci")))
        for f in files or []:
            self._append(f)

    def _append(self, path):
        item = QListWidgetItem(icona("pagina" if path.lower().endswith(".pdf") else "immagine"), os.path.basename(path))
        item.setData(Qt.ItemDataRole.UserRole, path)
        item.setToolTip(path)
        self.list.addItem(item)

    def _add(self):
        files, _ = QFileDialog.getOpenFileNames(self, T("Aggiungi file"), "", OPEN_FILTER)
        for f in files:
            self._append(f)

    def _move(self, step):
        row = self.list.currentRow()
        new = row + step
        if row < 0 or not 0 <= new < self.list.count():
            return
        item = self.list.takeItem(row)
        self.list.insertItem(new, item)
        self.list.setCurrentRow(new)

    def _remove(self):
        for item in self.list.selectedItems():
            self.list.takeItem(self.list.row(item))

    def files(self):
        return [self.list.item(i).data(Qt.ItemDataRole.UserRole) for i in range(self.list.count())]

    def accept(self):
        if not self.files():
            QMessageBox.information(self, APP_TITLE, T("Aggiungi almeno un file."))
            return
        super().accept()


# ====================================================================== dividi
class SplitDialog(QDialog):
    def __init__(self, parent, page_count, base_name, folder):
        super().__init__(parent)
        self.setWindowTitle(T("Dividi PDF"))
        self.setMinimumWidth(480)
        self.page_count = page_count
        lay = QVBoxLayout(self)
        lay.addWidget(QLabel(T("Il documento ha <b>{0}</b> pagine.", page_count)))

        self.rb_each = QRadioButton(T("Una pagina per file"))
        self.rb_n = QRadioButton(T("Ogni"))
        self.rb_ranges = QRadioButton(T("Intervalli (un file per intervallo)"))
        self.rb_each.setChecked(True)
        self.n = QSpinBox()
        self.n.setRange(1, max(1, page_count))
        self.n.setValue(min(2, max(1, page_count)))
        self.ranges = QLineEdit()
        self.ranges.setPlaceholderText(T("es. 1-3, 4, 5-10"))
        self.ranges.textEdited.connect(lambda: self.rb_ranges.setChecked(True))

        lay.addWidget(self.rb_each)
        row = QHBoxLayout()
        row.addWidget(self.rb_n)
        row.addWidget(self.n)
        row.addWidget(QLabel(T("pagine")))
        row.addStretch(1)
        lay.addLayout(row)
        lay.addWidget(self.rb_ranges)
        lay.addWidget(self.ranges)

        form = QFormLayout()
        self.name = QLineEdit(base_name)
        frow = QHBoxLayout()
        self.folder = QLineEdit(folder)
        browse = QPushButton(T("Sfoglia…"))
        browse.clicked.connect(self._browse)
        frow.addWidget(self.folder)
        frow.addWidget(browse)
        form.addRow(T("Nome base"), self.name)
        form.addRow(T("Cartella"), frow)
        lay.addLayout(form)
        lay.addWidget(_buttons(self, T("Dividi")))

    def _browse(self):
        d = QFileDialog.getExistingDirectory(self, T("Cartella di destinazione"), self.folder.text())
        if d:
            self.folder.setText(d)

    def groups(self):
        n = self.page_count
        if self.rb_each.isChecked():
            return [[i] for i in range(n)]
        if self.rb_n.isChecked():
            k = self.n.value()
            return [list(range(i, min(i + k, n))) for i in range(0, n, k)]
        return parse_ranges(self.ranges.text(), n, grouped=True)

    def accept(self):
        try:
            groups = self.groups()
        except ValueError as exc:
            QMessageBox.warning(self, APP_TITLE, str(exc))
            return
        if not groups:
            QMessageBox.warning(self, APP_TITLE, T("Indica almeno un intervallo di pagine."))
            return
        if not os.path.isdir(self.folder.text()):
            QMessageBox.warning(self, APP_TITLE, T("La cartella di destinazione non esiste."))
            return
        super().accept()


def parse_ranges(text, page_count, grouped=False):
    """'1-3, 5' -> [[0,1,2],[4]] (grouped) oppure [0,1,2,4]."""
    groups = []
    for part in re.split(r"[;,]", text):
        part = part.strip()
        if not part:
            continue
        m = re.fullmatch(r"(\d+)\s*-\s*(\d+)", part)
        if m:
            a, b = int(m.group(1)), int(m.group(2))
        elif part.isdigit():
            a = b = int(part)
        else:
            raise ValueError(T("Intervallo non valido: «{0}»", part))
        if a < 1 or b > page_count or a > b:
            raise ValueError(T("Intervallo fuori dalle pagine (1-{0}): «{1}»", page_count, part))
        groups.append(list(range(a - 1, b)))
    if grouped:
        return groups
    return [p for g in groups for p in g]


# ====================================================================== comprimi
class CompressDialog(QDialog):
    LEVELS = [
        (T("Leggera — qualità alta (immagini 150 dpi)"), 150, 80),
        (T("Media — consigliata (immagini 110 dpi)"), 110, 65),
        (T("Forte — file minimo (immagini 72 dpi)"), 72, 45),
    ]

    def __init__(self, parent, size_now):
        super().__init__(parent)
        self.setWindowTitle(T("Comprimi PDF"))
        self.setMinimumWidth(420)
        lay = QVBoxLayout(self)
        lay.addWidget(QLabel(T("Dimensione attuale stimata: <b>{0}</b>", size_now)))
        self.group = QButtonGroup(self)
        for i, (label, _, _) in enumerate(self.LEVELS):
            rb = QRadioButton(label)
            rb.setChecked(i == 1)
            self.group.addButton(rb, i)
            lay.addWidget(rb)
        self.gray = QCheckBox(T("Converti le immagini in bianco e nero (scala di grigi)"))
        lay.addWidget(self.gray)
        lay.addWidget(_buttons(self, T("Comprimi")))

    def values(self):
        _, dpi, quality = self.LEVELS[self.group.checkedId()]
        return dpi, quality, self.gray.isChecked()


# ====================================================================== password
class PasswordDialog(QDialog):
    def __init__(self, parent=None, confirm=False, title=T("Password"), message=""):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setMinimumWidth(360)
        lay = QFormLayout(self)
        if message:
            lab = QLabel(message)
            lab.setWordWrap(True)
            lay.addRow(lab)
        self.pw = QLineEdit()
        self.pw.setEchoMode(QLineEdit.EchoMode.Password)
        lay.addRow(T("Password"), self.pw)
        self.pw2 = None
        if confirm:
            self.pw2 = QLineEdit()
            self.pw2.setEchoMode(QLineEdit.EchoMode.Password)
            lay.addRow(T("Ripeti"), self.pw2)
        lay.addRow(_buttons(self, "OK"))

    def accept(self):
        if self.pw2 is not None:
            if len(self.pw.text()) < 4:
                QMessageBox.warning(self, APP_TITLE, T("Usa una password di almeno 4 caratteri."))
                return
            if self.pw.text() != self.pw2.text():
                QMessageBox.warning(self, APP_TITLE, T("Le due password non coincidono."))
                return
        super().accept()

    def password(self):
        return self.pw.text()
