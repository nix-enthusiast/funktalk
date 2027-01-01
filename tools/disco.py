#!/usr/bin/env python3
"""disco, the package manager and build tool of FunkTalk.

Everything that touches the world outside (git, the compiler, the VM) goes through
the functions under "hands", so that the rest can become FunkTalk one day."""
import argparse, json, os, pathlib, re, shutil, subprocess, sys, tempfile
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import host, packages, session
from packages import Package
from stkc import CompileError

ROOT = pathlib.Path(__file__).resolve().parent.parent

def fail(msg):
    raise CompileError(msg)
def say(verb, what):
    print(f"{verb:>10} {what}", file=sys.stderr)
def shown(path):
    """A path the way a person would write it from here."""
    short = os.path.relpath(path)
    return str(path) if short.startswith("../../..") else short

# ---- hands

def git(*args, cwd=None):
    # A library names the addresses of its own dependencies. Without this list one
    # of them could be ext::, which runs a command.
    env = {**os.environ, "GIT_ALLOW_PROTOCOL": "https:http:ssh:git:file", "GIT_LFS_SKIP_SMUDGE": "1"}
    try:
        r = subprocess.run(["git", *args], cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    except FileNotFoundError:
        fail("git is not installed")
    if r.returncode:
        fail("git: " + (r.stderr.strip().splitlines() or ["it failed"])[-1])
    return r.stdout.strip()

def fetch(dep, commit):
    """Bring a package from git into the store. Returns the commit."""
    if commit and dep.store(commit).is_dir():
        return commit
    say("Fetching", f"{dep.name} from {dep.git}" + (f", {dep.ref}" if dep.ref else ""))
    packages.library_folder().mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=packages.library_folder(), prefix=".new-") as tmp:
        new = pathlib.Path(tmp, "p")
        git("clone", "--quiet", "--no-checkout", "--", dep.git, str(new))
        if not commit:
            kind, _, ref = dep.ref.partition(" ")
            ref = {"tag": "refs/tags/", "branch": "refs/remotes/origin/"}.get(kind, "") + (ref or "HEAD")
            try:
                commit = git("rev-parse", "--verify", "--quiet", "--end-of-options", ref + "^{commit}", cwd=new)
            except CompileError:
                fail(f"{dep.git} has no {dep.ref or 'commits'}")
        git("checkout", "--quiet", "--detach", commit, cwd=new)
        for f in (new / ".git").rglob("*"):     # git's are read-only, and Windows keeps those
            f.chmod(0o700)
        shutil.rmtree(new / ".git")
        if not dep.store(commit).is_dir():
            check(dep, Package(new))
            dep.store(commit).parent.mkdir(exist_ok=True)
            new.rename(dep.store(commit))
    return commit

def compile_to(source, out):
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(host.compile_program([shown(source)]))
    return out

# ---- packages

def here():
    p = packages.package_of(pathlib.Path.cwd() / "x")
    if not p:
        fail("there is no disco.toml here or in a folder above. Start a project with: disco new <name>")
    if not p.name:
        fail(f"{p.folder / 'disco.toml'} has no [package] with a name")
    return p

def check(dep, package):
    if package.name != dep.name:
        fail(f"the package in {dep.git or dep.path} is called {package.name or 'nothing'}, not {dep.name}")
    package.entry()

def install(root, update=False):
    """Fetch everything the package needs, also indirectly, and write disco.lock."""
    old = {} if update else packages.read_lock(root.folder)
    lock, todo, seen = {}, [root], set()
    while todo:
        p = todo.pop()
        if os.path.realpath(p.folder) in seen:
            continue
        seen.add(os.path.realpath(p.folder))
        for dep in p.dependencies.values():
            if dep.path is None:
                if dep.key not in lock:
                    lock[dep.key] = fetch(dep, old.get(dep.key))
                todo.append(Package(dep.store(lock[dep.key])))
                packages.fits(dep.name, todo[-1].base, p.name, p.base)
                continue
            folder, store = p.path_of(dep), os.path.realpath(packages.library_folder())
            mine = os.path.realpath(p.folder)
            if mine.startswith(store + os.sep) and not os.path.realpath(folder).startswith(
                    os.sep.join(mine.split(os.sep)[:len(store.split(os.sep)) + 2]) + os.sep):
                fail(f"{p.name} depends on {dep.name} by a path outside its own repository")
            todo.append(Package(folder))
            check(dep, todo[-1])
            packages.fits(dep.name, todo[-1].base, p.name, p.base)
    packages.write_lock(root.folder, lock)
    return lock

