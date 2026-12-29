#!/usr/bin/env python3
"""The VM with a screen, and the server that gives it files.

  nix develop -c python3 tests/ide.py"""
import http.client, json, os, pathlib, shutil, struct, subprocess, sys, tempfile, threading

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "ide")]
import host, ide
passed = failed = 0

def check(what, got, want):
    global passed, failed
    if got == want:
        passed += 1
    else:
        failed += 1
        print(f"FAILED {what}\n  got  {got!r}\n  want {want!r}")

# ---- the VM: draw a square on a form, show part of it, and read a click
SOURCE = """
Bitmap extend [
    Bitmap class >> new: size [ <primitive: 71> self error: 'new:' ]
    at: index put: word [ <primitive: 61> self error: 'at:put:' ]
]
Object subclass: Form [
    | bits width height depth offset |
    Form class >> width: w height: h [ ^ self basicNew setWidth: w height: h ]
    setWidth: w height: h [
        width := w. height := h. depth := 32.
        bits := Bitmap new: w * h
    ]
    bits [ ^ bits ]
    beDisplay [ <primitive: 102> self error: 'beDisplay' ]
    show: l to: r from: t to: b [ <primitive: 127> self error: 'show' ]
]
Object subclass: Event [
    Event class >> next: anArray [ <primitive: 94> self error: 'event' ]
    Event class >> screenSize [ <primitive: 106> self error: 'size' ]
]
Object subclass: Main [
    Main class >> fill: form [
        | blt |
        blt := BitBlt basicNew.
        blt on: form x: 2 y: 1 width: 3 height: 2 color: ((Bitmap new: 1) at: 1 put: 16r7F2040; yourself).
        blt copyBits
    ]
    Main class >> main [
        | form event |
        form := Form width: 8 height: 6.
        form beDisplay.
        self fill: form.
        form show: 1 to: 6 from: 0 to: 4.
        event := Array new: 8.
        Event next: event.
        System log: event printString.
        System log: Event screenSize printString
    ]
]
Object subclass: BitBlt [
    | destForm sourceForm halftoneForm combinationRule destX destY width height sourceX sourceY clipX clipY clipWidth clipHeight colorMap |
    on: form x: x y: y width: w height: h color: bits [
        destForm := form. combinationRule := 3. halftoneForm := bits.
        destX := x. destY := y. width := w. height := h. sourceX := 0. sourceY := 0.
        clipX := 0. clipY := 0. clipWidth := 1000. clipHeight := 1000
    ]
    copyBits [ <primitive: 'primitiveCopyBits' module: 'BitBltPlugin'> self error: 'copyBits' ]
]
"""

def draw():
    with tempfile.TemporaryDirectory() as d:
        source, special = pathlib.Path(d, "p.st"), pathlib.Path(d, "funktalk")
        source.write_text(SOURCE)
        img = host.Image(host.TINY)
        if "Bitmap" not in img.named:           # words, which FunkTalk has no use for
            words = img.subclass(img.named["Object"], "Bitmap", [])
            words.data[2] = host.stkc.small(10 << 16)
        host.stkc.load(img, [*map(str, sorted(ROOT.glob("lib/*.st"))), str(source)])
        pathlib.Path(d, "p.image").write_bytes(img.to_bytes(heap=host.HEAP)[1])
        special.mkdir()
        (special / "events").write_bytes(struct.pack("<16i", 100, 0, 640, 480, 0, 0, 0, 0, 1, 0, 12, 34, 4, 0, 0, 1))
        r = subprocess.run(["wasmtime", "run", "--dir", f"{d}::/", ROOT / "vm/prebuilt/desktop.wasm", "/p.image"],
                           capture_output=True, text=True)
        out = (r.stdout + r.stderr).strip().splitlines()
        screen = (special / "screen").read_bytes() if (special / "screen").exists() else b""
        return out, screen

out, screen = draw()
check("a click and the size of the screen", [w.split()[2:5] for w in out[:1]] + out[1:], [["12", "34", "4"], "640@480"])
check("what was drawn", struct.unpack(f"<{len(screen) // 4}I", screen),
      (8, 6, 2, 1, 5, 3, *[0x7F2040] * 6,       # BitBlt shows what it did on the display
       8, 6, 1, 0, 6, 4, *[c * 0x7F2040 for c in (0, 0, 0, 0, 0,  0, 1, 1, 1, 0,  0, 1, 1, 1, 0,  0, 0, 0, 0, 0)]))

