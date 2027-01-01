"""The funk command, and programs that load and save images."""
import shutil
from support import *

def typed(text, *args):
    return funk(*args, input=text + "\n")

check("prompt", typed("1 + 2"), "=> 3")
check("two lines", typed("x = 5\nx"), "=> 5")
check("mistake", typed("x = 5\ny"), "line 2: unknown name 'y'")
check("mistake, exit code", typed("nope").code, 1)
check("save", typed('x = 5\n{ sleep(0.2); "awake" } & s\nsave("a.image")'), "")
check("goes on", typed("[x, <- s]", "a.image"), '=> [5, "awake"]')

write("ask.funk", "Main: { print([input(), input(), input(), input()]) }")
check("input", funk("ask.funk", input="one\n\ntwo"), '["one", "", "two", nil]')

CHILD = 'Main: { args = include("std").env.args; print("child", args); args.contains("bad") ? { error("oops") } }'
write("child.funk", CHILD)
write("c/disco.toml", '[package]\nname = "c"\n')
write("c/src/main.funk", CHILD)
disco("build", cwd="c")
shutil.copy("c/target/c.image", "child.image")
check("program", funk("child.funk", "a", "b"), 'child ["a", "b"]')
check("program, dashes", funk("child.funk", "--", "-x"), 'child ["-x"]')
check("folder", funk("c"), "child []")
check("image", funk("child.image", "a"), 'child ["a"]')
check("exit code", funk("child.funk", "bad").code, 1)

write("parent.funk", """
Main: {
  { sleep(0.2); "slept" } & sleeper
  img = load("child.image")
  print(img, img.name, img.size > 100000)
  img.run()
  img.run(["one", 2])
  img.run(["bad"]) !> ImageError { e | print(e.text) }
  ["nope.image", "../x.image", "/etc/passwd", "child.funk"].for({ n | load(n) !> ImageError { e | print(e.text) } })
  save("../x.image") !> ImageError { e | print(e.text) }
  print(<- sleeper)
  save("mid.image") ? { print("saved") } ! { print("started from the file") }
  img.open(["last"])
  print("never")
}
""")
out = funk("parent.funk").splitlines()
check("load and run", [line for line in out if not line.startswith(("Unhandled", "    "))], """\
the image child.image child.image true
child []
child ["one", "2"]
child ["bad"]
child.image ended with exit code 1
nope.image: No such file or directory
../x.image is outside the current folder
/etc/passwd is outside the current folder
child.funk is not a FunkTalk image
../x.image is outside the current folder
slept
saved
child ["last"]""".splitlines())
check("from the middle", funk("mid.image"), 'started from the file\nchild ["last"]')

write("geo.funk", """class Box {
  init: { self, w | self.w = w }
  half: { self |
    [1].for({ x |
      self.w / 0
    })
  }
  make: { Box.init(1) }
}
""")
write("deep.funk", """geo = include("geo.funk")
go: { n |
  n > 0 ? go(n - 1) ! geo.Box.make().half()
}


Main: {
  x = @red
  { go(2) } !> Bug { nil }
}
""")
check("a trace", funk("deep.funk"), """\
Unhandled ZeroDivide: division by zero
    in Box.half (geo.funk:5)
    in Box.half (geo.funk:4)
    in go (deep.funk:3)
    in Main (deep.funk:9)""")
write("long.funk", "Main: {" + "\n" * 700 + "x = 1" + "; x = x + 1" * 400 + "\n" * 300 + "@red.go(x)" + "\n" * 5 + "}")
check("a trace of a long program", funk("long.funk"), """\
Unhandled Bug: an atom has no go taking 1 value
    in Main (long.funk:1001)""")
write("deep.funk", "Main: { f = { n | n == 0 ? 0 ! 1 + f(n - 1) }; print(f(3000)) }")
check("deep recursion prints nothing else", funk("deep.funk"), "3000")

has("own names", typed("load: { x | x + 1 }\nsave = 2\nload(save)"), "=> 3")
write("c/src/main.funk", 'Main: { load("me.image").run() }')
disco("build", cwd="c")
shutil.copy("c/target/c.image", "me.image")
has("an image that runs itself", funk("me.image"), "too many images inside each other")
has("without funk", run(["wasmtime", "run", "--dir", ".", "--dir", "c/target::/app", "c/target/funktalk.wasm", "/app/c.image"]),
    "only funk, disco and the website")
pathlib.Path("zero.image").write_bytes(bytes(100000))
check("not an image", funk("zero.image"), "funk: zero.image is not a FunkTalk image")
check("no file", funk("x.funk"), "funk: x.funk: No such file or directory")
check("unknown option", funk("--x"), "funk: unknown option --x, see funk --help")
done()
