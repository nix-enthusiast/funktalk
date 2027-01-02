"""The FunkTalk front end: turns .funk files into stkc's syntax tree.

    class Name [is Parent] { method: { self, a | ... } }
    function: { a, b | ... }
    Main: { ... }

Blocks are { params | statements } and evaluate to their last expression.
`return` leaves the enclosing method or function. See docs/language.md.
"""
import copy, difflib, pathlib, re
from stkc import CompileError, Node, Sym, has_real_block
import modules, packages

TOKEN = re.compile(r'''
    (?P<nl>\n) | (?P<skip>[ \t\r]+|\#[^\n]*)
  | (?P<float>\d[\d_]*\.\d+(?:e[-+]?\d+)?|\d[\d_]*e[-+]?\d+)
  | (?P<int>0[xob]\w+|\d+r\w+|\d[\d_]*)
  | (?P<string>"(?:[^"\\]|\\[\s\S])*"|'[^']*')
  | (?P<ident>[A-Za-z_]\w*)
  | (?P<op>(?:<<|>>|//|[-+*/%^])=|<<|>>|\|>|!>|<-|->|<=|>=|==|!=|//|\.\.|[-+*/%^<>=?!&|.,:;(){}\[\]$]) | (?P<atom>@(?:[A-Za-z_]\w*|"(?:[^"\\]|\\[\s\S])*"|'[^']*'))
''', re.X)
ESCAPES = {"n": "\n", "t": "\t", "r": "\r", "0": "\0", '"': '"', "\\": "\\", "e": "\x1b", "\n": ""}
WORDS = {"and", "or", "xor", "not", "is", "return", "class", "true", "false", "nil", "self", "super"}

# operator -> (precedence, selector)
BINARY = {"or": (30, None), "xor": (35, "xor:"), "and": (40, None),
          "==": (50, "="), "!=": (50, "~="), "is": (50, "=="),
          "<": (50, "<"), ">": (50, ">"), "<=": (50, "<="), ">=": (50, ">="),
          "<<": (55, "<<"), ">>": (55, ">>"),
          "+": (60, "+"), "-": (60, "-"),
          "*": (70, "*"), "/": (70, "/"), "//": (70, "//"), "%": (70, "\\\\"),
          "^": (90, "raisedTo:")}
COMPARISONS = [op for op in BINARY if BINARY[op][0] == 50]
WAYS = [("<", "<="), (">", ">="), ("==",)]                      # what may follow each other: a < b <= c
UPDATES = {op + "=": op for op in ("+", "-", "*", "/", "//", "%", "^", "<<", ">>")}
NOT, NEGATE, CHOICE, PIPE, RANGE = 45, 80, 20, 25, 52
CONTINUES = {".", "?", "!", "|>", "!>", "and", "or", "xor"}     # may start a continuation line
# How many arguments they take. None is any number, given to them as a list.
BUILTINS = {"print": None, "printf": None, "eprint": None, "format": None, "input": None,
            "error": 1, "read": 1, "write": 2, "append": 2, "sleep": 1, "include": 1, "help": 1,
            "load": 1, "save": 1}
OPTIONAL = {"help", "load", "save"}      # a program may use these names for itself
ONLY_STD = {"read", "write", "append", "load", "save", "help"}     # not on a device without files

# Classes that belong to FunkTalk. The rest of what is in the image is Smalltalk's own, and
# a program may have a Time or a Point itself. Such a class gets another global name.
PRELUDE = pathlib.Path(__file__).parent.parent / "lib/funk/prelude.st"
LANGUAGE = {"Main", "Error", "Exception", "System"} | {a or b for a, b in re.findall(r"^(?:(\w+) extend|\w+ subclass: (\w+)) \[", PRELUDE.read_text(), re.M)}
LANGUAGE -= {"Tuple", "Remembering", "StoredValue", "Outcome", "Mailbox"}      # nobody needs these by name
MINE = modules.PREFIX + "* "

class Tok:
    def __init__(self, kind, text, line, nl):
        self.kind, self.text, self.line, self.nl = kind, text, line, nl

BUILTIN_HELP = {
    "print": "print(value, ...)       prints the values and a new line",
    "printf": "printf(pattern, ...)    prints text without a new line. %s text, %d number, %.2f decimals, %x hex, %b binary, %q quoted, %c class",
    "eprint": "eprint(pattern, ...)    like printf, with a new line, to the error output",
    "format": "format(pattern, ...)    like printf, but answers the text",
    "input": "input(question)         waits for a line from the keyboard",
    "error": "error(text)             raises an Error, or any error object",
    "read": "read(name)              the text of a file",
    "write": "write(name, text)       writes a file",
    "append": "append(name, text)      adds to the end of a file",
    "sleep": "sleep(seconds)          other processes go on meanwhile",
    "include": "include(\"name\")         a module. include(\"std\") is the standard library",
    "load": "load(name)              an image from a file: load(\"my.image\").run()",
    "save": "save(name)              saves everything that is going on to a file. false if just started from it",
    "help": "help(anything)          tells what is in it",
}
HELP = """help(x) tells what is in x:
  help(include("std"))   the standard library
  help(5)  help("text")  help([])  help({ })
  help(print)            a function
Built in: """ + " ".join(BUILTIN_HELP)

def entry(text, doc, indent="  "):
    """One line of help."""
    return f"{indent}{text:<{24 - len(indent)}} {doc}".rstrip() if doc else indent + text

# Programs see the letters of a text, Smalltalk's own code its bytes. See prelude.st.
LETTERS = {sel: "_" + sel for sel in ("size", "at:", "at:put:", "first", "last")}

def letters(rcvr, sel):
    return sel if rcvr.kind == "name" and rcvr.name == "super" else LETTERS.get(sel, sel)

def signature(d):
    params = [p for p in d.block.params if p not in ("self", "super")]
    return d.name + (f"({', '.join(params)})" if params else "")

def targets(n):
    """What an = gives values to. (a, b) = ... has several, also (a, (b, c)) = ..."""
    return [t for x in n.items for t in targets(x)] if n.kind == "tuple" else [n]

def is_path(n):
    """include("x"), or names joined by dots"""
    return n.kind == "name" or n.kind == "get" and is_path(n.rcvr) \
        or n.kind == "apply" and n.func.kind == "name" and n.func.name == "include"

def dotted(n):
    return n.name if n.kind == "name" else f"{dotted(n.rcvr)}.{n.name}" if n.kind == "get" else f'include("{n.args[0].value}")'

def first_paragraph(lines):
    lines = [l for l in lines if l is not None] + [""]
    return " ".join(lines[:lines.index("")])

