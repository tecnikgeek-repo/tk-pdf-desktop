"""Icone a tratto disegnate dal programma (niente emoji: ogni sistema le mostra a modo suo).

Nei testi di pulsanti e voci di menu l'icona si indica col nome fra due punti all'inizio:
    pulsante(":salva: Salva")      Menu().addAction(":stampa: Stampa…", fn)
"""
import re

from PySide6.QtCore import QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import QMenu, QPushButton

SCURO, GRIGIO, CHIARO, SPENTO = "#334155", "#64748b", "#ffffff", "#b6c0cd"
_NOME = re.compile(r"^:(\w+): ?")


def separa(testo):
    """":salva: Salva" → ("salva", "Salva"); senza icona → ("", testo)."""
    m = _NOME.match(testo)
    return (m.group(1), testo[m.end():]) if m else ("", testo)


def _disegna(nome, colore, lato):
    pm = QPixmap(lato * 2, lato * 2)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.scale(lato * 2 / 24, lato * 2 / 24)
    pen = QPen(QColor(colore), 2)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    p.setPen(pen)

    def L(x1, y1, x2, y2):
        p.drawLine(QPointF(x1, y1), QPointF(x2, y2))

    def R(x, y, w, h, r=2):
        p.drawRoundedRect(QRectF(x, y, w, h), r, r)

    def E(x, y, rx, ry=None):
        p.drawEllipse(QPointF(x, y), rx, ry or rx)

    def A(x, y, w, h, da, per):
        p.drawArc(QRectF(x, y, w, h), int(da * 16), int(per * 16))

    def poly(*pts):
        path = QPainterPath(QPointF(*pts[0]))
        for pt in pts[1:]:
            path.lineTo(QPointF(*pt))
        p.drawPath(path)

    def curva(inizio, *tratti):
        path = QPainterPath(QPointF(*inizio))
        for a, b, c in tratti:
            path.cubicTo(QPointF(*a), QPointF(*b), QPointF(*c))
        p.drawPath(path)

    def foglio():
        poly((6, 3), (14, 3), (19, 8), (19, 21), (6, 21), (6, 3))
        poly((14, 3), (14, 8), (19, 8))

    if nome == "cartella":
        poly((3, 6), (3, 19), (21, 19), (21, 8), (11, 8), (9, 6), (3, 6))
    elif nome == "orologio":
        E(12, 12, 9); poly((12, 7), (12, 12), (15.5, 14))
    elif nome == "cerca":
        E(10.5, 10.5, 6.5); L(15.5, 15.5, 20, 20)
    elif nome == "unisci":
        R(3, 4, 8, 11); R(13, 9, 8, 11); L(7, 18, 7, 20); L(7, 20, 10, 20)
    elif nome == "foto":
        poly((3, 8), (3, 19), (21, 19), (21, 8), (16.5, 8), (15, 5), (9, 5), (7.5, 8), (3, 8)); E(12, 13, 3.5)
    elif nome == "salva":
        poly((4, 4), (16, 4), (20, 8), (20, 20), (4, 20), (4, 4)); R(8, 4, 7, 5, 1); R(8, 13, 8, 7, 1)
    elif nome == "salva_come":
        poly((20, 11), (20, 8), (16, 4), (4, 4), (4, 20), (11, 20)); R(8, 4, 7, 5, 1)
        L(17.5, 14, 17.5, 21); L(14, 17.5, 21, 17.5)
    elif nome == "lucchetto":
        R(5, 11, 14, 10); A(8, 3, 8, 12, 0, 180); L(8, 9, 8, 11); L(16, 9, 16, 11)
    elif nome == "aperto":
        R(5, 11, 14, 10); A(8, 3, 8, 12, 20, 160); L(8, 9, 8, 11)
    elif nome == "stampa":
        poly((7, 9), (7, 3), (17, 3), (17, 9)); R(3, 9, 18, 8, 3); R(7, 14, 10, 7, 1)
    elif nome == "aiuto":
        E(12, 12, 9); L(12, 17, 12, 17.1); A(9, 7, 6, 6, 180, -230)
    elif nome == "lingua":
        E(12, 12, 9); E(12, 12, 4, 9); L(3, 12, 21, 12)
    elif nome == "info":
        E(12, 12, 9); L(12, 11, 12, 17); L(12, 7.5, 12, 7.6)
    elif nome == "chiudi":
        L(7, 7, 17, 17); L(17, 7, 7, 17)
    elif nome == "puntina":
        poly((8, 3), (16, 3)); poly((9.5, 3), (9.5, 9), (6, 14), (18, 14), (14.5, 9), (14.5, 3)); L(12, 14, 12, 21)
    elif nome == "aggiorna":
        A(4, 4, 16, 16, 40, 270); poly((17, 3), (19, 8), (14, 9))
    elif nome == "piu":
        L(12, 5, 12, 19); L(5, 12, 19, 12)
    elif nome == "cestino":
        L(5, 7, 19, 7); R(7, 7, 10, 13); poly((9, 7), (9, 4), (15, 4), (15, 7)); L(10, 11, 10, 17); L(14, 11, 14, 17)
    elif nome == "ruota_sx":
        A(4, 5, 15, 15, 90, 270); poly((11.5, 1.8), (8.3, 5), (11.5, 8.2))
    elif nome == "ruota_dx":
        A(5, 5, 15, 15, 180, 270); poly((12.5, 1.8), (15.7, 5), (12.5, 8.2))
    elif nome == "copia":
        R(9, 9, 11, 11); poly((15, 9), (15, 5), (5, 5), (5, 15), (9, 15))
    elif nome == "estrai":
        poly((8, 10), (4, 10), (4, 20), (20, 20), (20, 10), (16, 10)); L(12, 15, 12, 3); poly((8, 7), (12, 3), (16, 7))
    elif nome == "inserisci":
        poly((8, 10), (4, 10), (4, 20), (20, 20), (20, 10), (16, 10)); L(12, 3, 12, 15); poly((8, 11), (12, 15), (16, 11))
    elif nome == "opzioni":
        L(4, 7, 20, 7); L(4, 17, 20, 17)
        p.setBrush(QColor(colore)); E(9, 7, 2); E(15, 17, 2)
    elif nome == "rileva":
        E(12, 12, 6.5); E(12, 12, 1); L(12, 2, 12, 6); L(12, 18, 12, 22); L(2, 12, 6, 12); L(18, 12, 22, 12)
    elif nome == "espandi":
        poly((4, 9), (4, 4), (9, 4)); poly((15, 4), (20, 4), (20, 9))
        poly((20, 15), (20, 20), (15, 20)); poly((9, 20), (4, 20), (4, 15))
    elif nome == "colore":
        curva((12, 3), ((12, 3), (5, 11), (5, 14.5)), ((5, 18.5), (8.2, 21), (12, 21)),
              ((15.8, 21), (19, 18.5), (19, 14.5)), ((19, 11), (12, 3), (12, 3)))
    elif nome == "spessore":
        L(4, 6, 20, 6)
        for larg, y in ((3, 12), (4.5, 19)):
            pen.setWidthF(larg); p.setPen(pen); L(4, y, 20, y)
    elif nome == "su":
        L(12, 20, 12, 5); poly((6, 11), (12, 5), (18, 11))
    elif nome == "giu":
        L(12, 4, 12, 19); poly((6, 13), (12, 19), (18, 13))
    elif nome == "penna":
        poly((4, 20), (4, 16), (15, 5), (19, 9), (8, 20), (4, 20)); L(13, 7, 17, 11)
    elif nome == "evidenzia":
        poly((9, 15), (7, 12), (16, 3), (21, 8), (12, 17), (9, 15)); poly((7, 12), (6, 16), (9, 17), (12, 17)); L(3, 21, 15, 21)
    elif nome == "sottolinea":
        poly((7, 4), (7, 11)); A(7, 6, 10, 10, 180, 180); L(17, 4, 17, 11); L(5, 20, 19, 20)
    elif nome == "barra":
        L(6, 5, 18, 5); L(12, 5, 12, 20); L(4, 12.5, 20, 12.5)
    elif nome == "testo":
        poly((5, 8), (5, 5), (19, 5), (19, 8)); L(12, 5, 12, 19); L(9, 19, 15, 19)
    elif nome == "casella":
        R(3, 4, 18, 16); L(8, 9, 16, 9); L(12, 9, 12, 16)
    elif nome == "nota":
        poly((4, 5), (20, 5), (20, 16), (10, 16), (6, 20), (6, 16), (4, 16), (4, 5))
    elif nome == "annulla":
        poly((8, 4), (4, 8), (8, 12)); L(4, 8, 14, 8); A(8.5, 8, 11, 11, -90, 180); L(14, 19, 9, 19)
    elif nome == "ripeti":
        poly((16, 4), (20, 8), (16, 12)); L(20, 8, 10, 8); A(4.5, 8, 11, 11, 90, 180); L(10, 19, 15, 19)
    elif nome == "menu":
        L(4, 6, 20, 6); L(4, 12, 20, 12); L(4, 18, 20, 18)
    elif nome == "occhio":
        path = QPainterPath(QPointF(2, 12))
        path.quadTo(QPointF(12, 2), QPointF(22, 12))
        path.quadTo(QPointF(12, 22), QPointF(2, 12))
        p.drawPath(path); E(12, 12, 3)
    elif nome == "firma":
        curva((3, 16), ((6, 4), (11, 2), (10, 7)), ((9, 12), (5, 17), (8, 17)), ((11, 17), (12, 11), (14, 12)),
              ((15, 13), (13, 17), (16, 16)), ((18, 15), (19, 14), (21, 14)))
        L(4, 21, 20, 21)
    elif nome == "pagina":
        foglio()
    elif nome == "miniature":
        for x in (4, 14):
            for y in (4, 14):
                R(x, y, 6, 6, 1)
    elif nome == "freccia_mouse":
        poly((6, 3), (6, 19), (10, 15.5), (12.5, 21), (15, 20), (12.5, 14.5), (18, 14.5), (6, 3))
    elif nome == "mano":
        poly((12, 3), (12, 21)); poly((3, 12), (21, 12))
        poly((9.5, 5.5), (12, 3), (14.5, 5.5)); poly((9.5, 18.5), (12, 21), (14.5, 18.5))
        poly((5.5, 9.5), (3, 12), (5.5, 14.5)); poly((18.5, 9.5), (21, 12), (18.5, 14.5))
    elif nome == "larghezza":
        L(3, 5, 3, 19); L(21, 5, 21, 19); L(6, 12, 18, 12); poly((9, 9), (6, 12), (9, 15)); poly((15, 9), (18, 12), (15, 15))
    elif nome == "rettangolo":
        R(3, 6, 18, 12, 1)
    elif nome == "ellisse":
        E(12, 12, 9, 6.5)
    elif nome == "freccia":
        L(5, 19, 19, 5); poly((10, 5), (19, 5), (19, 14))
    elif nome == "campi":
        R(3, 4, 18, 6); R(3, 14, 18, 6); L(6, 7, 10, 7); L(6, 17, 13, 17)
    elif nome == "immagine":
        R(3, 4, 18, 16, 3); E(9, 10, 2); poly((4, 19), (10, 13), (14, 17), (17, 14), (21, 18))
    elif nome == "timbro":
        E(12, 6, 3.5); poly((10.5, 9.5), (9.5, 14)); poly((13.5, 9.5), (14.5, 14)); R(4, 14, 16, 4, 1.5); L(5, 21, 19, 21)
    elif nome == "spunta":
        poly((5, 12.5), (10, 17), (19, 7))
    elif nome == "gomma":
        poly((8, 20), (3, 15), (14, 4), (21, 11), (12, 20), (8, 20)); L(8.5, 9.5, 15.5, 16.5); L(12, 20, 20, 20)
    elif nome == "oggetti":
        R(3, 3, 11, 11); E(16, 16, 5)
    elif nome == "dividi":
        E(6, 6, 2.7); E(6, 18, 2.7); L(8.3, 7.7, 20, 17); L(8.3, 16.3, 20, 7)
    elif nome == "comprimi":
        L(4, 12, 20, 12); L(12, 2, 12, 8.5); poly((9, 5.5), (12, 8.5), (15, 5.5)); L(12, 22, 12, 15.5); poly((9, 18.5), (12, 15.5), (15, 18.5))
    else:
        p.end()
        raise KeyError(f"icona sconosciuta: {nome}")
    p.end()
    pm.setDevicePixelRatio(2)
    return pm


