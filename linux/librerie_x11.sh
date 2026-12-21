#!/bin/bash
# Librerie che Qt chiede sotto X11, da mettere nel programma (pacchetto .deb): prese dai pacchetti Ubuntu, non installate.
# File comune a tutti i software TK (copia di tk-software/librerie): si lancia dalla radice del programma.
# Lascia in build/x11/lib le librerie (le include il .spec) e in build/x11/licenze i testi originali.
# libxkbcommon-x11 va sempre insieme alla libxkbcommon della stessa versione: con una coppia spaiata Qt può bloccarsi.
set -euo pipefail
echo "== librerie di Qt per X11, dai pacchetti Ubuntu"
rm -rf build/x11 && mkdir -p build/x11/lib build/x11/licenze
for P in libxcb-cursor0 libxcb-icccm4 libxcb-image0 libxcb-keysyms1 libxcb-render-util0 libxcb-shape0 libxcb-util1 \
         libxcb-xkb1 libxkbcommon-x11-0 libxkbcommon0; do
    (cd build/x11 && apt-get download "$P" >/dev/null && dpkg-deb -x "$P"_*.deb "$P") || { echo "MANCA $P"; exit 1; }
    for F in build/x11/"$P"/usr/lib/*/*.so.?; do cp -L "$F" build/x11/lib/; done
    cp -L "build/x11/$P/usr/share/doc/$P/copyright" "build/x11/licenze/$P-copyright.txt"
done
ls build/x11/lib
