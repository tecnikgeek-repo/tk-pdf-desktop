#!/bin/bash
# Prova il pacchetto con X11 su Ubuntu e Debian più nuovi di quello della build: installarsi, aprirsi e chiudersi
# senza errori, con le sole librerie di base e con quelle di un desktop completo. Serve Docker (c'è sui runner di
# GitHub); senza, si salta. File comune a tutti i software TK (copia di tk-software/librerie).
# Uso: bash linux/prova_x11.sh <file .deb o .AppImage> <argomenti>   (FOTO negli argomenti = file della schermata)
# PROVA_BASE="pacchetti…": librerie che il programma lascia apposta al sistema (tk-tv, per VLC).
set -euo pipefail
if ! command -v docker >/dev/null; then echo "== prova X11 saltata: manca Docker"; exit 0; fi
APP="$(readlink -f "$1")"; shift
DENTRO='
export DEBIAN_FRONTEND=noninteractive
for _ in 1 2 3 4 5; do apt-get update -qq -o APT::Update::Error-Mode=any && break; sleep 15; done   # rete dei runner a volte assente
apt-get install -y -qq -o Acquire::Retries=5 --no-install-recommends xvfb xauth libegl1 libgl1 libfontconfig1 libdbus-1-3 ca-certificates \
    $BASE $ALTRE >/dev/null 2>&1 || { echo "pacchetti di prova non installati"; exit 1; }
if [ "$TIPO" = deb ]; then
    cp /app /tmp/programma.deb
    apt-get install -y -qq -o Acquire::Retries=5 --no-install-recommends /tmp/programma.deb >/tmp/installa 2>&1 || {
        tail -n 15 /tmp/installa; echo "il .deb non si installa"; exit 1; }
    PROG="/usr/bin/$(dpkg-deb -f /tmp/programma.deb Package)"
else
    apt-get install -y -qq -o Acquire::Retries=5 --no-install-recommends libglib2.0-0 >/dev/null 2>&1 || \
        apt-get install -y -qq -o Acquire::Retries=5 --no-install-recommends libglib2.0-0t64 >/dev/null 2>&1
    export APPIMAGE_EXTRACT_AND_RUN=1
    PROG=/app
fi
export QT_DEBUG_PLUGINS=1 QT_QPA_PLATFORM=xcb XDG_SESSION_TYPE=x11
mkdir -p /tmp/prova
timeout 150 xvfb-run -a "$PROG" "${@//FOTO//tmp/prova/foto.png}" >/tmp/registro 2>&1 || { R=$?; grep -i "cannot open" /tmp/registro | sort -u | head; tail -n 8 /tmp/registro; echo "uscita $R"; exit 1; }
[ -s /tmp/prova/foto.png ] || ls /tmp/prova | grep -q . || { echo "nessuna schermata"; exit 1; }
'
case "$APP" in *.deb) TIPO=deb ;; *) TIPO=appimage ;; esac
DESKTOP="libxcb-icccm4 libxcb-image0 libxcb-keysyms1 libxcb-render-util0 libxcb-util1 libxkbcommon-x11-0 libxcb-cursor0"
CASI=("ubuntu:24.04:" "ubuntu:26.04:" "ubuntu:26.04:$DESKTOP")
[ "$TIPO" = deb ] && CASI+=("debian:12:" "debian:13:$DESKTOP")
for CASO in "${CASI[@]}"; do
    IMMAGINE="${CASO%:*}"; ALTRE="${CASO##*:}"
    NOME="$IMMAGINE $([ -n "$ALTRE" ] && echo completo || echo essenziale)"
    docker run --rm -e TIPO="$TIPO" -e ALTRE="$ALTRE" -e BASE="${PROVA_BASE:-}" -v "$APP:/app:ro" -v "$PWD:/sorgenti:ro" "$IMMAGINE" bash -c "$DENTRO" prova "$@" || {
        echo "PROVA X11 FALLITA: $NOME"; exit 1; }
    echo "   prova X11 OK: $NOME"
done
