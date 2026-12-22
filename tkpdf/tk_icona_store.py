"""Icona sul desktop per la versione Microsoft Store dei software TK (TecnikGeek).

Regola di Pietro, 22/12/2026: le app dello Store non mettono icone sul desktop, quindi al primo avvio
il programma ne crea una, UNA volta sola (se l'utente la cancella non torna). Il tasto «Icona sul Desktop»
delle Informazioni chiama crea() e la rifà quando serve.

Il collegamento punta all'app dello Store (shell:AppsFolder\\<famiglia>!<app>, come quando la si trascina
da Start), mai al .exe dentro WindowsApps, che cambia cartella a ogni aggiornamento. Solo ctypes: niente
PowerShell (con il Controllo intelligente delle app gira limitato) e niente librerie in più.

Copia identica in ogni programma: la sorgente è Dropbox/CLAUDE/tk-software/librerie/tk_icona_store.py.
"""
from __future__ import annotations

import os
import sys

__all__ = ["id_app", "crea", "primo_avvio"]


def id_app() -> str:
    """Identità dell'app dello Store (es. TecnikGeek.tk-pdf_gw7h2gwdznjpm!App); vuoto fuori dallo Store."""
    if sys.platform != "win32":
        return ""
    try:
        import ctypes
        n = ctypes.c_uint32(0)
        f = ctypes.windll.kernel32.GetCurrentApplicationUserModelId
        if f(ctypes.byref(n), None) != 122:  # 122 = c'è e serve spazio; 15703 = nessuna identità
            return ""
        b = ctypes.create_unicode_buffer(n.value)
        return b.value if f(ctypes.byref(n), b) == 0 else ""
    except (AttributeError, OSError):
        return ""


def _desktop() -> str:
    import ctypes
    b = ctypes.create_unicode_buffer(32768)
    if ctypes.windll.shell32.SHGetFolderPathW(None, 0x0010, None, 0, b) != 0 or not b.value:  # CSIDL_DESKTOPDIRECTORY
        raise OSError("cartella del desktop non trovata")
    return b.value


def crea(nome: str, descrizione: str = "") -> str:
    """Crea (o rifà) <Desktop>\\<nome>.lnk verso l'app dello Store. Restituisce il percorso; OSError se non riesce."""
    aumid = id_app()
    if not aumid:
        raise OSError("il programma non è la versione dello Store")
    import ctypes
    from ctypes import POINTER, byref, c_void_p, wintypes

    class GUID(ctypes.Structure):
        _fields_ = [("a", wintypes.DWORD), ("b", wintypes.WORD), ("c", wintypes.WORD), ("d", ctypes.c_ubyte * 8)]

    def guid(t):
        g = GUID()
        ctypes.oledll.ole32.CLSIDFromString(t, byref(g))
        return g

    def chiama(ptr, i, *args):
        tipi = [c_void_p] + [wintypes.LPCWSTR if isinstance(a, str) else type(a) if isinstance(a, ctypes._SimpleCData) else c_void_p for a in args]
        tab = ctypes.cast(ptr, POINTER(POINTER(c_void_p))).contents
        return ctypes.WINFUNCTYPE(ctypes.HRESULT, *tipi)(tab[i])(ptr, *args)  # HRESULT: un errore diventa OSError

    def libera(ptr):
        tab = ctypes.cast(ptr, POINTER(POINTER(c_void_p))).contents
        ctypes.WINFUNCTYPE(wintypes.ULONG, c_void_p)(tab[2])(ptr)

    percorso = os.path.join(_desktop(), nome + ".lnk")
    ole32 = ctypes.windll.ole32
    ole32.CoInitialize(None)  # già fatto da Qt: risponde «già pronto», va bene lo stesso
    pidl = c_void_p()
    hr = ctypes.windll.shell32.SHParseDisplayName("shell:AppsFolder\\" + aumid, None, byref(pidl), 0, None)
    if hr != 0 or not pidl:
        raise OSError("app dello Store non trovata nel menu Start")
    link, persist = c_void_p(), c_void_p()
    try:
        ctypes.oledll.ole32.CoCreateInstance(byref(guid("{00021401-0000-0000-C000-000000000046}")), None, 1,
                                             byref(guid("{000214F9-0000-0000-C000-000000000046}")), byref(link))
        chiama(link, 5, pidl)                    # IShellLinkW::SetIDList
        if descrizione:
            chiama(link, 7, descrizione[:259])   # SetDescription
        chiama(link, 0, byref(guid("{0000010B-0000-0000-C000-000000000046}")), byref(persist))  # IPersistFile
        chiama(persist, 6, percorso, wintypes.BOOL(True))  # Save
    finally:
        if persist:
            libera(persist)
        if link:
            libera(link)
        ole32.CoTaskMemFree(pidl)
    if not os.path.isfile(percorso):
        raise OSError("icona non salvata")
    return percorso


def primo_avvio(nome: str, descrizione: str = "", segno: str | None = None) -> bool:
    """Al primo avvio della versione Store crea l'icona sul desktop, una volta sola. Mai un errore a schermo.

    `segno` è il file che ricorda che l'icona è già stata fatta; di serie sta nei dati privati del pacchetto
    (LocalState), che restano con gli aggiornamenti e spariscono quando si disinstalla l'app.
    Restituisce True se l'icona è stata creata adesso.
    """
    if not id_app():
        return False
    try:
        if segno is None:
            segno = _segno_pacchetto(nome)
        if os.path.exists(segno):
            return False
        crea(nome, descrizione)
        os.makedirs(os.path.dirname(segno), exist_ok=True)
        with open(segno, "w", encoding="utf-8") as f:
            f.write("icona sul desktop creata al primo avvio\n")
        return True
    except (OSError, ValueError):
        return False  # si riprova al prossimo avvio; il tasto in Informazioni resta


def _segno_pacchetto(nome: str) -> str:
    """LocalState del pacchetto: non condiviso con la versione del sito né con altri programmi."""
    try:
        import ctypes
        from ctypes import byref, c_void_p, wintypes
        n = wintypes.UINT(0)
        f = ctypes.windll.kernel32.GetCurrentPackageFamilyName
        if f(byref(n), None) == 122:
            b = ctypes.create_unicode_buffer(n.value)
            if f(byref(n), b) == 0 and b.value:
                base = os.path.join(os.environ.get("LOCALAPPDATA", ""), "Packages", b.value, "LocalState")
                if os.path.isdir(base):
                    return os.path.join(base, "tk-icona-desktop.txt")
    except (AttributeError, OSError):
        pass
    return os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), "TecnikGeek", nome, "store-icona-desktop.txt")
