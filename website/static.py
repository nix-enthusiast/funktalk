"""Writes the website as plain files, for GitHub Pages and other hosts without Python.

  static.py folder [--repository https://github.com/me/FunkTalk]

There the compiler runs in the browser too, in Pyodide, which it loads from a CDN."""
import argparse, json, pathlib, shutil, zipfile
import server
from server import HERE, host, session

PYODIDE = "https://cdn.jsdelivr.net/npm/pyodide@314.0.8/"

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("folder", type=pathlib.Path)
    ap.add_argument("--repository", default=server.REPOSITORY)
    ap.add_argument("--python", default=PYODIDE, help="where Pyodide is")
    ap.add_argument("--no-squeak", action="store_true", help="do not download Squeak")
    a = ap.parse_args()
    a.folder.mkdir(parents=True, exist_ok=True)
    for name in ("index.html", "style.css", "page.js", "vm.js", "compiler.js", "sw.js"):
        shutil.copyfile(HERE / name, a.folder / name)
    if server.LOGO.exists():
        shutil.copyfile(server.LOGO, a.folder / server.LOGO.name)
    shutil.copyfile(host.VM, a.folder / "funktalk.wasm")
    fresh = session.fresh(host.TINY)
    (a.folder / "fresh.image").write_bytes(fresh)
    (a.folder / "info.json").write_text(json.dumps(server.describe(repository=a.repository, python=a.python, heap=host.HEAP)))
    (a.folder / "docs").mkdir(exist_ok=True)
    for name, text in server.texts().items():
        (a.folder / name).write_text(text, newline="\n")
    squeak = a.folder / "squeak"
    squeak.mkdir(exist_ok=True)
    for f in [*(server.IDE / n for n in server.SQUEAK_PAGES), server.DESKTOP]:
        shutil.copyfile(f, squeak / f.name)
    if not a.no_squeak:
        file = squeak / server.SQUEAK["download"]
        try:
            with server.fetch_squeak() as source, open(file, "wb") as f:
                shutil.copyfileobj(source, f)
            if source.length or not zipfile.is_zipfile(file):
                raise OSError("the file is damaged")
        except OSError as e:                    # people can still choose the file themselves
            file.unlink(missing_ok=True)
            print(f"::warning::The website has no Squeak: {e}")
    (squeak / "info.json").write_text(json.dumps(server.SQUEAK))
    (a.folder / ".nojekyll").touch()
    for name in ("LICENSE", "THIRD-PARTY.md"):
        shutil.copyfile(host.ROOT / name, a.folder / f"{pathlib.Path(name).stem}.txt")
    with zipfile.ZipFile(a.folder / "compiler.zip", "w", zipfile.ZIP_DEFLATED, strict_timestamps=False) as z:
        z.writestr("fresh.image", fresh)
        for f in sorted([*host.ROOT.glob("tools/*.py"), *host.ROOT.glob("lib/std/*.funk"), *host.ROOT.glob("lib/core/*.funk"), session.funktalk.PRELUDE]):
            z.write(f, f.relative_to(host.ROOT))
    print(f"{a.folder}: {sum(f.stat().st_size for f in a.folder.rglob('*')) // 1024} KB")

if __name__ == "__main__":
    main()
