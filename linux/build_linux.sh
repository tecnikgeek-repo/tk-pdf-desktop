#!/bin/bash
# Crea dist/tk-pdf-<versione>-<arch>.deb (Ubuntu 22.04+, Debian 12+). Da eseguire su Linux (Ubuntu di casa o runner di GitHub).
# Uso: bash linux/build_linux.sh
# Usa al massimo METÀ dei processori (JOBS per cambiarlo): con tutti, sul PC di casa la memoria si riempie.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
export JOBS="${JOBS:-$(( $(nproc) / 2 > 0 ? $(nproc) / 2 : 1 ))}"  # esportato: dopo taskset nproc vede già la metà
if [ -z "${TK_BUILD_LIMITATA:-}" ] && command -v taskset >/dev/null; then
    export TK_BUILD_LIMITATA=1
    exec nice -n 10 taskset -c "0-$(( JOBS - 1 ))" bash "$0" "$@"
fi
ARCH="$(uname -m)"
PY="${PYTHON:-python3}"
VERSION="$($PY -c "import re;print(re.search(r'VERSION = \"(.+)\"', open('tkpdf/__init__.py').read()).group(1))")"
export OMP_THREAD_LIMIT="$JOBS"
echo "== tk-pdf $VERSION per Linux ($ARCH), $JOBS processori"

$PY -m venv .venv-linux
# shellcheck disable=SC1091
source .venv-linux/bin/activate
python -m pip install --quiet --upgrade pip
python -m pip install --quiet "pyside6-essentials==6.11.*" "pymupdf==1.28.*" certifi pyinstaller

mkdir -p dist build
echo "== Tesseract (riconoscimento del testo): preso dai pacchetti Ubuntu, non installato"
bash linux/prepara_tesseract.sh build/tesseract
echo "== prova dell'OCR (testo italiano con accenti e prezzi, posizioni delle parole)"
TK_TESSERACT_DIR="$ROOT/build/tesseract" python tests/verifica_ocr.py | tail -n 1

if [ "${SKIP_SMOKE_TEST:-0}" != "1" ]; then
    echo "== collaudo delle funzioni (tests/smoke.py)"
    TKPDF_DATI="$(mktemp -d)" QT_QPA_PLATFORM=offscreen python tests/smoke.py > "dist/test-smoke-linux-$ARCH.txt" 2>&1 || {
        tail -n 40 "dist/test-smoke-linux-$ARCH.txt"; echo "COLLAUDO FALLITO"; exit 1; }
    tail -n 3 "dist/test-smoke-linux-$ARCH.txt"
    grep -q "^ERRORI: \[\]$" "dist/test-smoke-linux-$ARCH.txt" || { echo "COLLAUDO FALLITO: errori nelle funzioni"; exit 1; }
fi

echo "== icona"
QT_QPA_PLATFORM=offscreen python -c "
import sys; sys.path.insert(0, '.')
from PySide6.QtGui import QGuiApplication
app = QGuiApplication([])
from tkpdf.icon import render_icon
assert render_icon(512).save('build/tk-pdf-512.png')"

bash linux/librerie_x11.sh

echo "== programma"
rm -rf build/tk-pdf-linux dist/tk-pdf
pyinstaller --noconfirm --clean --workpath build/tk-pdf-linux linux/tk-pdf-linux.spec
# versioni esatte dei componenti di questo pacchetto in coda a COMPONENTI.txt
python - "dist/tk-pdf/_internal/licenze/COMPONENTI.txt" <<'EOF'
import sys, ssl, importlib.metadata as m
with open(sys.argv[1], "a", encoding="utf-8") as f:
    f.write("\nVERSIONI ESATTE IN QUESTO PACCHETTO (Linux)\n")
    f.write("Python %s\n%s\n" % (sys.version.split()[0], ssl.OPENSSL_VERSION))
    for n in ("pyside6_essentials", "shiboken6", "pymupdf", "certifi", "pyinstaller"):
        f.write("%s %s\n" % (n, m.version(n)))
EOF

echo "== pacchetto .deb"
# Tesseract accanto all'eseguibile (tkpdf/ocr_linux.py lo cerca lì: /usr/lib/tk-pdf/tesseract), con i permessi di esecuzione
cp -a build/tesseract dist/tk-pdf/tesseract
mkdir -p build/deb
cat > build/deb/tk-pdf.desktop <<'FINE'
[Desktop Entry]
Type=Application
Name=tk-pdf
GenericName=Lettore PDF
Comment=Lettore ed editor PDF: leggi, annota, firma e modifica i PDF (TecnikGeek)
Exec=tk-pdf %U
TryExec=/usr/bin/tk-pdf
Icon=tk-pdf
Terminal=false
Categories=Office;Viewer;Graphics;
Keywords=pdf;firma;annota;modifica;unisci;scansione;
MimeType=application/pdf;image/png;image/jpeg;image/tiff;
StartupWMClass=tk-pdf
FINE
OUT="$(bash linux/crea_deb.sh dist/tk-pdf tk-pdf "$VERSION" build/deb/tk-pdf.desktop build/tk-pdf-512.png | tail -n 1)"
[ -f "$OUT" ] || { echo "CREAZIONE DEB FALLITA"; exit 1; }