# ---- the server
with tempfile.TemporaryDirectory() as d:
    folder = pathlib.Path(d, "images").resolve()
    folder.mkdir()
    pathlib.Path(d, "secret").write_text("secret")
    (folder / "a b.image").write_bytes(struct.pack("<I", 6521) + bytes(60))
    server = ide.Server(("127.0.0.1", 0), ide.Handler)
    server.folder, server.image = folder, "a b.image"
    port = server.server_address[1]
    threading.Thread(target=server.serve_forever, daemon=True).start()

    def ask(method, path, body=None, **headers):
        c = http.client.HTTPConnection("127.0.0.1", port)
        headers = {"Host": f"localhost:{port}", "X-FunkTalk": "1"} | {k.replace("_", "-"): v for k, v in headers.items()}
        c.putrequest(method, path, skip_host=True)
        for k, v in headers.items():
            c.putheader(k, v)
        c.putheader("Content-Length", str(len(body or b"")))
        c.endheaders(body)
        r = c.getresponse()
        return r.status, r.read()

    check("the page", ask("GET", "/", X_FunkTalk="0")[0], 200)
    check("the VM", ask("GET", "/desktop.wasm")[1][:4], b"\0asm")
    check("which image", json.loads(ask("GET", "/info.json")[1]), {"image": "a b.image"})
    check("a file", len(ask("GET", "/files/a%20b.image")[1]), 64)
    check("no such file", ask("GET", "/files/none")[0], 404)
    check("write", ask("PUT", "/files/new.txt", b"hello")[0], 204)
    check("read it back", ask("GET", "/files/new.txt"), (200, b"hello"))
    check("a folder", ask("POST", "/folder/sub")[0], 204)
    check("rename", ask("POST", "/rename/new.txt", b"sub/old.txt")[0], 204)
    check("list", [e["name"] for e in json.loads(ask("GET", "/list/")[1])], ["a b.image", "sub"])
    check("a folder with something in it", ask("DELETE", "/files/sub")[0], 404)
    check("delete", ask("DELETE", "/files/sub/old.txt")[0], 204)
    for path in "/files/../secret", "/files/%2e%2e/secret", "/files//etc/passwd", "/list/..":
        check(f"outside: {path}", ask("GET", path)[0], 403)
    check("rename to outside", ask("POST", "/rename/a%20b.image", b"../stolen")[0], 403)
    check("another web page", ask("PUT", "/files/x", b"x", X_FunkTalk="0")[0], 403)
    check("reading for another web page", ask("GET", "/files/a%20b.image", X_FunkTalk="0")[0], 403)
    check("under another name", ask("GET", "/files/a%20b.image", Host="evil.example")[0], 403)

    check("a good image", ide.check(folder / "a b.image"), None)
    (folder / "big.image").write_bytes(struct.pack("<I", 68533) + bytes(60))
    check("a 64-bit image", "64-bit" in ide.check(folder / "big.image"), True)
    (folder / "text.image").write_text("hello " * 20)
    check("no image", ide.check(folder / "text.image"), "this is not a 32-bit Spur image")

# ---- the same pages on the website, for Squeak in a window
sys.path.insert(0, str(ROOT / "website"))
import server as website
with tempfile.TemporaryDirectory() as d:
    subprocess.run([sys.executable, ROOT / "website/static.py", d, "--no-squeak"], check=True, capture_output=True)
    files = {p.name: p.read_bytes() for p in pathlib.Path(d, "squeak").iterdir()}
    texts = {n: pathlib.Path(d, n).read_bytes() for n in ("llms.txt", "llms-full.txt", "docs/tutorial.md", "docs/language.md")}
    # The compiler that the browser gets, with nothing around it but what is in its zip.
    alone = pathlib.Path(d, "alone")
    shutil.unpack_archive(pathlib.Path(d, "compiler.zip"), alone)
    r = subprocess.run([sys.executable, "-I", "-c", """if 1:
        import struct, sys
        sys.path.insert(0, sys.argv[1] + "/tools")
        import session
        fresh = open(sys.argv[1] + "/fresh.image", "rb").read()
        text = b'include("std"); class Time { }; print([a in [1], b in [2] | (a, b)].toMap())'
        ok, what, image = session.answer(struct.pack("<I", len(text)) + text + fresh, session.library(fresh), 1 << 20)
        print(ok, what, len(image) > len(fresh))""", alone], capture_output=True, text=True, cwd=d)
    check("the compiler of the website without a server", (r.stdout, r.stderr), ("True ['Time'] True\n", ""))
server = website.Server(("127.0.0.1", 0), website.Handler)
threading.Thread(target=server.serve_forever, daemon=True).start()
def get(path):
    c = http.client.HTTPConnection("127.0.0.1", server.server_address[1])
    c.request("GET", path)
    r = c.getresponse()
    return r.status, r.read()
check("the files", sorted(files), ["desktop.wasm", "disk.js", "index.html", "info.json", "page.js", "worker.js"])
check("both websites have the same", [n for n, text in files.items() if get("/squeak/" + n) != (200, text)], [])
check("texts for programs that read websites", [n for n, text in texts.items() if get("/" + n) != (200, text)], [])
check("no other texts", get("/docs/development.md")[0], 404)
check("the page of Squeak", get("/squeak/"), (200, files["index.html"]))
website.SQUEAK["source"] = f"http://127.0.0.1:{server.server_address[1]}/squeak/disk.js"
check("Squeak, passed on", get("/squeak/squeak.zip"), (200, files["disk.js"]))
website.SQUEAK["source"] = "http://127.0.0.1:1/"
check("no Squeak", get("/squeak/squeak.zip")[0], 502)
check("only these files", get("/squeak/ide.py")[0], 404)
check("where Squeak comes from", json.loads(files["info.json"])["source"].startswith("https://files.squeak.org/"), True)

print(f"{passed} passed, {failed} failed")
sys.exit(failed > 0)
