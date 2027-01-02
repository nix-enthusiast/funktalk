#!/usr/bin/env -S uv run --managed-python --script
# /// script
# requires-python = "==3.13.*"
# dependencies = ["pyinstaller==6.22.3"]
# ///
"""Packs funk and disco with Python and wasmtime, so that they run where neither is installed.

  uv run --managed-python release/pack.py 0.1.0

makes dist/funktalk-0.1.0-aarch64-macos.tar.gz, or what this system is called, and leaves the
same folder unpacked beside it. uv brings a Python that runs on old and new systems alike and
has no readline under the GPL. disco still needs git for libraries from git."""
import ast, compileall, hashlib, importlib.util, io, os, pathlib, platform, py_compile, shutil, subprocess, sys, tarfile, \
    tempfile, urllib.request, zipfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
DIST = ROOT / "dist"
WASMTIME = "52.0.1"
SYSTEMS = {         # Python's names -> ours and wasmtime's, and the checksum of wasmtime
    ("Linux", "x86_64"): ("x86_64-linux", "d9ba28a44c5eef07c6ca9290264433087895a601aef48ba7ea37d92922fdca9b"),
    ("Linux", "aarch64"): ("aarch64-linux", "58149ae79333e859908004dfeeac34648bf47b69a82e255a7971693365f829ca"),
    ("Darwin", "arm64"): ("aarch64-macos", "3b4db97627b6f58737f9fda994a861a49a38044382eaf357625233361fa57ef3"),
    ("Windows", "AMD64"): ("x86_64-windows", "7dd398f6c5347d5f0b421fb13c3805ee0e1c08198d2fc499cdcedb539bb986c6"),
}

def wasmtime(system, checksum, folder):
    """Puts wasmtime and its license into the folder."""
    windows = system.endswith("windows")
    name = f"wasmtime-v{WASMTIME}-{system}"
    url = f"https://github.com/bytecodealliance/wasmtime/releases/download/v{WASMTIME}/{name}.{'zip' if windows else 'tar.xz'}"
    with urllib.request.urlopen(url) as r:
        data = r.read()
    if hashlib.sha256(data).hexdigest() != checksum:
        sys.exit(f"pack.py: {url} is not the file it was")
    folder.mkdir()
    archive = zipfile.ZipFile(io.BytesIO(data)) if windows else tarfile.open(fileobj=io.BytesIO(data))
    with archive:
        for wanted in ("wasmtime.exe" if windows else "wasmtime", "LICENSE"):
            member = f"{name}/{wanted}"
            (folder / wanted).write_bytes(archive.read(member) if windows else archive.extractfile(member).read())
    if not windows:
        (folder / "wasmtime").chmod(0o755)

def imported():
    """What the tools need of Python. PyInstaller cannot see it, for it only gets start.py to read."""
    names = set()
    for file in ROOT.glob("tools/*.py"):
        for n in ast.walk(ast.parse(file.read_text(encoding="utf-8"))):
            if isinstance(n, ast.Import):
                names |= {a.name for a in n.names}
            elif isinstance(n, ast.ImportFrom):
                names.add(n.module)
    ours = {f.stem for f in ROOT.glob("tools/*.py")}
    return sorted(n for n in names - ours if importlib.util.find_spec(n))

def python_license():
    places = [pathlib.Path(os.__file__).parent, pathlib.Path(sys.base_prefix)]
    return next(p / "LICENSE.txt" for p in places if (p / "LICENSE.txt").exists())

def main():
    if len(sys.argv) != 2 or sys.argv[1].startswith("-"):
        sys.exit(__doc__)
    here = platform.system(), platform.machine()
    if here not in SYSTEMS:
        sys.exit(f"pack.py: nobody has packed FunkTalk for {' '.join(here)} yet")
    system, checksum = SYSTEMS[here]
    exe = ".exe" if here[0] == "Windows" else ""
    target = DIST / f"funktalk-{sys.argv[1].removeprefix('v')}-{system}"
    shutil.rmtree(target, ignore_errors=True)
    with tempfile.TemporaryDirectory(prefix="funk-pack-") as tmp:
        tmp = pathlib.Path(tmp)
        data = tmp / "data"
        for folder in ("tools", "lib"):
            shutil.copytree(ROOT / folder, data / folder, ignore=shutil.ignore_patterns("__pycache__"))
        (data / "vm/prebuilt").mkdir(parents=True)
        for file in ("funktalk.wasm", "tiny.image"):
            shutil.copy(ROOT / "vm/prebuilt" / file, data / "vm/prebuilt")
        # Compiled now, or Python would do it at every start
        compileall.compile_dir(data / "tools", quiet=1, stripdir=data,
                               invalidation_mode=py_compile.PycInvalidationMode.UNCHECKED_HASH)
        subprocess.run([sys.executable, "-m", "PyInstaller", "--noconfirm", "--log-level", "WARN", "--name", "funk",
                        "--contents-directory", "funktalk", "--python-option", "X utf8=1",
                        *(f"--hidden-import={n}" for n in imported()),
                        "--distpath", tmp / "dist", "--workpath", tmp / "build", "--specpath", tmp,
                        ROOT / "release/start.py"], check=True)
        # Not as data of PyInstaller, which would look into wasmtime and change it
        built = tmp / "dist/funk"
        shutil.copytree(data, built / "funktalk", dirs_exist_ok=True)
        wasmtime(system, checksum, built / "funktalk/wasmtime")
        shutil.copy(python_license(), built / "funktalk/PYTHON-LICENSE.txt")
        shutil.copy(built / f"funk{exe}", built / f"disco{exe}")
        for file in ("LICENSE", "THIRD-PARTY.md"):
            shutil.copy(ROOT / file, built)
        DIST.mkdir(exist_ok=True)
        shutil.copytree(built, target, symlinks=True)
    made = shutil.make_archive(str(target), "zip" if exe else "gztar", DIST, target.name)
    print(f"{made}, {os.path.getsize(made) // 1000000} MB")

if __name__ == "__main__":
    main()
