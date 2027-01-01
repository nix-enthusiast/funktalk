"""Serves the website and compiles for it.

  server.py [--host 127.0.0.1] [--port 7117]

Programs run in the browser, never here, and the server keeps no sessions: the page
sends its image with every input and gets the next one back. Compiling happens in
processes of their own, which are stopped if they take too long, so that the site
can also be open to others."""
import argparse, errno, json, os, pathlib, queue, re, shutil, socket, struct, subprocess, sys, tempfile, threading, time, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "tools"))
import host, session

REPOSITORY = "https://github.com/nix-enthusiast/funktalk"
# The Squeak that people can run. Browsers may not download it from squeak.org, which
# does not allow that to other websites, so they get it from this one.
SQUEAK = {"name": "Squeak 6.1", "download": "squeak.zip",
          "source": "https://files.squeak.org/6.1/Squeak6.1-23976-32bit/Squeak6.1-23976-32bit.zip"}
IDE = HERE.parent / "ide"
DESKTOP = HERE.parent / "vm/prebuilt/desktop.wasm"
LOGO = HERE / "github-mark.svg"          # the corner of the page shows it if it is there
SQUEAK_PAGES = "index.html", "page.js", "worker.js", "disk.js"
LIMIT = 4 << 20                         # bytes in a request
SECONDS = 10                            # to compile one input
LONGEST = 20                            # seconds that one request may wait
MOST_READERS = 1000                     # programs that wait for a line
TYPES = {".html": "text/html; charset=utf-8", ".css": "text/css", ".js": "text/javascript"}

def texts():
    """What programs that read websites get: name -> text. See https://llmstxt.org"""
    short = (HERE / "llms.txt").read_text()
    docs = {f"docs/{n}.md": (HERE.parent / f"docs/{n}.md").read_text() for n in ("tutorial", "language")}
    return {"llms.txt": short, "llms-full.txt": "\n\n".join([short.partition("## Docs")[0].strip(), *docs.values()]), **docs}

def examples():
    """examples/03-lists.funk becomes the button "Lists"."""
    return [{"name": p.stem.partition("-")[2].replace("-", " ").capitalize(), "text": p.read_text().rstrip()}
            for p in sorted((HERE / "examples").glob("*.funk"))]

def describe(**more):
    """info.json, what the page has to know."""
    return {"memory": host.HEAP // 1024 + 256, "room": host.HEAP - session.stkc.EDEN,
            "leastRoom": session.stkc.LEAST_ROOM, "examples": examples(), "logo": LOGO.exists(), **more}

def fetch_squeak():
    """An open reply from squeak.org."""
    return urllib.request.urlopen(urllib.request.Request(SQUEAK["source"], headers={"User-Agent": "FunkTalk"}), timeout=60)

class Compilers:
    def __init__(self, image):
        self.command = [sys.executable, str(HERE.parent / "tools/session.py"), "--serve", image, str(host.HEAP)]
        self.idle = queue.Queue()
        for _ in range(min(max(os.cpu_count() or 2, 2), 8)):
            self.idle.put(None)         # started when needed

    def ask(self, body):
        """(ok, names or message, image)"""
        try:
            process = self.idle.get(timeout=SECONDS)
        except queue.Empty:
            return False, "the compiler is busy, try again in a moment", b""
        try:
            if not process or process.poll() is not None:
                process = subprocess.Popen(self.command, stdin=subprocess.PIPE, stdout=subprocess.PIPE)
            late = threading.Timer(SECONDS, process.kill)
            late.start()
            try:
                process.stdin.write(struct.pack("<I", len(body)) + body)
                process.stdin.flush()
                a, b = struct.unpack("<II", process.stdout.read(8))
                (ok, what), image = json.loads(process.stdout.read(a)), process.stdout.read(b)
                return ok, what, image
            except (OSError, ValueError, struct.error):
                process.kill()
                process.wait()
                process = None
                return False, "this took the compiler too long, or too much memory", b""
            finally:
                late.cancel()
        finally:
            self.idle.put(process)

class Lines:
    """What people type for a running program, on pages without shared memory. The
    program waits for its line with a request, and the page sends it with another."""
    def __init__(self):
        self.lock, self.waiting = threading.Lock(), {}

    def of(self, id):
        with self.lock:
            now = time.monotonic()
            for k in [k for k, (_, seen) in self.waiting.items() if now - seen > 600]:
                del self.waiting[k]
            if id not in self.waiting and len(self.waiting) >= MOST_READERS:
                return None
            lines = self.waiting[id][0] if id in self.waiting else queue.Queue(4)
            self.waiting[id] = lines, now
            return lines

