#!/usr/bin/env python3
"""Turn one of VMMaker's plugins into C that a WebAssembly VM can call.

usage: plugins.py Name Name.c > out.c

Wasm checks the type of every indirect call, and the VM calls primitives as
void(void). The generated ones answer a number, so each gets a small wrapper.
"""
import re, sys

name, path = sys.argv[1:]
source = open(path).read()
table = re.search(rf"void\*\s*{name}_exports\[\]\[3\] = \{{(.*?)\n\}};", source, re.S)
if not table:
    sys.exit(f"plugins.py: {name} has no table of exports")
entries = re.findall(r'\{\(void\*\)_m, "([^"]*)", \(void\*\)(\w+)\}', table[1])
# These are called by the VM or by other plugins, with their own types.
raw = {"getModuleName", "setInterpreter", "initialiseModule", "shutdownModule", "moduleUnloaded"}
raw |= {f for _, f in entries if not re.search(rf"^{f}\(void\)$", source, re.M)}
if name == "BitBltPlugin":
    raw |= {"loadBitBltFrom", "copyBitsFromtoat"}
entries.sort(key=lambda e: e[1] != "setInterpreter")

print(f'#include "{path}"')
print("typedef struct { char *plugin, *name; void *function; } WasmExport;")
for _, f in entries:
    if f not in raw:
        print(f"static void wasm_{f}(void) {{ {f}(); }}")
print(f"WasmExport {name}_table[] = {{")
for text, f in entries:
    print(f'\t{{ "{name}", "{text}", (void *){f if f in raw else "wasm_" + f} }},')
print("\t{ 0, 0, 0 }\n};")