class Parser:
    def __init__(self, text, path):
        self.path, self.toks, self.i, self.parens = path, [], 0, 0
        self.comments = {}          # line -> text after ##, or None for a plain comment
        for i, l in enumerate(text.split("\n"), 1):
            if m := re.match(r"\s*#(?:#(?!#)\s?(.*?)\s*$)?", l):
                self.comments[i] = m[1]
        pos, line, nl = 0, 1, True
        while pos < len(text):
            m = TOKEN.match(text, pos)
            if not m:
                what = f"the text that starts here has no closing {text[pos]}" if text[pos] in "\"'" else f"unexpected character {text[pos]!r}"
                raise CompileError(f"{path}:{line}: {what}")
            pos = m.end()
            if m.lastgroup == "nl":
                line, nl = line + 1, True
            elif m.lastgroup != "skip":
                self.toks.append(Tok(m.lastgroup, m.group(), line, nl))
                nl = False
                for _ in range(m.group().count("\n")):          # a text may have several lines
                    line += 1
                    self.comments.pop(line, None)
        self.toks.append(Tok("eof", "the end of the file", line, True))

    @property
    def t(self):
        return self.toks[self.i]
    def peek(self, n=1):
        return self.toks[min(self.i + n, len(self.toks) - 1)]
    def fail(self, msg, line=None):
        raise CompileError(f"{self.path}:{line or self.t.line}: {msg}")
    def take(self):
        self.i += 1
        return self.toks[self.i - 1]
    def at(self, *texts):
        return self.t.kind in ("op", "ident") and self.t.text in texts
    def accept(self, text):
        return self.take() if self.at(text) else None
    def expect(self, text, why=""):
        return self.accept(text) or self.fail(f"expected '{text}'{why}, found '{self.t.text}'")
    def name(self, what="a name"):
        if self.t.kind != "ident" or self.t.text in WORDS:
            self.fail(f"expected {what}, found '{self.t.text}'")
        return self.take().text
    def path_name(self, what):
        """geo.Dog"""
        text = self.name(what)
        while self.at(".") and not self.t.nl:
            self.take()
            text += "." + self.name(what)
        return text
    def ended(self):
        """Does the statement stop before the current token?"""
        return self.t.kind == "eof" or (self.t.nl and not self.parens and not self.at(*CONTINUES))

    def doc(self, line):
        """The ## lines right above a definition. Plain comments may stand between them."""
        out = []
        while line - 1 in self.comments:
            line -= 1
            out.insert(0, self.comments[line])
        return first_paragraph(out)
    def file_doc(self):
        """The ## lines at the start of the file, unless they belong to the first definition."""
        out, line = [], 1
        while line in self.comments:
            out.append(self.comments[line])
            line += 1
        return "" if out and self.toks[0].line == line else first_paragraph(out)

    # -- definitions

    def file(self):
        out = []
        while self.t.kind != "eof":
            out.append(self.top_level())
        return out

    def top_level(self):
        line = self.t.line
        if self.accept("class"):
            name = self.name("a class name")
            sup = self.path_name("the parent class") if self.accept("is") else None
            if self.at(":"):
                self.fail(f"a class body goes in braces: class {name} {{ ... }}")
            self.expect("{")
            methods = []
            while not self.accept("}"):
                methods.append(self.definition(True))
            return Node("class", line, name=name, sup=sup, methods=methods, doc=self.doc(line))
        if self.t.kind == "ident" and self.peek().text == ":":
            return self.definition(False)
        if self.t.kind == "ident" and self.t.text not in WORDS and self.peek().text == "=":
            name = self.take().text
            self.take()
            value = self.expr()
            if not is_path(value):
                self.fail("outside a block, = is only for include(...). Variables belong in Main", line)
            return Node("include", line, name=name, value=value)
        self.fail("expected a definition such as 'name: { ... }'. Statements belong in Main")

    def unexpected(self):
        if self.at("{"):
            self.fail("a condition needs '?' before its block")
        if self.at("="):
            self.fail("cannot assign to this. Use == to compare")
        self.fail(f"unexpected '{self.t.text}'")

    def session(self):
        """What someone types at a prompt: definitions and statements, mixed."""
        defs, stmts = [], []
        while self.t.kind != "eof":
            if self.accept(";"):
                continue
            if self.at("class") or self.t.kind == "ident" and self.peek().text == ":":
                defs.append(self.top_level())
            else:
                stmts.append(self.statement())
                if self.t.kind != "eof" and not self.at(";") and not self.t.nl:
                    self.unexpected()
        return defs, stmts

    def definition(self, in_class):
        line = self.t.line
        if in_class and self.t.kind == "op" and self.t.text in BINARY:
            name = self.take().text
        elif in_class and self.at("[") and self.peek().text == "]":
            name = self.take().text
            name += self.take().text
            if self.at("="):
                name += self.take().text
        else:
            name = self.name("a method name" if in_class else "a name")
            if in_class and self.at("=") and self.peek().text == ":":
                name += self.take().text        # what  dog.age = 5  calls
        self.expect(":")
        return Node("def", line, name=name, block=self.block(), doc=self.doc(line))

    def block(self):
        line = self.expect("{").line
        parens, self.parens = self.parens, 0
        params, k = [], self.i
        while self.toks[k].kind == "ident" and (self.toks[k].text not in WORDS or self.toks[k].text in ("self", "super")):
            params.append(self.toks[k].text)
            k += 1
            if self.toks[k].text != ",":
                break
            k += 1
        if params and self.toks[k].kind == "op" and self.toks[k].text == "|":
            self.i = k + 1
        else:
            params = []
            self.accept("|")
        if len(set(params)) < len(params):
            self.fail("the same parameter appears twice", line)
        stmts = []
        while not self.at("}"):
            if self.t.kind == "eof":
                self.fail(f"the block opened on line {line} is never closed")
            if self.accept(";"):
                continue
            stmts.append(self.statement())
            if not self.at("}", ";") and not self.t.nl:
                self.unexpected()
        self.take()
        self.parens = parens
        return Node("block", line, params=params, stmts=stmts)

    # -- statements

    def statement(self):
        line = self.t.line
        if self.accept("return"):
            done = self.at("}", ";") or self.t.nl
            return Node("return", line, value=None if done else self.expr())
        if self.t.kind == "ident" and self.t.text not in WORDS and not self.peek().nl:
            if self.peek().text == "<-":
                name = self.take().text
                self.take()
                return Node("assign", line, target=Node("name", line, name=name),
                            value=Node("receive", line, source=self.expr()))
        e = self.expr()
        if self.at("=") and not self.ended():
            self.take()
            if any(t.kind not in ("name", "get", "index") for t in targets(e)):
                self.fail("cannot assign to this. Use == to compare", line)
            return Node("assign", line, target=e, value=self.expr())
        if self.at(*UPDATES) and not self.ended():
            op = self.take().text
            if e.kind not in ("name", "get", "index"):
                self.fail(f"cannot assign to this, {op} needs a variable, a field or an index", line)
            return Node("update", line, target=e, op=UPDATES[op], value=self.expr())
        if self.at("->") and not self.ended():
            self.take()
            return Node("send_to", line, value=e, target=self.expr())
        if self.at("&") and not self.ended():
            self.take()
            name = None if self.at("}", ";") or self.t.nl else self.name("a name for the process")
            return Node("spawn", line, value=e, name=name)
        return e

    # -- expressions

    def expr(self, level=0):
        line, start = self.t.line, self.i
        if self.accept("not"):
            e = Node("unary", line, sel="not", value=self.expr(NOT))
        elif self.accept("-"):
            v = self.expr(NEGATE)
            number = v.kind == "lit" and type(v.value) in (int, float)
            e = Node("lit", line, value=-v.value) if number else Node("unary", line, sel="negated", value=v)
        elif self.accept("<-"):
            e = Node("receive", line, source=self.expr(NEGATE))
        elif self.at("..") and level < RANGE:
            e = self.range(None)
        else:
            e = self.postfix(self.primary())
        bare = self.toks[start].text == ".."            # a range without ( ), whose end was read already
        while not self.ended():
            line, op = self.t.line, self.t.text
            if op == "?" and level <= CHOICE:
                self.take()
                if e.kind == "choice":
                    self.fail("a condition has one '?', then an optional '!'. Values go through several steps with |>")
                then, other = self.expr(CHOICE + 1), None
                if self.at("!") and not self.ended():
                    self.take()
                    self.not_an_error()
                    other = self.expr(CHOICE)
                e = Node("choice", line, cond=e, then=then, other=other)
            elif op == "!" and level <= CHOICE:
                self.take()
                self.not_an_error()
                self.fail("'!' is the other side of a '?'. To handle an error write !>", line)
            elif op == "|>" and level < PIPE:
                self.take()
                if e.kind != "try" or e.handler:
                    e = Node("try", line, first=e, steps=[], handler=None)
                e.steps.append(self.expr(PIPE))
            elif op == "!>" and level < PIPE:
                self.take()
                if e.kind != "try" or e.handler:
                    e = Node("try", line, first=e, steps=[], handler=None)
                e.error = self.error_kind()
                e.handler = self.expr(PIPE)
            elif op == ".." and self.t.kind == "op" and RANGE > level:
                if e.kind == "range":
                    self.fail("a range has one '..'. The step goes after a colon: 1..10:2")
                e, bare = self.range(e), True
            elif self.t.kind in ("op", "ident") and op in BINARY and BINARY[op][0] > level and not (bare and BINARY[op][0] > RANGE):
                self.take()
                power, bare = BINARY[op][0], False
                e = Node("binary", line, op=op, left=e, right=self.expr(power - 1 if op == "^" else power))
                if power == 50:
                    e = self.chain(e)
            else:
                break
        return e

    def chain(self, e):
        """a < b <= c, which means a < b and b <= c with b worked out once"""
        ops, values = [e.op], [e.left, e.right]
        while self.at(*COMPARISONS) and not self.ended():
            op = self.t.text
            if not any(ops[-1] in way and op in way for way in WAYS):
                self.fail(f"after {ops[-1]} there is no {op}. Comparisons in a row go one way, as in a < b <= c. Join others with 'and'")
            self.take()
            ops.append(op)
            values.append(self.expr(50))
        return Node("chain", e.line, ops=ops, values=values) if len(ops) > 1 else e

    def range(self, start):
        """a..b, a.., ..b and .., each with :step or without"""
        line, end, step = self.expect("..").line, None, None
        t = self.t
        if not self.ended() and (t.text in ("-", "<-", "$", "(", "[", "{") if t.kind == "op" else t.text not in ("and", "or", "xor", "is")):
            end = self.expr(RANGE)
        if self.at(":") and not self.ended():
            self.take()
            step = self.expr(RANGE)
        return Node("range", line, start=start, end=end, step=step)

    def error_kind(self):
        """The name in  !> FileError { e | ... }  or  !> geo.TooBig { e | ... }"""
        if self.t.kind != "ident" or self.t.text in WORDS:
            return None
        k = 1
        while self.peek(k).text == "." and self.peek(k + 1).kind == "ident":
            k += 2
        if self.peek(k).text != "{" or self.peek(k).nl:
            return None
        t = self.t
        return Tok("ident", self.path_name("a kind of error"), t.line, t.nl)

    def not_an_error(self):
        """! FileError { ... } was the way to handle errors once."""
        if kind := self.error_kind():
            self.fail(f"to handle a {kind.text} write !> {kind.text} {{ ... }}", kind.line)

    def args(self, close):
        self.parens += 1
        items, labels = [], []
        while not self.at(close):
            label = None
            if self.t.kind == "ident" and self.peek().text == ":":
                label = self.take().text
                self.take()
            labels.append(label)
            items.append(self.expr())
            if not self.accept(","):
                break
        self.parens -= 1
        self.expect(close)
        return items, labels

    def postfix(self, e):
        while True:
            line = self.t.line
            if self.at(".") and not self.ended():
                self.take()
                if self.t.kind != "ident":
                    self.fail(f"expected a name after '.', found '{self.t.text}'")
                name = self.take().text
                if self.at("(") and not self.t.nl:
                    self.take()
                    items, labels = self.args(")")
                    e = Node("call", line, rcvr=e, name=name, args=items, labels=labels)
                else:
                    e = Node("get", line, rcvr=e, name=name)
            elif self.at("(") and not self.t.nl:
                self.take()
                items, labels = self.args(")")
                if any(labels):
                    self.fail("only methods take labelled arguments", line)
                e = Node("apply", line, func=e, args=items)
            elif self.at("[") and not self.t.nl:
                self.take()
                items, _ = self.args("]")
                if len(items) != 1:
                    self.fail("an index is a single value", line)
                e = Node("index", line, rcvr=e, index=items[0])
            else:
                return e

    def has_source(self):
        """Does  x in ...  or  (a, b) in ...  start here?"""
        k, depth = 0, 0
        while (t := self.peek(k)).text in ("(", ")", ",") and (depth or t.text == "(") or t.kind == "ident" and t.text not in WORDS:
            depth += (t.text == "(") - (t.text == ")")
            k += 1
            if not depth:
                break
        return k > 0 and not depth and self.peek(k).text == "in" and self.peek(k).kind == "ident"

    def pattern(self):
        """A name, or names in parentheses, for one item"""
        line = self.t.line
        if not self.accept("("):
            return Node("name", line, name=self.name("a name for the items"))
        items = [self.pattern()]
        while self.accept(",") and not self.at(")"):
            items.append(self.pattern())
        self.expect(")")
        return Node("tuple", line, items=items) if len(items) > 1 else items[0]

    def collection(self, line):
        """[1, 2], [1: 2], [:], [x in list | x * 2] and [(a, b) in pairs, c in other | a + b + c]"""
        self.parens += 1
        if self.has_source():
            names, sources = [], []
            while True:
                names.append(self.pattern())
                if not self.accept("in"):
                    self.fail(f"where do the values of {shown(names[-1])} come from? {shown(names[-1])} in ...")
                sources.append(self.expr())
                if not self.accept(","):
                    break
            every = [t.name for n in names for t in targets(n)]
            if len(set(every)) < len(every):
                self.fail("the same name appears twice", line)
            self.expect("|")
            value = self.expr()
            if self.at(":"):
                self.fail("for a map make tuples first: [... | (key, value)].toMap()")
            self.parens -= 1
            self.expect("]")
            return Node("together", line, names=names, sources=sources, value=value)
        items, keys = [], []
        if self.accept(":"):
            self.parens -= 1
            self.expect("]")
            return Node("map", line, keys=[], items=[])
        while not self.at("]"):
            items.append(self.expr())
            if self.at(":") or keys:
                if len(keys) < len(items) - 1 or not self.at(":"):
                    self.fail("either every item has a key or none")
                self.take()
                keys.append(items.pop())
                items.append(self.expr())
            if not self.accept(","):
                break
        self.parens -= 1
        self.expect("]")
        return Node("map", line, keys=keys, items=items) if keys else Node("list", line, items=items)

    def whole_number(self, t):
        """1_000, 0xff, 0o17, 0b101, and 36rFUNK as in Smalltalk: any base from 2 to 36"""
        base, letter, digits = re.fullmatch(r"(?:(\d+)([xobr]))?(\w+)", t.text).groups()
        base = {"x": 16, "o": 8, "b": 2}.get(letter) or int(base or 10)
        if not 2 <= base <= 36:
            self.fail(f"a base goes from 2 to 36, not {base}", t.line)
        digits = digits.replace("_", "")
        for c in digits:
            if not c.isascii() or int(c, 36) >= base:
                self.fail(f"{c} is no digit in base {base}", t.line)
        return int(digits, base) if digits else self.fail(f"{t.text} has no digits", t.line)

    def primary(self):
        t = self.t
        if self.at("{"):
            return self.block()
        self.take()
        if t.kind == "int":
            return Node("lit", t.line, value=self.whole_number(t))
        if t.kind == "float":
            return Node("lit", t.line, value=float(t.text.replace("_", "")))
        if t.kind in ("string", "atom"):
            def escape(m):
                return ESCAPES[m[1]] if m[1] in ESCAPES else self.fail(f"unknown escape \\{m[1]}", t.line)
            text = t.text[1:] if t.kind == "atom" else t.text
            if text[0] == "'":                  # just as it stands there
                text = text[1:-1]
            elif text[0] == '"':
                text = re.sub(r"\\([\s\S])", escape, text[1:-1])
            return Node("lit", t.line, value=Sym(text) if t.kind == "atom" else text)
        if t.text == "$":                       # $list.items is the size of the items
            return Node("unary", t.line, sel="size", value=self.postfix(self.primary()))
        if t.kind == "ident":
            if t.text in ("true", "false", "nil"):
                return Node("lit", t.line, value={"true": True, "false": False, "nil": None}[t.text])
            if t.text in ("self", "super"):
                return Node(t.text, t.line)
            if t.text not in WORDS:
                return Node("name", t.line, name=t.text)
        if t.text == "(":
            self.parens += 1
            e = self.statement()                # (x = f()) has the value of x
            self.parens -= 1
            if e.kind in ("return", "spawn", "send_to"):
                self.fail("only a value can go in parentheses", t.line)
            if self.at(","):
                items = [e]
                self.parens += 1
                while self.accept(",") and not self.at(")"):
                    items.append(self.expr())
                self.parens -= 1
                if len(items) == 1:
                    self.fail("a tuple has at least two values: (a, b)")
                e = Node("tuple", t.line, items=items)
            self.expect(")")
            return e
        if t.text == "[":
            return self.collection(t.line)
        self.fail(f"expected a value, found '{t.text}'", t.line)

