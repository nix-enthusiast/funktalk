"""Makes the pages of the website out of docs/, and builds them with Zola.

  wiki.py folder [--url http://localhost:8000]

docs/ stays the only place where the texts are. Each part of a text that begins with ##
becomes a page of its own. Everything else of the website is in wiki/."""
import argparse, json, pathlib, re, shutil, subprocess, sys, tempfile

HERE = pathlib.Path(__file__).resolve().parent
DOCS = HERE.parent / "docs"
URL = "https://nix-enthusiast.github.io/funktalk"
SOURCE = "https://github.com/nix-enthusiast/funktalk/blob/main/"

# portal: (texts, title, what it is)
PORTALS = {
    "tour": (["tutorial"], "The tour", "Learn FunkTalk in half an hour. Every program runs right in the page."),
    "language": (["language"], "The language", "Every detail, to look things up."),
    "inside": (["development", "roadmap"], "Inside FunkTalk", "How the VM, the images and the compiler fit together, and what comes next."),
}
GROUPS = {          # the first page under each heading in the list at the side
    "Blocks": "Basics", "Classes": "Classes", "Loops": "Loops and values", "Printing": "Programs",
    "Images: load and save": "Bigger things",
}

def plain(text):
    """Markdown without its signs."""
    return re.sub(r"[`*]|\[([^\]]*)\]\([^)]*\)", r"\1", text)

def slug(title):
    """As GitHub makes them for links to a heading."""
    return re.sub(r"[^\w\- ]", "", title.lower()).strip().replace(" ", "-")

def outside_code(text, change):
    """change(part) for everything that is not in a ``` block."""
    return "".join(p if p.startswith("```") else change(p) for p in re.split(r"(^```.*?^```$)", text, flags=re.S | re.M))

def fenced(text, language):
    """Blocks that are code because of four spaces, as ``` blocks."""
    def one(m):
        code = re.sub(r"^ {4}", "", m[1].rstrip("\n"), flags=re.M)
        return f"```{language(code)}\n{code}\n```\n"
    return outside_code(text, lambda p: re.sub(r"(?<=\n\n)((?: {4}.*\n|\n(?= {4}))+)", one, p))

def language_of(title):
    def of(code):
        if re.match(r"\[?\w+\]?$|\w+ = [\"{]", code.splitlines()[0]) and "disco" in title:
            return "toml"
        if re.match(r"(disco|funk|nix|tests/|python3|VMM|git|vm/|bin/|ide|cd|\./) ?", code) or "disco" in title:
            return "sh"
        return "funk" if title != "Layout" else "text"
    return of

def name_of(title):
    return re.sub("-+", "-", slug(title)).strip("-")

class Text:
    """A file of docs/ in parts: the one before the first ##, and [(title, text)]."""
    def __init__(self, name):
        self.name, text = name, (DOCS / f"{name}.md").read_text()
        first, *rest = re.split(r"^## ", text, flags=re.M)
        self.title, _, self.start = first.partition("\n")
        self.title = plain(self.title.lstrip("# "))
        self.parts = []
        for part in rest:
            title, _, body = part.partition("\n")
            self.parts.append((re.sub(r"^\d+\. ", "", plain(title)), "\n\n" + body.strip("\n") + "\n", slug(title)))

