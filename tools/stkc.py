#!/usr/bin/env python3
"""stkc: compile Smalltalk source into a 32-bit Spur image.

usage: stkc.py base.image source.st... -o out.image [--headroom BYTES]

Sources use GNU Smalltalk's bracket syntax:

    Object subclass: Counter [
        | count |                       "instance variables"
        Total := nil.                   "class variable"
        Counter class >> new [ ^ super new reset ]
        reset [ count := 0 ]
    ]
    Integer extend [ double [ ^ self * 2 ] ]

Files ending in .funk are FunkTalk instead, see funktalk.py.

Later definitions replace earlier ones, so sources can also patch the image.
"""
import argparse, pathlib, re, struct, sys

FUNK = (".funk", ".stk")        # the second is its old name

EDEN = 16384                    # as in vm/build.sh
LEAST_ROOM = 88064              # the VM keeps 54 KB for deep recursion and a full GC needs 32 KB

class CompileError(Exception):
    pass

# ---------------------------------------------------------------- image model

POINTERS = range(1, 6)
CONTEXT = 36                    # class index of stack frames
FULL_BLOCK = 38                 # and of blocks whose code is an object of its own
FORMATS = 6521, 6521 | 512      # 32-bit Spur: with one set of bytecodes, with two

class Obj:
    """One heap object. `data` is a list of references/ints for pointer objects,
    bytes for raw ones. Compiled methods have `lits` and `code`."""
    def __init__(self, cls, fmt, hash_=0, data=None, flags=0):
        self.cls, self.fmt, self.hash, self.data, self.flags = cls, fmt, hash_, data, flags
        self.header = self.lits = self.code = None

class Raw(int):
    """An immediate word (SmallInteger or Character), already tagged."""

def small(n):
    return Raw(((n << 1) | 1) & 0xFFFFFFFF)

