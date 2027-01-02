"""Is the grammar in spec/grammar.ebnf the one of the compiler? Every .funk file has to fit it, and of
programs with a mistake the grammar and the compiler have to think the same."""
import functools, random, re, sys
from support import ROOT, check, done
import funktalk
from funktalk import CompileError

text = re.sub(r"^#.*\n", "", (ROOT / "spec/grammar.ebnf").read_text(), flags=re.M)
SIGN = re.compile(r'"(?:[^"]|(?<=")"(?="))*"|\'[^\']*\'|\?[^?\n]*\?|\w+|…|[][{}()|=;]')

def rules():
    """{name: tree}. A tree is a tuple such as ("all", ...), ("any", ...), ("repeat", x), ("maybe", x)"""
    signs, out = SIGN.findall(text), {}
    def any_of(stop):
        ways = [[]]
        while signs[0] not in stop:
            t = signs.pop(0)
            if t == "|": ways.append([])
            elif t in "([{": ways[-1].append(({"(": "all", "[": "maybe", "{": "repeat"}[t], any_of(")]}"))); signs.pop(0)
            elif t == "…": ways[-1].append(("to", ways[-1].pop()[1], signs.pop(0)[1:-1]))
            elif t[0] in "\"'": ways[-1].append(("text", t[1:-1]))
            elif t[0] == "?": ways[-1].append(("other", t[1:-1].strip()))
            else: ways[-1].append(("rule", t))
        return ("any", *(("all", *w) for w in ways))
    while signs:
        name = signs.pop(0)
        signs.pop(0)
        out[name] = any_of(";")
        signs.pop(0)
    return out
RULES = rules()
OTHER = {"any other letter of Unicode": r"[^\W\d_]", 'any character but " and \\': r'[^"\\]', "any character but '": "[^']", "the end of a line": "\n"}

def fits(rule, items, leaf=lambda name, item: None):
    """Do all items fit the rule? The first way that fits is taken. leaf says whether an item is a whole rule."""
    sys.setrecursionlimit(20000)
    @functools.cache
    def at(tree, i):
        """How far it goes, or None"""
        kind = tree[0]
        if kind == "all":
            for t in tree[1:]:
                if (i := at(t, i)) is None: return None
            return i
        if kind == "any": return next((j for t in tree[1:] if (j := at(t, i)) is not None), None)
        if kind == "maybe": return i if (j := at(tree[1], i)) is None else j
        if kind == "repeat":
            while (j := at(tree[1], i)) is not None and j > i: i = j
            return i
        if kind == "rule":
            if i < len(items) and (known := leaf(tree[1], items[i])) is not None: return i + 1 if known else None
            return None if tree[1] not in RULES else at(RULES[tree[1]], i)
        if kind == "text":
            n = len(tree[1]) if isinstance(items, str) else 1
            return i + n if (items[i:i + n] == tree[1] if isinstance(items, str) else i < n * len(items) and items[i].text == tree[1] and items[i].kind != "string") else None
        if i >= len(items): return None
        good = tree[1] <= items[i] <= tree[2] if kind == "to" else re.match(OTHER[tree[1]], items[i])
        return i + 1 if good else None
    return at(RULES[rule], 0) == len(items)

KINDS = {"Number": ("int", "float"), "Text": ("string",), "Atom": ("atom",)}
def leaf(name, t):
    if name == "NewLine": return t.kind == "line"
    if name == "Word": return t.kind == "ident"
    if name == "Name": return t.kind == "ident" and t.text not in funktalk.WORDS
    return t.kind in KINDS[name] if name in KINDS else None

def with_ends(toks):
    """Chapter "Lines" of the specification: which ends of lines end a statement"""
    out, open_ = [], []
    for t in toks[:-1]:
        before = out[-1] if out else None
        ends = before and (before.kind not in ("op", "line") and before.text not in ("and", "or", "xor", "not", "is", "class")
                           or before.text in (")", "]", "}", "&", "..") and before.kind == "op")
        inside = open_ and open_[-1] in "([" and not (t.kind == "op" and t.text in "([")
        if t.nl and ends and not inside and t.text not in funktalk.CONTINUES:
            out.append(funktalk.Tok("line", "", t.line, False))
        if t.kind == "op" and t.text in "([{": open_.append(t.text)
        if t.kind == "op" and t.text in ")]}" and open_: open_.pop()
        out.append(t)
    return out

def grammar(toks): return fits("Program", with_ends(toks), leaf)
# What the compiler says while it reads, though the form is right: see the chapters on these
MEANING = re.compile(r"appears twice|no digit|has no digits|a base goes|unknown escape|Comparisons in a row|cannot assign|needs a variable|only methods take labelled"
                     r"|an index is|outside a block|make tuples first|takes one text|name of a def|is never closed")
def compiler(toks):
    p = funktalk.Parser("", "x")
    p.toks = toks
    try:
        p.file()
    except CompileError as e:
        return None if MEANING.search(str(e)) else False
    return True

files = [f for f in sorted(ROOT.rglob("*.funk")) if "target" not in f.parts]
texts = {f.relative_to(ROOT).as_posix(): f.read_text() for f in files}
programs = {n: funktalk.Parser(t, n).toks for n, t in texts.items()}
programs = {n: toks for n, toks in programs.items() if compiler(toks)}
check("there are programs", len(programs) > 30, True)
check("every program fits the grammar", [n for n, toks in programs.items() if not grammar(toks)], [])
words = {("Number" if t.kind in ("int", "float") else {"string": "Text", "atom": "Atom"}[t.kind], t.text)
         for toks in programs.values() for t in toks if t.kind in ("int", "float", "string", "atom")}
check("every number, text and atom too", [w for w in sorted(words) if not fits(*w)], [])
check("names", [fits("Name", n) for n in ("x", "_a1", "çay", "1a", "a-b", "")], [True, True, True, False, False, False])

# One definition at a time, with something missing, twice or from elsewhere
chance, different, tried = random.Random(int(sys.argv[1]) if sys.argv[1:] else 7), [], 0
pieces = [t for toks in programs.values() for t in toks[:-1]]
blocks = []
for toks in programs.values():
    depth, start = 0, 0
    for i, t in enumerate(toks[:-1]):
        depth += (t.kind == "op") * ((t.text == "{") - (t.text == "}"))
        if t.kind == "op" and t.text == "}" and not depth:
            if i - start < 90 and not any(t.text == "include" for t in toks[start:i]): blocks.append(toks[start:i + 1])
            start = i + 1
for _ in range(int(sys.argv[2]) if sys.argv[2:] else 3000):
    toks = list(chance.choice(blocks))
    for _ in range(chance.choice((1, 1, 2))):
        i = chance.randrange(len(toks))
        other = chance.choice(pieces)
        toks[i:i + chance.choice((0, 1, 1))] = chance.choice(([], [other], [toks[i], toks[i]]))
        if not toks: break
    toks.append(funktalk.Tok("eof", "the end of the file", 1, True))
    if (want := compiler(toks)) is not None:
        tried += 1
        if grammar(toks) != want:
            different.append(f"the compiler says {want}: " + "".join(("\n" if t.nl else " ") + t.text for t in toks[:-1]))
check(f"{tried} programs with mistakes", "\n\n".join(different[:int(sys.argv[3]) if sys.argv[3:] else 3]), "")
done()
