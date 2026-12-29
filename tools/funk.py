"""funk, the FunkTalk interpreter.

  funk                               a prompt, like the one on the website
  funk my.image [arguments]          run an image. One from a prompt goes on at a prompt
  funk program.funk [arguments]      compile and run
  funk folder [arguments]            the project in a folder"""
import os, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import host, session, funktalk
from stkc import CompileError

LOGO = r"""
    ______            __  ______      ____
   / ____/_  ______  / /_/_  __/___ _/ / /__
  / /_  / / / / __ \/ //_// / / __ `/ / //_/
 / __/ / /_/ / / / / ,<  / / / /_/ / / ,<
/_/    \__,_/_/ /_/_/|_|/_/  \__,_/_/_/|_|
"""

def note(text):
    print(text, file=sys.stderr)

class Prompt:
    def __init__(self):
        self.image = session.fresh(host.TINY)
        self.library = session.library(self.image)
        self.count = 1

    def start(self, image):
        """Run an image. If it saved itself and can go on, that is the session now."""
        try:
            code, saved = host.play(image)
        except KeyboardInterrupt:
            note("\nStopped. The image is as it was before this program.")
            return 130
        if saved and host.is_session(saved):
            self.image = saved
        elif code > 2:
            note("The VM stopped. The image is as it was before.")
        elif code:
            note("The program ended early. The image is as it was before.")
        else:
            note("This image ran and ended without saving itself, so your own session goes on.")
        return code

    def submit(self, text):
        try:
            image, names = session.extend(self.image, text, self.library, host.HEAP)
        except CompileError as e:
            note(session.message(e, text))
            return 1
        except RecursionError:
            note("this program is nested too deeply")
            return 1
        code = self.start(image)
        if names and not code:
            note("defined " + ", ".join(names))
        return code

    def read(self):
        """One input. It goes on over several lines while a bracket or a text is open."""
        text = input(f"funktalk:{self.count}> ")
        while open := unfinished(text):
            more = input("." * (len(str(self.count)) + 9) + "> ")
            if not more.strip() and open != "text":        # Ctrl+C gets out of that
                break
            text += "\n" + more
        return text

    def loop(self):
        remember = history()
        while True:
            try:
                text = self.read()
            except EOFError:
                print()
                break
            except KeyboardInterrupt:
                print()
                continue
            if text.strip() in ("exit", "quit"):
                break
            if text.strip():
                self.submit(text)
                self.count += 1
        remember()

def unfinished(text):
    try:
        toks = funktalk.Parser(text, "line").toks
    except CompileError as e:
        return "text" if "has no closing" in str(e) else False
    ops = [t.text for t in toks if t.kind == "op"]
    return sum(ops.count(o) for o in "([{") > sum(ops.count(o) for o in ")]}")

def history():
    """The arrow keys, and what was typed the last time. Returns how to keep it."""
    try:
        import readline
    except ImportError:
        return lambda: None
    folder = pathlib.Path(os.environ.get("XDG_STATE_HOME") or pathlib.Path.home() / ".local/state", "funktalk")
    try:
        readline.read_history_file(folder / "history")
    except OSError:
        pass
    readline.set_history_length(1000)
    def keep():
        try:
            folder.mkdir(parents=True, exist_ok=True)
            readline.write_history_file(folder / "history")
        except OSError:
            pass
    return keep

def prompt(image=None):
    p = Prompt()
    if not sys.stdin.isatty():              # echo 'print(1)' | funk
        code = p.start(image) if image else 0
        text = sys.stdin.read()
        return code or (p.submit(text) if text.strip() else 0)
    if image:
        p.start(image)
    else:
        print(LOGO.strip("\n"))
        print(f"\nImage {len(p.image) // 1024} KB, {host.HEAP // 1024} KB for objects, fixed. "
              "help() shows what there is, Ctrl+D leaves.\n")
    p.loop()
    return 0

def main():
    args = sys.argv[1:]
    if args[:1] in (["-h"], ["--help"]):
        print(__doc__)
        return 0
    if not args:
        return prompt()
    if args[0].startswith("-"):
        sys.exit(f"funk: unknown option {args[0]}, see funk --help")
    path, rest = pathlib.Path(args[0]), args[1:]
    if rest[:1] == ["--"]:
        rest = rest[1:]
    data = b"" if path.is_dir() or path.suffix in (".funk", ".st") else path.read_bytes()
    if data or path.suffix == ".image":
        image = host.fitted(data, str(path))
        if host.is_session(image):
            return prompt(image)
    else:
        image = host.compile_program([path])
    return host.play(image, rest)[0]

if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(130)
    except CompileError as e:
        sys.exit(f"funk: {e}")
    except OSError as e:
        sys.exit(f"funk: {e.filename}: {e.strerror}")
