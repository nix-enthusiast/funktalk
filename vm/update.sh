#!/usr/bin/env bash
# Rebuild the VMs that everybody uses, the small one and the one with a screen, after a change in this folder.
#
#   nix develop .#vm -c vm/update.sh          then commit vm/prebuilt
#   vm/update.sh --check                      is it up to date?
#
# A Wasm module is the same on every system, so it is kept in git. That way nobody
# needs a C compiler to use FunkTalk.
set -euo pipefail
cd "$(dirname "$0")"
sources() { cat build.sh fix_interp.py plugins.py upstream.patch ./*.c ./*.h shim/*.h | { sha256sum 2>/dev/null || shasum -a 256; } | cut -d' ' -f1; }
if [ "${1:-}" = --check ]; then
  [ "$(sources)" = "$(cat prebuilt/sources.sha256)" ] ||
    { echo "vm/prebuilt is older than its sources, run: nix develop .#vm -c vm/update.sh" >&2; exit 1; }
  echo "vm/prebuilt is up to date"
  exit
fi
./build.sh prebuilt/funktalk.wasm
DESKTOP=1 ./build.sh prebuilt/desktop.wasm
sources > prebuilt/sources.sha256
