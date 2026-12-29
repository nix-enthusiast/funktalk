#!/usr/bin/env bash
# The funk command, and programs that load and save images.
set -uo pipefail
root=$(cd "$(dirname "$0")/.." && pwd)
tmp=$(cd "$(mktemp -d)" && pwd -P); trap 'rm -rf "$tmp"' EXIT
export HOME=$tmp
funk() { "$root/bin/funk" "$@"; }
good=0 bad=0
is() { # what, wanted, got
  if [ "$2" = "$3" ]; then good=$((good + 1)); else
    echo "FAILED $1"; echo "  wanted: $2"; echo "  got:    $3"; bad=$((bad + 1)); fi
}
typed() { printf '%s\n' "$1" | funk "${@:2}" 2>&1; }

cd "$tmp" || exit
is prompt '=> 3' "$(typed '1 + 2')"
is "two lines" '=> 5' "$(typed $'x = 5\nx')"
is mistake "line 2: unknown name 'y'" "$(typed $'x = 5\ny')"
typed 'nope' > /dev/null; is "mistake, exit code" 1 $?
is save "" "$(typed $'x = 5\n{ sleep(0.2); "awake" } & s\nsave("a.image")')"
is "goes on" '=> [5, "awake"]' "$(typed '[x, <- s]' a.image)"

echo 'Main: { args = include("std").env.args; print("child", args); args.contains("bad") ? { error("oops") } }' > child.funk
mkdir -p c/src; printf '[package]\nname = "c"\n' > c/disco.toml; cp child.funk c/src/main.funk
(cd c && "$root/bin/disco" build 2> /dev/null); cp c/target/c.image child.image
is program 'child ["a", "b"]' "$(funk child.funk a b)"
is "program, dashes" 'child ["-x"]' "$(funk child.funk -- -x)"
is folder 'child []' "$(funk c)"
is image 'child ["a"]' "$(funk child.image a)"
funk child.funk bad > /dev/null 2>&1; is "exit code" 1 $?

cat > parent.funk <<'F'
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
F
is "load and run" 'the image child.image child.image true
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
child ["last"]' "$(funk parent.funk 2>&1 | grep -vE "^Unhandled|^    ")"
is "from the middle" $'started from the file\nchild ["last"]' "$(funk mid.image)"
is "own names" "=> 3" "$(typed $'load: { x | x + 1 }\nsave = 2\nload(save)' 2>&1 | grep '=>')"
echo 'Main: { load("me.image").run() }' > c/src/main.funk; (cd c && "$root/bin/disco" build 2> /dev/null); cp c/target/c.image me.image
got=$(funk me.image 2>&1); [[ $got == *"too many images inside each other"* ]]; is "image that runs itself" 0 $?
got=$(wasmtime run --dir . --dir c/target::/app c/target/funktalk.wasm /app/c.image 2>&1); [[ $got == *"only funk, disco and the website"* ]]; is "without funk" 0 $?
echo 'Main: { f = { n | n == 0 ? 0 ! 1 + f(n - 1) }; print(f(3000)) }' > deep.funk; is "deep recursion prints nothing else" "3000" "$(funk deep.funk 2>&1)"
head -c 100000 /dev/zero > zero.image; is "not an image" "funk: zero.image is not a FunkTalk image" "$(funk zero.image 2>&1)"
is "no file" "funk: x.funk: No such file or directory" "$(funk x.funk 2>&1)"
is "unknown option" "funk: unknown option --x, see funk --help" "$(funk --x 2>&1)"

echo "$good passed, $bad failed"
[ "$bad" = 0 ]
