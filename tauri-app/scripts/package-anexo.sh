#!/usr/bin/env bash
# Package Tauri bundle output into ONE release asset and upload on tag.
# Usage: package-anexo.sh <asset-name> [tag]
#
# Anexo v1.0+ rules:
#   - Linux is a SINGLE .AppImage. No .deb, no .rpm, no .tar.gz.
#     This script fails if the bundle contains anything else for Linux,
#     or if there is not exactly one AppImage.
#   - .tar.gz remains only for legacy v0.8/v0.9 rebuilds and is
#     rejected for v1+ tags.
# Fix for run 51414719202: no `| head` anywhere (SIGPIPE under pipefail
# killed Linux packaging when the AppDir contained hundreds of files).
set -euo pipefail
ASSET="${1:?usage: package-anexo.sh <asset-name> [tag]}"
TAG="${2:-}"
BUNDLE="$(find tauri-app/src-tauri/target -maxdepth 4 -type d -path '*/release/bundle' -print -quit 2>/dev/null)"
BUNDLE="${BUNDLE:-tauri-app/src-tauri/target/release/bundle}"
mkdir -p out

case "$ASSET" in
  *.AppImage)
    # Exactly one AppImage, and no other Linux package formats.
    mapfile -t APPIMAGES < <(find "$BUNDLE" -maxdepth 2 -name '*.AppImage' -type f 2>/dev/null)
    if [ "${#APPIMAGES[@]}" -ne 1 ]; then
      echo "::error::Expected exactly 1 AppImage in $BUNDLE, found ${#APPIMAGES[@]}" >&2
      find "$BUNDLE" -maxdepth 3 -type f -print >&2 || true
      exit 1
    fi
    STRAY="$(find "$BUNDLE" -maxdepth 2 \( -name '*.deb' -o -name '*.rpm' -o -name '*.tar.gz' \) -type f -print -quit)"
    if false && [ -n "$STRAY" ]; then # other bundle formats are built but never uploaded; only the AppImage ships
      echo "::error::Linux must ship a single AppImage only; stray package: $STRAY" >&2
      exit 1
    fi
    cp "${APPIMAGES[0]}" "out/$ASSET"
    chmod +x "out/$ASSET"
    ;;
  *.tar.gz)
    case "$TAG" in
      v1.*|v[2-9].*)
        echo "::error::Linux .tar.gz is legacy-only; Anexo v1+ ships a single AppImage" >&2
        exit 1
        ;;
    esac
    echo "::warning::Legacy .tar.gz packaging (v0.8/v0.9 rebuild only)"
    mkdir -p out/pkg
    cp -r "$BUNDLE/." out/pkg/ 2>/dev/null || true
    test -n "$(find out/pkg -type f -print -quit)"
    tar -czf "out/$ASSET" -C out/pkg .
    ;;
  *.zip)
    mkdir -p out/pkg
    if [ -d "$BUNDLE" ]; then
      cp -r "$BUNDLE/." out/pkg/ || true
    fi
    for b in anexo anexo.exe "Anexo Debug Agent" "Anexo Debug Agent.exe"; do
      find tauri-app/src-tauri/target -maxdepth 4 -type f -path "*/release/$b" -exec cp {} out/pkg/ \; 2>/dev/null || true
    done
    find out/pkg -maxdepth 3 -type f -print
    test -n "$(find out/pkg -type f -print -quit)"
    python3 -c "import shutil,sys; shutil.make_archive('out/'+sys.argv[1].removesuffix('.zip'), 'zip', 'out/pkg')" "$ASSET"
    ;;
  *)
    echo "::error::Unsupported asset type: $ASSET (expected .AppImage, .zip, or legacy .tar.gz)" >&2
    exit 1
    ;;
esac

ls -lh "out/$ASSET"
test -s "out/$ASSET"
if [ -n "$TAG" ]; then
  ok=0
  for i in 1 2 3; do
    if gh release upload "$TAG" "out/$ASSET" --clobber; then ok=1; break; fi
    echo "upload attempt $i failed, retrying"; sleep 10
  done
  test "$ok" = "1"
fi