class Image:
    def __init__(self, path):
        """path may also be the contents of an image file"""
        d = path if isinstance(path, bytes) else open(path, "rb").read()
        path = "the image" if isinstance(path, bytes) else path
        self.classvars = {}
        if len(d) < 80 or struct.unpack_from("<I", d)[0] not in FORMATS:
            raise CompileError(f"{path}: not a 32-bit little-endian Spur image")
        self.head = bytearray(d[:64])
        size, base, special = struct.unpack_from("<III", d, 8)
        if struct.unpack_from("<I", d, 48)[0] != size:
            raise CompileError(f"{path}: images with several segments are not supported")
        self.base, off = base, 64 - base
        self.tail = d[64 + size - 16:64 + size]
        table, a, end = {}, base, base + size - 16
        while a < end:
            h, = struct.unpack_from("<Q", d, a + off)
            n = h >> 56
            if n == 255:
                n = h & ((1 << 56) - 1)
                a += 8
                h, = struct.unpack_from("<Q", d, a + off)
            o = Obj(h & 0x3FFFFF, h >> 24 & 31, h >> 32 & 0x3FFFFF, flags=h & 1 << 23)
            o.data = d[a + off + 8:a + off + 8 + n * 4]
            table[a] = o
            a += 8 + max(8, (n * 4 + 7) // 8 * 8)
        self.objs = [o for o in table.values() if o.cls]        # class 0 is free space
        nil = self.objs[0]

        def ref(w):
            return Raw(w) if w & 3 else table[w]
        for o in self.objs:
            words = lambda b: [ref(w) for w in struct.unpack(f"<{len(b) // 4}I", b)]
            if o.cls == CONTEXT:
                # Only the slots below the stack pointer mean anything.
                used = 6 + (struct.unpack_from("<I", o.data, 8)[0] >> 1)
                o.data = words(o.data[:used * 4]) + [nil] * (len(o.data) // 4 - used)
            elif o.fmt in POINTERS:
                o.data = words(o.data)
            elif o.fmt >= 24:
                raw = o.data[:len(o.data) - (o.fmt - 24)]
                o.header, = struct.unpack_from("<I", raw)
                k = 4 + 4 * (o.header >> 1 & 0x7FFF)
                o.lits, o.code, o.data = words(raw[4:k]), raw[k:], None
            elif 16 <= o.fmt < 24:
                o.data = o.data[:len(o.data) - (o.fmt - 16)]
        self.nil, self.false, self.true, self.freelists, self.roots = self.objs[:5]
        self.special = table[special]
        # A saved image has free lists and GC work space. Neither survives moving.
        self.freelists.data = bytes(len(self.freelists.data))
        self.roots.data[4096:4099] = [self.nil] * 3
        self.index()

    def index(self):
        self.classes = {}       # class index -> class
        for p, page in enumerate(self.roots.data[:4096]):
            if page is not self.nil:
                for i, c in enumerate(page.data):
                    if c is not self.nil:
                        self.classes[p * 1024 + i] = c
        c = self.classes
        named, titled = {}, []
        for k in c.values():
            if len(k.data) >= 6 and isinstance(k.data[3], Obj) and 16 <= k.data[3].fmt < 24:
                titled.append((k.data[3].data.decode(), k))
                named.setdefault(*titled[-1])           # the library's own come first
        self.symbol_class = named["Symbol"].hash
        self.sources = {}
        self.symbols = {o.data: o for o in self.objs if o.cls == self.symbol_class}
        gd = next(o for o in self.objs if o.cls == named["SystemDictionary"].hash)
        self.globals_dict = gd
        self.globals = {}
        # Not everything reachable by name is listed in the globals dictionary.
        for o in self.objs:
            if o.cls == named["Association"].hash and isinstance(o.data[0], Obj) \
                    and o.data[0].cls == self.symbol_class:
                self.globals.setdefault(o.data[0].data.decode(), o)
        for a in gd.data[1].data:
            if a is not self.nil:
                self.globals[a.data[0].data.decode()] = a
        listed = {id(a) for a in gd.data[1].data}
        self.unlisted = {n for n, a in self.globals.items() if id(a) not in listed}
        # Classes of modules go by their global name, others by their own.
        inside = {n: a.data[1] for n, a in self.globals.items() if n.startswith("mod ")}
        hidden = {id(k) for k in inside.values()}
        self.named = {n: k for n, k in titled if id(k) not in hidden} | inside
        self.next_class = max(c) + 1
        self.seed = 12345
        # A hash of 0 means that nobody asked for it yet. The VM would pick one at the first
        # lookup, and then not find a method that is filed under 0.
        late = {id(o) for o in self.symbols.values() if o.hash == 0}
        for o in self.symbols.values():
            if o.hash == 0:
                o.hash = self.next_hash()
        for md in [o for o in self.objs if o.cls == named["MethodDictionary"].hash]:
            if any(id(k) in late for k in md.data[2:]):
                vals = md.data[1].data
                self.rebuild_dict(md, {k: v for k, v in zip(md.data[2:], vals) if k is not self.nil})

    def name_of(self, cls):
        return next((n for n, k in self.named.items() if k is cls), "?")

    def add(self, o):
        self.objs.append(o)
        return o

    def new(self, name, data, fmt=2):
        return self.add(Obj(self.named[name].hash, fmt, data=data))

    def source_file(self, path, functions):
        """What a method knows about where it is from. An input at the prompt has no path."""
        if "SourceFile" not in self.named:          # an image from before
            return None
        if (path, functions) not in self.sources:
            self.sources[path, functions] = self.new("SourceFile", [
                self.nil if path == "line" else self.literal(path), self.literal(functions)], 1)
        return self.sources[path, functions]

    def symbol(self, s):
        b = s.encode()
        if b not in self.symbols:
            self.symbols[b] = self.add(Obj(self.symbol_class, 16, self.next_hash(), b))
        return self.symbols[b]

    def next_hash(self):
        self.seed = self.seed * 1103515245 + 12345 & 0x7FFFFFFF
        return self.seed >> 8 & 0x3FFFFF or 1

    def literal(self, v):
        if isinstance(v, (Raw, Obj)):
            return v
        if v is None or v is True or v is False:
            return {None: self.nil, True: self.true, False: self.false}[v]
        if isinstance(v, int):
            if -(1 << 30) <= v < 1 << 30:
                return small(v)
            n = "LargePositiveInteger" if v > 0 else "LargeNegativeInteger"
            return self.new(n, abs(v).to_bytes((abs(v).bit_length() + 7) // 8, "little"), 16)
        if isinstance(v, float):
            return self.new("Float", struct.pack("<d", v), 10)
        if isinstance(v, Sym):
            return self.symbol(v)
        if isinstance(v, Char):
            return Raw(ord(v) << 2 | 2)
        if isinstance(v, str):
            return self.new("String", v.encode(), 16)
        if isinstance(v, list):
            return self.new("Array", [self.literal(x) for x in v])
        raise CompileError(f"bad literal {v!r}")

    # -- classes and methods

    def rebuild_dict(self, md, items):
        size = 4
        while size * 3 < len(items) * 4 + 4:
            size *= 2
        keys, vals = [self.nil] * size, [self.nil] * size
        for sel, m in items.items():
            i = sel.hash & size - 1
            while keys[i] is not self.nil:
                i = (i + 1) % size
            keys[i], vals[i] = sel, m
        md.data = [small(len(items)), self.new("Array", vals)] + keys

    def methods(self, cls):
        md = cls.data[1]
        vals = md.data[1].data if len(md.data) > 2 else []
        return {k: v for k, v in zip(md.data[2:], vals) if k is not self.nil}

    def install(self, cls, selector, method):
        items = self.methods(cls)
        items[self.symbol(selector)] = method
        self.rebuild_dict(cls.data[1], items)

    def uninstall(self, cls, selector):
        items = self.methods(cls)
        items.pop(self.symbol(selector), None)
        self.rebuild_dict(cls.data[1], items)

    def method_dict(self):
        md = self.add(Obj(self.named["MethodDictionary"].hash, 3))
        self.rebuild_dict(md, {})
        return md

    def meta(self, cls):
        return self.classes[cls.cls]

    def ivars(self, cls):
        out = []
        while cls is not self.nil:
            if len(cls.data) >= 6:
                out = [s.data.decode() for s in cls.data[4].data] + out
            cls = cls.data[0]
        return out

    def subclass(self, sup, name, ivars, title=None):
        fmt = sup.data[2] >> 1
        kind, total = fmt >> 16, (fmt & 0xFFFF) + len(ivars)
        if kind not in (0, 1) and sup not in (self.named.get("Block"), self.named.get("CompiledMethod")):
            raise CompileError(f"cannot subclass {self.name_of(sup)}: only plain classes are supported")
        metaclass = self.named["Metaclass"]
        idx = self.next_class
        self.next_class += 2
        meta = self.add(Obj(metaclass.hash, 1, idx))
        cls = self.add(Obj(idx, 1, FULL_BLOCK if name == "FullBlockClosure" else idx + 1))
        meta.data = [self.meta(sup), self.method_dict(), self.meta(sup).data[2], cls]
        d = self.new("Dictionary", [small(0), self.new("Array", [self.nil] * 4)], 1)
        cls.data = [sup, self.method_dict(), small((kind << 16 if kind > 1 else 1 << 16 if total else 0) | total),
                    self.literal(title or name), self.new("Array", [self.literal(i) for i in ivars]), d]
        for c in (meta, cls):
            page, slot = divmod(c.hash, 1024)
            if self.roots.data[page] is self.nil:
                raise CompileError("class table page is full")
            self.roots.data[page].data[slot] = c
            self.classes[c.hash] = c
        self.named[name] = cls
        if name in self.unlisted:               # a constant inside another class, such as Float's Pi
            self.unlisted.remove(name)
            del self.globals[name]
        self.set_global(name, cls)
        return cls

    def set_global(self, name, value):
        if name in self.globals:
            self.globals[name].data[1] = value
        else:
            a = self.globals[name] = self.new("Association", [self.symbol(name), value], 1)
        # Rebuild the dictionary, probing from the symbol hash.
        arr = self.globals_dict.data[1]
        listed = [x for x in arr.data if x is not self.nil]
        if self.globals[name] not in listed:
            listed.append(self.globals[name])
        size = len(arr.data)
        while size * 3 < len(listed) * 4 + 4:
            size *= 2
        slots = [self.nil] * size
        for x in listed:
            i = x.data[0].hash % size
            while slots[i] is not self.nil:
                i = (i + 1) % size
            slots[i] = x
        self.globals_dict.data = [small(len(listed)), self.new("Array", slots)]

    # -- writing

    def save(self, path, headroom=None, heap=None):
        objects, data = self.to_bytes(headroom, heap)
        with open(path, "wb") as f:
            f.write(data)
        return objects, len(data)

    def to_bytes(self, headroom=None, heap=None):
        struct.pack_into("<I", self.head, 0, FORMATS[1])
        # Keep the five objects Spur expects first, then whatever is reachable.
        order, seen = [], set()
        stack = [self.special] + self.objs[4::-1]
        while stack:
            o = stack.pop()
            if id(o) in seen:
                continue
            seen.add(id(o))
            order.append(o)
            refs = o.lits if o.lits is not None else o.data if o.fmt in POINTERS or o.fmt == 0 else ()
            stack.extend(r for r in reversed(refs) if isinstance(r, Obj) and id(r) not in seen)
        first = self.objs[:5]
        order = first + [o for o in order if not any(o is f for f in first)]
        body, addr, a = [], {}, self.base
        for o in order:
            if o.lits is not None:
                nbytes = 4 + 4 * len(o.lits) + len(o.code)
            elif o.fmt in POINTERS or o.fmt == 0:
                nbytes = 4 * len(o.data)
            else:
                nbytes = len(o.data)
            n = (nbytes + 3) // 4
            a += 8 if n >= 255 else 0
            addr[id(o)] = a
            body.append((o, n, nbytes))
            a += 8 + max(8, (n * 4 + 7) // 8 * 8)
        w = lambda v: int(v) if isinstance(v, Raw) else addr[id(v)]
        out = bytearray()
        for o, n, nbytes in body:
            fmt = o.fmt
            if o.lits is not None:
                raw = struct.pack(f"<I{len(o.lits)}I", o.header, *map(w, o.lits)) + o.code
                fmt = 24 + n * 4 - nbytes
            elif fmt in POINTERS or fmt == 0:
                raw = struct.pack(f"<{n}I", *map(w, o.data))
            else:
                raw = o.data
                if 16 <= fmt < 24:
                    fmt = 16 + n * 4 - nbytes
            h = o.cls | o.flags | fmt << 24 | o.hash << 32
            if n >= 255:
                out += struct.pack("<Q", n | 255 << 56)
            out += struct.pack("<Q", h | min(n, 255) << 56)
            out += raw + bytes(max(8, (n * 4 + 7) // 8 * 8) - len(raw))
        out += self.tail
        struct.pack_into("<I", self.head, 8, len(out))
        struct.pack_into("<I", self.head, 16, addr[id(self.special)])
        struct.pack_into("<I", self.head, 48, len(out))
        if heap is not None:            # everything the image leaves free
            headroom = heap - EDEN - len(out)
            if headroom < LEAST_ROOM:
                raise CompileError(f"the program takes {len(out) // 1024} KB, which leaves too little of the "
                                   f"{heap // 1024} KB of memory")
        if headroom is not None:
            struct.pack_into("<I", self.head, 32, headroom)
        struct.pack_into("<I", self.head, 52, 0)        # free space inside the image
        return len(order), bytes(self.head + out)

# -------------------------------------------------------------------- parsing

class Sym(str):
    pass
class Char(str):
    pass

TOKEN = re.compile(r'''
    (?P<skip>\s+|"[^"]*")
  | (?P<float>\d+\.\d+(?:e-?\d+)?|\d+e-\d+)
  | (?P<radix>\d+r[0-9A-Z]+)
  | (?P<int>\d+(?:e\d+)?)
  | (?P<string>'(?:[^']|'')*')
  | (?P<char>\$[\s\S])
  | (?P<symbol>\#(?:[A-Za-z_][\w:]*|'(?:[^']|'')*'|[-+*/\\<>=~@%|&?,]+))
  | (?P<litarray>\#\()
  | (?P<keyword>[A-Za-z_]\w*:(?!=))
  | (?P<ident>[A-Za-z_]\w*)
  | (?P<assign>:=)
  | (?P<binary>[-+*/\\<>=~@%|&?,]+)
  | (?P<punct>[][(){}.;^:!])
''', re.X)

class Tok:
    __slots__ = ("kind", "text", "line", "end", "start")
    def __init__(self, kind, text, line, start, end):
        self.kind, self.text, self.line, self.start, self.end = kind, text, line, start, end

class Node:
    def __init__(self, kind, line, **kw):
        self.kind, self.line = kind, line
        self.__dict__.update(kw)

class Parser:
    def __init__(self, text, path):
        self.path, self.toks, self.i = path, [], 0
        pos, line = 0, 1
        while pos < len(text):
            m = TOKEN.match(text, pos)
            if not m:
                raise CompileError(f"{path}:{line}: unexpected character {text[pos]!r}")
            if m.lastgroup != "skip":
                self.toks.append(Tok(m.lastgroup, m.group(), line, pos, m.end()))
            line += m.group().count("\n")
            pos = m.end()
        self.toks.append(Tok("eof", "end of file", line, pos, pos))

    @property
    def t(self):
        return self.toks[self.i]
    def peek(self, n=1):
        return self.toks[min(self.i + n, len(self.toks) - 1)]
    def fail(self, msg, tok=None):
        raise CompileError(f"{self.path}:{(tok or self.t).line}: {msg}")
    def take(self):
        self.i += 1
        return self.toks[self.i - 1]
    def at(self, text, kinds=("punct", "binary")):
        return self.t.text == text and self.t.kind in kinds
    def accept(self, text):
        if self.at(text):
            return self.take()
    def expect(self, text):
        return self.accept(text) or self.fail(f"expected {text!r}, found {self.t.text!r}")
    def ident(self):
        return self.take().text if self.t.kind == "ident" else self.fail(f"expected a name, found {self.t.text!r}")

    # -- definitions

    def file(self):
        out = []
        while self.t.kind != "eof":
            line, name = self.t.line, self.ident()
            if self.t.text == "subclass:":
                self.take()
                out.append(Node("class", line, sup=name, name=self.ident(), **self.body(None)))
            elif self.t.text == "extend":
                self.take()
                out.append(Node("extend", line, name=name, **self.body(name)))
            else:
                self.fail("expected 'subclass:' or 'extend'")
        return out

    def body(self, name):
        self.expect("[")
        ivars, cvars, methods = [], [], []
        while not self.accept("]"):
            if self.accept("|"):
                while not self.accept("|"):
                    ivars.append(self.ident())
            elif self.t.kind == "ident" and self.peek().kind == "assign":
                cvars.append(self.ident())
                self.take()
                if self.ident() != "nil":
                    self.fail("class variables start as nil")
                self.expect(".")
            else:
                methods.append(self.method())
        return dict(ivars=ivars, cvars=cvars, methods=methods)

    def method(self):
        line, meta = self.t.line, False
        if self.t.kind == "ident" and self.peek().text == "class" and self.peek(2).text == ">>":
            self.i += 3
            meta = True
        if self.t.kind == "ident":
            sel, params = self.take().text, []
        elif self.t.kind == "binary":
            sel, params = self.take().text, [self.ident()]
        elif self.t.kind == "keyword":
            sel, params = "", []
            while self.t.kind == "keyword":
                sel += self.take().text
                params.append(self.ident())
        else:
            self.fail(f"expected a method, found {self.t.text!r}")
        self.expect("[")
        temps, prim, stmts = self.temps(), 0, None
        if self.at("<") and self.peek().text == "primitive:":
            self.i += 2
            prim = self.lit(False)
            if self.t.text == "module:":
                self.take()
                prim = (self.lit(False), prim)
            self.expect(">")
            temps += self.temps()
        stmts = self.statements("]")
        self.expect("]")
        return Node("method", line, sel=sel, params=params, temps=temps, prim=prim, stmts=stmts, meta=meta)

    def temps(self):
        out = []
        if self.accept("||"):
            return out
        while self.accept("|"):
            while not self.accept("|"):
                out.append(self.ident())
        return out

    def statements(self, close):
        out = []
        while not self.at(close):
            line = self.t.line
            if self.accept("^"):
                out.append(Node("return", line, value=self.expr()))
                self.accept(".")
                if not self.at(close):
                    self.fail("unreachable code after ^")
                break
            out.append(self.expr())
            if not self.accept("."):
                break
        return out

    # -- expressions

    def expr(self):
        if self.t.kind == "ident" and self.peek().kind == "assign":
            line, name = self.t.line, self.ident()
            self.take()
            return Node("assign", line, name=name, value=self.expr())
        e = self.keyword_expr()
        if self.at(";"):
            if e.kind != "send":
                self.fail("a cascade needs a message before ';'")
            rcvr, e.rcvr = e.rcvr, None
            msgs = [e]
            while self.accept(";"):
                line = self.t.line
                if self.t.kind == "ident":
                    msgs.append(Node("send", line, rcvr=None, sel=self.take().text, args=[]))
                elif self.t.kind == "binary":
                    msgs.append(Node("send", line, rcvr=None, sel=self.take().text, args=[self.unary_expr()]))
                else:
                    msgs.append(self.keyword_part(None))
            return Node("cascade", e.line, rcvr=rcvr, msgs=msgs)
        return e

    def keyword_expr(self):
        e = self.binary_expr()
        return self.keyword_part(e) if self.t.kind == "keyword" else e

    def keyword_part(self, rcvr):
        line, sel, args = self.t.line, "", []
        while self.t.kind == "keyword":
            sel += self.take().text
            args.append(self.binary_expr())
        if not args:
            self.fail(f"expected a message, found {self.t.text!r}")
        return Node("send", line, rcvr=rcvr, sel=sel, args=args)

    def binary_expr(self):
        e = self.unary_expr()
        while self.t.kind == "binary":
            line, op = self.t.line, self.take().text
            e = Node("send", line, rcvr=e, sel=op, args=[self.unary_expr()])
        return e

    def unary_expr(self):
        e = self.primary()
        while self.t.kind == "ident":
            e = Node("send", self.t.line, rcvr=e, sel=self.take().text, args=[])
        return e

    def primary(self):
        t = self.t
        if t.kind == "ident":
            return Node("name", t.line, name=self.take().text)
        if self.accept("("):
            e = self.expr()
            self.expect(")")
            return e
        if self.accept("["):
            params = []
            while self.accept(":"):
                params.append(self.ident())
            if params and not self.at("]"):
                self.expect("|")
            temps = self.temps()
            stmts = self.statements("]")
            self.expect("]")
            return Node("block", t.line, params=params, temps=temps, stmts=stmts)
        if self.accept("{"):
            items = []
            while not self.accept("}"):
                items.append(self.expr())
                if not self.at("}"):
                    self.expect(".")
            return Node("brace", t.line, items=items)
        return Node("lit", t.line, value=self.lit(False))

    def lit(self, inside):
        t = self.take()
        if t.text == "-" and self.t.kind in ("int", "float", "radix") and self.t.start == t.end:
            return -self.lit(inside)
        if t.kind == "int":
            m, _, e = t.text.partition("e")
            return int(m) * 10 ** int(e or 0)
        if t.kind == "radix":
            r, _, digits = t.text.partition("r")
            return int(digits, int(r))
        if t.kind == "float":
            return float(t.text)
        if t.kind == "string":
            return t.text[1:-1].replace("''", "'")
        if t.kind == "char":
            return Char(t.text[1])
        if t.kind == "symbol":
            s = t.text[1:]
            return Sym(s[1:-1].replace("''", "'") if s[0] == "'" else s)
        if t.kind == "litarray" or inside and t.text == "(":
            out = []
            while not self.accept(")"):
                out.append(self.lit(True))
            return out
        if inside and t.kind in ("ident", "keyword", "binary"):
            return {"nil": None, "true": True, "false": False}.get(t.text, Sym(t.text))
        self.fail(f"unexpected {t.text!r}", t)

# ------------------------------------------------------------ code generation

SPECIAL = ("+ - < > <= >= = ~= * / \\\\ @ bitShift: // bitAnd: bitOr: at: at:put: size next "
           "nextPut: atEnd == class ~~ value value: do: new new: x y").split()
EXT_A, EXT_B, NOP, MAX_LITERALS = 224, 225, 95, 4000
PSEUDO = {"self", "super", "true", "false", "nil", "thisContext"}

class Var:
    def __init__(self, name, func, param=False):
        self.name, self.func, self.param = name, func, param
        self.captured = self.assigned = False
        self.slot = None
    @property
    def indirect(self):
        return self.captured and self.assigned

class Label:
    """A place in the bytecode, known when everything has its size."""

class Mark:
    """The code from here on comes from this line."""
    size = 0
    def __init__(self, line):
        self.line = line

def line_table(marks):
    """[(where in the code, line)] to bytes: pairs of how much further and how many lines on,
    the first line, and how many pairs. See CompiledMethod >> lineAt: in exceptions.st."""
    if not marks:
        return bytes(4)
    out, at, line = [], 0, marks[0][1]
    for pos, now in marks:
        while pos - at > 255 or abs(now - line) > 127:
            step, lines = min(pos - at, 255), max(-127, min(127, now - line))
            out += [step, lines + 128]
            at, line = at + step, line + lines
        out += [pos - at, now - line + 128]
        at, line = pos, now
    return bytes(out) + struct.pack("<HH", marks[0][1] & 0xffff, len(out) // 2)

class Jump:
    """To a label. when: 'always', True or False."""
    def __init__(self, when, to):
        self.when, self.to, self.size = when, to, 1

    def encode(self, d):
        if 1 <= d <= 8:
            return [{"always": 176, True: 184, False: 192}[self.when] + d - 1]
        op = {"always": 237, True: 238, False: 239}[self.when]
        return [op, d] if 0 <= d <= 255 else [EXT_B, d >> 8 & 255, op, d & 255]

class Closure:
    """Makes a block, whose code follows up to a label."""
    def __init__(self, copied, params, to):
        self.copied, self.params, self.to, self.size = copied, params, to, 3

    def encode(self, d):
        a = self.copied >> 3 << 4 | self.params >> 3
        return ([EXT_A, a] if a else []) + ([EXT_B, d >> 8] if d > 255 else []) + [
            250, (self.copied & 7) << 3 | self.params & 7, d & 255]

def assemble(code):
    """Bytes, labels, jumps and closures to bytes, and where the marks are. Short forms where
    they reach."""
    while True:
        at, pos = {}, 0
        for x in code:
            if isinstance(x, (Label, Mark)):
                at[id(x)] = pos
            else:
                pos += 1 if isinstance(x, int) else x.size
        out, grown = bytearray(), False
        for x in code:
            if isinstance(x, int):
                out.append(x)
            elif not isinstance(x, (Label, Mark)):
                d = at[id(x.to)] - len(out) - x.size
                if not -32768 <= d <= 32767:
                    return None, []
                b = x.encode(d)
                if len(b) > x.size:             # moves what follows, so start again
                    x.size, grown = len(b), True
                elif len(b) < x.size:           # it was longer in an earlier round
                    b = [NOP] * (x.size - len(b)) + b
                out += bytes(b)
        if not grown:
            return bytes(out), [(at[id(x)], x.line) for x in code if isinstance(x, Mark)]

class Func:
    """A method or a real (not inlined) block."""
    def __init__(self, parent):
        self.parent, self.vars, self.uses = parent, [], []
        self.vector = None

def inline_args(n):
    """The argument positions the compiler inlines for this send, or None."""
    B = lambda x, k=0: x.kind == "block" and len(x.params) == k and not (k and x.temps and False)
    a = n.args
    if n.rcvr is None:
        return None
    s = n.sel
    if s in ("ifTrue:", "ifFalse:", "and:", "or:", "ifNil:", "ifTrue:ifFalse:", "ifFalse:ifTrue:"):
        return [*a] if all(B(x) for x in a) else None
    if s == "ifNotNil:":
        return [*a] if B(a[0]) or B(a[0], 1) else None
    if s == "ifNil:ifNotNil:":
        return [*a] if B(a[0]) and (B(a[1]) or B(a[1], 1)) else None
    if s == "ifNotNil:ifNil:":
        return [*a] if B(a[1]) and (B(a[0]) or B(a[0], 1)) else None
    if s in ("whileTrue:", "whileFalse:"):
        return [n.rcvr, *a] if B(n.rcvr) and B(a[0]) else None
    if s in ("whileTrue", "whileFalse", "repeat", "value"):
        return [n.rcvr] if B(n.rcvr) else None
    if s == "to:do:":
        return [a[1]] if B(a[1], 1) and not has_real_block(a[1]) else None
    return None

def has_real_block(b):
    def walk(n):
        if isinstance(n, list):
            return any(map(walk, n))
        if not isinstance(n, Node):
            return False
        if n.kind == "block":
            return True
        if n.kind == "send":
            inl = inline_args(n) or []
            return any(walk(x.stmts) if any(x is i for i in inl) else walk(x)
                       for x in [n.rcvr, *n.args] if x is not None)
        return any(walk(v) for k, v in n.__dict__.items() if k not in ("kind", "line"))
    return walk(b.stmts)

class MethodCompiler:
    def __init__(self, img, cls, meta, node, path, cvars):
        self.img, self.node, self.path, self.cvars = img, node, path, cvars
        self.cls = img.meta(cls) if meta else cls
        self.owner, self.is_meta = cls, meta
        self.fields = [] if meta else img.ivars(cls)
        k, self.is_context = cls, False
        while k is not img.nil:
            self.is_context |= k is img.named["Context"]
            k = k.data[0]
        self.lits, self.keys, self.code = [], [], []
        self.full = FULL_BLOCK in img.classes       # not in images from before
        self.source = img.source_file(node.path, node.functions) if getattr(node, "path", None) else None

    def fail(self, n, msg):
        raise CompileError(f"{self.path}:{n.line}: in {self.node.sel}: {msg}")

    # -- pass 1: who declares, assigns and captures what

    def resolve(self, n, func, scope, loop=False):
        if n is None or isinstance(n, (str, int)):
            return
        r = lambda x, s=scope, l=loop: self.resolve(x, func, s, l)
        if n.kind == "name":
            n.var = self.lookup(n, func, scope)
        elif n.kind == "assign":
            n.var = self.lookup(n, func, scope)
            if isinstance(n.var, Var):
                if n.var.param:
                    self.fail(n, f"cannot assign to argument '{n.name}'")
                n.var.assigned = True
            elif n.name in PSEUDO:
                self.fail(n, f"cannot assign to '{n.name}'")
            r(n.value)
        elif n.kind == "return":
            r(n.value)
        elif n.kind == "brace":
            for x in n.items:
                r(x)
        elif n.kind == "cascade":
            r(n.rcvr)
            for m in n.msgs:
                for x in m.args:
                    r(x)
        elif n.kind == "send":
            n.inl = inline_args(n)
            looping = loop or n.sel in ("whileTrue:", "whileFalse:", "whileTrue", "whileFalse", "repeat", "to:do:")
            for x in [n.rcvr, *n.args]:
                if n.inl and any(x is i for i in n.inl):
                    s = dict(scope)
                    x.vars = [Var(v, func) for v in x.params + x.temps]
                    for v in x.vars:
                        s[v.name] = v
                        v.loop = looping
                        func.vars.append(v)
                    if x.params:
                        x.vars[0].assigned = True
                    for st in x.stmts:
                        r(st, s, looping)
                else:
                    r(x)
        elif n.kind == "block":
            n.func = f = Func(func)
            s = dict(scope)
            for v in n.params:
                s[v] = Var(v, f, True)
                f.vars.append(s[v])
            for v in n.temps:
                s[v] = Var(v, f)
                f.vars.append(s[v])
            for st in n.stmts:
                self.resolve(st, f, s)

    def lookup(self, n, func, scope):
        name = n.name
        if name in PSEUDO:
            return name
        if name.startswith("self."):            # from FunkTalk: a field, never a local
            return ("field", self.fields.index(name[5:]))
        if name in scope:
            v = scope[name]
            if v.func is not func:
                v.captured = True
                f = func
                while f is not v.func:
                    if not any(u is v for u in f.uses):
                        f.uses.append(v)
                    f = f.parent
            return v
        if name in self.fields:
            return ("field", self.fields.index(name))
        if name in self.cvars:
            return ("global", self.cvars[name])
        if name in self.img.globals:
            return ("global", self.img.globals[name])
        self.fail(n, f"unknown name '{name}'")

    # -- pass 2: bytecode (the Sista V1 set)

    def emit(self, *b):
        self.code += b
        self.depth_seen()
    def depth_seen(self):
        self.max_depth = max(self.max_depth, self.depth)

    def mark(self, line):
        """Remembers the line of the next instruction, for traces."""
        if self.source and line != self.line:
            self.line = line
            self.code.append(Mark(line))

    def lit(self, v):
        key = ("g", id(v)) if isinstance(v, Obj) else (type(v).__name__, repr(v))
        if key not in self.keys:
            if len(self.lits) >= MAX_LITERALS:
                raise CompileError(f"{self.path}: {self.node.sel} uses too many names and constants, split it up")
            self.keys.append(key)
            self.lits.append(self.img.literal(v))
        return self.keys.index(key)

    def ext(self, op, i):
        """An instruction with an index of any size."""
        self.emit(*([EXT_A, i >> 8] if i > 255 else []), op, i & 255)

    def ref(self, op, kind, i):
        """op: 0 push, 1 store, 2 store and pop; kind: 0 field, 1 temp, 3 global"""
        if kind == 0 and self.is_context and op:
            raise CompileError(f"{self.path}: contexts are read-only here")
        self.depth += {0: 1, 1: 0, 2: -1}[op]
        if op == 0 and i < {0: 16, 1: 12, 3: 16}[kind] and not (kind == 0 and self.is_context):
            self.emit({0: 0, 1: 64, 3: 16}[kind] + i)
        elif op == 2 and i < 8 and kind != 3:
            self.emit({0: 200, 1: 208}[kind] + i)
        else:                           # for a field of a context, the form that is safe on live frames
            self.ext({0: (226, 243, 240), 1: (229, 245, 242), 3: (227, 244, 241)}[kind][op], i)

    def access(self, n, op):
        v = n.var
        if isinstance(v, Var):
            slot = self.func_slots[id(v.func) if v.indirect else id(v)]
            if v.indirect:
                self.depth += {0: 1, 1: 0, 2: -1}[op]
                self.emit(251 + op, v.slot, slot)
            else:
                self.ref(op, 1, slot)
        elif isinstance(v, tuple):
            self.ref(op, 0, v[1]) if v[0] == "field" else self.ref(op, 3, self.lit(v[1]))
        else:
            self.depth += 1
            self.emit({"self": 76, "super": 76, "true": 77, "false": 78, "nil": 79, "thisContext": 82}[v])

    def push_lit(self, v):
        self.depth += 1
        if v is None or v is True or v is False:
            self.emit({True: 77, False: 78, None: 79}[v])
        elif isinstance(v, int) and v in (0, 1):
            self.emit(80 + v)
        elif isinstance(v, int) and -32768 <= v <= 32767:
            self.emit(*([] if 0 <= v <= 255 else [EXT_B, v >> 8 & 255]), 232, v & 255)
        elif isinstance(v, Char) and ord(v) < 256:
            self.emit(233, ord(v))
        else:
            i = self.lit(v)
            self.emit(32 + i) if i < 32 else self.ext(228, i)

    def send(self, sel, nargs, sup=False):
        self.depth -= nargs
        if not sup and sel in SPECIAL:
            self.emit(96 + SPECIAL.index(sel))
            return
        i = self.lit(Sym(sel))
        above = 0
        if sup and self.func.parent and self.full:      # such code has no class of its own
            c = self.lit(self.cls)
            self.depth += 1
            self.emit(32 + c) if c < 32 else self.ext(228, c)
            self.depth -= 1
            above = 64
        if not sup and i < 16 and nargs < 3:
            self.emit(128 + 16 * nargs + i)
        else:
            self.emit(*([EXT_A, i >> 5] if i > 31 else []), *([EXT_B, above | nargs >> 3] if above or nargs > 7 else []),
                      235 if sup else 234, (i & 31) << 3 | nargs & 7)

    def jump(self, when):
        """when: 'always', True or False. Returns the label to land on."""
        if when != "always":
            self.depth -= 1
        to = Label()
        self.code.append(Jump(when, to))
        return to
    def land(self, label):
        self.code.append(label)
    def here(self):
        self.land(label := Label())
        return label
    def jump_back(self, label):
        self.code.append(Jump("always", label))

    def layout(self, func, params):
        """Assign frame slots and emit the prologue. Returns the slot count."""
        slots, i = {}, 0
        for v in func.vars[:params]:
            slots[id(v)] = i
            i += 1
        for u in func.copied:
            slots[id(u)] = i
            i += 1
        moved = [v for v in func.vars if v.indirect]
        for k, v in enumerate(moved):
            v.slot = k
        base = i
        if moved:
            slots[id(func)] = i
            i += 1
        for v in func.vars[params:]:
            if not v.indirect:
                slots[id(v)] = i
                i += 1
        self.func_slots = slots
        block = func.parent is not None and not self.full
        if moved:
            self.depth += 1
            self.emit(231, len(moved))
            if not block:
                self.ref(2, 1, base)
        if block:
            for _ in range(i - base - bool(moved)):
                self.depth += 1
                self.emit(79)
        return i

    def body(self, stmts, last="self"):
        """Statements of a method (last='self') or of a block (last='value')."""
        for k, s in enumerate(stmts):
            if s.kind == "return":
                self.expr(s.value)
                self.depth -= 1
                self.emit(92)
                return True
            self.expr(s)
            if last == "value" and k == len(stmts) - 1:
                return False
            self.depth -= 1
            self.emit(216)
        if last == "value":
            self.push_lit(None)
        return False

    def inline(self, b):
        for v in b.vars[len(b.params):]:
            if v.indirect and v.loop:
                self.fail(b, f"'{v.name}' is declared inside a loop and used by a block, declare it outside")
            if v.loop:      # a fresh nil on every pass
                self.push_lit(None)
                self.access(Node("name", b.line, var=v), 2)
        return self.body(b.stmts, "value")

    def branch(self, first, second):
        """Two alternatives that each leave one value."""
        at = self.jump(False)
        start = self.depth
        first()
        out = self.jump("always")
        self.land(at)
        self.depth = start
        second()
        self.land(out)
        self.depth = start + 1

    def inlined(self, n):
        s, a = n.sel, n.args
        blk = lambda b: (lambda: self.inline(b))
        const = lambda v: (lambda: self.push_lit(v))
        if s in ("ifTrue:", "ifFalse:", "ifTrue:ifFalse:", "ifFalse:ifTrue:", "and:", "or:"):
            self.expr(n.rcvr)
            self.branch(*{"ifTrue:": lambda: (blk(a[0]), const(None)),
                          "ifFalse:": lambda: (const(None), blk(a[0])),
                          "ifTrue:ifFalse:": lambda: (blk(a[0]), blk(a[1])),
                          "ifFalse:ifTrue:": lambda: (blk(a[1]), blk(a[0])),
                          "and:": lambda: (blk(a[0]), const(False)),
                          "or:": lambda: (const(True), blk(a[0]))}[s]())
        elif s == "value":                      # [...] value is just what is in it
            self.inline(n.rcvr)
        elif s in ("ifNil:", "ifNotNil:", "ifNil:ifNotNil:", "ifNotNil:ifNil:"):
            nil_b = a[0] if s.startswith("ifNil:") else a[1] if len(a) > 1 else None
            val_b = a[0] if s.startswith("ifNotNil:") else a[1] if len(a) > 1 else None
            self.expr(n.rcvr)
            self.depth += 1
            self.emit(83)
            self.push_lit(None)
            self.send("==", 1)
            def when_nil():
                self.depth -= 1
                self.emit(216)
                self.inline(nil_b) if nil_b else self.push_lit(None)
            def when_value():
                if val_b is None:
                    return
                if val_b.params:
                    self.access(Node("name", n.line, var=val_b.vars[0]), 2)
                else:
                    self.depth -= 1
                    self.emit(216)
                self.inline(val_b)
            at = self.jump(False)
            start = self.depth
            when_nil()
            out = self.jump("always")
            self.land(at)
            self.depth = start
            when_value()
            self.land(out)
            self.depth = start
        elif s == "to:do:":
            var = Node("name", n.line, var=a[1].vars[0])
            limit_const = a[0].kind == "lit"
            self.expr(n.rcvr)
            self.access(var, 2)
            if not limit_const:
                self.expr(a[0])                 # limit stays on the stack
            top = self.here()
            if limit_const:
                self.access(var, 0)
                self.expr(a[0])
                self.send("<=", 1)
            else:
                self.depth += 1
                self.emit(83)
                self.access(var, 0)
                self.send(">=", 1)
            out = self.jump(False)
            self.inline(a[1])
            self.depth -= 1
            self.emit(216)
            self.access(var, 0)
            self.push_lit(1)
            self.send("+", 1)
            self.access(var, 2)
            self.jump_back(top)
            self.land(out)
            if not limit_const:
                self.depth -= 1
                self.emit(216)
            self.push_lit(None)
        else:
            top = self.here()
            self.inline(n.rcvr)
            if s == "repeat":
                self.depth -= 1
                self.emit(216)
                self.jump_back(top)
                self.push_lit(None)             # not reached, keeps the depth right
                return
            out = self.jump(s.startswith("whileFalse"))
            if a:
                self.inline(a[0])
                self.depth -= 1
                self.emit(216)
            self.jump_back(top)
            self.land(out)
            self.push_lit(None)

    def expr(self, n):
        k = n.kind
        if k == "lit":
            self.push_lit(n.value)
        elif k == "name":
            self.access(n, 0)
        elif k == "assign":
            self.expr(n.value)
            self.access(n, 1)
        elif k == "brace":
            for x in n.items:
                self.expr(x)
            self.depth += 1 - len(n.items)
            self.emit(231, 128 | len(n.items))
        elif k == "cascade":
            self.expr(n.rcvr)
            sup = n.rcvr.kind == "name" and n.rcvr.name == "super"
            for i, m in enumerate(n.msgs):
                last = i == len(n.msgs) - 1
                if not last:
                    self.depth += 1
                    self.emit(83)
                for x in m.args:
                    self.expr(x)
                self.send(m.sel, len(m.args), sup)
                if not last:
                    self.depth -= 1
                    self.emit(216)
        elif k == "send":
            if n.inl:
                self.inlined(n)
                return
            self.expr(n.rcvr)
            for x in n.args:
                self.expr(x)
            self.mark(n.line)
            self.send(n.sel, len(n.args), n.rcvr.kind == "name" and n.rcvr.name == "super")
        elif k == "block":
            self.block(n)
        else:
            self.fail(n, "^ is only allowed as a statement")

    def block(self, n):
        f, copied = n.func, []
        for v in f.uses:                        # variables, or their owner's vector
            u = v.func if v.indirect else v
            if not any(u is c for c in copied):
                copied.append(u)
        f.copied = copied
        if len(n.params) > 15 or len(copied) > 15:
            self.fail(n, "block uses too many variables")
        for u in copied:
            self.ref(0, 1, self.func_slots[id(u)])
        self.depth += 1 - len(copied)
        outer = self.func, self.func_slots, self.depth
        if self.full:
            self.ext(249, len(self.lits))
            self.emit(len(copied))
            rest = self.lits, self.keys, self.code, self.max_depth, self.line
            m = self.img.add(Obj(self.img.named["CompiledBlock"].hash, 24))
            rest[0].append(m)
            rest[1].append(("block", id(m)))
            self.begin(f, [], [])
            self.finish(m, n, len(n.params), False)
            m.lits.append(None)                 # the code around it, see finish
            self.lits, self.keys, self.code, self.max_depth, self.line = rest
        else:
            end = Label()
            self.code.append(Closure(len(copied), len(n.params), end))
            self.func = f
            self.depth = len(n.params) + len(copied)
            self.layout(f, len(n.params))
            if not self.body(n.stmts, "value"):
                self.emit(94)
            self.land(end)
        self.func, self.func_slots, self.depth = outer

    def begin(self, func, lits, keys):
        self.func, self.lits, self.keys, self.code, self.line = func, lits, keys, [], None
        self.depth = self.max_depth = 0

    def finish(self, m, n, params, prim):
        """The rest of a method, or of a block that is an object of its own."""
        block = self.func.parent is not None
        temps = self.layout(self.func, params)
        if not self.body(n.stmts, "value" if block else "self"):
            self.emit(94 if block else 88)
        frame = temps + self.max_depth + 1
        if temps > 60:
            self.fail(n, "too many variables")
        if frame > 56:
            self.fail(n, "expression is too deep")
        code, marks = assemble(self.code)
        if code is None:
            self.fail(n, f"{self.node.sel} is too long, split it up")
        m.lits, m.code = self.lits, code + line_table(marks)
        for x in m.lits:                        # its blocks point back
            if isinstance(x, Obj) and x.lits and x.lits[-1] is None:
                x.lits[-1] = m
        literals = len(m.lits) + (1 if block else 3 if self.source else 2)
        m.header = (literals | prim << 16 | (frame > 16) << 17
                    | temps << 18 | params << 24) << 1 | 1 | 1 << 31

    def compile(self):
        n, img = self.node, self.img
        f = Func(None)
        f.copied = []
        scope = {}
        for v in n.params:
            scope[v] = Var(v, f, True)
            f.vars.append(scope[v])
        for v in n.temps:
            scope[v] = Var(v, f)
            f.vars.append(scope[v])
        for s in n.stmts:
            self.resolve(s, f, scope)
        self.begin(f, [], [])
        if isinstance(n.prim, tuple):           # looked up by name when first called
            self.keys.append(None)
            self.lits.append(img.literal([Sym(n.prim[0]), Sym(n.prim[1]), 0, 0]))
            n.prim = 117
        if n.prim:
            self.emit(248, n.prim & 255, n.prim >> 8)
        m = Obj(img.named["CompiledMethod"].hash, 24)
        self.finish(m, n, len(n.params), bool(n.prim))
        # The last two literals are what the VM and debugger expect.
        m.lits += [self.source] * bool(self.source) + [img.symbol(n.sel), self.binding()]
        img.add(m)
        img.install(self.cls, n.sel, m)

    def binding(self):
        img = self.img
        if not self.is_meta:
            return img.globals[img.name_of(self.owner)]
        for m in img.methods(self.cls).values():
            if m.lits[-1].data[1] is self.cls:
                return m.lits[-1]
        return img.new("Association", [img.nil, self.cls], 1)

# ----------------------------------------------------------------------- main

def load(img, paths):
    units, program = [], []
    paths = [modules.project_main(p) if pathlib.Path(p).is_dir() else p for p in paths]
    if any(p.endswith(FUNK) for p in paths):
        funk = pathlib.Path(__file__).parent.parent / "lib/funk"
        helps = any(p.endswith(FUNK) and re.search(r"\bhelp\(", open(p).read()) for p in paths)
        paths = [*paths, str(funk / "prelude.st"), str(funk / "host.st")] + [str(funk / "help.st")] * helps
    for p in paths:
        with open(p) as f:
            text = f.read()
        if p.endswith(FUNK):
            program.append((p, funktalk.Parser(text, p).file()))
        else:
            units += [(p, d) for d in Parser(text, p).file()]
    if program:
        img.named.update({d.name: None for _, d in units if d.kind == "class"} | img.named)
        library = {d.name: d for _, d in units if d.kind == "class"}
        front = funktalk.Lowering(img, program, library)
        front.modules.documented = helps
        front.common |= {m.sel for _, d in units if d.name == "Object" for m in d.methods if not m.meta}
        lowered = front.units()
        img.named = {k: v for k, v in img.named.items() if v}
        if not front.modules.host:              # nothing in it needs the system
            units = [(p, d) for p, d in units if d.name != "Host"]
            img.named.pop("Host", None)
        units += lowered
    return build(img, units)

def build(img, units):
    """Compile [(path, class or extension)] into the image."""
    count = 0
    # Declare every class first, so sources may refer to each other freely.
    for p, d in units:
        if d.kind == "class":
            if d.sup not in img.named:
                raise CompileError(f"{p}:{d.line}: unknown superclass {d.sup}")
            if d.name in img.named:
                raise CompileError(f"{p}:{d.line}: {d.name} already exists, use '{d.name} extend ['")
            cls = img.subclass(img.named[d.sup], d.name, d.ivars, getattr(d, "title", None))
        else:
            if d.name not in img.named:
                raise CompileError(f"{p}:{d.line}: unknown class {d.name}")
            if d.ivars:
                raise CompileError(f"{p}:{d.line}: cannot add variables to the existing class {d.name}")
            cls = img.named[d.name]
        for v in d.cvars:
            img.classvars.setdefault(id(cls), {})[v] = img.new("Association", [img.symbol(v), img.nil], 1)
    for p, d in units:
        cls, cvars, k = img.named[d.name], {}, img.named[d.name]
        while k is not img.nil:
            cvars = {**img.classvars.get(id(k), {}), **cvars}
            k = k.data[0]
        for m in d.methods:
            MethodCompiler(img, cls, m.meta, m, p, cvars).compile()
            count += 1
    return count

def main():
    ap = argparse.ArgumentParser(usage=__doc__.split("\n\n")[1].strip()[7:])
    ap.add_argument("base")
    ap.add_argument("sources", nargs="+")
    ap.add_argument("-o", dest="out", required=True)
    ap.add_argument("--headroom", type=int, help="spare old space the image asks for")
    ap.add_argument("--heap", type=int, help="the VM's fixed heap, to give the image what it leaves free")
    a = ap.parse_args()
    try:
        img = Image(a.base)
        n = load(img, a.sources)
        objs, size = img.save(a.out, a.headroom, a.heap)
    except (CompileError, OSError) as e:
        sys.exit(f"stkc: {e}")
    print(f"{a.out}: {n} methods added, {objs} objects, {size} bytes")

if __name__ == "__main__":
    sys.modules["stkc"] = sys.modules[__name__]     # funktalk imports us by name
    import funktalk, modules
    main()
