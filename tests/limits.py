#!/usr/bin/env python3
"""Programs at the edges of the bytecode: every length of jump, methods, numbers
and constants of every size, blocks with many variables.

  nix develop -c python3 tests/limits.py"""
import pathlib, subprocess, sys, tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
source, calls = [], []

def test(name, block, *cases):
    """Each case is the arguments and the wanted answer."""
    source.append(f"{name}: {block}")
    calls.extend((f"{name}({args})", want) for args, want in cases)

def join(f, items, by="; "):
    return by.join(map(f, items))

for n in [*range(12), *range(60, 66), *range(83, 88), *range(126, 131), 300, 2500]:
    steps = "; ".join(["t = t + a"] * n) or "t"
    test(f"if{n}", f"{{ x, a | t = 0; x > 0 ? {{ {steps}; t = t + 1 }} ! {{ t = -5; {steps} }}; t }}",
         ("1, 2", 2 * n + 1), ("0, 3", 3 * n - 5))
    test(f"loop{n}", f"{{ k, a | t = 0; i = 0; {{ i < k }}.while({{ i = i + 1; {steps} }}); t }}", ("3, 2", 6 * n))
    test(f"block{n}", f"{{ a | g = {{ b | t = 0; {steps}; t + b }}; g(7) }}", ("2", 2 * n + 7))

for i, n in enumerate([0, 1, 2, 127, 128, 255, 256, 257, 32767, 32768, 32769, 2**30 - 1, 2**30, 2**40]):
    test(f"number{i}", f"{{ {n} }}", ("", n))
    test(f"minus{i}", f"{{ -{n} }}", ("", -n))

test("constants", "{ t = 0; %s; t }" % join(lambda i: f"t = t + {100000 + i}", range(700)),
     ("", sum(range(100000, 100700))))
test("names", "{ x | %s; x }" % join(lambda i: f"x = step{i}(x)", range(400)), ("0", 400))
source += [f"step{i}: {{ x | x + 1 }}" for i in range(400)]

for n in 5, 7, 8, 9, 11, 12, 13, 14, 20, 40:
    v = [f"v{i}" for i in range(n)]
    total, numbers = sum(range(n)), ", ".join(map(str, range(n)))
    if n < 15:
        test(f"params{n}", f"{{ {', '.join(v)} | g = {{ x | {' + '.join(v)} + x }}; g(100) }}", (numbers, total + 100))
    test(f"shared{n}", "{ %s; g = { %s }; g(); g(); %s }" % (
        join(lambda i: f"v{i} = {i}", range(n)), join(lambda x: f"{x} = {x} + 1", v), " + ".join(v)), ("", total + 2 * n))
    source.append("class Has%d {\n init: { self | %s }\n more: { self | %s; self }\n sum: { self | %s }\n}" % (
        n, join(lambda i: f"self.v{i} = {i}", range(n)), join(lambda x: f"self.{x} = self.{x} + 1", v),
        join(lambda x: f"self.{x}", v, " + ")))
    calls.append((f"Has{n}.init().more().sum()", total + n))

source.append('check: { got, want, call | got == want ? { 1 } ! { print("FAILED", call, "got", got, "want", want); 0 } }')
parts = [calls[i:i + 20] for i in range(0, len(calls), 20)]
for i, part in enumerate(parts):
    source.append(f"part{i}: {{ {join(lambda c: f'check({c[0]}, {c[1]}, {chr(34)}{c[0]}{chr(34)})', part, ' + ')} }}")
source.append(f'Main: {{ print({join(lambda i: f"part{i}()", range(len(parts)), " + ")}, "passed of {len(calls)}") }}')

with tempfile.TemporaryDirectory() as d:
    path = pathlib.Path(d, "limits.funk")
    path.write_text("\n".join(source))
    out = subprocess.run([ROOT / "bin/funk", path], capture_output=True, text=True)
print((out.stdout + out.stderr).strip()[-3000:])
sys.exit(out.stdout.strip() != f"{len(calls)} passed of {len(calls)}")
