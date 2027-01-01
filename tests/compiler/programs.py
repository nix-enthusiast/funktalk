"""Programs that the compiler must reject, and what ends up in an image."""
import os, pathlib, re
from support import *
os.environ["DISCO_HOME"] = str(DATA)            # where include("greet") is
import host

def compiled(program):
    """The image, or what the compiler says."""
    write("p.funk", program)
    try:
        return host.compile_program(["p.funk"])
    except host.CompileError as e:
        return str(e)

def cases(file):
    """[(mark, title, text)] of the parts that begin with --- or ==="""
    text = pathlib.Path(__file__).with_name(file).read_text()
    return [(m[1], m[2], m[3].strip("\n")) for m in re.finditer(r"^(---|===) (.*)\n((?:(?!--- |=== ).*\n?)*)", text, re.M)]

for file in "rejected.txt", "rejected_modules.txt":
    for mark, title, text in cases(file):
        if mark == "===":
            write(title, text + "\n")
        else:
            got = compiled(text)
            has(f"{file}: {title}", got if isinstance(got, str) else "it was accepted:\n" + text, title)

write("t.funk", 'g = include("greet")\nMain: { print(g.hello("script")) }')
check("a package for a program without a project", funk("t.funk").last, "Hello, script!")

# The project prints ok for everything that is right
out = funk(DATA / "project").splitlines()
check("the project in tests/data", [line for line in out if line != "ok"], [])
check("all of it", len(out) > 50, True)
write("empty/disco.toml", "")
has("a folder without a program", funk("empty"), "there is no src/main.funk")

check("only what is used becomes part of the image",
      len(compiled('std = include("std")\nMain: { 1 }')), len(compiled("Main: { 1 }")))
done()
