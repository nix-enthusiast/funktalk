"""A session is an image that remembers. Compile each input into it, run it, and
continue with the image the VM saved."""
import json, pathlib, re, struct, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import stkc
import funktalk, modules
stkc.modules = modules
from stkc import CompileError, Image, Node

ROOT = pathlib.Path(__file__).parent.parent
LIBRARY = [str(p) for p in (*sorted(ROOT.glob("lib/*.st")), ROOT / "lib/funk/prelude.st", ROOT / "lib/funk/host.st", ROOT / "lib/funk/help.st")]

def fresh(tiny):
    """The first image of every session: the libraries and an empty Main."""
    img = Image(tiny)
    units = [(p, d) for p in LIBRARY for d in stkc.Parser(pathlib.Path(p).read_text(), p).file()]
    units.append(("session", Node("class", 1, sup="Object", name="Main", ivars=[], cvars=[], methods=[])))
    stkc.build(img, units)
    add(img, "", set(img.named))
    return img.to_bytes()[1]

def library(image):
    """The names of the classes in a fresh image. Sessions may not redefine them."""
    return set(Image(image).named)

def add(img, text, library, path=None):
    """path: the file the text is from. Only then it may include other files."""
    units, names = funktalk.Session(img, library, bool(path)).add(text, path or "line")
    stkc.build(img, units)
    own = {n for n in set(img.named) - library if not n.startswith(modules.PREFIX)}
    own |= {k.data[3].data.decode() for n, k in img.named.items() if n.startswith(modules.PREFIX) and not n.startswith(("mod std", "mod core"))}
    own = " ".join(f"'{n}'" for n in ["Main", *sorted(own)])
    code = f"Repl extend [ Repl class >> ownClasses [ ^ #({own}) ] ]"
    stkc.build(img, [("session", d) for d in stkc.Parser(code, "session").file()])
    return names

def extend(image, text, library, heap):
    """Returns the image with the input compiled in, and the names it defined."""
    img = Image(image)
    if "Repl" not in img.named or "Main" not in img.named:
        raise CompileError("this image cannot be continued. Make one with: disco build --session")
    names = add(img, text, library)
    return img.to_bytes(heap=heap)[1], names

def message(error, text):
    """A compile error without the parts that mean nothing at a prompt."""
    return re.sub(r"^line:(\d+): ", r"line \1: " if "\n" in text.strip() else "", str(error))

def program(tiny, path):
    """A session that begins by running the program in a file."""
    image = fresh(tiny)
    img = Image(image)
    add(img, pathlib.Path(path).read_text(), library(image), str(path))
    return img.to_bytes()[1]

def answer(body, library, heap):
    """What the website asks: length of the text, text, image. Returns (ok, names or message, image)."""
    text = ""
    try:
        n = struct.unpack_from("<I", body)[0]
        text = body[4:4 + n].decode()
        image, names = extend(body[4 + n:], text, library, heap)
        return True, names, image
    except CompileError as e:
        return False, message(e, text), b""
    except RecursionError:
        return False, "this program is nested too deeply", b""
    except Exception as e:
        print(f"compiler: {e!r}", file=sys.stderr)
        return False, f"the compiler failed on this: {e!r}", b""

def serve(fresh_image, heap):
    """A compiler process for the website: requests on stdin, replies on stdout."""
    try:
        import resource
        resource.setrlimit(resource.RLIMIT_AS, (1 << 30, 1 << 30))
    except (ImportError, ValueError, OSError):
        pass                            # macOS has no such limit
    names = library(pathlib.Path(fresh_image).read_bytes())
    source, out = sys.stdin.buffer, sys.stdout.buffer
    while head := source.read(4):
        ok, what, image = answer(source.read(struct.unpack("<I", head)[0]), names, heap)
        what = json.dumps([ok, what]).encode()
        out.write(struct.pack("<II", len(what), len(image)) + what + image)
        out.flush()

if __name__ == "__main__":
    match sys.argv[1:]:
        case ["--fresh", tiny, out]:
            pathlib.Path(out).write_bytes(fresh(tiny))
        case ["--serve", image, heap]:
            serve(image, int(heap))
        case _:
            sys.exit("session.py is used by disco, funk and the website")