def change_dependency(root, name, spec):
    """Add, replace or, without a spec, remove one line of disco.toml. Keeps the rest as it is."""
    path = root.folder / "disco.toml"
    lines, inside, start = path.read_text().splitlines(), False, None
    for i, line in enumerate(lines):
        if line.strip().startswith("["):
            if re.match(rf"\s*\[\s*dependencies\s*\.\s*\"?{re.escape(name)}\"?\s*\]", line):
                fail(f"{name} has a table of its own in {path}. Change it there")
            inside = bool(re.match(r"\s*\[\s*dependencies\s*\]", line))
            start = i if inside else start
        elif inside and re.match(rf"\s*\"?{re.escape(name)}\"?\s*=", line):
            lines[i:i + 1] = [f"{name} = {spec}"] if spec else []
            break
    else:
        if not spec:
            fail(f"{path} does not list {name}")
        if start is None:
            lines += ["", "[dependencies]"]
            start = len(lines) - 1
        end = start + 1
        while end < len(lines) and lines[end].strip() and not lines[end].strip().startswith("["):
            end += 1
        lines.insert(end, f"{name} = {spec}")
    path.write_text("\n".join(lines) + "\n", newline="\n")

# ---- commands

def do_new(a):
    folder = pathlib.Path(a.name)
    name = folder.name
    if not packages.NAME.fullmatch(name) or name in packages.RESERVED:
        fail(f"a name has letters, digits, _ and -, and starts with a letter: {name}")
    if folder.exists():
        fail(f"{folder} exists already")
    files = {
        "disco.toml": f'[package]\nname = "{name}"\nversion = "0.1.0"\n' + 'base = "core"\n' * a.core + '\n[dependencies]\n',
        ".gitignore": "/target\n",
    }
    if a.lib:
        files["src/lib.funk"] = f'## What {name} is for.\n\n## Greets somebody.\n' + 'hello: { name | "Hello, " + name + "!" }\n'
        files["tests/hello.funk"] = (f'lib = include("{name}")\n\nMain: {{\n'
                                     '  lib.hello("you") != "Hello, you!" ? { error("wrong greeting") }\n}\n')
    else:
        files["src/main.funk"] = f'Main: {{\n  print("Hello from {name}")\n}}\n'
    for f, text in files.items():
        (folder / f).parent.mkdir(parents=True, exist_ok=True)
        (folder / f).write_text(text, newline="\n")
    say("Created", f"{'library' if a.lib else 'program'} {name}")

def do_add(a):
    root = here()
    if a.path is not None:
        spec = {"path": pathlib.Path(os.path.relpath(a.path, root.folder)).as_posix()}
    else:
        spec = {"git": a.git}
        spec |= {k: getattr(a, k) for k in packages.REFS if getattr(a, k)}
    packages.Dependency(a.name, spec, "disco add")
    toml = root.folder / "disco.toml"
    before = toml.read_text()
    change_dependency(root, a.name, "{ " + ", ".join(f"{k} = {json.dumps(v)}" for k, v in spec.items()) + " }")
    try:
        install(Package(root.folder))
    except BaseException:
        toml.write_text(before, newline="\n")
        raise
    say("Added", a.name)

def do_remove(a):
    root = here()
    change_dependency(root, a.name, None)
    install(Package(root.folder))
    say("Removed", a.name)

