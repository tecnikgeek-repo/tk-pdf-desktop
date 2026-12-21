#!/bin/bash
# Versione del Mac App Store: un solo pacchetto per i Mac Intel e Apple (universal2), nel recinto di Apple,
# firmato e pronto da inviare. Gira sul runner macOS di GitHub (workflow mac-store.yml).
# Variabili: TKPDF_BUILD (numero di build, sempre crescente), MAS_* e ASC_* (firma e invio, dai segreti).
# Uso: bash mac/build_store.sh [prova]   («prova» = senza firma vera né invio)
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
MODO="${1:-vero}"
VERSION="$(sed -n 's/^VERSION = "\(.*\)"/\1/p' tkpdf/__init__.py)"
export TKPDF_STORE=1 TKPDF_ARCH=universal2 TKPDF_BUILD="${TKPDF_BUILD:-1}"
echo "== tk-pdf $VERSION per il Mac App Store (build $TKPDF_BUILD, $MODO)"

echo "== Python universale (python.org)"
PYV="$(curl -fsS https://www.python.org/ftp/python/ | grep -o '3\.13\.[0-9]*/' | tr -d / | sort -t. -k3 -n -r | while read -r v; do
    curl -fsI "https://www.python.org/ftp/python/$v/python-$v-macos11.pkg" >/dev/null 2>&1 && { echo "$v"; break; }; done)"
[ -n "$PYV" ] || { echo "PYTHON NON TROVATO"; exit 1; }
curl -fsSL -o /tmp/python.pkg "https://www.python.org/ftp/python/$PYV/python-$PYV-macos11.pkg"
sudo installer -pkg /tmp/python.pkg -target / >/dev/null
PY="/Library/Frameworks/Python.framework/Versions/3.13/bin/python3.13"
lipo -archs "$PY"
rm -rf .venv-store
"$PY" -m venv .venv-store
# shellcheck disable=SC1091
source .venv-store/bin/activate
python -m pip install --quiet --upgrade pip
python -m pip install --quiet "pyside6-essentials==6.11.*" certifi pyinstaller delocate \
    pyobjc-core pyobjc-framework-Vision

echo "== PyMuPDF universale (unione dei pacchetti Intel e Apple)"
W="$(mktemp -d)"
for piatt in macosx_11_0_arm64 macosx_10_15_x86_64; do
    python -m pip download --quiet --only-binary=:all: --no-deps --platform "$piatt" "pymupdf==1.28.*" -d "$W/$piatt"