def pages():
    """{path in content/: text}"""
    texts = {n: Text(n) for names, *_ in PORTALS.values() for n in names if (DOCS / f"{n}.md").exists()}
    places = {}                     # "language#modules": where that is now
    for portal, (names, *_) in PORTALS.items():
        for n in names:
            if n in texts:
                places[n] = f"@/portals/{portal}/_index.md" if n == names[0] else f"@/portals/{portal}/{n}.md"
                for title, body, anchor in texts[n].parts if n == names[0] else ():
                    page = f"@/portals/{portal}/{name_of(title)}.md"
                    places[f"{n}#{anchor}"] = page
                    for sub in re.findall(r"^### (.*)", body, re.M):
                        places[f"{n}#{slug(sub)}"] = f"{page}#{slug(sub)}"

    def link(name):
        def one(m):
            to, _, anchor = m[1].partition("#")
            if "://" in to:
                return m[0]
            file = (DOCS / to).resolve() if to else DOCS / f"{name}.md"
            key = file.stem + (f"#{anchor}" if anchor else "")
            if file.parent == DOCS and key in places:
                return f"]({places[key]})"
            if not file.exists():
                raise SystemExit(f"docs/{name}.md: there is no {m[1]}")
            if anchor and file.parent == DOCS:
                raise SystemExit(f"docs/{name}.md: {m[1]} is no heading")
            return f"]({SOURCE}{file.relative_to(HERE.parent).as_posix()})"
        return lambda p: re.sub(r"\]\(([^)]+)\)", one, p)

    def page(title, body, name, weight, extra=(), head=()):
        body = re.sub(r"^```funk\n(.*?^```)\n```text\n", r"```funk,name=Program\n\1\n```text,name=Output\n", body, flags=re.S | re.M)
        body = outside_code(fenced(body, language_of(title)), lambda p: link(name)(re.sub(r"^###", "##", p, flags=re.M)))
        texts = [p for p in re.sub(r"^```.*?^```$", "", body, flags=re.S | re.M).split("\n\n") if p.strip() and p.strip()[0] not in "-|#"]
        first = plain(texts[0].strip()).replace("\n", " ") if texts else ""
        about = re.match(r".{20,}?[.:](?= |$)|.*", first)[0].rstrip(":") + "." if first else ""
        about = re.sub(r"\.\.$", ".", about)
        lines = [f"title = {json.dumps(title, ensure_ascii=False)}", f"weight = {weight}", *head, "[extra]", *extra]
        if about:
            lines.append(f"summary = {json.dumps(about, ensure_ascii=False)}")
        if re.search(r"\{[{%#]", body):          # these mean something to Zola
            body = "{% raw %}\n" + body.strip() + "\n{% endraw %}"
        return "+++\n" + "\n".join(lines) + "\n+++\n" + body.strip("\n") + "\n"

    out = {}
    for at, (portal, (names, title, about)) in enumerate(PORTALS.items(), 1):
        for n in names:
            if n not in texts:
                continue
            t = texts[n]
            if n != names[0]:       # stays one page
                whole = t.start + "".join(f"\n### {a}\n\n{b}" for a, b, _ in t.parts)
                out[f"portals/{portal}/{n}.md"] = page(t.title, whole, n, len(texts[names[0]].parts) + 1)
                continue
            out[f"portals/{portal}/_index.md"] = page(title, t.start, n, at, ["toc = false"],
                [f"description = {json.dumps(about)}", 'sort_by = "weight"'])
            group = ""
            for i, (name, body, _) in enumerate(t.parts, 1):
                if portal == "language":
                    group = GROUPS.get(name, group)
                out[f"portals/{portal}/{name_of(name)}.md"] = page(name, body, n, i, [f'group = "{group}"'] if group else [])
    return out

def build(folder, url=URL):
    zola = shutil.which("zola") or sys.exit("wiki.py: there is no zola. Get version 0.23.6 or newer from https://www.getzola.org")
    with tempfile.TemporaryDirectory() as d:
        site = pathlib.Path(d, "wiki")
        shutil.copytree(HERE / "wiki", site)
        for name, text in pages().items():
            (site / "content" / name).parent.mkdir(parents=True, exist_ok=True)
            (site / "content" / name).write_text(text, newline="\n")
        console = (HERE / "index.html").read_text().split("<!-- console")[1].partition("-->")[2].partition("<!-- end of console")[0]
        (site / "templates/partials/console.html").write_text(console, newline="\n")
        r = subprocess.run([zola, "--root", site, "build", "--base-url", url.rstrip("/"), "--output-dir", folder.resolve(), "--force"],
                           capture_output=True, text=True)
        if r.returncode or "WARN" in r.stdout + r.stderr:
            sys.exit(f"wiki.py: {r.stdout}{r.stderr}")

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("folder", type=pathlib.Path)
    ap.add_argument("--url", default=URL)
    a = ap.parse_args()
    build(a.folder, a.url)
