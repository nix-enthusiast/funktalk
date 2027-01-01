"""disco.toml, disco.lock and where packages live. Shared by the compiler, which
only reads, and by disco, which installs.

  [package]
  name = "app"
  version = "0.1.0"
  base = "core"             # or "std", which it is if nothing is said

  [dependencies]
  greet = { path = "../greet" }
  json = { git = "https://example.com/json", tag = "v1.2.0" }     # or branch, or rev

A program starts in src/main.funk, a library in src/lib.funk. Packages from git are
kept in ~/.disco/lib/<name>/<tag>-<commit>. disco.lock says which commit.

core is what works everywhere, also on a device without files. std is core and the rest.
Everything that a core package uses has to be in core, libraries too."""
import functools, json, os, pathlib, re, tomllib
from stkc import CompileError

NAME = re.compile(r"[A-Za-z_][\w-]*")
REFS = ("tag", "branch", "rev")
BASES = ("core", "std")                         # each one has all of those before it
RESERVED = {*BASES}                             # no names for a library
CORE = pathlib.Path(__file__).parent.parent / "lib/core"

def library_folder():
    return pathlib.Path(os.environ.get("DISCO_HOME") or pathlib.Path.home() / ".disco") / "lib"

def read_toml(path):
    try:
        return tomllib.loads(path.read_text())
    except (tomllib.TOMLDecodeError, UnicodeDecodeError) as e:
        raise CompileError(f"{path}: {e}")

class Dependency:
    def __init__(self, name, spec, where):
        def fail(msg):
            raise CompileError(f"{where}: {name}: {msg}")
        if not NAME.fullmatch(name) or name in RESERVED:
            fail("this cannot be the name of a library")
        if isinstance(spec, str):
            fail(f"there is no registry yet, so a version is not enough. Use {{ git = \"...\", tag = \"{spec}\" }} or {{ path = \"...\" }}")
        if not isinstance(spec, dict) or not all(isinstance(v, str) for v in spec.values()):
            fail("expected { path = \"...\" } or { git = \"...\", tag = \"...\" }")
        if extra := set(spec) - {"path", "git", *REFS}:
            fail(f"unknown key {sorted(extra)[0]}")
        refs = [r for r in REFS if r in spec]
        if ("path" in spec) == ("git" in spec) or len(refs) > 1 or refs and "path" in spec:
            fail("give either a path, or git with at most one of tag, branch and rev")
        self.name, self.path, self.git = name, spec.get("path"), spec.get("git")
        self.ref = f"{refs[0]} {spec[refs[0]]}" if refs else ""
        if self.git is not None and (not self.git or self.git.startswith("-")):
            fail("this is not the address of a git repository")
        if self.ref and not re.fullmatch(r"\w[\w./+-]*", self.ref.split(" ")[1]):
            fail(f"bad {refs[0]}")

    @property
    def key(self):
        return self.name, self.git, self.ref

    def store(self, commit):
        label = re.sub(r"[^\w.+-]", "_", self.ref.partition(" ")[2]) if self.ref[:3] != "rev" else ""
        return library_folder() / self.name / f"{label or 'git'}-{commit[:12]}"

class Package:
    def __init__(self, folder):
        self.folder, toml = pathlib.Path(folder), pathlib.Path(folder, "disco.toml")
        data = read_toml(toml) if toml.is_file() else {}
        info = data.get("package", {})
        if "package" not in data and data:
            raise CompileError(f"{toml}: name and version go under [package]")
        self.name = info.get("name") if isinstance(info, dict) else None
        if "package" in data and (not isinstance(self.name, str) or not NAME.fullmatch(self.name) or self.name in RESERVED):
            raise CompileError(f"{toml}: [package] needs a name, made of letters, digits, _ and -")
        self.base = info.get("base", "std") if isinstance(info, dict) else "std"
        if self.base not in BASES:
            raise CompileError(f"{toml}: base is \"core\" or \"std\"")
        deps = data.get("dependencies", {})
        if not isinstance(deps, dict):
            raise CompileError(f"{toml}: dependencies is a table: [dependencies]")
        self.dependencies = {n: Dependency(n, s, toml) for n, s in deps.items()}

    def entry(self, *names):
        """Its first file. A library that is only a program is used through src/main.funk."""
        for n in names or ("lib", "main"):
            path = self.folder / f"src/{n}.funk"
            if path.is_file():
                return path
        raise CompileError(f"{self.folder}: there is no " + " or ".join(f"src/{n}.funk" for n in names or ("lib", "main")))

    def path_of(self, dep):
        """The folder of a dependency with a path."""
        folder = pathlib.Path(os.path.normpath(self.folder / dep.path))
        if not (folder / "disco.toml").is_file():
            raise CompileError(f"{self.folder / 'disco.toml'}: {dep.name}: there is no disco.toml in {folder}")
        return folder

@functools.lru_cache(None)
def package(folder):
    return Package(folder)

def package_of(path):
    """The package that a file belongs to, or None."""
    for folder in pathlib.Path(os.path.abspath(path)).parents:
        if (folder / "disco.toml").is_file():
            return package(folder)
    return None

def base_of(path):
    """What a file may use: core or std"""
    if pathlib.Path(path).parent == CORE:
        return "core"
    p = package_of(path)
    return p.base if p else "std"

def fits(name, base, user, user_base):
    """Can something with this base be part of something with that one? Stops if not."""
    if BASES.index(base) > BASES.index(user_base):
        raise CompileError(f"{name} has base = \"{base}\", but {user} has base = \"{user_base}\"")

def read_lock(folder):
    """{(name, git, ref): commit}"""
    path = pathlib.Path(folder, "disco.lock")
    if not path.is_file():
        return {}
    try:
        lock = {(p["name"], p["git"], p["ref"]): p["commit"] for p in read_toml(path).get("package", [])}
        if not all(re.fullmatch(r"[0-9a-f]{40,64}", c) for c in lock.values()):
            raise ValueError
        return lock
    except (KeyError, TypeError, ValueError):
        raise CompileError(f"{path} is damaged. Delete it and run: disco install")

def write_lock(folder, lock):
    path = pathlib.Path(folder, "disco.lock")
    if not lock:
        path.unlink(missing_ok=True)
        return
    text = "# Written by disco. Keep it in git, so that everybody gets the same libraries.\n"
    for (name, git, ref), commit in sorted(lock.items()):
        text += "\n[[package]]\n" + "".join(f"{k} = {json.dumps(v)}\n" for k, v in
                                               [("name", name), ("git", git), ("ref", ref), ("commit", commit)])
    if not path.is_file() or path.read_text() != text:
        path.write_text(text, newline="\n")

def find_library(name, user, lock):
    """The first file of the library that a file of the package `user` includes."""
    if user and user.name == name:
        return user.entry("lib")                # tests include their own library
    dep = user and user.dependencies.get(name)
    if dep:
        if dep.path is not None:
            return package(user.path_of(dep)).entry()
        commit = lock.get(dep.key)
        if not commit or not dep.store(commit).is_dir():
            raise CompileError(f"{name} is not installed. Run: disco install")
        return package(dep.store(commit)).entry()
    by_hand = library_folder() / name           # copied there, for scripts without a package
    if not (user and user.name) and (by_hand / "src").is_dir():
        return Package(by_hand).entry()
    if user and user.name:
        raise CompileError(f"{user.folder / 'disco.toml'} does not list {name}. Add it with: disco add {name} --git ... or --path ...")
    raise CompileError(f"there is no library {name} in {library_folder()}")