# ------------------------------------------------------------------- lowering

def shown(n):
    return n.name if n.kind == "name" else f"({', '.join(shown(x) for x in n.items)})"

class Scope:
    """Names of one block. Blocks attached to `?` share their parent's names, so
    a variable first assigned in one is still there afterwards."""
    def __init__(self, parent, params=(), shared=False):
        self.parent, self.params, self.shared = parent, list(params), shared
        self.temps, self.changed = [], []
    def find(self, name):
        s = self
        while s and name not in s.params and name not in s.temps:
            s = s.parent
        return s
    def declare(self, name):
        if self.shared:
            return self.parent.declare(name)
        self.temps.append(name)
    def visible(self):
        return set(self.params) | set(self.temps) | (self.parent.visible() if self.parent else set())

class SessionScope(Scope):
    """Variables of a session. They live in the image as globals, under a name
    that cannot clash with anything else."""
    PREFIX = "var "
    def __init__(self, names):
        super().__init__(None)
        self.temps, self.new = list(names), []
    def declare(self, name):
        self.temps.append(name)
        self.new.append(name)

def spelled(scope, name):
    return SessionScope.PREFIX + name if isinstance(scope, SessionScope) else name

def is_setter(d):
    """A method for  dog.age = 5 , and not an operator such as <= ."""
    return d.name.endswith("=") and (d.name[0].isalpha() or d.name[0] == "_")

def stores(d):
    """age=: { self, old, new | ... } answers what to store. With one value it is just a method."""
    return is_setter(d) and len(set(d.block.params) - {"self", "super"}) == 2

def selector(name, count, labels=()):
    parts = [l or "_" for l in labels[1:]] or ["_"] * (count - 1)
    return name + "".join(f":{p}" for p in parts) + ":" if count else name

def send(line, rcvr, sel, *args):
    return Node("send", line, rcvr=rcvr, sel=sel, args=list(args))
def name(line, text):
    return Node("name", line, name=text)
def lit(line, value):
    return Node("lit", line, value=value)

