"""Do core.json and Python agree on random values, and are floats exact?"""
import json, pathlib, random, struct, subprocess, sys, tempfile

ROOT = pathlib.Path(__file__).parent.parent
PROGRAM = """
json = include("core").json
Main: {
  value = json.parse(read("in.json"))
  write("out.json", json.text(value)); write("pretty.json", json.pretty(value))
  write("floats.out", ""); read("floats.txt").lines.for({ l | append("floats.out", l.number.text + "\\n") })
}
"""
DEEP = """
json = include("core").json
Main: {
  deep = { n | [x in 1..n | "["].join("") + [x in 1..n | "]"].join("") }
  print(json.text(json.parse(deep(200))) == deep(200))
  { json.parse(deep(201)) } !> json.JsonError { e | print(e.text) }
  itself = [1]; itself.add(itself)
  { json.text(itself) } !> json.JsonError { e | print(e.text) }
}
"""
random.seed(7)

def text():
    return "".join(random.choice(["a", "b", "ç", '"', "\\", "\n", "\t", "\x01", "🤷🏻‍♂️", "e\u0301", " ", "/", "\u2028", "\x7f"]) for _ in range(random.randint(0, 8)))

def value(depth):
    kind = random.randint(0, 7 if depth else 5)
    if kind == 6:
        return [value(depth - 1) for _ in range(random.randint(0, 6))]
    if kind == 7:
        return {text(): value(depth - 1) for _ in range(random.randint(0, 6))}
    return [None, True, False, random.randint(-10 ** random.randint(1, 25), 10 ** 12), random.uniform(-1, 1) * 10 ** random.randint(-30, 30), text()][kind]

passed = failed = 0
def check(name, good):
    global passed, failed
    passed, failed = passed + good, failed + (not good)
    good or print("FAILED", name)

with tempfile.TemporaryDirectory() as folder:
    at = pathlib.Path(folder)
    (at / "p.funk").write_text(PROGRAM)
    for i in range(6):
        values = [value(4) for _ in range(60)]
        floats = [struct.unpack("d", random.randbytes(8))[0] for _ in range(300)] + [round(random.uniform(-1000, 1000), random.randint(0, 6)) for _ in range(200)] \
            + [10.0 ** random.randint(-20, 25), 5e-324, 1.7976931348623157e308, 0.1 + 0.2, 1 / 3]
        floats = [x for x in floats if x - x == 0]
        (at / "in.json").write_text(json.dumps(values, ensure_ascii=i % 2 == 0, indent=[None, 1][i % 3 == 0]))
        (at / "floats.txt").write_text("".join(f"{x!r}\n" for x in floats))
        r = subprocess.run([ROOT / "bin/funk", "p.funk"], cwd=at, capture_output=True, text=True, timeout=120)
        check(f"run {i}: {r.stdout}{r.stderr}", r.returncode == 0)
        if r.returncode == 0:
            check(f"text {i}", json.loads((at / "out.json").read_text()) == values)
            check(f"pretty {i}", json.loads((at / "pretty.json").read_text()) == values)
            check(f"floats {i}", [*map(float, (at / "floats.out").read_text().split())] == floats)
    (at / "p.funk").write_text(DEEP)
    r = subprocess.run([ROOT / "bin/funk", "p.funk"], cwd=at, capture_output=True, text=True, timeout=120)
    check("deep: " + r.stdout + r.stderr, r.stdout == "true\nline 1: too many lists and maps inside each other\n"
          "this has too many values inside each other, or it contains itself\n")
print(f"{passed} passed, {failed} failed")
sys.exit(failed > 0)
