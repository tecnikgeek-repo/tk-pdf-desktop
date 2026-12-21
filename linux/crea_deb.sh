#!/bin/bash
# Crea il pacchetto .deb (Ubuntu 22.04+ e Debian 12+) di un software TK dalla cartella di PyInstaller.
# File comune a tutti i software TK (copia IDENTICA in linux/ di ogni repo, originale in tk-software/librerie).
#
# Uso: bash linux/crea_deb.sh <cartella programma> <pacchetto> <versione> <file .desktop> <icona png> [eseguibile]
#   cartella programma = dist/<nome> di PyInstaller; eseguibile = nome del file dentro (predefinito = pacchetto)
#   DEB_DIPENDENZE="libvlc5, …"  pacchetti di sistema in più che il programma usa (es. tk-tv per VLC)
#   DEB_USCITA=<cartella>         dove scrivere il .deb (predefinito dist)
#   DEB_LICENZA="…"               riga della licenza in /usr/share/doc (predefinito AGPL; i software privati la cambiano)
# Esce: <uscita>/<pacchetto>-<versione>-<arch>.deb e ne stampa il percorso nell'ultima riga.
#
# Dentro il pacchetto:
#   /usr/lib/<pacchetto>/            il programma; .tk-deb dice a tk_linux.py che gira dal .deb
#   /usr/lib/<pacchetto>/tk-aggiorna installa un aggiornamento (solo un .deb di questo stesso pacchetto)
#   /usr/bin/<pacchetto>             comando che avvia il programma
#   /usr/share/applications/…        voce nel menu, /usr/share/icons/hicolor/… icona
#   /usr/share/polkit-1/actions/…    finestra della password in italiano per l'aggiornamento
# Il programma si aggiorna da solo (tk_linux.applica_aggiornamento): scarica il .deb firmato e lo installa con pkexec.
set -euo pipefail
SORGENTE="$(readlink -f "$1")"; PKG="$2"; VER="$3"; DESKTOP="$(readlink -f "$4")"; ICONA="$(readlink -f "$5")"
ESEGUIBILE="${6:-$PKG}"
[ -x "$SORGENTE/$ESEGUIBILE" ] || { echo "CREA DEB: manca $SORGENTE/$ESEGUIBILE"; exit 1; }
[ -f "$DESKTOP" ] && [ -f "$ICONA" ] || { echo "CREA DEB: mancano il file .desktop o l'icona"; exit 1; }
[[ "$PKG" =~ ^[a-z0-9][a-z0-9.+-]+$ ]] || { echo "CREA DEB: nome pacchetto non valido: $PKG"; exit 1; }
case "$(uname -m)" in x86_64) ARCH=amd64 ;; aarch64|arm64) ARCH=arm64 ;; *) echo "CREA DEB: architettura $(uname -m)"; exit 1 ;; esac
USCITA="$(readlink -f "${DEB_USCITA:-dist}")"
mkdir -p "$USCITA"
OUT="$USCITA/$PKG-$VER-$ARCH.deb"

# campi presi dal file .desktop del programma
campo() { sed -n "s/^$1=//p" "$DESKTOP" | head -n 1; }
NOME="$(campo Name)"; COMMENTO="$(campo Comment)"; ICON_ID="$(campo Icon)"; DESKTOP_ID="$(basename "$DESKTOP" .desktop)"
[ -n "$ICON_ID" ] || ICON_ID="$DESKTOP_ID"
AZIONE="it.tecnikgeek.$(echo "$PKG" | tr -c 'a-z0-9\n' '.').aggiorna"

RADICE="$(mktemp -d)"
trap 'rm -rf "$RADICE"' EXIT
mkdir -p "$RADICE/DEBIAN"
mkdir -p "$RADICE/usr/lib"
mkdir -p "$RADICE/usr/bin"
mkdir -p "$RADICE/usr/share/applications"
mkdir -p "$RADICE/usr/share/polkit-1/actions"
mkdir -p "$RADICE/usr/share/doc/$PKG"
cp -a "$SORGENTE" "$RADICE/usr/lib/$PKG"
printf '%s\n' "$PKG" > "$RADICE/usr/lib/$PKG/.tk-deb"

cat > "$RADICE/usr/bin/$PKG" <<EOF
#!/bin/sh
exec /usr/lib/$PKG/$ESEGUIBILE "\$@"
EOF

cat > "$RADICE/usr/lib/$PKG/tk-aggiorna" <<EOF
#!/bin/sh
# Installa l'aggiornamento di $PKG. Lo avvia il programma con pkexec dopo averne verificato la firma e l'impronta;
# accetta solo un .deb di questo stesso pacchetto.
set -eu
F="\$(readlink -f "\${1:-}")"
[ -f "\$F" ] || { echo "file dell'aggiornamento mancante"; exit 2; }
[ "\$(dpkg-deb -f "\$F" Package 2>/dev/null)" = "$PKG" ] || { echo "il file non è un aggiornamento di $PKG"; exit 3; }
export DEBIAN_FRONTEND=noninteractive
# se Ubuntu sta già installando qualcosa (aggiornamenti automatici) aspetta fino a 5 minuti che finisca
apt-get install -y -q --allow-downgrades -o DPkg::Lock::Timeout=300 "\$F"
EOF