# le prove partono dal programma installato col .deb (serve sudo senza password: runner di GitHub o Ubuntu di casa)
echo "== installazione del .deb"
sudo -n apt-get install -y -q --allow-downgrades -o DPkg::Lock::Timeout=120 "$OUT" > build/installa-deb.log 2>&1 || {
    tail -n 20 build/installa-deb.log; echo "INSTALLAZIONE DEL DEB FALLITA"; exit 1; }
PROG=/usr/bin/tk-pdf

echo "== selftest (dal programma installato)"
SHOT="$ROOT/dist/selftest-linux-$ARCH.png"
TXT="$ROOT/dist/selftest-linux-$ARCH.txt"
rm -f "$SHOT" "$TXT"
QT_QPA_PLATFORM="${QT_QPA_PLATFORM:-offscreen}" timeout 90 "$PROG" "$ROOT/tests/prova.pdf" --selftest "$SHOT" || true
[ -f "$SHOT" ] || { echo "SELFTEST FALLITO: il programma non si avvia"; exit 1; }
cat "$TXT"; echo
grep -q "^OK" "$TXT" || { echo "SELFTEST FALLITO: componenti mancanti nel pacchetto"; exit 1; }

echo "== OCR dal programma installato (Tesseract in /usr/lib/tk-pdf/tesseract)"
OCR_OUT="$ROOT/dist/ocr-linux-$ARCH.txt"
rm -f "$OCR_OUT"
timeout 90 "$PROG" --ocr-test "$ROOT/tests/ocr-it.png" "$OCR_OUT" || true
python tests/verifica_ocr.py "$OCR_OUT" || { echo "TEST OCR FALLITO"; exit 1; }

bash linux/prova_x11.sh "$OUT" /sorgenti/tests/prova.pdf --selftest FOTO

if [ "${SKIP_UPDATE_TEST:-0}" != "1" ]; then
    echo "== test aggiornamento automatico (.deb firmato, installato dal programma)"
    WORK="$(mktemp -d)"
    chmod 755 "$WORK"
    NUOVO="$(DEB_USCITA="$WORK" bash linux/crea_deb.sh dist/tk-pdf tk-pdf 99.0.0 build/deb/tk-pdf.desktop build/tk-pdf-512.png | tail -n 1)"
    SHA="$(sha256sum "$NUOVO" | cut -d' ' -f1)"
    SIZE="$(stat -c %s "$NUOVO")"
    MANIFEST="$WORK/tk-pdf.json"
    printf '{"version":"99.0.0","notes":["test"],"linux-deb-%s":{"url":"file://%s","sha256":"%s","size":%s}}' \
        "$ARCH" "$NUOVO" "$SHA" "$SIZE" > "$MANIFEST"
    # aggiornamenti firmati: chiave usa e getta solo per questo test (la vera resta sul PC di Pietro)
    read -r SEME PUB <<< "$(python mac/firma_aggiornamenti.py prova)"
    TK_FIRMA_SEME_PROVA="$SEME" python mac/firma_aggiornamenti.py firma --slug tk-pdf "$MANIFEST"
    export TKPDF_DATI="$WORK/dati"
    # prima la prova contraria: manifest firmato con un'altra chiave = rifiutato
    read -r _ ALTRA <<< "$(python mac/firma_aggiornamenti.py prova)"
    TK_AGGIORNAMENTI_PROVA="$ALTRA" "$PROG" --update-test "file://$MANIFEST" --no-relaunch || true
    grep -q "rifiutato" "$TKPDF_DATI/update-test.log" || { cat "$TKPDF_DATI/update-test.log"; echo "TEST FIRMA FALLITO: accettato con la chiave sbagliata"; exit 1; }
    TK_AGGIORNAMENTI_PROVA="$PUB" TK_DEB_PROVA_SUDO=1 "$PROG" --update-test "file://$MANIFEST" --no-relaunch
    INSTALLATA=""
    for _ in $(seq 1 180); do
        INSTALLATA="$(dpkg-query -W -f='${Version}' tk-pdf 2>/dev/null || true)"
        [ "$INSTALLATA" = "99.0.0" ] && grep -q "^fine" "$TKPDF_DATI/aggiornamento.log" 2>/dev/null && break
        sleep 1
    done
    cat "$TKPDF_DATI/update-test.log" "$TKPDF_DATI/aggiornamento.log" 2>/dev/null || true
    unset TKPDF_DATI
    [ "$INSTALLATA" = "99.0.0" ] || { echo "TEST AGGIORNAMENTO FALLITO (installata: $INSTALLATA)"; exit 1; }
    sudo -n apt-get install -y -q --allow-downgrades -o DPkg::Lock::Timeout=120 "$OUT" > /dev/null 2>&1
    rm -rf "$WORK"
    echo "   aggiornamento OK (.deb 99.0.0 installato dal programma, firma sbagliata rifiutata)"
fi
# fuori da GitHub (Ubuntu di casa) il pacchetto della prova non resta installato: TK_TIENI_DEB=1 per tenerlo
if [ -z "${GITHUB_ACTIONS:-}" ] && [ "${TK_TIENI_DEB:-0}" != "1" ]; then sudo -n apt-get remove -y -q tk-pdf >/dev/null 2>&1 || true; fi
echo "== Pronto $OUT"
