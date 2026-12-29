"""Runs images on the VM with wasmtime, and does for them what a program in a
sandbox cannot do alone: load and save images.

A program that calls load(...).run(), save(...) and so on writes a request, saves
its own image and stops. This starts the other image, writes down the answer and
starts the first image again, which goes on in the middle of the call. The website
does the same in page.js."""
import os, pathlib, struct, subprocess, sys, tempfile
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import stkc, funktalk, modules
from stkc import CompileError, Image
stkc.funktalk, stkc.modules = funktalk, modules

ROOT = pathlib.Path(__file__).resolve().parent.parent
VM = os.environ.get("FUNK_VM") or str(ROOT / "vm/prebuilt/funktalk.wasm")
TINY = str(ROOT / "vm/prebuilt/tiny.image")
HEAP = int(os.environ.get("HEAP") or 1048576)       # as in vm/build.sh
DEEPEST = 8                                         # images that run images that ...

def compile_program(paths):
    """An image that runs the program in these files, or in a project's folder."""
    img = Image(TINY)
    stkc.load(img, [*map(str, sorted(ROOT.glob("lib/*.st"))), *map(str, paths)])
    return img.to_bytes(heap=HEAP)[1]

def is_image(data):
    return len(data) >= 80 and struct.unpack_from("<I", data)[0] in stkc.FORMATS

def is_session(data):
    """Was it made at a prompt? Then it can go on at one."""
    img = Image(data)
    return "Main" in img.named and any(s.data == b"input" for s in img.methods(img.meta(img.named["Main"])))

def fitted(data, name="this image"):
    """The image, asking for exactly the memory that the VM has."""
    if not is_image(data):
        raise CompileError(f"{name} is not a FunkTalk image")
    room = HEAP - stkc.EDEN - len(data)
    if room < stkc.LEAST_ROOM:
        raise CompileError(f"{name} is too big for the VM's memory")
    data = bytearray(data)
    struct.pack_into("<I", data, 32, room)
    return bytes(data)

def inside(name):
    """A path that a program gave. It may only reach what is in the current folder."""
    path, here = pathlib.Path(os.path.realpath(name)), pathlib.Path(os.path.realpath("."))
    if here not in path.parents:
        raise CompileError(f"{name} is outside the current folder")
    return path

def read_image(name):
    try:
        return fitted(inside(name).read_bytes(), name)
    except OSError as e:
        raise CompileError(f"{name}: {e.strerror}")

def play(image, args=(), depth=0, **io):
    """Run an image to its end. Returns the exit code, and the image that it saved, if any."""
    with tempfile.TemporaryDirectory(prefix="funk-") as folder:
        file, request, reply = (pathlib.Path(folder, n) for n in ("program.image", "request", "answer"))
        pathlib.Path(folder, "host").touch()
        answer = "0"                    # "you have just been started"
        while True:
            image = fitted(image)
            file.write_bytes(image)
            reply.write_text(answer)
            request.unlink(missing_ok=True)
            try:
                # The program sees the current folder and this one, nothing else of the disk.
                code = subprocess.run(["wasmtime", "run", "-S", "inherit-env", "--dir", ".", "--dir", f"{folder}::/funktalk", VM,
                                       "/funktalk/program.image", *args], **io).returncode
            except FileNotFoundError:
                raise CompileError("wasmtime is not installed")
            saved = file.read_bytes()
            if code or saved == image:
                return code, None
            if not request.exists():
                return code, saved
            what, name, *rest = request.read_text(errors="replace").split("\n")
            image = saved
            try:
                if what == "save":
                    path = inside(name)
                    path.write_bytes(saved)
                    answer = "+"
                elif what == "load":
                    answer = f"+{len(read_image(name))}"
                elif what == "run":
                    if depth >= DEEPEST:
                        raise CompileError("too many images inside each other")
                    answer = f"+{play(read_image(name), rest, depth + 1, **io)[0]}"
                elif what == "open":
                    image, args, answer = read_image(name), rest, "0"
                else:
                    raise CompileError(f"cannot do {what}")
            except CompileError as e:
                answer = f"-{e}"
            except OSError as e:
                answer = f"-{name}: {e.strerror}"
