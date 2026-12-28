"""Opens a Smalltalk image with its windows, on FunkTalk's VM, in the browser.

  funktalk-ide [image] [--port 7118]

The image needs to be a 32-bit Spur image, such as those of Squeak 5 and 6 or Cuis.
Without one this makes a copy of Cuis in ~/.funktalk/ide and opens that.

The VM runs in the browser. This program only gives it the files in the folder of the
image, and writes back what the image saves. It answers nobody but this computer."""
import argparse, json, os, pathlib, shutil, struct, sys, urllib.parse, webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = pathlib.Path(__file__).resolve().parent
VM = pathlib.Path(os.environ.get("FUNK_DESKTOP_VM") or HERE.parent / "vm/prebuilt/desktop.wasm")
HOME = pathlib.Path(os.environ.get("FUNK_IDE_HOME") or "~/.funktalk/ide").expanduser()
TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript"}
LIMIT = 1 << 30

def check(image):
    """What is wrong with this image, if anything."""
    try:
        with open(image, "rb") as f:
            head = f.read(64)
    except OSError as e:
        return e.strerror
    if len(head) < 64:
        return "this is not an image"
    number, = struct.unpack_from("<I", head)
    if number & ~512 == 6521:
        return None
    if number & ~512 == 68021:
        return "this is a 64-bit image, and the VM has 32 bits. Squeak and Cuis both have 32-bit images too"
    return "this is not a 32-bit Spur image"

class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def reply(self, code, body=b"", kind="application/octet-stream"):
        self.send_response(code)
        for k, v in {"Content-Type": kind, "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff",
                     "Cross-Origin-Opener-Policy": "same-origin", "Cross-Origin-Embedder-Policy": "require-corp"}.items():
            self.send_header(k, v)
        if code != 204:
            self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def allowed(self):
        """Other web pages can send requests to this computer too, but not with our
        header, and not under our name."""
        port = self.server.server_address[1]
        own = self.headers.get("Host") in (f"localhost:{port}", f"127.0.0.1:{port}")
        return own and (self.command == "GET" and "/" not in self.path[1:] or self.headers.get("X-FunkTalk") == "1")

    def target(self):
        """("files", path) for /files/a/b, never outside the folder."""
        what, _, name = self.path[1:].partition("?")[0].partition("/")
        path = (self.server.folder / urllib.parse.unquote(name)).resolve()
        return what, path if path.is_relative_to(self.server.folder) else None

    def handle_one(self):
        size = self.headers.get("Content-Length") or "0"
        if not size.isdigit() or int(size) > LIMIT:
            self.close_connection = True
            return self.reply(400)
        body = self.rfile.read(int(size))
        if not self.allowed():
            return self.reply(403)
        if self.command == "GET" and "/" not in self.path[1:]:
            name = self.path[1:].partition("?")[0] or "index.html"
            if name in ("index.html", "page.js", "worker.js"):
                return self.reply(200, (HERE / name).read_bytes(), TYPES[pathlib.Path(name).suffix])
            if name == "desktop.wasm":
                return self.reply(200, VM.read_bytes(), "application/wasm")
            if name == "info.json":
                return self.reply(200, json.dumps({"image": self.server.image}).encode(), "application/json")
            return self.reply(404)
        what, path = self.target()
        if not path:
            return self.reply(403)
        about = lambda p: {"name": p.name, "dir": p.is_dir(), "size": p.stat().st_size, "time": p.stat().st_mtime * 1000}
        try:
            match self.command, what:
                case "GET", "files":
                    self.reply(200, path.read_bytes())
                case "GET", "stat":
                    self.reply(200, json.dumps(about(path)).encode(), "application/json")
                case "GET", "list":
                    self.reply(200, json.dumps([about(p) for p in sorted(path.iterdir()) if p.exists()]).encode(), "application/json")
                case "PUT", "files":        # all or nothing, an image is precious
                    new = path.with_name(path.name + ".saving")
                    new.write_bytes(body)
                    new.replace(path)
                    self.reply(204)
                case "DELETE", "files":
                    path.rmdir() if path.is_dir() else path.unlink()
                    self.reply(204)
                case "POST", "folder":
                    path.mkdir()
                    self.reply(204)
                case "POST", "rename":
                    to = (self.server.folder / body.decode()).resolve()
                    if not to.is_relative_to(self.server.folder):
                        return self.reply(403)
                    path.replace(to)
                    self.reply(204)
                case _:
                    self.reply(400)
        except OSError:
            self.reply(404)

    do_GET = do_PUT = do_POST = do_DELETE = handle_one

    def log_message(self, *args):
        pass

class Server(ThreadingHTTPServer):
    daemon_threads = True
    def handle_error(self, request, client_address):
        if not isinstance(sys.exc_info()[1], (ConnectionError, TimeoutError)):
            super().handle_error(request, client_address)

def own_copy():
    """The image that comes with this, copied to where it can be changed."""
    given = os.environ.get("FUNK_IDE_IMAGE")
    images = sorted(HOME.glob("*.image")) if HOME.exists() else []
    if images:
        return images[0]
    if not given:
        sys.exit("ide.py: which image? The one that comes with this is only there with: nix run .#ide")
    HOME.mkdir(parents=True, exist_ok=True)
    for p in pathlib.Path(given).iterdir():
        shutil.copyfile(p, HOME / p.name)     # and not its permissions, the Nix store is read-only
    return next(HOME.glob("*.image"))

def main():
    ap = argparse.ArgumentParser(prog="funktalk-ide", usage="%(prog)s [image] [--port 7118]",
                                 description="Opens a Smalltalk image with its windows, in the browser.")
    ap.add_argument("image", nargs="?")
    ap.add_argument("--port", type=int, default=7118)
    ap.add_argument("--no-browser", action="store_true", help="only print the address")
    a = ap.parse_args()
    image = pathlib.Path(a.image).resolve() if a.image else own_copy()
    if wrong := check(image):
        sys.exit(f"ide.py: {image}: {wrong}")
    try:
        server = Server(("127.0.0.1", a.port), Handler)
    except OSError as e:
        sys.exit(f"ide.py: port {a.port}: {e.strerror}, pick another with --port")
    server.folder, server.image = image.parent.resolve(), image.name
    address = f"http://localhost:{a.port}"
    print(f"{image.name} is at {address}\nIt saves into {server.folder}  (Ctrl+C stops it)", flush=True)
    if not a.no_browser:
        webbrowser.open(address)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print()

if __name__ == "__main__":
    main()
