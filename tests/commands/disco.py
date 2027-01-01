"""disco: projects, libraries from paths and git, the lock file, build and test.
Needs no network, the repositories are made here."""
import os, shutil
from support import *

top = pathlib.Path.cwd()                        # an empty folder, see run.py
store = top / "home"
os.environ |= {"DISCO_HOME": str(store), "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": str(top / "gitconfig")}
write("gitconfig", "[user]\n\tname = t\n\temail = t@example.com\n[init]\n\tdefaultBranch = main\n")

def go(folder):
    os.chdir(top / folder)
def git(*args):
    assert run(["git", *args]).code == 0, args
def commit(message):
    git("add", "-A")
    git("commit", "-qm", message)
def url(name):
    return (top / name).as_uri()
def read(path):
    return pathlib.Path(path).read_text()
def append(path, text):
    write(path, read(path) + text)
def says(what, part, *args, **options):
    """Does disco with these arguments say this?"""
    has(what, disco(*args, **options), part)
def program(text):
    write("src/main.funk", text)

says("new", "program app", "new", "app")
says("new twice", "exists already", "new", "app")
says("bad name", "a name has letters", "new", "1x")
says("new library", "library words", "new", "--lib", "words")
go("app")
says("run", "Hello from app", "run")
says("run from a folder below", "Hello from app", "run", cwd="src")
says("no tests", "there are no tests", "test")
go("words")
says("library runs", "is a library", "run")
says("library test", "1 passed, 0 failed", "test")
write("tests/bad.funk", 'Main: { print("seen"); error("broken") }')
out = disco("test")
has("failing test", out, "1 passed, 1 failed")
has("failing test shows output", out, "seen")
check("failing test exit code", out.code, 1)
os.remove("tests/bad.funk")

# Two versions of words, and a library that needs the old one.
git("init", "-q", "."); commit("one"); git("tag", "v1")
write("src/lib.funk", 'hello: { name | "Good day, " + name }')
commit("two"); git("tag", "v2")
go("."); disco("new", "--lib", "polite"); go("polite")
says("add from git", "Added words", "add", "words", "--git", url("words"), "--tag", "v1")
write("src/lib.funk", 'words = include("words")\ngreet: { name | words.hello(name) + " How are you?" }')
shutil.rmtree("tests")
git("init", "-q", "."); commit("one")
go("app")
says("add another", "Added polite", "add", "polite", "--git", url("polite"))
says("add a second version", "Added words", "add", "words", "--git", url("words"), "--tag", "v2")
program("""
words = include("words")
polite = include("polite")
Main: {
  args = include("std").env.args
  print(polite.greet("Ada"))
  print(words.hello("Ada"))
  print(args.size)
}
""")
says("two versions together", "Hello, Ada! How are you?\nGood day, Ada\n2", "run", "--", "one", "two")
check("the store has both", sorted(p.name.split("-")[0] for p in (store / "lib/words").iterdir()), ["v1", "v2"])
has("lock", read("disco.lock"), 'ref = "tag v2"')
says("nothing to fetch", "3 packages from git", "install")
says("no network needed", "Good day", "run", GIT_ALLOW_PROTOCOL="none")

# A branch stays where the lock says, until update.
go("polite")
write("src/lib.funk", 'words = include("words")\ngreet: { name | "New " + words.hello(name) }')
commit("two"); go("app")
says("locked", "Hello, Ada! How are you?", "run")
shutil.rmtree(store, onerror=lambda f, path, _: (os.chmod(path, 0o700), f(path)))      # git's files are read-only
says("locked after a fresh install", "Hello, Ada! How are you?", "run")
disco("update")
says("updated", "New Hello, Ada!", "run")

says("build", "funktalk.wasm /app/app.image", "build")
has("built program", run(["wasmtime", "run", "--dir", ".", "--dir", "target::/app", "target/funktalk.wasm", "/app/app.image"]), "Good day, Ada")
says("session image", "Import image", "build", "--session")
has("ignored by git", read(".gitignore"), "/target")

before = read("disco.toml")
says("unknown tag", "has no tag v9", "add", "words", "--git", url("words"), "--tag", "v9")
check("failed add changes nothing", read("disco.toml"), before)
says("wrong name", "is called words, not verbs", "add", "verbs", "--git", url("words"))
says("no repository", "git: ", "add", "nope", "--git", url("nope"))
says("ext::", "not allowed", "add", "evil", "--git", f"ext::sh -c touch% {top}/evil")
says("option as an address", "not the address", "add", "evil", "--git=--upload-pack=x")
says("option as a ref", "bad rev", "add", "words", "--git", url("words"), "--rev=--output=x")
check("nothing ran", (top / "evil").exists(), False)
says("remove", "Removed words", "remove", "words")
says("removed", "does not list words", "run")
says("remove twice", "does not list words", "remove", "words")

# By path, without the lock file.
says("add a path", "Added words", "add", "words", "--path", "../words")
has("path", read("disco.toml"), 'words = { path = "../words" }')
says("path runs", "Good day, Ada", "run")
write("../words/src/lib.funk", 'hello: { name | "Changed" }')
says("path is live", "Changed", "run")

program('x = include("json") Main: { 1 }')
says("unlisted", "disco add json", "run")
append("disco.toml", 'json = "1.2"\n')
says("registry", "there is no registry yet", "run")
write("disco.toml", before)
write("disco.lock", "[[package]]\n")
says("damaged lock", "disco.lock is damaged", "install")
write("disco.toml", 'name = "x\n')
says("damaged toml", "disco.toml: ", "install")
says("no project", "there is no disco.toml", "run", cwd=top.anchor)

# A library may not reach outside its repository.
go("."); disco("new", "--lib", "sly"); disco("new", "clean"); go("sly")
append("disco.toml", 'words = { path = "../words" }\n')
shutil.rmtree("tests")
git("init", "-q", "."); commit("one"); go("clean")
write(store / "lib/sly/words/disco.toml", read(top / "words/disco.toml"))
says("path out of a repository", "outside its own repository", "add", "sly", "--git", url("sly"))

# core and std
go("."); disco("new", "tiny", "--core"); disco("new", "pure", "--lib", "--core"); disco("new", "big", "--lib"); go("tiny")
for what, text, part in [
    ("core runs", 'Main: { print(include("core").math.gcd(12, 18)) }', "6"),
    ("all of core is core", 'Main: { all = include("core"); print([all].size) }', "1"),
    ("no std in core", 'Main: { include("std").math.pi }', 'std is not for packages with base = "core"'),
    ("no files in core", 'Main: { include("core").files.exists("x") }', "files is not in core, only in std"),
    ("no read in core", 'Main: { read("x") }', "read is only in std"),
    ("not as a value either", 'Main: { ["x"].map(read) }', "read is only in std"),
    ("no help in core", "Main: { help(1) }", "help is only in std"),
    ("no std file", 'Main: { include("../../big/src/lib.funk").hello("you") }', 'has base = "std"'),
]:
    program(text)
    says(what, part, "run")
says("no std library", 'big has base = "std", but tiny has base = "core"', "add", "big", "--path", "../big")
disco("add", "pure", "--path", "../pure")
program('Main: { print(include("pure").hello("you")) }')
says("core library", "Hello, you!", "run")
write("disco.toml", read("disco.toml").replace('base = "core"', 'base = "tiny"'))
says("unknown base", 'base is "core" or "std"', "run")
go("big"); disco("add", "pure", "--path", "../pure")
write("src/lib.funk", 'hello: { name | include("pure").hello(name) }')
says("core in std", "passed", "test")
os.chdir(top)                                   # so that Windows can remove the folders
done()