done
delocate-merge "$W"/macosx_11_0_arm64/*.whl "$W"/macosx_10_15_x86_64/*.whl -w "$W/uni"
python -m pip install --quiet "$W"/uni/*.whl

echo "== icona"
python tools_make_icon.py --iconset
iconutil -c icns assets/tk-pdf.iconset -o assets/tk-pdf.icns

echo "== app"
rm -rf build dist
pyinstaller --noconfirm --clean mac/tk-pdf-mac.spec
APP="dist/TK PDF.app"
for lang in it en fr es ru zh-Hans; do
    mkdir -p "$APP/Contents/Resources/$lang.lproj"
    printf 'CFBundleDisplayName = "tk-pdf";\nCFBundleName = "tk-pdf";\n' >"$APP/Contents/Resources/$lang.lproj/InfoPlist.strings"
done
LIC="$APP/Contents/Resources/licenze"
[ -f "$LIC/COMPONENTI.txt" ] || { echo "MANCANO LE LICENZE NEL PACCHETTO"; exit 1; }
python - "$LIC/COMPONENTI.txt" <<'EOF'
import sys, ssl, importlib.metadata as m
with open(sys.argv[1], "a", encoding="utf-8") as f:
    f.write("\nVERSIONI ESATTE IN QUESTO PACCHETTO (macOS, Mac App Store)\n")
    f.write("Python %s\n%s\n" % (sys.version.split()[0], ssl.OPENSSL_VERSION))
    for n in ("pyside6_essentials", "shiboken6", "pymupdf", "certifi", "pyobjc-core", "pyobjc-framework-Vision"):
        f.write("%s %s\n" % (n, m.version(n)))
EOF

echo "== ogni parte del programma deve girare sia su Intel sia su Apple"
MANCA=0
while IFS= read -r -d '' f; do
    if file -b "$f" | grep -q "Mach-O"; then
        a="$(lipo -archs "$f" 2>/dev/null || true)"
        case "$a" in *x86_64*arm64*|*arm64*x86_64*) ;; *) echo "   solo [$a]: ${f#"$APP"/}"; MANCA=1 ;; esac
    fi
done < <(find "$APP" -type f -print0)
[ "$MANCA" = 0 ] || { echo "PACCHETTO NON UNIVERSALE"; exit 1; }
echo "   tutto universale"

# firma: prima le librerie, poi le cartelle .framework, per ultima l'app con i permessi del recinto
firma_tutto() {
    local id="$1" permessi="$2"
    while IFS= read -r -d '' f; do
        file -b "$f" | grep -q "Mach-O" && codesign --force --sign "$id" "$f"
    done < <(find "$APP/Contents/Frameworks" "$APP/Contents/Resources" -type f -print0)
    while IFS= read -r -d '' fw; do
        codesign --force --sign "$id" "$fw"
    done < <(find "$APP/Contents/Frameworks" -type d -name "*.framework" -print0)
    codesign --force --sign "$id" --entitlements "$permessi" "$APP"
    codesign --verify --strict --deep --verbose=2 "$APP"
}

avvia_prova() {  # $1 = file dello schermo; vero se l'app si è avviata e l'ha scritto
    rm -f "$1"
    "$APP/Contents/MacOS/TK PDF" "$ROOT/tests/prova.pdf" --selftest "$1" &
    local pid=$!
    for _ in $(seq 1 90); do kill -0 "$pid" 2>/dev/null || break; sleep 1; done
    kill "$pid" 2>/dev/null || true
    [ -f "$1" ]
}

echo "== prova nel recinto (firma provvisoria)"
firma_tutto - mac/store/permessi-prova.plist
CONT="$HOME/Library/Containers/it.pietrodefilippis.tkpdf/Data"
# nel recinto l'app scrive solo nella sua cartella: lo schermo della prova va lì
SHOT="$CONT/tmp/selftest.png"
mkdir -p dist/prove
if avvia_prova "$SHOT" || avvia_prova "$SHOT"; then
    cp "$SHOT" dist/prove/selftest-arm64.png
    echo "   l'app si avvia nel recinto (cartella $CONT)"
else
    ls -la "$CONT" 2>/dev/null || true
    log show --last 3m --predicate 'sender == "Sandbox"' 2>/dev/null | tail -30 || true
    echo "PROVA NEL RECINTO FALLITA"; exit 1
fi
if arch -x86_64 /usr/bin/true 2>/dev/null; then
    rm -f "$SHOT"
    arch -x86_64 "$APP/Contents/MacOS/TK PDF" "$ROOT/tests/prova.pdf" --selftest "$SHOT" & pid=$!
    for _ in $(seq 1 120); do kill -0 "$pid" 2>/dev/null || break; sleep 1; done
    kill "$pid" 2>/dev/null || true
    if [ -f "$SHOT" ]; then cp "$SHOT" dist/prove/selftest-x86_64.png; echo "   parte Intel OK"
    else echo "PARTE INTEL NON PARTITA"; exit 1; fi
fi
echo "== OCR nel recinto (Apple Vision)"
cp tests/ocr.png "$CONT/tmp/ocr.png"
"$APP/Contents/MacOS/TK PDF" --ocr-test "$CONT/tmp/ocr.png" "$CONT/tmp/ocr.txt" || true
grep -q "OCR" "$CONT/tmp/ocr.txt" 2>/dev/null || { echo "TEST OCR FALLITO"; exit 1; }
echo "   OCR OK"

if [ "$MODO" = "prova" ]; then
    echo "== prova finita (niente firma vera)"
    exit 0
fi

echo "== firma vera"
KC="$RUNNER_TEMP/firma.keychain-db"
security create-keychain -p tk "$KC"
security set-keychain-settings -lut 3600 "$KC"
security unlock-keychain -p tk "$KC"
for n in APP INSTALLER; do
    v="MAS_P12_$n"
    printf '%s' "${!v}" | base64 --decode >"$RUNNER_TEMP/$n.p12"
    security import "$RUNNER_TEMP/$n.p12" -k "$KC" -P "$MAS_P12_PASS" -T /usr/bin/codesign -T /usr/bin/productbuild
done
security set-key-partition-list -S apple-tool:,apple:,codesign: -s -k tk "$KC" >/dev/null
security list-keychains -d user -s "$KC" $(security list-keychains -d user | tr -d '"')
ID_APP="$(security find-identity -v -p codesigning "$KC" | sed -n 's/.*"\(Apple Distribution: [^"]*\)".*/\1/p' | head -1)"
ID_PKG="$(security find-identity -v "$KC" | sed -n 's/.*"\(3rd Party Mac Developer Installer: [^"]*\)".*/\1/p' | head -1)"
[ -n "$ID_APP" ] && [ -n "$ID_PKG" ] || { security find-identity -v "$KC"; echo "CERTIFICATI NON TROVATI"; exit 1; }
printf '%s' "$MAS_PROFILO" | base64 --decode >"$APP/Contents/embedded.provisionprofile"
firma_tutto "$ID_APP" mac/store/permessi.plist
codesign -d --entitlements - "$APP" 2>/dev/null | grep -q app-sandbox || { echo "PERMESSI MANCANTI"; exit 1; }

PKG="dist/tk-pdf-$VERSION-mac-app-store.pkg"
productbuild --component "$APP" /Applications --sign "$ID_PKG" "$PKG"
echo "== creato $PKG ($(du -h "$PKG" | cut -f1))"

echo "== controllo e invio ad Apple"
mkdir -p "$HOME/.appstoreconnect/private_keys"
printf '%s' "$ASC_KEY_P8" >"$HOME/.appstoreconnect/private_keys/AuthKey_$ASC_KEY_ID.p8"
xcrun altool --validate-app -f "$PKG" -t macos --apiKey "$ASC_KEY_ID" --apiIssuer "$ASC_ISSUER_ID"
if [ "${TKPDF_INVIA:-0}" = "1" ]; then
    xcrun altool --upload-app -f "$PKG" -t macos --apiKey "$ASC_KEY_ID" --apiIssuer "$ASC_ISSUER_ID"
    echo "== inviato"
fi
security delete-keychain "$KC"
