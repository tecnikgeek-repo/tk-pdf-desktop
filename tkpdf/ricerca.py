"""Ricerca dei documenti per nome e per parole scritte dentro, anche nelle scansioni.

Due parti: il testo nascosto che rende cercabile una pagina fotografata (strato), e l'elenco del testo già letto
dei file (Indice): un file si rilegge solo se cambia."""
# Copyright (C) 2026 Pietro De Filippis (TecnikGeek) — AGPL-3.0-or-later, vedi COPYING
import json
import os
import re
import stat
import threading

import pymupdf as fitz

from tkpdf import ocr
from tkpdf.filesave import _attributes
from tkpdf.util import app_data_dir, pix_to_qimage

_GRUPPI = ("aàáâä", "eèéêë", "iìíîï", "oòóôö", "uùúûü", "cç", "nñ", "'’‘`´")
_LATO_OCR = 2000


# ---------------------------------------------------------------- parole
def _lettera(c):
    for g in _GRUPPI:
        if c in g:
            return f"[{g}]"
    return re.escape(c)


def parole(testo):
    return testo.lower().split()


def schema(testo):
    """Non guarda maiuscole, accenti e a capo. None se non c'è niente da cercare."""
    p = parole(testo)
    return re.compile(r"\s+".join("".join(map(_lettera, x)) for x in p), re.IGNORECASE) if p else None


def _piano(s):
    return re.sub(r"\s+", " ", s)


def cerca_nel_documento(path, pagine, testo):
    """None oppure {path, nel_nome, pagina (da 0 o None), frase, evidenza}.

    Se la frase c'è tutta di seguito vince quella; altrimenti devono esserci tutte le parole, anche sparse."""
    frase = schema(testo)
    if frase is None:
        return None
    nome = os.path.splitext(os.path.basename(path))[0]
    nel_nome = bool(frase.search(nome))

    def da(i, m):
        t = pagine[i]
        a, b = max(0, m.start() - 50), min(len(t), m.end() + 80)
        return dict(path=path, nel_nome=nel_nome, pagina=i, evidenza=_piano(m.group(0)),
                    frase=("…" if a else "") + _piano(t[a:b]).strip() + ("…" if b < len(t) else ""))

    for i, t in enumerate(pagine):
        m = frase.search(t)
        if m:
            return da(i, m)
    solo_nome = dict(path=path, nel_nome=True, pagina=None, evidenza="", frase="")
    if nel_nome:
        return solo_nome
    if len(parole(testo)) < 2:
        return None
    prima = None
    for p in parole(testo):
        s = schema(p)
        trovata = next(((i, s.search(t)) for i, t in enumerate(pagine) if s.search(t)), None)
        if trovata is None:
            if not s.search(nome):
                return None
        elif prima is None:
            prima = da(*trovata)
    return prima or solo_nome


# ---------------------------------------------------------------- testo nascosto
def pagina_senza_testo(page):
    return not page.get_text().strip()


def immagine_pagina(page):
    z = _LATO_OCR / max(1.0, page.rect.width, page.rect.height)
    return pix_to_qimage(page.get_pixmap(matrix=fitz.Matrix(z, z), alpha=False))


def scrivi_strato(page, righe, img_w, img_h, target=None):
    """Scrive invisibili le righe di ocr.recognize (riquadri in pixel dell'immagine, pagina come si vede)."""
    target = target or page.rect
    kx, ky = target.width / img_w, target.height / img_h
    page.wrap_contents()
    font = fitz.Font("helv")
    for items in righe:
        for testo, r in items:
            testo = testo.replace("‑", "-").encode("cp1252", "ignore").decode("cp1252").strip()
            largo = font.text_length(testo, fontsize=1) if testo else 0
            w, h = r.width() * kx, r.height() * ky
            if largo <= 0 or w <= 0 or h <= 0:
                continue
            # largo come la parola nella foto: l'evidenziazione cade al posto giusto
            corpo = max(1.0, min(w / largo, h * 1.6))
            base = fitz.Point(target.x0 + r.left() * kx, target.y0 + r.bottom() * ky - 0.1 * h)
            # lo spazio finale tiene separate le parole vicine
            page.insert_text(base * page.derotation_matrix, testo + " ", fontname="helv", fontsize=corpo,
                             rotate=page.rotation, render_mode=3)