cp "$DESKTOP" "$RADICE/usr/share/applications/$DESKTOP_ID.desktop"
# icona nella cartella hicolor della sua misura vera (larghezza letta dall'intestazione del PNG);
# se la misura non è una di quelle di hicolor va in /usr/share/pixmaps, dove il menu la trova lo stesso
LATO="$(od -An -tu1 -j16 -N4 "$ICONA" | awk '{print $1*16777216+$2*65536+$3*256+$4}')"
case "$LATO" in
    16|22|24|32|48|64|96|128|256|512) DIR_ICONA="$RADICE/usr/share/icons/hicolor/${LATO}x${LATO}/apps" ;;
    *) DIR_ICONA="$RADICE/usr/share/pixmaps" ;;
esac
mkdir -p "$DIR_ICONA"
cp "$ICONA" "$DIR_ICONA/$ICON_ID.png"

cat > "$RADICE/usr/share/polkit-1/actions/$AZIONE.policy" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE policyconfig PUBLIC "-//freedesktop//DTD PolicyKit Policy Configuration 1.0//EN"
 "http://www.freedesktop.org/standards/PolicyKit/1/policyconfig.dtd">
<policyconfig>
  <vendor>TecnikGeek</vendor>
  <vendor_url>https://pietrodefilippis.it</vendor_url>
  <action id="$AZIONE">
    <description>Aggiornamento di $NOME</description>
    <message>Per installare la nuova versione di $NOME serve la password del computer</message>
    <icon_name>$ICON_ID</icon_name>
    <defaults>
      <allow_any>auth_admin</allow_any>
      <allow_inactive>auth_admin</allow_inactive>
      <allow_active>auth_admin_keep</allow_active>
    </defaults>
    <annotate key="org.freedesktop.policykit.exec.path">/usr/lib/$PKG/tk-aggiorna</annotate>
  </action>
</policyconfig>
EOF

cat > "$RADICE/usr/share/doc/$PKG/copyright" <<EOF
$NOME - TecnikGeek (https://pietrodefilippis.it)
Licenza: ${DEB_LICENZA:-GNU AGPL v3 o successive}. Le librerie incluse hanno le loro licenze (vedi la finestra Informazioni).
EOF

# permessi puliti: cartelle e programmi 755, file 644 (PyInstaller lascia quelli del runner)
find "$RADICE" -type d -exec chmod 755 {} +
find "$RADICE/usr" -type f -exec chmod go-w,a+r {} +
chmod 755 "$RADICE/usr/bin/$PKG" "$RADICE/usr/lib/$PKG/tk-aggiorna" "$RADICE/usr/lib/$PKG/$ESEGUIBILE"
chmod 644 "$RADICE/usr/share/applications/$DESKTOP_ID.desktop" "$RADICE/usr/lib/$PKG/.tk-deb"

DIPENDENZE="libc6 (>= 2.35), pkexec | policykit-1, libegl1, libfontconfig1, libdbus-1-3, libglib2.0-0 | libglib2.0-0t64"
[ -n "${DEB_DIPENDENZE:-}" ] && DIPENDENZE="$DIPENDENZE, $DEB_DIPENDENZE"
cat > "$RADICE/DEBIAN/control" <<EOF
Package: $PKG
Version: $VER
Architecture: $ARCH
Maintainer: TecnikGeek <https://pietrodefilippis.it/contatti>
Installed-Size: $(du -sk "$RADICE/usr" | cut -f1)
Depends: $DIPENDENZE
Recommends: gnome-keyring
Section: misc
Priority: optional
Homepage: https://pietrodefilippis.it/software/
Description: $NOME - ${COMMENTO:-software TecnikGeek}
 $NOME di TecnikGeek per Ubuntu e Debian.
 Si aggiorna da solo: quando esce una versione nuova la scarica, ne controlla
 la firma e chiede la password del computer per installarla.
EOF

# alla rimozione: via le voci del menu scritte dal programma nelle cartelle degli utenti (puntano a /usr/bin/$PKG)
cat > "$RADICE/DEBIAN/postrm" <<EOF
#!/bin/sh
set -e
if [ "\$1" = "remove" ] || [ "\$1" = "purge" ]; then
    for f in /home/*/.local/share/applications/$DESKTOP_ID.desktop /root/.local/share/applications/$DESKTOP_ID.desktop \
             /home/*/.config/autostart/$DESKTOP_ID.desktop; do
        [ -f "\$f" ] && grep -q '^X-TecnikGeek=1' "\$f" && grep -q '/usr/bin/$PKG' "\$f" && rm -f "\$f" || true
    done
fi
exit 0
EOF
chmod 755 "$RADICE/DEBIAN/postrm"

rm -f "$OUT"
dpkg-deb --root-owner-group -Zxz -z6 --build "$RADICE" "$OUT" >/dev/null
dpkg-deb --info "$OUT" | sed -n 's/^ *\(Package\|Version\|Installed-Size\|Depends\):/   \1:/p'
echo "== Creato $OUT ($(du -h "$OUT" | cut -f1))"
echo "$OUT"