class Lowering:
    replacing = False           # may definitions replace earlier ones?
    updates = 0                 # += inside the target of another one
    chains = 0                  # a < b < c inside another one

    def __init__(self, img, program, library, registry=None, module=None):
        """program: [(path, definitions)] for every .funk file
        library: classes from .st files, which are not in the image yet
        module: what is being compiled, if it is not the program itself"""
        self.img, self.library = img, library
        self.classes, self.functions, self.includes = {}, {}, {}
        self.modules, self.module = registry or modules.Modules(self), module
        self.home = module.global_name if module else "Main"
        self.path, self.fields, self.cls, self.doc = "", [], None, ""
        self.base = None            # "core" or "std", see packages.py
        self.hidden = set(img.named) - LANGUAGE
        self.common = {s.data.decode() for s in img.methods(img.named["Object"])}
        for path, defs in program:
            self.define(path, defs)

    def define(self, path, defs):
        self.base = self.base or packages.base_of(path)
        seen = set()
        for d in defs:
            kinds = [self.classes, self.functions, self.includes]
            mine = kinds.pop({"class": 0, "include": 2}.get(d.kind, 1))
            if d.name in seen or any(d.name in k for k in kinds) or not self.replacing and d.name in mine:
                raise CompileError(f"{path}:{d.line}: {d.name} is defined twice")
            if d.kind != "class" and d.name in BUILTINS and d.name not in OPTIONAL:
                raise CompileError(f"{path}:{d.line}: {d.name} is built in, pick another name")
            if d.kind != "class" and d.name == "Main" and d.kind != "include" and d.block.params:
                raise CompileError(f"{path}:{d.line}: Main takes no parameters. The arguments are in std.env.args, after std = include(\"std\")")
            if d.kind == "class" and d.name == "Main":
                raise CompileError(f"{path}:{d.line}: Main is the program itself: Main: {{ ... }}")
            seen.add(d.name)
            d.path = path
            mine[d.name] = d

    # -- modules

    def static(self, n, scope):
        """The module, or the thing in a module, that an expression names. Or None."""
        if n.kind == "name":
            return self.include(n.name) if n.name in self.includes and not scope.find(n.name) else None
        if n.kind == "apply" and n.func.kind == "name" and n.func.name == "include":
            if len(n.args) != 1 or n.args[0].kind != "lit" or type(n.args[0].value) is not str:
                self.fail(n, "include takes one text in quotes, because it is looked up before the program runs")
            try:
                return modules.Ref("module", self.modules.find(n.args[0].value, self.path, self.base or "std"))
            except CompileError as e:           # errors inside a module name their own place
                raise e if re.match(r"[^ ]+:\d+: ", str(e)) else CompileError(f"{self.path}:{n.line}: {e}")
        if n.kind == "get":
            r = self.static(n.rcvr, scope)
            return self.member(n, r.module, n.name) if r and r.kind == "module" else None
        return None

    def member(self, n, module, x):
        found = module.member(x)
        if not found:
            if module.title == "core" and (modules.STD / f"{x}.funk").is_file():
                self.fail(n, f"{x} is not in core, only in std")
            close = difflib.get_close_matches(x, module.names(), 1)
            names = sorted(module.names())
            hint = f", did you mean '{close[0]}'?" if close else \
                f". See help({dotted(n.rcvr)})" if self.modules.documented and is_path(n.rcvr) else \
                f". It has {', '.join(names[:8])}" + ", ..." * (len(names) > 8)
            self.fail(n, f"{module.title} has no '{x}'{hint}")
        return found

    def include(self, x):
        """What the name x, given to an include, stands for."""
        d = self.includes[x]
        if isinstance(d, modules.Ref):
            return d
        if d is None:
            raise CompileError(f"{self.path}: the include {x} refers to itself")
        self.includes[x], saved, self.path = None, self.path, d.path
        ref = self.static(d.value, Scope(None))
        if not ref:
            self.fail(d, "outside a block, = is only for include(...) and what is in a module")
        self.includes[x], self.path = ref, saved
        return ref

    def whole(self, l, ref):
        """A module as a value. Which parts will be used is not known, so take all."""
        if isinstance(ref.module, modules.Folder):
            ref.module.whole()
        return name(l, ref.global_name)

    def as_value(self, l, ref):
        if ref.kind != "function":
            return self.whole(l, ref)
        ps = [f"a{i}" for i in range(ref.count)]
        return Node("block", l, params=ps, temps=[], stmts=[self.call_ref(l, ref, [name(l, p) for p in ps])])

    def call_ref(self, n, ref, args):
        l = n if isinstance(n, int) else n.line
        if ref.kind == "class":
            self.fail(n, f"make an object with {ref.name}.init(...)")
        if ref.kind == "module":
            self.fail(n, f"{ref.module.title} is a module, call something in it")
        if ref.count != len(args):
            self.fail(n, f"{ref.name} takes {ref.count} argument{'s' * (ref.count != 1)}, not {len(args)}")
        return send(l, name(l, ref.module.global_name), selector(ref.name, len(args)), *args)

    def named_function(self, n, scope):
        """Is this the name of something to call, rather than a value?"""
        ref = n.kind == "get" and self.static(n, scope)
        return n.kind == "name" or bool(ref) and ref.kind == "function" and ref.count > 0

    # -- help

    def class_help(self, d, indent=""):
        lines = [entry(f"{d.name}{' is ' + d.sup if d.sup else ''}, a class", d.doc, indent)]
        for m in d.methods:
            lines.append(entry(signature(m), m.doc, indent + "  "))
        if d.own:
            lines.append(f"{indent}  fields: {' '.join(d.own)}")
        return lines

    def module_help(self):
        lines = [self.module.title + (": " + self.doc if self.doc else "")]
        lines += [entry(signature(d), d.doc) for f, d in self.functions.items() if f != "Main"]
        for d in self.classes.values():
            lines += self.class_help(d, "  ")
        lines += [entry(x, "included") for x in self.includes]
        return lines

    def help_method(self, line, lines):
        return self.simple(line, "helpText", [], [Node("return", line, value=lit(line, "\n".join(lines)))], True)

    def help(self, n, scope):
        """help(x). Functions are known here, all else says it itself when running."""
        l, show = n.line, lambda text: send(n.line, name(n.line, "Builtins"), "print:", Node("brace", n.line, items=[lit(n.line, text)]))
        if not self.modules.documented:
            self.fail(n, "help is for the prompt, and for programs that call it in their own files")
        if not n.args:
            return show(HELP)
        if len(n.args) > 1:
            self.fail(n, "help takes one thing")
        a = n.args[0]
        ref = self.static(a, scope)
        if ref and ref.kind == "function":
            return send(l, name(l, "Builtins"), "showHelp:in:", lit(l, ref.name), name(l, ref.module.global_name))
        if a.kind == "name" and not scope.find(a.name):
            if a.name in self.functions:
                d = self.functions[a.name]
                known = self.img.globals.get(Session.HELP + d.name)      # from an earlier input
                return show(known.data[1].data.decode() if known and not hasattr(d, "doc") else entry(signature(d), getattr(d, "doc", ""), ""))
            if a.name in BUILTIN_HELP:
                return show(BUILTIN_HELP[a.name])
        return send(l, name(l, "Builtins"), "showHelp:", self.expr(a, scope))

    def answer(self, line, sel, global_name):
        return self.simple(line, sel, [], [Node("return", line, value=name(line, global_name))], True)

    def module_units(self):
        """The module as a class. Others can also reach everything in it by message,
        for modules that are passed around: a function with parameters as a block."""
        out = self.class_units()
        methods = []
        for f, d in self.functions.items():
            if f == "Main":                     # a library may also be a program
                continue
            m = self.method(d.path, d, [], None)
            m.meta = True
            methods.append(m)
            if d.block.params:
                block = self.as_value(d.line, modules.Ref("function", self.module, f, len(d.block.params)))
                methods.append(self.simple(d.line, f, [], [Node("return", d.line, value=block)], True))
        methods += [self.answer(d.line, c, self.global_name(c)) for c, d in self.classes.items()]
        for x in self.includes:
            ref = self.include(x)
            if ref.kind != "function" and not isinstance(ref.module, modules.Folder):
                methods.append(self.answer(1, x, ref.global_name))
        if self.modules.documented:
            methods.append(self.help_method(1, self.module_help()))
        out.append((self.path or self.module.id, Node("class", 1, sup="Object", name=self.home, title=self.module.title,
                                                     ivars=[], cvars=[], methods=methods)))
        return out

    # -- classes

    def global_name(self, cls):
        return f"{self.home} {cls}" if self.module else MINE + cls if cls in self.hidden else cls

    def known(self, x):
        """Is x a class of the library?"""
        if x == "Host":                             # the door to the system
            if self.base == "core":
                return False
            self.modules.host = True
        return x in self.img.named and (not self.module or not self.modules.visible or x in self.modules.visible)

    def actual(self, x):
        """The global name of a class that is in the image already."""
        return MINE + x if not self.module and MINE + x in self.img.named else x

    def find_class(self, text, line):
        """(global name, its Lowering, its definition), the last two only if it is being compiled."""
        first, *rest = text.split(".")
        if not rest and first in self.classes:
            return self.global_name(first), self, self.classes[first]
        if first in self.includes:
            n = name(line, first)
            for r in rest:
                n = Node("get", line, rcvr=n, name=r)
            ref = self.static(n, Scope(None))
            if ref and ref.kind == "class":
                front = getattr(ref.module, "front", None)
                return ref.global_name, front, front and front.classes[ref.name]
        return (self.actual(first), None, None) if not rest and self.known(first) else None

    def fail(self, n, msg):
        raise CompileError(f"{self.path}:{n.line}: {msg}")

    def fields_of(self, d, seen=()):
        """All fields of a class. Each is created by `self.x = ...` in one of its methods."""
        me = self.global_name(d.name)
        if me in seen:
            raise CompileError(f"{d.path}:{d.line}: {d.name} inherits from itself")
        inherited = []
        d.parent = "Object"
        if d.sup:
            self.path = d.path
            found = self.find_class(d.sup, d.line)
            if not found:
                raise CompileError(f"{d.path}:{d.line}: unknown class {d.sup}")
            d.parent, front, parent = found
            inherited = front.fields_of(parent, (*seen, me)) if parent else self.library_fields(d.parent)
        own = []
        def walk(n):
            if isinstance(n, list):
                for x in n:
                    walk(x)
            elif isinstance(n, Node):
                for t in targets(n.target) if n.kind == "assign" else []:
                    if t.kind == "get" and t.rcvr.kind == "self" and t.name not in inherited + own:
                        own.append(t.name)
                for v in list(n.__dict__.values()):
                    walk(v)
        for m in d.methods:
            walk(m.block)
            if stores(m) and "self" in m.block.params and m.name[:-1] not in inherited + own:
                own.append(m.name[:-1])
        d.own = own
        return inherited + own

    def library_fields(self, cls):
        d = self.library.get(cls)
        return self.library_fields(d.sup) + d.ivars if d else self.img.ivars(self.img.named[cls])

    def units(self):
        """Definitions in the form stkc's own parser produces, parents first."""
        for x in self.includes:                 # report mistakes even in unused ones
            self.include(x)
        out = self.class_units()
        main = self.functions.get("Main")
        if not main:
            raise CompileError("no Main: add  Main: { ... }")
        methods = [self.method(d.path, d, [], None) for d in self.functions.values()]
        for m in methods:
            m.meta = True
        line = main.line
        start = send(line, name(line, "self"), "Main")
        channel = name(line, "Channel")
        methods.append(self.simple(line, "main", [], [
            send(line, channel, "startUp"), start, send(line, channel, "reportUnheard")], True))
        out.append((main.path, Node("class", line, sup="Object", name="Main", ivars=[], cvars=[], methods=methods)))
        return modules.parents_first(out + self.modules.units())

    def class_units(self):
        for d in self.classes.values():
            self.fields_of(d)
        return [(d.path, self.lower_class(d)) for d in self.classes.values()]

    def simple(self, line, sel, params, stmts, meta=False):
        return Node("method", line, sel=sel, params=params, temps=[], prim=0, stmts=stmts, meta=meta)

    def lower_class(self, d):
        fields, methods, taken = self.fields_of(d), [], set()
        stored = self.stored_values(d)
        for m in d.methods:
            node = self.method(d.path, m, fields, d)
            if m.name in stored and not node.params:
                # The block only runs for the first value, as a method of its own.
                l, first = m.line, m.name + " first"
                methods.append(self.simple(l, first, [], node.stmts, True))
                methods[-1].temps, methods[-1].path, methods[-1].functions = node.temps, d.path, False
                start = Node("block", l, params=[], temps=[], stmts=[send(l, name(l, self.global_name(d.name)), first)])
                node.temps, node.stmts = [], [Node("return", l, value=send(l, self.cell(l, d, m.name), "get:", start))]
            elif stores(m):
                # The block is a method of its own here too. Its answer is stored.
                l, x, kept = m.line, m.name[:-1], copy.copy(node)
                kept.sel = selector(m.name + " next", 2)
                methods.append(kept)
                me = name(l, self.global_name(d.name) if node.meta else "self")
                old = send(l, me, x) if node.meta else name(l, "self." + x)
                new = send(l, me, kept.sel, old, name(l, "value"))
                node = self.simple(l, m.name, ["value"], [Node("return", l, value=(
                    send(l, self.cell(l, d, x), "set:", new) if node.meta else Node("assign", l, name="self." + x, value=new)))], node.meta)
            if (node.sel, node.meta) in taken:
                raise CompileError(f"{d.path}:{m.line}: {d.name} has two methods {m.name} with the same parameters")
            taken.add((node.sel, node.meta))
            methods.append(node)
            if m.name == "init":
                node.meta = False
            elif node.meta:
                # Without self it works on the class and on its objects, except for what
                # every object knows already, like text: that is meant for the objects.
                methods.append(self.simple(m.line, node.sel, node.params, node.stmts))
                methods[-1].temps, methods[-1].path, methods[-1].functions = node.temps, d.path, False
                if node.sel in self.common:
                    methods.pop(-2)
            if m.name == "init":                        # Person.init(...) makes the object
                l, ps = m.line, [f"a{i}" for i in range(len(node.params))]
                obj = send(l, name(l, "self"), "basicNew")
                methods.append(self.simple(l, node.sel, ps, [Node("return", l, value=Node(
                    "cascade", l, rcvr=obj, msgs=[Node("send", l, rcvr=None, sel=node.sel, args=[name(l, p) for p in ps]),
                                                  Node("send", l, rcvr=None, sel="yourself", args=[])]))], True))
        if self.modules.documented:
            methods.append(self.help_method(d.line, self.class_help(d)))
        written = {m.sel for m in methods if not m.meta}
        methods += self.comparisons(d.line, written)
        for f in d.own:
            if f not in written:
                methods.append(self.simple(d.line, f, [], [Node("return", d.line, value=name(d.line, f))]))
            if f + "=" not in written:
                methods.append(self.simple(d.line, f + "=", ["new'"], [
                    Node("return", d.line, value=Node("assign", d.line, name=f, value=name(d.line, "new'")))]))
        return Node("class", d.line, sup=d.parent, name=self.global_name(d.name), title=d.name, ivars=d.own, cvars=[self.cell_name(d, x) for x in stored], methods=methods)

    def comparisons(self, l, written):
        """One of < > <= >= is enough, the others follow from it."""
        me, other = name(l, "self"), name(l, "other")
        base = next((op for op in ("<", ">", "<=", ">=") if op in written), None)
        out = []
        for op in ("<", ">", "<=", ">=") if base else ():
            if op not in written:
                strict, turned = (op[1:] == base[1:]), (op[0] == base[0]) != (op[1:] == base[1:])
                value = send(l, other, base, me) if turned else send(l, me, base, other)
                out.append(self.simple(l, op, ["other"], [Node("return", l, value=value if strict else send(l, value, "not"))]))
        return out

    def stored_values(self, d):
        """count=: { old, new | new } makes count a value that the class keeps."""
        found = []
        for m in d.methods:
            x = m.name[:-1]
            if is_setter(m) and not {"self", "super"} & set(m.block.params):
                if self.assigns_static(m.block, x, d):
                    raise CompileError(f"{d.path}:{m.line}: {m.name} would call itself here. "
                                       f"Answer the value to store instead: {m.name}: {{ old, new | new }}")
                if stores(m):
                    if not any(g.name == x and not g.block.params for g in d.methods):
                        raise CompileError(f"{d.path}:{m.line}: {x} needs a first value: {x}: {{ ... }}")
                    found.append(x)
        return found

    def assigns_static(self, n, x, d):
        """Is there a Self.x = ... in n, or Dog.x = ... where d is Dog?"""
        if isinstance(n, list):
            return any(self.assigns_static(v, x, d) for v in n)
        if not isinstance(n, Node):
            return False
        return any(t.kind == "get" and t.name == x and t.rcvr.kind == "name" and t.rcvr.name in ("Self", d.name)
                   for t in (targets(n.target) if n.kind in ("assign", "update") else [])) \
            or any(self.assigns_static(v, x, d) for v in n.__dict__.values())

    def cell_name(self, d, x):
        return f"{self.global_name(d.name)} {x}"        # no other name has a space

    def cell(self, l, d, x):
        """Holds the value. Made when it is first needed."""
        var = self.cell_name(d, x)
        new = Node("block", l, params=[], temps=[], stmts=[
            Node("assign", l, name=var, value=send(l, name(l, "StoredValue"), "new"))])
        return send(l, name(l, var), "ifNil:", new)

    def method(self, path, d, fields, cls):
        self.path, self.fields, self.cls = path, fields, cls
        params, self.listed = list(d.block.params), []
        while params and params[0] in ("self", "super"):
            self.listed.append(params.pop(0))
        if "self" in params or "super" in params:
            self.fail(d, "self and super come before the other parameters")
        if self.listed and not cls:
            self.fail(d, f"only methods of a class take {self.listed[0]}")
        self.has_self = bool(self.listed)
        scope = Scope(None, params)
        stmts = self.body(d.block.stmts, scope)
        if stmts and stmts[-1].kind != "return":
            stmts[-1] = Node("return", stmts[-1].line, value=stmts[-1])
        elif not stmts:
            stmts = [Node("return", d.line, value=lit(d.line, None))]
        params, stmts = self.finish(scope, stmts, d.line)
        if d.name in BINARY:
            if len(params) != 1:
                self.fail(d, f"the operator {d.name} takes self and one other value")
            self.has_self = True
            sel = BINARY[d.name][1] or self.fail(d, f"{d.name} cannot be redefined")
        elif d.name == "[]":
            if len(params) != 1:
                self.fail(d, f"{d.name} takes one value as index/key, and self before them if it is for objects")
            self.has_self = True 
            sel = "at:"
        elif d.name == "[]=":
            if len(params) != 2:
                self.fail(d, f"{d.name} takes an index/key value, a value to be assigned against it, and self before them if it is for objects")
            self.has_self = True 
            sel = "at:put:"
        elif d.name.endswith("="):
            if len(params) not in (1, 2):
                self.fail(d, f"{d.name} takes the old and the new value, and self before them if it is for objects")
            sel = d.name
        else:
            sel = selector(d.name, len(params))
        return Node("method", d.line, sel=sel, params=params, temps=scope.temps, prim=0,
                    stmts=stmts, meta=bool(cls) and not self.has_self, path=path, functions=not cls)

    def finish(self, scope, stmts, line):
        """Parameters are read-only underneath. Copy the ones that get assigned."""
        params = [p + "'" if p in scope.changed else p for p in scope.params]
        copies = [Node("assign", line, name=p, value=name(line, p + "'")) for p in scope.changed]
        scope.temps += scope.changed
        return params, copies + stmts

    def body(self, stmts, scope):
        out = []
        for i, s in enumerate(stmts):
            if s.kind == "return" and i < len(stmts) - 1:
                self.fail(stmts[i + 1], "this can never run, it comes after return")
            s.unused = i < len(stmts) - 1               # nobody sees its value
            out.append(self.expr(s, scope))
        return out

    def block(self, n, scope, shared=False):
        """A block as a value, or a branch or loop body that stkc will inline."""
        for p in ("self", "super"):
            if p in n.params:
                self.fail(n, f"only methods of a class take {p}")
        s = Scope(scope, n.params, shared)
        stmts = self.body(n.stmts, s)
        params, stmts = self.finish(s, stmts, n.line)
        return Node("block", n.line, params=params, temps=s.temps, stmts=stmts)

    def branch(self, n, scope):
        """One side of a choice: a block, or a plain value."""
        if n.kind == "block":
            if n.params:
                self.fail(n, "the blocks of a condition take no parameters. For the value of something write |> { x | ... }, for its error !> { e | ... }")
            return self.block(n, scope, True)
        return Node("block", n.line, params=[], temps=[], stmts=[self.expr(n, scope)])

    def is_boolean(self, n):
        return (n.kind == "lit" and isinstance(n.value, bool) or n.kind == "chain"
                or n.kind == "binary" and (BINARY[n.op][0] == 50 or n.op in ("and", "or")
                                           and self.is_boolean(n.left) and self.is_boolean(n.right))
                or n.kind == "unary" and n.sel == "not" and self.is_boolean(n.value))

    def assign(self, n, target, value, scope, block=None):
        """value is lowered already, or given as an unlowered block that may call itself."""
        found = scope.find(target)
        if not found:
            if target in self.functions or target in self.classes or target in BUILTINS and target not in OPTIONAL or self.known(target):
                self.fail(n, f"'{target}' is already the name of a function or class")
            if target in self.includes:
                self.fail(n, f"'{target}' is already the name of an include")
            scope.declare(target)
        elif target in found.params and target not in found.changed:
            found.changed.append(target)
        if block:
            value = self.block(block, scope)
        return Node("assign", n.line, name=spelled(scope.find(target), target), value=value)

    def lookup(self, n, scope):
        l, x = n.line, n.name
        found = scope.find(x)
        if found:
            return name(l, spelled(found, x))
        if x == "Self" and self.cls:
            return name(l, self.global_name(self.cls.name))
        if x in self.includes:
            return self.as_value(l, self.include(x))
        if x in self.classes:
            return name(l, self.global_name(x))
        if self.known(x):
            return name(l, self.actual(x))
        if x in self.functions or x in BUILTINS:        # a function used as a value
            count = len(self.functions[x].block.params) if x in self.functions else BUILTINS[x] or 1
            ps = [f"a{i}" for i in range(count)]
            args = [name(l, p) for p in ps]
            return Node("block", l, params=ps, temps=[], stmts=[self.call_function(n, x, args)])
        if x in self.fields:
            self.fail(n, f"unknown name '{x}'. For the field write self.{x}")
        known = scope.visible() | set(self.functions) | set(self.classes) | set(BUILTINS) | set(self.includes)
        close = difflib.get_close_matches(x, known, 1)
        self.fail(n, f"unknown name '{x}'" + (f", did you mean '{close[0]}'?" if close else ""))

    def in_base(self, n, f):
        if f in ONLY_STD and self.base == "core" and f not in self.functions:
            self.fail(n, f"{f} is only in std, and this is for base = \"core\"")

    def call_function(self, n, f, args):
        l = n.line
        self.in_base(n, f)
        if f in self.functions:
            want = len(self.functions[f].block.params)
            if want != len(args):
                self.fail(n, f"{f} takes {want} argument{'s' * (want != 1)}, not {len(args)}")
            return send(l, name(l, self.home), selector(f, len(args)), *args)
        if f == "help":
            return send(l, name(l, "Builtins"), "showHelp:", *args)
        if f == "include":
            self.fail(n, "include takes one text in quotes, because it is looked up before the program runs")
        if BUILTINS[f] is None:
            if f not in ("print", "input") and not args:
                self.fail(n, f"{f} needs a text to print")
            return send(l, name(l, "Builtins"), f + ":", Node("brace", l, items=args))
        if len(args) != BUILTINS[f]:
            self.fail(n, f"{f} takes {BUILTINS[f]} argument{'s' * (BUILTINS[f] > 1)}, not {len(args)}")
        return send(l, name(l, "Builtins"), selector(f, len(args)), *args)

    def expr(self, n, scope):
        return getattr(self, "x_" + n.kind)(n, scope)

    def x_lit(self, n, scope):
        return lit(n.line, n.value)
    def x_name(self, n, scope):
        return self.lookup(n, scope)
    def x_self(self, n, scope):
        if not self.has_self:
            self.fail(n, f"no {n.kind} here. A method needs it before its other parameters: {{ {n.kind}, ... | ... }}")
        if n.kind not in self.listed:
            both = "self, super" if n.kind == "super" else "super, self"
            self.fail(n, f"to use {n.kind}, list it: {{ {n.kind} | ... }} or {{ {both} | ... }}")
        return name(n.line, n.kind)
    x_super = x_self
    def x_block(self, n, scope):
        return self.block(n, scope)
    def x_list(self, n, scope):
        items = [self.expr(x, scope) for x in n.items]
        if len(items) > 120:
            self.fail(n, "a list literal can have at most 120 items")
        return send(n.line, Node("brace", n.line, items=items), "asList")
    def x_tuple(self, n, scope):
        if len(n.items) > 120:
            self.fail(n, "a tuple can have at most 120 values")
        return send(n.line, name(n.line, "Tuple"), "of:", Node("brace", n.line, items=[self.expr(x, scope) for x in n.items]))
    def x_map(self, n, scope):
        if len(n.items) > 60:
            self.fail(n, "a map literal can have at most 60 items")
        items = [self.expr(x, scope) for kv in zip(n.keys, n.items) for x in kv]
        return send(n.line, name(n.line, "Map"), "of:", Node("brace", n.line, items=items))
    def x_together(self, n, scope):
        l = n.line
        # (a, b) in pairs: the block gets the tuple and takes it apart
        params = [x.name if x.kind == "name" else f"item{i}'" for i, x in enumerate(n.names)]
        apart = [Node("assign", l, target=x, value=name(l, p), fresh=True) for x, p in zip(n.names, params) if x.kind != "name"]
        block = self.block(Node("block", l, params=params, stmts=[*apart, n.value]), scope)
        return send(l, name(l, "Builtins"), "listFrom:do:",
                    Node("brace", l, items=[self.expr(s, scope) for s in n.sources]), block)
    def x_return(self, n, scope):
        return Node("return", n.line, value=self.expr(n.value, scope) if n.value else lit(n.line, None))
    def x_receive(self, n, scope):
        return send(n.line, self.expr(n.source, scope), "receive")
    def x_send_to(self, n, scope):
        value = self.expr(n.value, scope)
        return send(n.line, self.expr(n.target, scope), "post:", value)
    def x_spawn(self, n, scope):
        if n.value.kind == "block" and len(n.value.params) > 1:
            self.fail(n, "a process block takes at most one parameter, its end of the channel")
        run = send(n.line, name(n.line, "Channel"), "run:" if n.name else "start:", self.expr(n.value, scope))
        return self.assign(n, n.name, run, scope) if n.name else run

    def x_unary(self, n, scope):
        value = self.expr(n.value, scope)
        return send(n.line, value, letters(value, n.sel))

    def x_binary(self, n, scope):
        l, left = n.line, self.expr(n.left, scope)
        if n.op not in ("and", "or"):
            return send(l, left, BINARY[n.op][1], self.expr(n.right, scope))
        if n.right.kind == "lit" and type(n.right.value) is int:
            return send(l, left, {"and": "bitAnd:", "or": "bitOr:"}[n.op], lit(l, n.right.value))
        right = Node("block", l, params=[], temps=[], stmts=[self.expr(n.right, scope)])
        # Known Booleans become jumps. Otherwise the left value decides: a Boolean
        # may skip the right side, an integer combines the bits of both.
        plain = {"and": "and:", "or": "or:"} if self.is_boolean(n.left) else {"and": "andAlso:", "or": "orElse:"}
        return send(l, left, plain[n.op], right)

    def x_chain(self, n, scope):
        """The values in the middle are kept, and nothing after the first false is worked out."""
        l, first, *rest = n.line, *n.values
        self.chains += 1
        kept = [f"chain{self.chains}'{i}" for i in range(len(rest) - 1)]
        left, tests = self.expr(first, scope), []
        for i, (op, x) in enumerate(zip(n.ops, rest)):
            right = self.expr(x, scope)
            if i < len(kept):
                right = Node("assign", x.line, name=kept[i], value=right)
            tests.append(send(l, left, BINARY[op][1], right))
            left = i < len(kept) and name(l, kept[i])
        self.chains -= 1
        whole = tests.pop()
        while tests:
            whole = send(l, tests.pop(), "and:", Node("block", l, params=[], temps=[], stmts=[whole]))
        return send(l, Node("block", l, params=[], temps=kept, stmts=[whole]), "value")

    def x_try(self, n, scope):
        """first |> step |> step !> handler: each step gets the value before it, and
        an error anywhere skips to the handler."""
        l, first = n.line, n.first
        for b, most, text in [(first, 0, "a block before |> or !> takes no parameters"), (n.handler, 1, "a handler takes at most one parameter")]:
            if b and b.kind == "block" and len(b.params) > most:
                self.fail(b, text)
        if first.kind != "block":                   # may turn out to be a process
            value = self.expr(first, Scope(scope, (), True))
            if first.kind == "name":                # a variable may hold a block
                value = send(l, value, "attempt")
            return self.flow(l, value, n.steps, n.handler, scope, self.error_class(n))
        # With a handler all of this runs inside a block of its own.
        inner = Scope(scope, (), True) if n.handler else scope
        value = send(l, self.block(first, inner, True), "value")
        for s in n.steps:
            value = send(s.line, self.step_value(s, inner), "valueAfter:", value)
        if not n.handler:
            return value
        body = Node("block", l, params=[], temps=[], stmts=[value])
        handler = self.step_value(n.handler, scope)
        if self.named_function(n.handler, scope):
            handler = Node("block", l, params=["e'"], temps=[], stmts=[send(l, handler, "valueAfter:", name(l, "e'"))])
        return send(l, body, "on:do:", self.error_class(n), handler)

    def error_class(self, n):
        """Which errors a handler is for. Plain Error covers everything but bugs."""
        kind = getattr(n, "error", None)
        if not kind:
            return name(n.line, "Error")
        found = self.find_class(kind.text, kind.line)
        if not found:
            close = difflib.get_close_matches(kind.text, set(self.classes) | set(self.library), 1)
            self.fail(kind, f"unknown kind of error '{kind.text}'" + (f", did you mean '{close[0]}'?" if close else ""))
        return name(kind.line, found[0])

    def flow(self, l, value, steps, handler, scope, kind=None):
        """Leave it to the prelude: run the steps once, or on everything a process sends."""
        start = Node("block", l, params=[], temps=[], stmts=[value])
        return send(l, name(l, "Channel"), "flow:steps:kind:handler:", start,
                    Node("brace", l, items=[self.step_value(s, scope) for s in steps]), kind or name(l, "Error"),
                    self.step_value(handler, scope) if handler else lit(l, None))

    def step_value(self, n, scope):
        """A named function or variable is called, any other value is just the result."""
        if n.kind == "block":
            return self.block(n, scope, True)
        v = self.expr(n, scope)
        return v if self.named_function(n, scope) else Node("block", n.line, params=[], temps=[], stmts=[v])

    def x_choice(self, n, scope):
        l = n.line
        if n.cond.kind == "block":
            self.fail(n, "a block is no condition. To go on with its value write |> instead of ?")
        cond = self.expr(n.cond, scope)
        then = self.branch(n.then, scope)
        if n.other:
            return send(l, cond, "ifTrue:ifFalse:", then, self.branch(n.other, scope))
        return send(l, cond, "ifTrue:", then)

    def x_assign(self, n, scope):
        t, l = n.target, n.line
        if t.kind == "tuple":
            return self.take_apart(n, scope)
        if t.kind == "name":
            if n.value.kind == "block":
                return self.assign(n, t.name, None, scope, n.value)
            if n.value.kind == "call" and n.value.name == "remember" and n.value.rcvr.kind == "block":
                self.assign(n, t.name, None, scope)     # this block may call itself too
            return self.assign(n, t.name, self.expr(n.value, scope), scope)
        if t.kind == "index":
            rcvr = self.expr(t.rcvr, scope)
            return send(l, rcvr, letters(rcvr, "at:put:"), self.expr(t.index, scope), self.expr(n.value, scope))
        if t.rcvr.kind == "self":
            self.x_self(t.rcvr, scope)
            if t.name not in self.fields:
                self.fail(n, f"{self.cls.name} has no field '{t.name}'. Give it a value first, with self.{t.name} = ...")
            return Node("assign", l, name=self.field(t.name, scope, n), value=self.expr(n.value, scope))
        return send(l, self.expr(t.rcvr, scope), t.name + "=", self.expr(n.value, scope))

    def helper(self, scope, needed=True):
        """Where a name for something in between can go. A session has no temporaries,
        only variables, so there a block holds them."""
        root = scope
        while root.shared:
            root = root.parent
        return Scope(scope) if needed and isinstance(root, SessionScope) else None

    def take_apart(self, n, scope):
        """(a, b) = value. The whole value is there before a gets its part."""
        l = n.line
        block = self.helper(scope)
        inner, x = block or scope, f"parts{self.updates}'"
        if not inner.find(x):
            inner.declare(x)
        self.updates += 1
        if getattr(n, "unused", False) and n.value.kind == "tuple" and len(n.value.items) == len(n.target.items):
            return self.side_by_side(n, scope, inner, block)
        stmts = [Node("assign", l, name=x, value=self.expr(n.value, scope))]
        parts = send(l, name(l, x), "parts:", lit(l, len(n.target.items)))
        for i, t in enumerate(n.target.items, 1):
            if getattr(n, "fresh", False) and t.kind == "name":        # as parameters are
                scope.declare(t.name)
            value = Node("lowered", l, node=send(l, parts if i == 1 else name(l, x), "at:", lit(l, i)))
            stmts.append(self.expr(Node("assign", l, target=t, value=value, fresh=getattr(n, "fresh", False)), scope))
        self.updates -= 1
        run = Node("block", l, params=[], temps=block.temps if block else [], stmts=[*stmts, name(l, x)])
        return send(l, run, "value")

    def side_by_side(self, n, scope, inner, block):
        """(a, b) = (b, a) without making a tuple: first all values, then all names."""
        l, stmts = n.line, []
        names = [f"part{self.updates}.{i}'" for i in range(len(n.target.items))]
        for x, value in zip(names, n.value.items):
            if not inner.find(x):
                inner.declare(x)
            stmts.append(Node("assign", l, name=x, value=self.expr(value, scope)))
        for x, t in zip(names, n.target.items):
            stmts.append(self.expr(Node("assign", l, target=t, value=Node("lowered", l, node=name(l, x))), scope))
        self.updates -= 1
        return send(l, Node("block", l, params=[], temps=block.temps if block else [], stmts=stmts), "value")

    def x_update(self, n, scope):
        """a[i] += v is a[i] = a[i] + v, but a and i are only computed once."""
        t, l = n.target, n.line
        parts = {"name": [], "get": ["rcvr"], "index": ["rcvr", "index"]}[t.kind]
        parts = [p for p in parts if not self.steady(getattr(t, p))]
        first, again = copy.copy(t), copy.copy(t)
        block = self.helper(scope, parts)
        inner = block or scope
        self.updates += 1
        for p in parts:
            x = f"{p}{self.updates}'"
            if not inner.find(x):
                inner.declare(x)
            setattr(first, p, Node("lowered", l, node=Node("assign", l, name=x, value=self.expr(getattr(t, p), inner))))
            setattr(again, p, Node("lowered", l, node=name(l, x)))
        self.updates -= 1
        value = Node("binary", l, op=n.op, left=again, right=n.value)
        e = self.x_assign(Node("assign", l, target=first, value=value), inner)
        return send(l, Node("block", l, params=[], temps=block.temps, stmts=[e]), "value") if block else e

    def x_lowered(self, n, scope):
        return n.node

    def steady(self, n):
        """Can be computed twice: it does nothing and stays the same."""
        return n.kind in ("name", "lit", "self", "super") or n.kind == "get" and n.rcvr.kind == "self" and n.name in self.fields

    def field(self, f, scope, n):
        # stkc finds locals before fields, so a local of the same name hides one.
        return "self." + f

    def x_get(self, n, scope):
        if n.rcvr.kind == "self" and n.name in self.fields:
            self.x_self(n.rcvr, scope)
            return name(n.line, self.field(n.name, scope, n))
        ref = self.static(n, scope)
        if ref and ref.kind != "function":
            return self.whole(n.line, ref)
        if ref:                                 # calls it, or answers it as a block
            return send(n.line, name(n.line, ref.module.global_name), n.name)
        rcvr = self.expr(n.rcvr, scope)
        return send(n.line, rcvr, letters(rcvr, n.name))

    def x_range(self, n, scope):
        l = n.line
        return send(l, name(l, "Range"), "start:end:step:", *(
            self.expr(x, scope) if x else lit(l, None) for x in (n.start, n.end, n.step)))

    def x_index(self, n, scope):
        rcvr = self.expr(n.rcvr, scope)
        return send(n.line, rcvr, letters(rcvr, "at:"), self.expr(n.index, scope))

    def x_apply(self, n, scope):
        f, l = n.func, n.line
        if ref := self.static(n, scope):        # include("...") itself
            return self.whole(l, ref)
        if f.kind == "name" and f.name == "help" and not scope.find("help") and "help" not in self.functions:
            self.in_base(n, "help")
            return self.help(n, scope)
        if ref := self.static(f, scope):
            return self.call_ref(n, ref, [self.expr(a, scope) for a in n.args])
        if f.kind == "name" and not scope.find(f.name) and (f.name in self.functions or f.name in BUILTINS):
            return self.call_function(n, f.name, [self.expr(a, scope) for a in n.args])
        if f.kind == "name" and not scope.find(f.name) and self.cls and any(m.name == f.name for m in self.cls.methods):
            self.fail(n, f"'{f.name}' is a method, call it as self.{f.name}(...)")
        if f.kind == "name" and f.name in self.classes and not scope.find(f.name):
            self.fail(n, f"make an object with {f.name}.init(...)")
        func, args = self.expr(f, scope), [self.expr(a, scope) for a in n.args]
        if len(args) < 3:
            return send(l, func, ("value", "value:", "value:value:")[len(args)], *args)
        return send(l, func, "valueWithArguments:", Node("brace", l, items=args))

    def x_call(self, n, scope):
        l = n.line
        ref = self.static(n.rcvr, scope)
        if ref and ref.kind == "module" and not any(n.labels):
            return self.call_ref(n, self.member(n, ref.module, n.name), [self.expr(a, scope) for a in n.args])
        if n.name == "while" and len(n.args) == 1 and n.rcvr.kind == n.args[0].kind == "block" \
                and not n.rcvr.params and not n.args[0].params:
            test, body = self.block(n.rcvr, scope, True), self.block(n.args[0], scope)
            if not (has_real_block(test) or has_real_block(body)):
                return send(l, test, "whileTrue:", body)
            return send(l, test, "while:", body)
        r = n.rcvr
        if n.name == "for" and len(n.args) == 1 and n.args[0].kind == "block" and len(n.args[0].params) == 1 \
                and r.kind == "call" and r.name == "to" and len(r.args) == 1:
            start, stop = self.expr(r.rcvr, scope), self.expr(r.args[0], scope)
            return send(l, start, "to:do:", stop, self.block(n.args[0], scope))
        if n.name == "for" and len(n.args) == 1 and n.args[0].kind == "block" and len(n.args[0].params) == 1 \
                and r.kind == "range" and r.end and not r.step and r.start and r.start.kind == "lit" and type(r.start.value) is int:
            return send(l, self.expr(r.start, scope), "to:do:", self.expr(r.end, scope), self.block(n.args[0], scope))
        rcvr = self.expr(n.rcvr, scope)
        args = [self.expr(a, scope) for a in n.args]
        if n.labels and n.labels[0]:
            self.fail(n, "the first argument has no label: at(key, put: value)")
        return send(l, rcvr, letters(rcvr, selector(n.name, len(args), n.labels)), *args)

