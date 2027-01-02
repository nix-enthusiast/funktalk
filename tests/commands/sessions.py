#!/usr/bin/env python3
"""Sessions, as the website uses them: every input continues the image the last
one left. Also runs every example and guide program of the website."""
import html, os, pathlib, re, subprocess, sys, tempfile
from support import ROOT
import session

import host
HEAP, wasm, tiny = host.HEAP, host.VM, host.TINY
fresh = session.fresh(tiny)
library = session.library(fresh)
passed = failed = 0

class Session:
    def __init__(self):
        self.image = fresh

    def run(self, text, typed=""):
        try:
            image, _ = session.extend(self.image, text, library, HEAP)
        except session.CompileError as e:
            return session.message(e, text)
        with tempfile.TemporaryDirectory() as d:
            path = pathlib.Path(d, "s.image")
            path.write_bytes(image)
            r = subprocess.run(["wasmtime", "run", "--dir", f"{d}::/", wasm, "/s.image"],
                               input=typed, capture_output=True, text=True, timeout=30)
            if r.returncode == 0:
                self.image = path.read_bytes()
        return (r.stdout + r.stderr).strip()

def check(s, text, want, typed=""):
    global passed, failed
    got = s.run(text, typed)
    if want(got) if callable(want) else got == want:
        passed += 1
    else:
        failed += 1
        print(f"FAILED {text!r}\n  got  {got!r}\n  want {'something else' if callable(want) else repr(want)}")

s = Session()
for text, want in [
    ("1 + 2", "=> 3"),
    ("x = 20", ""),
    ("x * 2", "=> 40"),
    ("x = x + 1; x", "=> 21"),
    ("true ? { side = 1 }; side", "=> 1"),
    ("side", "=> 1"),
    ('{ error("bad") } & job; { <- job } !> { e | e.text }', '=> "bad"'),
    ("class Odd is Error { init: { self, n | self.n = n } text: { self | self.n + 1 } }", ""),
    ("error(Odd.init(3))", lambda got: got.startswith("Odd, and its text failed: ") and got.count("\n") < 3),
    ("class Odd2 is Odd { text: { self | self.n + \"!\" } }\nerror(Odd2.init(3))", lambda got: got.startswith("Odd2, and its text failed: cannot do 3 + ")),
    ("double: { n | n * 2 }", ""),
    ("double(x)", "=> 42"),
    ("double: { n, m | n * m }\ndouble(3, 4)", "=> 12"),
    ("double(3)", "double takes 2 arguments, not 1"),
    ("double = 3", "'double' is already the name of a function or class"),
    ("x: { 1 }", "x is already a variable"),
    ("local: { x = 1; x }\nlocal()", "=> 1"),
    ("x", "=> 21"),
    ("{ x = x + 1 }.value\nx", "=> 22"),
    ("x += 20", ""),
    ("class Foo is Open { }\nfoo = Foo.init(); foo.color = 3; foo.color", "=> 3"),
    ("class St { n: { 1 } n=: { old, new | new } k: { 4 } }", ""),
    ("St.n += 4", ""),
    ("St.n", "=> 5"),
    ("St.k = 5", "Bug: St has no k="),
    ("class Time { init: { self, t | self.t = t } }", ""),
    ("t = Time.init(5); [t.t, t.class]", "=> [5, Time]"),
    ("class Late is Time { }", ""),
    ("Late.init(3).t", "=> 3"),
    ("class Time { hi: { 1 } }", ""),
    ("Time.hi()", "=> 1"),
    ("(1..).map({ x | x })", "Bug: 1.. never ends. Loop with for, or use take(n)"),
    ("'a\\nb'", "=> \"a\\nb\""),
    ('"a\nb".lines', '=> ["a", "b"]'),
    ("2..4", "=> 2..4"),
    ("mood = @happy", ""),
    ('[mood == @happy, "happy".atom is mood]', "=> [true, true]"),
    ("ages = [n in [\"a\", \"b\"], a in 7.. | (n, a)].toMap(); ages += (\"c\", 1); ages", '=> ["a": 7, "b": 8, "c": 1]'),
    ("$ages", "=> 3"),
    ("Foo.addField(1, 2)", "Bug: Foo has no addField taking 2 values, but its objects do"),
    ("foo.colour", "Bug: Foo has no colour"),
    ("foo.text = 1", "Bug: Foo has a method text already"),
    ("foo.fields", '=> ["color": 3]'),
    ('printf("%x", [1])', "Bug: %x needs hex, and a list has none"),
    ('printf("%z", 1)', "Bug: %z means nothing here. For a percent sign write %%"),
    ("x -= 20; x", "=> 22"),
    ("parts = [1, 2]; seen = 0; next = { seen += 1; seen }; parts[next()] += next(); [parts, seen]", "=> [[3, 2], 2]"),
    ("nmae", "unknown name 'nmae'"),
    ("a = 1\nb = nope", "line 2: unknown name 'nope'"),
    ("a", "unknown name 'a'"),
    ("class Pet { init: { self, name | self.name = name } text: { self | self.name } }", ""),
    ("rex = Pet.init(\"Rex\")\nprint(rex)", "Rex"),
    ("class Pet { init: { self, name, age | self.age = age } }\nPet.init(\"Rex\", 3).age", "=> 3"),
    ("print(rex)", "Rex"),
    ("class Error { }", "Error belongs to the library, pick another name"),
    ("bad: { n | n / 0 }\nclass Box { go: { bad(1) } }\nBox.init().go()", "ZeroDivide: division by zero\n    in bad\n    in Box.go"),
    ("error(\"a\") !> { e | error(\"b\") }", "Error: b\ncaused by Error: a"),
    ("nil.foo", "Bug: nil has no foo"),
    ("{ me | { true }.while({ v <- me; v * 10 -> me }) } & times", ""),
    ("7 -> times", ""),
    ("<- times", "=> 70"),
    ("{ sleep(0.2); \"done\" } & job", ""),
    ("<- job", "=> \"done\""),
    ("Main: { print(\"main\") }", "main"),
    ("Main: { args | print(\"main\") }", "Main takes no parameters. The arguments are in std.env.args, after std = include(\"std\")"),
    ("list = []; 1.to(3000).for({ i | list.add([i, \"n\" + i]) })", ""),
    ("list.size", "=> 3000"),
    ("l = []; { true }.while({ l.add(\"abc\" + l.size) })", lambda out: "low space" in out or "out of memory" in out),
    ("l = nil; list = nil", ""),
    ("1.to(3000).map({ i | \"n\" + i }).size", "=> 3000"),
    ("x", "=> 22"),
]:
    check(s, text, want)
