#!/usr/bin/env bash
# include, the standard library and projects. Runs tests/modules/project.
set -uo pipefail
root=$(cd "$(dirname "$0")/.." && pwd)
export DISCO_HOME=$root/tests/modules/disco
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
cd "$tmp" || exit
out=$("$root/bin/funk" "$root/tests/modules/project" 2>&1)
good=$(grep -c '^ok$' <<< "$out")
bad=$(grep -vcE '^ok$|program.image: |stk.wasm$' <<< "$out")
grep -vE '^ok$|program.image: |stk.wasm$' <<< "$out"

rejects() { # message, program
  printf '%s\n' "$2" > p.funk
  local got
  if got=$(python3 "$root/tools/stkc.py" "$root/vm/prebuilt/tiny.image" "$root"/lib/*.st p.funk -o o.image 2>&1); then
    echo "FAILED accepted, wanted: $1"; bad=$((bad + 1))
  elif [[ $got != *"$1"* || $got == *Traceback* ]]; then
    echo "FAILED wanted: $1"; echo "       got: ${got##*$'\n'}"; bad=$((bad + 1))
  else good=$((good + 1)); fi
}
std='std = include("std")'
echo 'f: { x | x' > broken.funk
echo 'f: { x | y }' > wrong.funk
echo 'a = include("p.funk").b' > loop.funk
rejects "std has no 'zzz'. It has continuations, entropy, env, files, json, math, random, time" "$std"$'\nMain: { std.zzz }'
rejects "math has no 'gdc', did you mean 'gcd'" "$std"$'\nMain: { std.math.gdc(1, 2) }'
rejects "gcd takes 2 arguments, not 1" "$std"$'\nMain: { std.math.gcd(1) }'
rejects "make an object with Random.init" "$std"$'\nMain: { std.random.Random(1) }'
rejects "math is a module" "$std"$'\nMain: { std.math(1) }'
rejects "there is no file nope.funk" $'x = include("nope.funk")\nMain: { 1 }'
rejects "there is no library greeet" $'x = include("greeet")\nMain: { 1 }'
cat > t.funk <<< $'g = include("greet")\nMain: { print(g.hello("script")) }'
got=$("$root/bin/funk" t.funk 2>&1 | tail -1)
if [ "$got" = "Hello, script!" ]; then good=$((good + 1)); else echo "FAILED by hand: $got"; bad=$((bad + 1)); fi
rejects "broken.funk:2: the block opened on line 1 is never closed" $'x = include("broken.funk")\nMain: { 1 }'
rejects "wrong.funk:1: unknown name 'y'" $'x = include("wrong.funk")\nMain: { 1 }'
rejects "refers to itself" $'b = include("loop.funk").a\nMain: { 1 }'
rejects "include takes one text in quotes" 'Main: { x = "std"; include(x) }'
rejects "include takes \"std\", \"core\"" $'x = include("std/math")\nMain: { 1 }'
rejects "= is only for include" $'x = 3\nMain: { x }'
rejects "std is defined twice" "$std"$'\nstd: { 1 }\nMain: { 1 }'
rejects "'std' is already the name of an include" "$std"$'\nMain: { std = 1 }'
rejects "is built in" $'include: { x | x }\nMain: { 1 }'
rejects "math has no 'Foo'" "$std"$'\nclass A is std.math.Foo { }\nMain: { 1 }'
rejects "math has no 'Foo'" "$std"$'\nMain: { 1.foo !> std.math.Foo { 2 } }'
rm -rf project; mkdir -p empty; touch empty/disco.toml
got=$("$root/bin/funk" empty 2>&1)
if [[ $got == *"there is no src/main.funk"* ]]; then good=$((good + 1)); else echo "FAILED project: $got"; bad=$((bad + 1)); fi

# Only what is used becomes part of the image.
size() { printf '%s\n' "$1" > p.funk; python3 "$root/tools/stkc.py" "$root/vm/prebuilt/tiny.image" "$root"/lib/*.st p.funk -o o.image | grep -o '[0-9]* bytes'; }
if [ "$(size 'Main: { 1 }')" = "$(size $'std = include("std")\nMain: { 1 }')" ]; then good=$((good + 1)); else
  echo "FAILED unused std costs memory: $(size 'Main: { 1 }'), $(size $'std = include("std")\nMain: { 1 }')"; bad=$((bad + 1)); fi

echo "$good passed, $bad failed"
[ "$bad" = 0 ]
