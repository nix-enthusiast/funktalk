"""Does funkc cut programs into the same tokens as the compiler in Python?"""
import pathlib, shutil, subprocess, sys, tempfile

ROOT = pathlib.Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import funktalk, host

passed = failed = 0

def check(name, got, want):
    global passed, failed
    if got == want:
        passed += 1
        return
    failed += 1
    i = next((i for i, (a, b) in enumerate(zip(got, want)) if a != b), min(len(got), len(want)))
    print(f"FAILED {name}, line {i + 1}: got {got[i:i + 1]}, wanted {want[i:i + 1]}")

def expected(text):
    """One line for each token: line, is it the first there, kind, text"""
    try:
        parser = funktalk.Parser(text, "x")
    except funktalk.CompileError as e:
        return ["funkc: line " + BETTER.get(text, str(e).removeprefix("x:"))]
    out = []
    for t in parser.toks:
        kind = {"int": "whole", "ident": "name", "string": "raw" if t.text[:1] == "'" else "text", "eof": "end"}.get(t.kind, t.kind)
        if t.kind == "op" or t.kind == "ident" and t.text in funktalk.WORDS:
            kind = t.text
        text = "" if t.kind == "eof" else t.text
        out.append(f"{t.line} {int(t.nl or t is parser.toks[0])} {kind} {text.encode().hex()}")
    return out

def tokens(text):
    (tmp / "x.funk").write_text(text)
    r = subprocess.run([ROOT / "bin/funk", "funkc.image", "--tokens", "x.funk"], cwd=tmp, capture_output=True, text=True, timeout=120)
    return (r.stdout + r.stderr).splitlines()

BETTER = {        # funkc says it more clearly
    "@ red": "1: @ needs a name, such as @red",
    "@1": "1: @ needs a name, such as @red",
    "5 ❤️ 3": "1: unexpected character '❤️'",
}
ODD = [
    "", "\n\n", "a", "# only this", "a\n# and this", "a # b\n#c\n  ## d\ne",
    "1..3 1.5 1. 1.x 1e5 1e-5 1e 1e+ 1.5e3 1.5e 1_000 1_0.5 0xff 0b1 0o17 0x 0 00 16r1e5 36rFUNK 3r 10x1 0xg 1.5.2",
    "a+=1 a//=2 a<<=3 a<<b a|>b a!>b !=x ==y <-z ->z ... .. . $a a|b a||b a!!b",
    'x = "a\\"b" + \'c"d\' y', '"a\nb" (c)\nd', '"a\\\nb" c', "'a\n\nb'\nc", '@red @"two words" @\'x\' @"a\nb" c',
    "and andy or xor is iss nil nill self selfie class clas fals false falxe super ret return returm",
    "çay ça", "gülçin = 1", "a_b __c d9 _", '"❤️ ç" x "😀"', "a\tb\r\nc",
]
WRONG = ['"abc', "a\nb 'c\nd", "x = ~3", "a\n\n  ` b", "@ red", "@1", "5 ❤️ 3", 'a "b\\"']

with tempfile.TemporaryDirectory() as folder:
    tmp = pathlib.Path(folder)
    (tmp / "funkc.image").write_bytes(host.compile_program([ROOT / "funkc/src/main.funk"]))
    for file in sorted(ROOT.rglob("*.funk")):
        check(file.relative_to(ROOT), tokens(file.read_text()), expected(file.read_text()))
    for text in ODD + WRONG:
        check(repr(text), tokens(text), expected(text))
print(f"{passed} passed, {failed} failed")
sys.exit(failed > 0)