class Handler(BaseHTTPRequestHandler):
    timeout = 60

    def reply(self, code, kind, body, **headers):
        self.send_response(code)
        for k, v in {
            "Content-Type": kind, "Content-Length": len(body), "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
            # Shared memory, for sleep() and input(), requires these two. Browsers only
            # allow it on https and localhost. Elsewhere the page asks us to wait instead.
            "Cross-Origin-Opener-Policy": "same-origin", "Cross-Origin-Embedder-Policy": "require-corp",
            **headers,
        }.items():
            self.send_header(k.replace("_", "-"), str(v))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path, _, query = self.path.partition("?")
        name = "index.html" if path == "/" else path[1:]
        if name in ("index.html", "style.css", "console.css", "page.js", "vm.js"):
            self.reply(200, TYPES[pathlib.Path(name).suffix], (HERE / name).read_bytes())
        elif name == LOGO.name and LOGO.exists():
            self.reply(200, "image/svg+xml", LOGO.read_bytes())
        elif name.endswith((".txt", ".md")) and name in (found := texts()):
            self.reply(200, "text/plain; charset=utf-8", found[name].encode())
        elif name == "squeak/" or name in [f"squeak/{n}" for n in SQUEAK_PAGES]:
            file = IDE / (name.partition("/")[2] or "index.html")
            self.reply(200, TYPES[file.suffix], file.read_bytes())
        elif name == "squeak/desktop.wasm":
            self.reply(200, "application/wasm", DESKTOP.read_bytes())
        elif name == "squeak/squeak.zip":
            self.squeak()
        elif name == "squeak/info.json":
            self.reply(200, "application/json", json.dumps(SQUEAK).encode())
        elif name == "funktalk.wasm":
            self.reply(200, "application/wasm", self.server.wasm)
        elif name == "fresh.image":
            self.reply(200, "application/octet-stream", self.server.fresh)
        elif name == "info.json":
            self.reply(200, "application/json", self.server.info)
        elif name == "sleep" and re.fullmatch(r"\d{1,9}", query):
            time.sleep(min(int(query) / 1000, LONGEST))
            self.reply(204, "text/plain", b"")
        elif m := re.fullmatch(r"line/([0-9a-f]{32})", name):
            lines = self.server.lines.of(m[1])
            try:
                line = lines.get(timeout=LONGEST) if lines else None
            except queue.Empty:
                line = None
            self.reply(204 if line is None else 200, "text/plain; charset=utf-8", line or b"")
        else:
            self.reply(404, "text/plain", b"not found")

    def squeak(self):
        """Passes it on from squeak.org while it arrives."""
        try:
            source = fetch_squeak()
        except OSError as e:
            print(f"cannot download {SQUEAK['source']}: {e}", file=sys.stderr, flush=True)
            return self.reply(502, "text/plain", b"cannot reach squeak.org")
        with source:
            self.close_connection = True        # shows where it ends, if the length is unknown
            self.send_response(200)
            self.send_header("Content-Type", "application/zip")
            self.send_header("Connection", "close")
            if source.length is not None:
                self.send_header("Content-Length", str(source.length))
            self.end_headers()
            shutil.copyfileobj(source, self.wfile)

    def do_POST(self):
        size = self.headers.get("Content-Length") or ""
        size = int(size) if re.fullmatch(r"\d{1,9}", size) else -1
        line = re.fullmatch(r"/line/([0-9a-f]{32})", self.path)
        if not (self.path == "/compile" and 4 <= size <= LIMIT or line and 0 <= size <= 65536):
            self.close_connection = True
            return self.reply(400, "text/plain", b"bad request")
        body = self.rfile.read(size)
        if line:
            lines = self.server.lines.of(line[1])
            try:
                lines.put_nowait(body)
            except (AttributeError, queue.Full):
                return self.reply(503, "text/plain", b"too many lines")
            return self.reply(204, "text/plain", b"")
        ok, what, image = self.server.compilers.ask(body)
        if ok:
            self.reply(200, "application/octet-stream", image, X_Defined=json.dumps(what))
        else:
            self.reply(422, "text/plain; charset=utf-8", what.encode())

    def log_message(self, *args):
        pass

class Server(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 128
    def handle_error(self, request, client_address):
        if not isinstance(sys.exc_info()[1], (ConnectionError, TimeoutError)):      # people close pages
            super().handle_error(request, client_address)

class Server6(Server):
    address_family = socket.AF_INET6

def listen(address, port):
    for p in range(port, port + 20):
        try:
            return (Server6 if ":" in address else Server)((address, p), Handler)
        except OSError as e:
            if e.errno != errno.EADDRINUSE:
                sys.exit(f"cannot listen on {address}: {e.strerror}")
    sys.exit(f"ports {port} to {port + 19} are all taken, pick another with --port")

def main():
    ap = argparse.ArgumentParser(description="The FunkTalk website.")
    ap.add_argument("--host", default="127.0.0.1", help="0.0.0.0 lets other computers in")
    ap.add_argument("--port", type=int, default=7117)
    a = ap.parse_args()
    server = listen(a.host, a.port)
    with tempfile.TemporaryDirectory(prefix="funktalk-") as folder:
        image = pathlib.Path(folder, "fresh.image")
        server.fresh = session.fresh(host.TINY)
        image.write_bytes(server.fresh)
        server.wasm = pathlib.Path(host.VM).read_bytes()
        server.compilers, server.lines = Compilers(str(image)), Lines()
        server.info = json.dumps(describe(repository=REPOSITORY)).encode()
        port = server.server_address[1]
        if a.host in ("127.0.0.1", "localhost", "::1"):
            print(f"FunkTalk is at http://localhost:{port}  (Ctrl+C stops it)", flush=True)
        else:
            print(f"FunkTalk is at port {port} of this computer, for everyone who can reach it: "
                  f"http://{socket.gethostname()}:{port}  (Ctrl+C stops it)", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print()

if __name__ == "__main__":
    main()
