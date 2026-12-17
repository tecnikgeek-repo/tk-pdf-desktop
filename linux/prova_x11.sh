#!/bin/bash
# Prova l'AppImage con X11 su Ubuntu più nuovi di quello della build: aprirsi e chiudersi senza errori, con le sole
# librerie di base e con quelle di un desktop completo. Serve Docker (c'è sui runner di GitHub); senza, si salta.
# File comune a tutti i software TK (copia di tk-software/librerie).
# Uso: bash linux/prova_x11.sh <AppImage> <argomenti>   (FOTO negli argomenti = file della schermata di prova)
# PROVA_BASE="pacchetti…": librerie che il programma lascia apposta al sistema (tk-tv, per VLC).
set -euo pipefail
if ! command -v docker >/dev/null; then echo "== prova X11 saltata: manca Docker"; exit 0; fi
APP="$(readlink -f "$1")"; shift
DENTRO='
apt-get update -qq
apt-get install -y -qq --no-install-recommends xvfb xauth libegl1 libgl1 libfontconfig1 libdbus-1-3 ca-certificates \
    libglib2.0-0 $BASE $ALTRE >/dev/null 2>&1 || { echo "pacchetti di prova non installati"; exit 1; }
export APPIMAGE_EXTRACT_AND_RUN=1 QT_DEBUG_PLUGINS=1 QT_QPA_PLATFORM=xcb XDG_SESSION_TYPE=x11
mkdir -p /tmp/prova
timeout 150 xvfb-run -a /app "${@//FOTO//tmp/prova/foto.png}" >/tmp/registro 2>&1 || { R=$?; grep -i "cannot open" /tmp/registro | sort -u | head; tail -n 8 /tmp/registro; echo "uscita $R"; exit 1; }
[ -s /tmp/prova/foto.png ] || ls /tmp/prova | grep -q . || { echo "nessuna schermata"; exit 1; }
'
DESKTOP="libxcb-icccm4 libxcb-image0 libxcb-keysyms1 libxcb-render-util0 libxcb-util1 libxkbcommon-x11-0 libxcb-cursor0"
for CASO in "24.04:" "26.04:" "26.04:$DESKTOP"; do
    V="${CASO%%:*}"; ALTRE="${CASO#*:}"
    NOME="Ubuntu $V $([ -n "$ALTRE" ] && echo completo || echo essenziale)"
    docker run --rm -e ALTRE="$ALTRE" -e BASE="${PROVA_BASE:-}" -v "$APP:/app:ro" -v "$PWD:/sorgenti:ro" "ubuntu:$V" bash -c "$DENTRO" prova "$@" || {
        echo "PROVA X11 FALLITA: $NOME"; exit 1; }
    echo "   prova X11 OK: $NOME"
done
