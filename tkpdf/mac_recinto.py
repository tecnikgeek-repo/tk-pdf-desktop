"""Versione del Mac App Store: l'app gira nel recinto di Apple (App Sandbox).

Nel recinto il programma vede solo i file che l'utente ha scelto (finestra Apri/Salva, doppio clic,
trascinamento). Per riaprirli dopo un riavvio, dai «File recenti», serve un segnalibro di sicurezza
(security-scoped bookmark) creato mentre il permesso c'è: qui si crea, si conserva e si usa.
Fuori dal recinto (dmg del sito, Windows, Linux) tutte le funzioni non fanno niente.
"""
import base64
import os
import sys

_aperti = {}  # percorso → NSURL con l'accesso acceso (resta acceso finché il programma è aperto)


def nel_recinto():
    return sys.platform == "darwin" and bool(os.environ.get("APP_SANDBOX_CONTAINER_ID"))


def _chiave(path):
    return os.path.normcase(os.path.abspath(path))


def ricorda(settings, path):
    """Crea il segnalibro del file appena aperto o salvato (il permesso c'è adesso)."""
    if not nel_recinto() or not path:
        return
    try:
        from Foundation import NSURL
        url = NSURL.fileURLWithPath_(os.path.abspath(path))
        dati, _err = url.bookmarkDataWithOptions_includingResourceValuesForKeys_relativeToURL_error_(
            1 << 11, None, None, None)  # NSURLBookmarkCreationWithSecurityScope
        if dati is None:
            return
        segnalibri = dict(settings.value("mac/segnalibri", {}) or {})
        segnalibri[_chiave(path)] = base64.b64encode(bytes(dati)).decode("ascii")
        settings.setValue("mac/segnalibri", segnalibri)
    except Exception:
        pass


def accedi(settings, path):
    """Riaccende il permesso su un file già scelto in passato. Vero se il file ora si può leggere."""
    if not nel_recinto():
        return True
    k = _chiave(path)
    if k in _aperti:
        return True
    b64 = (settings.value("mac/segnalibri", {}) or {}).get(k)
    if not b64:
        return os.access(path, os.R_OK)
    try:
        from Foundation import NSURL, NSData
        dati = NSData.dataWithBytes_length_(base64.b64decode(b64), len(base64.b64decode(b64)))
        url, vecchio, _err = NSURL.URLByResolvingBookmarkData_options_relativeToURL_bookmarkDataIsStale_error_(
            dati, 1 << 10, None, None, None)  # NSURLBookmarkResolutionWithSecurityScope
        if url is None or not url.startAccessingSecurityScopedResource():
            return False
        _aperti[k] = url
        if vecchio:
            ricorda(settings, path)
        return True
    except Exception:
        return False


def dimentica(settings, tenuti):
    """Toglie i segnalibri dei file che non sono più nei recenti."""
    if not nel_recinto():
        return
    segnalibri = dict(settings.value("mac/segnalibri", {}) or {})
    tieni = {_chiave(p) for p in tenuti}
    nuovi = {k: v for k, v in segnalibri.items() if k in tieni}
    if len(nuovi) != len(segnalibri):
        settings.setValue("mac/segnalibri", nuovi)


def cartella_appoggio():
    """Cartella per i file temporanei: nel recinto non si può creare un file accanto al PDF."""
    import tempfile
    return tempfile.gettempdir()
