#!/usr/bin/env bash
# Package Tauri bundle output into one release asset and upload on tag.
# Usage: package-debugagent.sh <asset-name> [tag]
# Fix for run 51414719202: Linux packaging died instantly because
# `ls -R out/pkg | head -80` under pipefail SIGPIPEs when the Linux
# AppDir contains hundreds of files. No `| head` anywhere here.
set -x
ASSET="$1"
TAG="${2:-}"
mkdir -p out/pkg
if [ -d tauri-app/src-tauri/target/release/bundle ]; then
  cp -r tauri-app/src-tauri/target/release/bundle/. out/pkg/ || true
fi
for b in ai-qa-agent-tauri ai-qa-agent-tauri.exe DebugAgent DebugAgent.exe; do
  cp "tauri-app/src-tauri/target/release/$b" out/pkg/ 2>/dev/null || true
done
find out/pkg -maxdepth 3 -type f -print
test -n "$(find out/pkg -type f -print -quit)"
case "$ASSET" in
  *.tar.gz) tar -czf "out/$ASSET" -C out/pkg . ;;
  *) python -c "import shutil,sys; shutil.make_archive('out/'+sys.argv[1].replace('.zip',''), 'zip', 'out/pkg')" "$ASSET" ;;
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