def icona(nome, colore=SCURO, acceso=None, spento=SPENTO, lato=18):
    """QIcon nel colore indicato; `acceso` = colore quando il pulsante è premuto/scelto."""
    ic = QIcon(_disegna(nome, colore, lato))
    ic.addPixmap(_disegna(nome, spento, lato), QIcon.Mode.Disabled)
    if acceso:
        for modo in (QIcon.Mode.Normal, QIcon.Mode.Active):
            ic.addPixmap(_disegna(nome, acceso, lato), modo, QIcon.State.On)
    return ic


def vesti(b, testo, colore=SCURO, acceso=None, spento=SPENTO, lato=18):
    """Mette testo e icona su un pulsante (QPushButton o QToolButton)."""
    nome, testo = separa(testo)
    b.setText(" " + testo if nome and testo else testo)  # un filo d'aria fra icona e scritta
    if nome:
        b.setIcon(icona(nome, colore, acceso, spento, lato))
        b.setIconSize(QSize(lato, lato))
    return b


def pulsante(testo, colore=SCURO):
    return vesti(QPushButton(), testo, colore, lato=16)


class Menu(QMenu):
    """QMenu che capisce i nomi delle icone nei testi."""

    def addAction(self, *args):
        if args and isinstance(args[0], str):
            nome, testo = separa(args[0])
            a = super().addAction(testo, *args[1:])
            if nome:
                a.setIcon(icona(nome, lato=16))
            return a
        return super().addAction(*args)

    def addMenu(self, titolo):
        nome, testo = separa(titolo)
        sub = Menu(testo, self)
        super().addMenu(sub)
        if nome:
            sub.menuAction().setIcon(icona(nome, lato=16))
        return sub