class Session(Lowering):
    """Adds what was typed at a prompt to an image that remembers everything before.

    Functions are class methods of Main, variables are globals, and the typed
    statements become the method Main class >> input, which Repl runs."""
    replacing = True
    HIDDEN = {"main", "input"}

    HELP = "doc "               # globals with a line of help for each function
    INCLUDE = "inc "            # globals that remember what a name was included as

    def __init__(self, img, base_classes, files=False):
        super().__init__(img, [], {}, modules.Modules(self, files, base_classes))
        self.modules.documented = True
        self.base_classes = base_classes
        self.hidden = set(base_classes) - LANGUAGE
        self.main = img.meta(img.named["Main"])
        for sel in img.methods(self.main):
            sel = sel.data.decode()
            if sel not in self.HIDDEN:
                block = Node("block", 0, params=[f"a{i}" for i in range(sel.count(":"))], stmts=[])
                self.functions[sel.partition(":")[0]] = Node("def", 0, name=sel.partition(":")[0], block=block)
        self.variables = SessionScope(k[len(SessionScope.PREFIX):] for k in img.globals if k.startswith(SessionScope.PREFIX))

    def add(self, text, path="line"):
        """Returns the units for stkc.build and the names that were defined."""
        for k, a in list(self.img.globals.items()):
            if k.startswith(self.INCLUDE):
                id, _, member = a.data[1].data.decode().partition("\n")
                m = modules.ImageModule(id, self.img)
                self.includes[k[len(self.INCLUDE):]] = m.member(member) if member else modules.Ref("module", m)
        defs, stmts = Parser(text, path).session()
        self.path = path
        for d in defs:
            if d.kind == "class" and d.name in self.base_classes and d.name not in self.hidden:
                raise CompileError(f"{path}:{d.line}: {d.name} belongs to the library, pick another name")
            if self.variables.find(d.name):
                raise CompileError(f"{path}:{d.line}: {d.name} is already a variable")
        old = {sel.data.decode() for sel in self.img.methods(self.main)} - self.HIDDEN
        stmts, included = self.take_includes(stmts)
        self.define(path, defs)
        units = []
        classes = [d for d in defs if d.kind == "class"]
        functions = [d for d in defs if d.kind != "class"]
        for d in classes:
            self.fields_of(d)
        for d in classes:
            units.append((path, self.lower_class(d)))
        methods = [self.method(path, d, [], None) for d in functions]
        for d in functions:                     # also with other numbers of parameters
            for sel in old:
                if sel.partition(":")[0] == d.name:
                    self.img.uninstall(self.main, sel)
        line = 1
        main = next((d for d in functions if d.name == "Main"), None)
        if main:
            stmts = [*stmts, Node("apply", line, func=Node("name", line, name="Main"), args=[])]
        self.path, self.fields, self.cls, self.has_self, self.listed = path, [], None, False, []
        code = self.body(stmts, self.variables)
        quiet = not stmts or main or stmts[-1].kind in ("assign", "update", "spawn", "send_to") or self.calls_save(stmts[-1])
        if stmts and stmts[-1].kind != "return":
            code[-1:] = [code[-1], Node("return", line, value=lit(line, None))] if quiet \
                else [Node("return", line, value=code[-1])]
        elif not stmts:
            code = [Node("return", line, value=lit(line, None))]
        loop = send(line, name(line, "Repl"), "loop")
        methods += [self.simple(line, "input", [], code), self.simple(line, "main", [], [loop])]
        for m in methods:
            m.meta = True
        for v in self.variables.new:
            self.img.set_global(SessionScope.PREFIX + v, self.img.nil)
        for d in functions:
            self.img.set_global(self.HELP + d.name, self.img.literal(entry(signature(d), d.doc, "")))
        for x in included:
            ref = self.includes[x]
            self.whole(line, ref)
            self.img.set_global(self.INCLUDE + x, self.img.literal(
                ref.module.id + (f"\n{ref.name}" if ref.kind != "module" else "")))
        for id in modules.LIBRARY:              # later inputs may want any of it
            if id in self.modules.found:
                self.modules.found[id].whole()
        units = modules.parents_first(units + self.modules.units())
        for d in classes:                       # a new version replaces the old one
            self.img.named.pop(self.global_name(d.name), None)
        units.append((path, Node("extend", line, name="Main", ivars=[], cvars=[], methods=methods)))
        return units, included + [d.name for d in defs if d is not main]

    def calls_save(self, n):
        return n.kind == "apply" and n.func.kind == "name" and n.func.name == "save" and "save" not in self.functions

    def take_includes(self, stmts):
        """`geo = include("geo.funk")` gives a name to a module, it makes no variable."""
        rest, names = [], []
        for s in stmts:
            ref = s.kind == "assign" and s.target.kind == "name" and is_path(s.value) and self.static(s.value, self.variables)
            if not ref or ref.kind == "function" and not ref.count:
                rest.append(s)
                continue
            x = s.target.name
            if self.variables.find(x):
                self.fail(s, f"{x} is already a variable")
            if x in self.functions or x in self.classes or x in BUILTINS or self.known(x):
                self.fail(s, f"'{x}' is already the name of a function or class")
            self.includes[x] = ref
            names.append(x)
        return rest, names
