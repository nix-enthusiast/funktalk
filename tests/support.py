"""What the tests in Python share. tests/run.py makes it possible to import this."""
import os, pathlib, subprocess, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA = ROOT / "tests/data"
PACKED = os.environ.get("FUNK_BIN")          # a folder with the programs of release/pack.py
FUNK = [os.path.join(PACKED, "funk")] if PACKED else [sys.executable, str(ROOT / "tools/funk.py")]
DISCO = [os.path.join(PACKED, "disco")] if PACKED else [sys.executable, str(ROOT / "tools/disco.py")]
sys.path.insert(0, str(ROOT / "tools"))

passed = failed = 0

def check(what, got, want):
    """Is it exactly this?"""
    report(what, got == want, got, want)

def has(what, got, part):
    """Is this a part of it? Python's own errors never are what we want."""
    report(what, part in got and "Traceback" not in got, got, part)

def report(what, good, got, want):
    global passed, failed
    passed, failed = passed + bool(good), failed + (not good)
    if not good:
        print(f"FAILED {what}\n--- got\n{show(got)}\n--- wanted\n{show(want)}")

def show(value):
    return value.rstrip("\n") if isinstance(value, str) else repr(value)

def done():
    print(f"{passed} passed, {failed} failed")
    sys.exit(failed > 0)

class Result(str):
    """Everything a program wrote, without the last line end, and its exit code."""
    code = 0
    @property
    def last(self):
        return self.rpartition("\n")[2]

def run(command, *args, input="", cwd=None, **env):
    """Runs a command to its end. More names are environment variables."""
    r = subprocess.run([*command, *map(str, args)], input=input, cwd=cwd, env=os.environ | env, text=True, timeout=300,
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    out = Result(r.stdout.removesuffix("\n"))
    out.code = r.returncode
    return out

def funk(*args, **options):
    return run(FUNK, *args, **options)
def disco(*args, **options):
    return run(DISCO, *args, **options)

def write(path, text):
    """Writes a file, with the folders it needs."""
    path = pathlib.Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, newline="\n")
