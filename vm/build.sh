#!/usr/bin/env bash
# Build the 32-bit Spur stack VM as one WASI module with a fixed-size memory.
#
#   ./build.sh [out.wasm]
#
# Uses clang with wasi-libc, `nix develop .#vm` has both, and sets VMM_TREE
# to the source of the OpenSmalltalk VM.
# Sizes in bytes, except PAGES (Wasm pages, 64 KB each). Memory cannot grow, but see
# DESKTOP=1 below.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
vm=$(cd "${VMM_TREE:?is not set, run this inside: nix develop .#vm}" && pwd)
out=${1:-stk.wasm}
: "${WASM_CC:=clang --target=wasm32-wasi}"
if [[ ${DESKTOP:-} ]]; then            # may grow, to half a gigabyte
  : "${PAGES:=128}" "${MAX_PAGES:=8192}" "${EDEN:=4194304}" "${STACK_PAGES:=50}" "${CSTACK:=1048576}"
fi
: "${PAGES:=20}" "${MAX_PAGES:=$PAGES}" "${HEAP:=1048576}" "${EDEN:=16384}" "${STACK_PAGES:=4}" "${CSTACK:=32768}"

tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT

# Work on copies, the checkout stays untouched.
mkdir -p "$tmp/platforms/Cross"
cp -R "$vm/platforms/Cross/vm" "$tmp/platforms/Cross/vm"
chmod -R u+w "$tmp"
(cd "$tmp" && patch -s -p1) < "$here/upstream.patch"
cross=$tmp/platforms/Cross/vm

python3 "$here/fix_interp.py" "$vm/src/spur32.stack/interp.c" > "$tmp/interp.c"

# --table-base: the VM reads function pointers below 520 as quick-primitive
# numbers. In Wasm they are table indexes counted from 1, so start higher.
# With DESKTOP=1 the VM also draws and reads a mouse and a keyboard, see desktop.c.
plugins=()
if [[ ${DESKTOP:-} ]]; then
  plugins=(-DDESKTOP -DVM_PROXY_MAJOR=1 -DVM_PROXY_MINOR=17 -DHAVE_DIRENT_H=1 -DHAVE_TM_GMTOFF=1 -I"$tmp" -I"$vm/platforms/Cross/plugins/FilePlugin" -I"$vm/platforms/unix/plugins/FilePlugin")
  for p in BitBltPlugin VectorEnginePlugin MiscPrimitivePlugin LargeIntegers FilePlugin \
           B2DPlugin FloatArrayPlugin Matrix2x3Plugin ZipPlugin; do
    python3 "$here/plugins.py" $p "$vm/src/plugins/$p/$p.c" > "$tmp/$p.wasm.c"
    echo "PLUGIN($p)" >> "$tmp/plugins.h"
    plugins+=("$tmp/$p.wasm.c")
  done
  plugins+=("$vm/platforms/Cross/plugins/FilePlugin/sqFilePluginBasicPrims.c" "$vm/platforms/unix/plugins/FilePlugin/sqUnixFile.c")
fi

# WASM_CC is split on purpose: it is a command plus flags.
$WASM_CC -Os -fno-strict-aliasing -fwrapv -w \
  -Wno-implicit-function-declaration -Wno-int-conversion -Wno-incompatible-pointer-types \
  -DNDEBUG -DDEBUGVM=0 -DLSB_FIRST=1 -DHAVE_CONFIG_H -DMUSL -DSQUEAK_BUILTIN_PLUGIN -D_GNU_SOURCE \
  -DHEAP_BYTES="$HEAP" -DEDEN_BYTES="$EDEN" -DSTACK_PAGES="$STACK_PAGES" \
  -I"$here/shim" -I"$here" -I"$vm/platforms/minheadless/common" -I"$cross" -I"$vm/src/spur32.stack" \
  "$tmp/interp.c" "$here/sqWasm.c" \
  ${plugins[@]+"${plugins[@]}"} \
  "$cross"/{sqNamedPrims,sqVirtualMachine,sqExternalSemaphores,sqHeapMap,sqTicker}.c \
  ${STRIP--Wl,--strip-all} -Wl,--table-base=1024 -Wl,-z,stack-size="$CSTACK" \
  -Wl,--initial-memory=$((PAGES * 65536)) -Wl,--max-memory=$((MAX_PAGES * 65536)) \
  -o "$out"
ls -l "$out"
