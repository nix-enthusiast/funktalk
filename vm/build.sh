#!/usr/bin/env bash
# Build the 32-bit Spur stack VM as one WASI module with a fixed-size memory.
#
#   ./build.sh [out.wasm]
#
# Uses clang with wasi-libc, `nix develop .#vm` has both, and sets VMM_TREE
# to the source of the OpenSmalltalk VM.
# Sizes in bytes, except PAGES (Wasm pages, 64 KB each). Memory cannot grow.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
vm=$(cd "${VMM_TREE:?is not set, run this inside: nix develop .#vm}" && pwd)
out=${1:-stk.wasm}
: "${WASM_CC:=clang --target=wasm32-wasi}"
: "${PAGES:=20}" "${HEAP:=1048576}" "${EDEN:=16384}" "${STACK_PAGES:=4}" "${CSTACK:=32768}"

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
# WASM_CC is split on purpose: it is a command plus flags.
$WASM_CC -Os -fno-strict-aliasing -fwrapv -w \
  -Wno-implicit-function-declaration -Wno-int-conversion -Wno-incompatible-pointer-types \
  -DNDEBUG -DDEBUGVM=0 -DLSB_FIRST=1 -DHAVE_CONFIG_H -DMUSL -DSQUEAK_BUILTIN_PLUGIN -D_GNU_SOURCE \
  -DHEAP_BYTES="$HEAP" -DEDEN_BYTES="$EDEN" -DSTACK_PAGES="$STACK_PAGES" \
  -I"$here/shim" -I"$here" -I"$vm/platforms/minheadless/common" -I"$cross" -I"$vm/src/spur32.stack" \
  "$tmp/interp.c" "$here/sqWasm.c" \
  "$cross"/{sqNamedPrims,sqVirtualMachine,sqExternalSemaphores,sqHeapMap,sqTicker}.c \
  -Wl,--strip-all -Wl,--table-base=1024 -Wl,-z,stack-size="$CSTACK" \
  -Wl,--initial-memory=$((PAGES * 65536)) -Wl,--max-memory=$((PAGES * 65536)) \
  -o "$out"
ls -l "$out"
