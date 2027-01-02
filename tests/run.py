#!/usr/bin/env python3
"""Runs the tests. Needs python3 (3.11 or newer), git and wasmtime, on any system.

  tests/run.py                  all of them
  tests/run.py core parser      only those with one of these words in their path
  tests/run.py --list           what there is

Every .funk, .st and .py file in a folder here is a test, so a new one needs no list. It
passes if its exit code is 0, and its last line is shown. Each runs in an empty folder of its
own. tests/data/ has files that tests use.

With FUNK_BIN=folder they test the funk and disco in there, such as those of release/pack.py."""
import argparse, concurrent.futures, os, pathlib, subprocess, sys, tempfile, time

if sys.version_info < (3, 11):      # such as Apple's. The Nix shell knows a better one
    better = os.environ.pop("FUNK_PYTHON", None)
    if not better:
        sys.exit("the tests need Python 3.11 or newer, or: nix develop -c tests/run.py")
    os.execv(better, [better, *sys.argv])

HERE = pathlib.Path(__file__).resolve().parent
LONGEST = 600               # seconds

def tests():
    return sorted(p for p in HERE.glob("*/**/*") if p.suffix in (".funk", ".st", ".py")
                  and not {"data", "__pycache__"} & set(p.relative_to(HERE).parts))

def name(path):
    return path.relative_to(HERE).with_suffix("").as_posix()

def run(path):
    packed = os.environ.get("FUNK_BIN")
    if path.suffix == ".py":
        command = [sys.executable, path]
    elif packed:
        command = [pathlib.Path(packed, "funk"), path]
    else:
        command = [sys.executable, HERE.parent / "tools/funk.py", path]
    with tempfile.TemporaryDirectory(prefix="funk-test-", ignore_cleanup_errors=True) as folder:
        folder = os.path.realpath(folder)
        env = os.environ | {"HOME": folder, "PYTHONPATH": str(HERE), "PYTHONUTF8": "1", "PYTHONDONTWRITEBYTECODE": "1"}
        start = time.monotonic()
        try:
            r = subprocess.run([*map(str, command)], cwd=folder, env=env, timeout=LONGEST,
                               stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
            code, out = r.returncode, r.stdout
        except subprocess.TimeoutExpired as e:
            code, out = 1, (e.stdout or b"") + f"\nstopped after {LONGEST} seconds".encode()
        return code == 0, out.decode(errors="replace").strip(), time.monotonic() - start

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("words", nargs="*", help="run only the tests with one of these in their path")
    ap.add_argument("-l", "--list", action="store_true", help="only show the names of the tests")
    ap.add_argument("-j", "--jobs", type=int, default=min(os.cpu_count() or 1, 8), help="how many at the same time")
    a = ap.parse_args()
    if "FUNK_BIN" in os.environ:        # the tests run in other folders
        os.environ["FUNK_BIN"] = os.path.abspath(os.environ["FUNK_BIN"])
    sys.stdout.reconfigure(encoding="utf-8")
    chosen = [t for t in tests() if not a.words or any(w in name(t) for w in a.words)]
    if not chosen:
        sys.exit("there is no such test, see tests/run.py --list")
    if a.list:
        return print(*map(name, chosen), sep="\n")
    width, bad, start = max(len(name(t)) for t in chosen), [], time.monotonic()
    with concurrent.futures.ThreadPoolExecutor(max(a.jobs, 1)) as pool:
        for test, (good, out, seconds) in zip(chosen, pool.map(run, chosen)):
            print(f"{'ok    ' if good else 'FAILED'}  {name(test):{width}}  {seconds:5.1f} s  {out.rpartition(chr(10))[2]}", flush=True)
            if not good:
                bad.append(test)
                print("\n".join("        " + line for line in out.splitlines()[-40:]))
    print(f"\n{len(chosen) - len(bad)} of {len(chosen)} passed in {time.monotonic() - start:.0f} s")
    if bad:
        sys.exit("failed: " + " ".join(map(name, bad)))

if __name__ == "__main__":
    main()
