"""The start of the packed funk and disco, see pack.py. Both are this same file, and its name says which one to run."""
import os, pathlib, runpy, sys

# PyInstaller makes programs find its own libraries first. That is not for git and wasmtime.
for name in ("LD_LIBRARY_PATH", "DYLD_LIBRARY_PATH"):
    before = os.environ.pop(name + "_ORIG", None)
    if before is None:
        os.environ.pop(name, None)
    else:
        os.environ[name] = before

inside = pathlib.Path(sys._MEIPASS)
os.environ["PATH"] = str(inside / "wasmtime") + os.pathsep + os.environ.get("PATH", "")
command = "disco" if pathlib.Path(sys.executable).stem.lower() == "disco" else "funk"
runpy.run_path(str(inside / f"tools/{command}.py"), run_name="__main__")