def riquadri_foto(page, testo):
    """Dove sta il testo in una pagina fotografata (coordinate del PDF), senza cambiare il documento."""
    s = schema(testo)
    if s is None:
        return []
    img = immagine_pagina(page)
    kx, ky = page.rect.width / img.width(), page.rect.height / img.height()
    parti, riquadri = "", []  # testo di tutta la pagina + (inizio, fine, riquadro) di ogni parola
    for riga in ocr.recognize([img])[0]:
        for parola, r in riga:
            riquadri.append((len(parti), len(parti) + len(parola),
                             fitz.Rect(r.left() * kx, r.top() * ky, r.right() * kx, r.bottom() * ky), len(parola)))
            parti += parola + " "
    trovati = []
    for m in s.finditer(parti):
        for a, b, r, n in riquadri:
            da, al = max(a, m.start()), min(b, m.end())
            if da < al:  # solo il pezzo della parola che è stato cercato
                pezzo = fitz.Rect(r.x0 + r.width * (da - a) / n, r.y0, r.x0 + r.width * (al - a) / n, r.y1)
                trovati.append(pezzo * page.derotation_matrix)
    return trovati


# ---------------------------------------------------------------- elenco dei file
def _solo_online(path):
    """File di OneDrive/Dropbox non ancora scaricati: aprirli li scaricherebbe tutti."""
    attrs = _attributes(path)
    return attrs is not None and bool(attrs & (0x400000 | 0x40000))


def elenco_pdf(cartelle, altri=()):
    """I PDF delle cartelle (sottocartelle comprese, quelle nascoste no) più quelli in `altri`. Uno alla volta."""
    visti = set()

    def nuovo(p):
        k = os.path.normcase(os.path.abspath(p))
        if k in visti:
            return False
        visti.add(k)
        return True

    for p in altri:
        if p.lower().endswith(".pdf") and os.path.exists(p) and nuovo(p):
            yield os.path.abspath(p)
    for cartella in cartelle:
        for base, sotto, nomi in os.walk(cartella):
            sotto[:] = sorted(d for d in sotto if not d.startswith((".", "$")) and d != "node_modules"
                              and not _nascosta(os.path.join(base, d)))
            for n in sorted(nomi):
                p = os.path.join(base, n)
                if n.lower().endswith(".pdf") and not n.startswith("._") and nuovo(p):
                    yield p
            yield None  # si può fare altro tra una cartella e l'altra


def _nascosta(path):
    try:
        attr = getattr(os.lstat(path), "st_file_attributes", 0)
    except OSError:
        return True
    return bool(attr & getattr(stat, "FILE_ATTRIBUTE_HIDDEN", 2))


class Indice:
    def __init__(self, path=None):
        self.path = path or os.path.join(app_data_dir(), "ricerca.json")
        try:
            with open(self.path, encoding="utf-8") as fh:
                self.voci = json.load(fh)
            if not isinstance(self.voci, dict):
                self.voci = {}
        except (OSError, ValueError):
            self.voci = {}
        self.cambiato = False

    @staticmethod
    def _firma(path):
        s = os.stat(path)
        return f"{s.st_size}-{s.st_mtime_ns}"

    def noto(self, path):
        voce = self.voci.get(path)
        try:
            return voce["pagine"] if voce and voce["firma"] == self._firma(path) else None
        except (OSError, KeyError, TypeError):
            return None

    def leggi(self, path, fermo=lambda: False):
        """Generatore: legge il file un passo alla volta (MuPDF resta nel thread principale) e alla fine lo annota.

        Il riconoscimento gira in un thread a parte e intanto il generatore restituisce il controllo."""
        if _solo_online(path):
            return
        try:
            firma = self._firma(path)
            doc = fitz.open(path)
        except Exception:
            return
        completo = True
        try:
            if doc.needs_pass:
                return
            pagine = []
            for page in doc:
                try:
                    testo = page.get_text()
                    if not testo.strip() and ocr.available():
                        esito = {}
                        img = immagine_pagina(page)
                        t = threading.Thread(target=_riconosci, args=(img, esito), daemon=True)
                        t.start()
                        while t.is_alive():
                            if fermo():
                                return
                            yield
                        if "righe" in esito:
                            testo = "\n".join(" ".join(w for w, _ in r) for r in esito["righe"])
                        else:
                            completo = False  # la prossima volta si riprova
                except Exception:
                    testo, completo = "", False
                pagine.append(testo)
                yield
        except Exception:
            return  # file rovinato: si cerca solo nel nome
        finally:
            doc.close()
        self.voci[path] = dict(firma=firma if completo else "", pagine=pagine)
        self.cambiato = True
        yield

    def salva(self):
        if not self.cambiato:
            return
        self.voci = {p: v for p, v in self.voci.items() if os.path.exists(p)}
        tmp = self.path + ".nuovo"
        try:
            with open(tmp, "w", encoding="utf-8") as fh:
                json.dump(self.voci, fh, ensure_ascii=False)
            os.replace(tmp, self.path)
            self.cambiato = False
        except OSError:
            pass  # la prossima volta si rilegge


def _riconosci(img, esito):
    try:
        esito["righe"] = ocr.recognize([img])[0]
    except Exception:
        pass