for names in (["core", "std"], ["std", "core"]):          # core.math and std.math are one module
    c = Session()
    for x in names:
        check(c, f'{x} = include("{x}")', "")
        check(c, f"help({x})", lambda out: out.startswith(x + ": ") and "  math " in out and ("  files " in out) == (x == "std"))
    check(c, "core.math.gcd(12, 18) + std.math.gcd(4, 6)", "=> 8")
    check(c, "core.files", "files is not in core, only in std")
    check(c, "class Dice is core.random.Random { }\nDice.init(1).int(3, 3)", "=> 3")
m = Session()
for text, want in [
    ('std = include("std")', ""),
    ("std.math.gcd(12, 18)", "=> 6"),
    ("math = std.math", ""),
    ("math.max(3, 9)", "=> 9"),
    ("[[4, 6]].map({ p | math.gcd(p[1], p[2]) })", "=> [2]"),
    ("half: { x | math.clamp(x / 2, 0, 10) }\nhalf(50)", "=> 10"),
    ("gcd = math.gcd\ngcd(8, 12)", "=> 4"),
    ("half(6)", "=> 3"),
    ("dice = std.random.seeded(1)\n[dice.int(1, 6)].all({ x | x < 7 })", "=> true"),
    ("dice.int(4, 4)", "=> 4"),
    ("class Loaded is std.random.Random { int: { self, a, b | b } }\nLoaded.init(3).int(1, 6)", "=> 6"),
    ("{ s | s.math.min(1, 2) }.value(std)", "=> 1"),
    ("start = std.time.now\nstart.year > 2000", "=> true"),
    ("co = std.continuations\nco.mark({ 1 + co.capture({ k | k.run(10) + k.run(20) }) })", "=> 32"),
    ("keep = co.mark({ co.capture({ k | k }) * 2 })", ""),
    ("keep.run(21)", "=> 42"),
    ("std = 5", "'std' is already the name of an include"),
    ("half = include(\"std\")", "'half' is already the name of a function or class"),
    ("dice = include(\"std\")", "dice is already a variable"),
    ("math.gdc(1, 2)", "math has no 'gdc', did you mean 'gcd'?"),
    ("math.gcd(1)", "gcd takes 2 arguments, not 1"),
    ("x = include(\"../secret.funk\")", "cannot include \"../secret.funk\" here, only \"std\" and \"core\""),
    ("x = include(\"greet\")", "cannot include \"greet\" here, only \"std\" and \"core\""),
    ("class Random { }\nRandom.init()\nstd.random.seeded(1).int(2, 2)", "=> 2"),
    ("std.random.seeded(1).int(3, 3)", "=> 3"),
    ('std = include("std")\nstd.math.pi > 3', "=> true"),
]:
    check(m, text, want)