def do_install(a):
    root = here()
    lock = install(root, a.command == "update")
    for (name, _, ref), commit in sorted(lock.items()):
        say("Ready", f"{name} {ref.partition(' ')[2]} {commit[:12]}")
    say("Finished", f"{len(lock)} package{'s' * (len(lock) != 1)} from git")

def build(root):
    if not (root.folder / "src/main.funk").is_file():
        fail(f"{root.name} is a library, there is no src/main.funk to run")
    install(root)
    return compile_to(root.entry("main"), root.folder / "target" / f"{root.name}.image")

def do_build(a):
    root = here()
    if a.session:
        source = root.entry("main")
        install(root)
        image = root.folder / "target" / f"{root.name}-session.image"
        image.parent.mkdir(exist_ok=True)
        image.write_bytes(session.program(host.TINY, shown(source)))
    else:
        image = build(root)
        shutil.copyfile(host.VM, image.parent / "funktalk.wasm")
    say("Built", f"{shown(image)}, {image.stat().st_size // 1024} KB")
    say("Run it", f"funk {shown(image)}")
    if a.session:
        say("", "or use Import image on the website")
    else:
        say("Without us", f"wasmtime run --dir . --dir {shown(image.parent)}::/app {shown(image.parent)}/funktalk.wasm /app/{image.name}")

def do_run(a):
    sys.exit(host.play(build(here()).read_bytes(), a.args)[0])

def do_test(a):
    root = here()
    tests = sorted((root.folder / "tests").glob("*.funk"))
    if not tests:
        fail(f"there are no tests, {shown(root.folder / 'tests')} has no .funk files")
    install(root)
    bad = 0
    os.chdir(root.folder)
    for t in tests:
        with tempfile.TemporaryFile() as out:
            try:
                image = compile_to(t, root.folder / "target/tests" / f"{t.stem}.image")
                code = host.play(image.read_bytes(), stdin=subprocess.DEVNULL, stdout=out, stderr=out)[0]
            except CompileError as e:
                code = 1
                out.write(str(e).encode())
            say("FAILED" if code else "ok", t.stem)
            if code:
                bad += 1
                out.seek(0)
                print("\n".join("           " + line for line in out.read().decode(errors="replace").strip().splitlines()), file=sys.stderr)
    say("Finished", f"{len(tests) - bad} passed, {bad} failed")
    sys.exit(bad > 0)

def main():
    ap = argparse.ArgumentParser(prog="disco", description="The package manager and build tool of FunkTalk.")
    sub = ap.add_subparsers(dest="command", required=True, metavar="command")
    def command(name, do, help):
        p = sub.add_parser(name, help=help, description=help)
        p.set_defaults(do=do)
        return p
    p = command("new", do_new, "start a project")
    p.add_argument("name")
    p.add_argument("--lib", action="store_true", help="a library instead of a program")
    p.add_argument("--core", action="store_true", help="for devices too: only what works without files and a network")
    p = command("add", do_add, "add a library to this project")
    p.add_argument("name")
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--path", help="a folder on this computer")
    g.add_argument("--git", help="the address of a repository")
    g = p.add_mutually_exclusive_group()
    for r in packages.REFS:
        g.add_argument("--" + r)
    command("remove", do_remove, "remove a library from this project").add_argument("name")
    command("install", do_install, "fetch the libraries this project needs")
    command("update", do_install, "move branches to their newest commit")
    command("build", do_build, "make an image of this program").add_argument(
        "--session", action="store_true", help="one that the website can import and continue")
    command("run", do_run, "build and run this program").add_argument("args", nargs="*")
    command("test", do_test, "run the programs in tests/")
    a = ap.parse_args()
    if a.command == "add" and a.path is not None and (a.tag or a.branch or a.rev):
        ap.error("--tag, --branch and --rev go with --git")
    try:
        a.do(a)
    except (CompileError, OSError) as e:
        sys.exit(f"disco: {e}")
    except KeyboardInterrupt:
        sys.exit(130)

if __name__ == "__main__":
    main()
