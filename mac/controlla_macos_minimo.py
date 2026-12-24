"""Ferma la build se nell'app c'è una libreria che chiede un macOS più nuovo di quello dichiarato in Info.plist.

Uso: python mac/controlla_macos_minimo.py dist/tk-desk.app
"""
import os
import plistlib
import struct
import sys

MACH_O = 0xFEEDFACF
FAT = 0xCAFEBABE
CPU = {"arm64": 0x0100000C, "x86_64": 0x01000007}
LC_VERSION_MIN_MACOSX = 0x24
LC_BUILD_VERSION = 0x32


def minimo(percorso, cpu):
    """(maggiore, minore) richiesto dal file per quel processore, None se non è un programma Mach-O."""
    with open(percorso, "rb") as fh:
        testa = fh.read(8)
        if len(testa) < 8:
            return None
        inizio = 0
        if struct.unpack(">I", testa[:4])[0] == FAT:
            for _ in range(struct.unpack(">I", testa[4:])[0]):
                tipo, _sotto, dove, _lungo, _allinea = struct.unpack(">5I", fh.read(20))
                if tipo == cpu:
                    inizio = dove
                    break
            else:
                return None
        fh.seek(inizio)
        intestazione = fh.read(32)
        if len(intestazione) < 32 or struct.unpack("<I", intestazione[:4])[0] != MACH_O:
            return None
        quanti, lungo = struct.unpack("<II", intestazione[16:24])
        comandi = fh.read(lungo)
    pos = 0
    for _ in range(quanti):
        comando, misura = struct.unpack("<II", comandi[pos:pos + 8])
        if comando in (LC_VERSION_MIN_MACOSX, LC_BUILD_VERSION):
            salto = 8 if comando == LC_VERSION_MIN_MACOSX else 12
            v = struct.unpack("<I", comandi[pos + salto:pos + salto + 4])[0]
            return v >> 16, (v >> 8) & 255
        pos += misura
    return None


def main():
    app = sys.argv[1]
    with open(os.path.join(app, "Contents", "Info.plist"), "rb") as fh:
        dichiarato = tuple(int(x) for x in plistlib.load(fh)["LSMinimumSystemVersion"].split(".")[:2])
    cpu = CPU[sys.argv[2] if len(sys.argv) > 2 else os.uname().machine]
    troppo_nuovi, contati = [], 0
    for cartella, _, nomi in os.walk(app):
        for nome in nomi:
            percorso = os.path.join(cartella, nome)
            if os.path.islink(percorso):
                continue
            v = minimo(percorso, cpu)
            if v:
                contati += 1
                if v > dichiarato:
                    troppo_nuovi.append((v, os.path.relpath(percorso, app)))
    if not contati:
        sys.exit("NESSUNA LIBRERIA CONTROLLATA")
    for v, nome in sorted(troppo_nuovi):
        print("   chiede macOS %d.%d: %s" % (v[0], v[1], nome))
    if troppo_nuovi:
        sys.exit("CI SONO LIBRERIE PIÙ NUOVE DI macOS %d.%d" % dichiarato)
    print("   %d librerie, tutte da macOS %d.%d in su" % ((contati,) + dichiarato))


if __name__ == "__main__":
    main()
