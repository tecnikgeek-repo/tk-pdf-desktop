"""Margine delle icone per il Mac.

Le icone del Dock e del Finder hanno il disegno a 824 px su 1024 con il bordo trasparente
intorno (la griglia di Apple): un'icona a tutto riquadro nel Dock sembra più grande delle altre.
Riduce ogni PNG di una cartella .iconset tenendola al centro. Se l'icona ha già il margine, la lascia com'è.
Uso: python margine_icona.py <cartella .iconset>
"""
import glob
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtCore import QRect, Qt  # noqa: E402
from PySide6.QtGui import QGuiApplication, QImage, QPainter  # noqa: E402

app = QGuiApplication.instance() or QGuiApplication(sys.argv[:1])


def ha_margine(img):
    """Vero se la fascia esterna (il 5% del lato) è già tutta trasparente."""
    lato = img.width()
    bordo = max(1, round(lato * 0.05))
    passo = max(1, lato // 64)
    for i in range(0, lato, passo):
        for x, y in ((i, bordo // 2), (i, lato - 1 - bordo // 2), (bordo // 2, i), (lato - 1 - bordo // 2, i)):
            if img.pixelColor(x, y).alpha() > 8:
                return False
    return True


def con_margine(img):
    lato = img.width()
    dentro = round(lato * 824 / 1024)
    pad = (lato - dentro) // 2
    nuova = QImage(lato, lato, QImage.Format.Format_ARGB32_Premultiplied)
    nuova.fill(Qt.GlobalColor.transparent)
    p = QPainter(nuova)
    p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.drawImage(QRect(pad, pad, dentro, dentro), img)
    p.end()
    return nuova


def main(cartella):
    file = sorted(glob.glob(os.path.join(cartella, "*.png")))
    if not file:
        sys.exit(f"nessuna icona in {cartella}")
    immagini = {}
    for f in file:
        img = QImage(f).convertToFormat(QImage.Format.Format_ARGB32)
        if img.isNull() or img.width() != img.height():
            sys.exit(f"icona non valida: {f}")
        immagini[f] = img
    grande = max(immagini.values(), key=lambda i: i.width())
    if ha_margine(grande):
        print("margine Mac: c'è già, icone lasciate com'erano")
        return
    for f, img in immagini.items():
        con_margine(img).save(f, "PNG")
    fatte = len(immagini)
    print(f"margine Mac: {fatte} di {len(file)} icone")


if __name__ == "__main__":
    main(sys.argv[1])
