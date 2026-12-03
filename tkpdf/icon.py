"""Icona dell'applicazione disegnata via codice (nessun file esterno necessario)."""
from PySide6.QtGui import QIcon, QPixmap


def render_icon(size):
    """L'icona del programma (QImage)."""
    from tkpdf.icona_app import immagine
    return immagine(size)


def app_icon():
    icon = QIcon()
    for size in (16, 24, 32, 48, 64, 128, 256):
        icon.addPixmap(QPixmap.fromImage(render_icon(size)))
    return icon