h = Session()
for text, *wanted in [
    ("help()", "help(x) tells", "print printf"),
    ('std = include("std")\nhelp(std)', "math ", "files ", "Random numbers."),
    ("help(std.math)", "clamp(x, low, high)", "The greatest common divisor."),
    ("help(std.math.max)", "max(a, b)"),
    ("dice = std.random.seeded(1)\nhelp(dice)", "Random, a class", "int(low, high)"),
    ("help(5)", "sqrt"), ('help("a")', "split(letters)"), ("help([])", "reduce(start, block)"), ("help({ })", "while(block)"),
    ("help(Dictionary.new())", "values"), ("help(nil)", "nothing"), ("help(1 < 2)", "true or false"), ("help(print)", "new line"),
    ("## Barks.\nclass Dog {\n  ## Noise.\n  bark: { self, times | times }\n}\nhelp(Dog)", "Barks.", "bark(times)", "Noise."),
    ("help(Dog.init())", "Dog, a class"),
    ("## Twice.\n# Not this.\n##\n## More.\ndouble: { n | n * 2 }", ""),
    ("help(double)", "double(n) ", "Twice."),
    ("# Hidden\n### Hidden\nthree: { 3 }\nhelp(three)", "three"),
    ("std.math.zzz", "math has no 'zzz'. See help(std.math)"),
    ("{ 1 } & p\nhelp(p)", "waits for a value"),
    ("help: { 5 }\nhelp()", "=> 5"),
]:
    check(h, text, lambda out: all(w in out for w in wanted) and "Bug" not in out and not re.search("More|Not this|Hidden", out))
size = len(m.image)
for i in range(20):
    m.run('std = include("std")\nstd.math.gcd(4, 6)')
check(m, "gcd(8, 12)", lambda out: out == "=> 4" and len(m.image) < size + 1000)

# An image made from a project with its own files, continued at the prompt
with tempfile.TemporaryDirectory() as d:
    path = pathlib.Path(d, "p.image")
    pathlib.Path(d, "geo.funk").write_text("class Box { init: { self, w | self.w = w } bad: { self | self.w / 0 } }\narea: { w | w * w }\n")
    pathlib.Path(d, "p.funk").write_text('geo = include("geo.funk")\nshow: { print(geo.area(3)) }\nMain: { show() }\n')
    path.write_bytes(session.program(tiny, pathlib.Path(d, "p.funk")))
    s2 = Session()
    s2.image = path.read_bytes()
    check(s2, "geo.area(4)", "=> 16")
    check(s2, "geo.Box.init(2).w", "=> 2")
    check(s2, "geo.Box.init(2).bad()", f"ZeroDivide: division by zero\n    in Box.bad ({path.parent / 'geo.funk'}:1)")
    check(s2, "show()", "9")
other = Session()                               # what "Export image" does
s.run("{ sleep(0.2); \"travelled\" } & job\nprint(\"once\")")
other.image = session.extend(s.image, "", library, HEAP)[0]
check(other, "", "")
check(other, "<- job", "=> \"travelled\"")
for i in range(60):                             # nothing may pile up in the image
    s.run(f"x = {i}\nf: {{ n | n + {i} }}\nf(x)")
size = len(s.image)
for i in range(60):
    s.run(f"x = {i}\nf: {{ n | n + {i} }}\nf(x)")
check(s, "x", lambda out: out == "=> 59" and len(s.image) < size + 2000)

clean = lambda out: not re.search(r"Error: |Bug|unknown|line \d|pick another", out)
s = Session()
c = Session()
twice = (ROOT / "website/examples/16-continuations.funk").read_text()
for _ in range(2):                      # the button, pressed again
    check(c, twice, "start\n  the rest, with x = 10\nfirst run gave 11\n  the rest, with x = 20\nsecond run gave 21\nresult 32")
for p in sorted((ROOT / "website/examples").glob("*.funk")):
    check(s, p.read_text(), clean, "1\n2\n3\n4\n5\n6\n7\n8\n9\n10\n")
for text in re.findall(r"<pre>(.*?)</pre>", (ROOT / "website/index.html").read_text(), re.S):
    check(s, html.unescape(text), clean)

print(f"{passed} passed, {failed} failed")
sys.exit(failed > 0)
