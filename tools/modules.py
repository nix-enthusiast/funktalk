"""include("..."): finds modules and says what is in them.

A module is an object: a class whose class methods are the module's functions,
and that answers its classes. So `geo.area(3)` is an ordinary message. Includes
are resolved while compiling, only modules that are used become part of the image.

  include("core")           the directory lib/core, one module for each file
  include("std")            the same and those in lib/std, not for packages with base = "core"
  include("name")           a library that disco.toml lists, see packages.py
  include("dir/file.funk")  a file, relative to the one that includes it

In the image a module is the global "mod <id>", its class Dog is "mod <id> Dog"."""
import os, pathlib, re
import packages
from stkc import CompileError, Node

PREFIX = "mod "
STD = pathlib.Path(__file__).parent.parent / "lib/std"
LIBRARY = {"std": (packages.CORE, STD), "core": (packages.CORE,)}

def project_main(folder):
    """The first file of the program in a folder."""
    return str(packages.package(pathlib.Path(folder)).entry("main"))

class Ref:
    """What a name in a module stands for. count: how many parameters a function takes."""
    def __init__(self, kind, module, name=None, count=0):
        self.kind, self.module, self.name, self.count = kind, module, name, count
        self.global_name = module.global_name + (f" {name}" if kind == "class" else "")

class Module:
    def __init__(self, id):
        self.id, self.global_name = id, PREFIX + id
        self.title = re.sub(r"\.funk$", "", id.split("/")[-1]).split(":")[-1].split("~")[0]

class SourceModule(Module):
    front = None                # the Lowering of its file
    def names(self):
        return [n for n in (*self.front.functions, *self.front.classes, *self.front.includes) if n != "Main"]
    def member(self, name):
        f = self.front
        if name in f.functions and name != "Main":
            return Ref("function", self, name, len(f.functions[name].block.params))
        if name in f.classes:
            return Ref("class", self, name)
        return f.include(name) if name in f.includes else None

class Folder(Module):
    """std, or core. Its files are only loaded when somebody asks for them. In the image core
    is a part of std and has no module of its own."""
    def __init__(self, title, registry, whole=None):
        super().__init__("std")
        self.title, self.registry, self.parts = title, registry, whole.parts if whole else {}
        self.files = {p.stem: p for folder in LIBRARY[title] for p in folder.glob("*.funk")}
    def names(self):
        return sorted(self.files)
    def member(self, name):
        if name not in self.parts:
            if name not in self.names():
                return None
            self.parts[name] = self.registry.load(self.files[name], f"{self.id}/{name}")
        return Ref("module", self.parts[name])
    def whole(self):
        for n in self.names():
            self.member(n)

class ImageModule(Module):
    """A module that an earlier input of a session has put into the image."""
    def __init__(self, id, img):
        super().__init__(id)
        self.img, self.counts = img, {}
        for sel in img.methods(img.meta(img.named[self.global_name])):
            n, _, rest = sel.data.decode().partition(":")
            self.counts[n] = max(self.counts.get(n, 0), sel.data.count(b":"))
    def names(self):
        return [n for n in self.counts if n != "helpText"]
    def member(self, name):
        if name not in self.names():
            return None
        if f"{self.global_name}/{name}" in self.img.named:
            return Ref("module", ImageModule(f"{self.id}/{name}", self.img))
        if f"{self.global_name} {name}" in self.img.named:
            return Ref("class", self, name)
        return Ref("function", self, name, self.counts[name])

class Modules:
    """All modules of one compilation."""
    def __init__(self, front, files=True, visible=None):
        """files: may include read files other than std?
        visible: the library's classes, if the image has others that modules must not see"""
        self.front, self.files, self.visible = front, files, visible
        self.found, self.order, self.lock = {}, [], None
        self.documented = False     # does the image need texts for help()?

    def find(self, spec, path, base):
        """path: the file with the include, base: what it may use.
        Raises CompileError with only a message."""
        if spec in LIBRARY:
            if spec == "std" and base == "core":
                raise CompileError("std is not for packages with base = \"core\". include(\"core\") has what works everywhere")
            std = self.in_image("std") or self.found.setdefault("std", Folder("std", self))
            return std if spec == "std" or isinstance(std, ImageModule) else Folder("core", self, std)
        if spec.endswith(".funk"):
            full = pathlib.Path(os.path.dirname(path), spec)
            id = os.path.normpath(full if self.files else spec).replace(os.sep, "/")
        elif re.fullmatch(r"\w[\w-]*", spec):
            id = "lib:" + spec
        else:
            raise CompileError(f"include takes \"std\", \"core\", the name of a library or a .funk file, not \"{spec}\"")
        if known := self.in_image(id):
            return known
        if not self.files:
            raise CompileError(f"cannot include \"{spec}\" here, only \"std\" and \"core\"")
        if spec.endswith(".funk"):
            if not full.is_file():
                raise CompileError(f"there is no file {full}")
            packages.fits(spec, packages.base_of(full), f"what includes it", base)
            return self.load(full, id)
        user = packages.package_of(path)
        if self.lock is None:                   # the program's own package decides, for all of them
            self.lock = packages.read_lock(user.folder) if user else {}
        file = packages.find_library(spec, user, self.lock)
        packages.fits(spec, packages.base_of(file), user.name if user and user.name else "this file", base)
        return self.load(file, id)

    def in_image(self, id):
        return ImageModule(id, self.front.img) if self.front.img.named.get(PREFIX + id) else None

    def load(self, path, id):
        import funktalk
        key = os.path.realpath(path)
        if key not in self.found:
            taken = {m.id for m in self.order}
            id = next(i for i in (id, *(f"{id}~{n}" for n in range(2, 1000))) if i not in taken)
            m = self.found[key] = SourceModule(id)      # before reading it: modules may include each other
            self.order.append(m)
            shown = f"{path.parent.name}/{path.name}" if path.parent in LIBRARY["std"] else str(path)
            try:
                text = path.read_text()
            except (OSError, UnicodeDecodeError) as e:
                raise CompileError(f"cannot read {path}: {e}")
            f = self.front
            m.front = funktalk.Lowering(f.img, [], f.library, self, m)
            m.front.common, m.front.base = f.common, packages.base_of(path)
            parser = funktalk.Parser(text, shown)
            m.front.doc = parser.file_doc()
            m.front.define(shown, parser.file())
        return self.found[key]

    def units(self):
        import funktalk
        out, i = [], 0
        while i < len(self.order):              # compiling one may ask for more
            out += self.order[i].front.module_units()
            i += 1
        std = self.found.get("std")
        if std and std.parts:
            methods = [self.front.answer(1, n, m.global_name) for n, m in std.parts.items()]
            if self.documented:
                methods.append(self.front.help_method(1, ["std: the standard library. help(std.math) tells more"] + [
                    funktalk.entry(n, m.front.doc) for n, m in sorted(std.parts.items())]))
            out.append(("std", Node("class", 1, sup="Object", name=std.global_name, title="std", ivars=[], cvars=[], methods=methods)))
        return out

def parents_first(units):
    """Sort classes so that each comes after the one it inherits from."""
    classes = {d.name: (p, d) for p, d in units if d.kind == "class"}
    out, done = [], set()
    def visit(p, d):
        if d.name not in done:
            done.add(d.name)
            if d.sup in classes:
                visit(*classes[d.sup])
            out.append((p, d))
    for p, d in units:
        visit(p, d) if d.kind == "class" else out.append((p, d))
    return out
