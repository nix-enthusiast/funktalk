"""The pages that website/wiki.py makes out of docs/: is everything there, and does every link lead somewhere?
Without zola only the texts for it are checked."""
import html.parser, pathlib, re, shutil, sys, tempfile, urllib.parse
from support import ROOT, check, done
sys.path.insert(0, str(ROOT / "website"))
import wiki

pages = wiki.pages()                # stops if a link in docs/ leads nowhere
tour, text = [t for n, t in pages.items() if "/tour/" in n], (ROOT / "docs/tutorial.md").read_text()
check("every program of the tour can run", sum(t.count("```funk,name=Program\n") for t in tour), text.count("```funk\n"))
check("and has its output", sum(t.count("```text,name=Output\n") for t in tour), text.count("```text\n"))
check("every part is a page", sum("/language/" in n for n in pages) - 1, len(re.findall("^## ", (ROOT / "docs/language.md").read_text(), re.M)))

class Page(html.parser.HTMLParser):
    def __init__(self, file):
        super().__init__()
        self.ids, self.links = set(), set()
        self.feed(file.read_text())
    def handle_starttag(self, tag, attributes):
        a = dict(attributes)
        self.ids.add(a.get("id"))
        self.links |= {a[x] for x in ("href", "src") if a.get(x)}

if shutil.which("zola"):
    with tempfile.TemporaryDirectory() as d:
        folder, url = pathlib.Path(d, "site"), "http://example.com/a/b"
        wiki.build(folder, url)
        found = {f: Page(f) for f in folder.rglob("*.html")}
        bad = set()
        for file, page in found.items():
            here = f"{url}/{file.relative_to(folder).as_posix()}".removesuffix("index.html")
            for link in page.links:
                to, _, anchor = urllib.parse.urljoin(here, link).partition("#")
                if not to.startswith(url) or to == f"{url}/try/console.css" or to == f"{url}/try/page.js":
                    continue                # static.py brings those two
                there = folder / urllib.parse.unquote(urllib.parse.urlparse(to).path.removeprefix("/a/b").lstrip("/"))
                there = there / "index.html" if there.is_dir() else there
                if not there.is_file() or anchor and anchor not in found[there].ids:
                    bad.add(f"{here}: {link}")
        check("every page has the scripts", [f.name for f in found if "site.js" not in f.read_text()], [])
        check("every block of code has its frame", [f.name for f in found if f.read_text().count("<pre class=\"giallo") > f.read_text().count("data-decorated")], [])
        check("links that lead nowhere", sorted(bad), [])
        # page.js asks for these without looking whether they are there
        needed = set(re.findall(r'\$\("([\w-]+)"\)', (ROOT / "website/page.js").read_text())) | {"screen", "input", "prompt", "stop"}
        check("parts of the console", needed - found[folder / "try/index.html"].ids - {"source", "guide", "guide-button"}, set())
done()
