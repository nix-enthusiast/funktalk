#!/usr/bin/env bash
# Programs that must be rejected, each with the message to expect.
set -uo pipefail
cd "$(dirname "$0")/.." || exit
image=vm/prebuilt/tiny.image
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
bad=0 good=0
rejects() { # message, program
  printf '%s\n' "$2" > "$tmp/p.funk"
  local out
  if out=$(python3 tools/stkc.py "$image" lib/*.st "$tmp/p.funk" -o "$tmp/o.image" 2>&1); then
    echo "FAIL accepted, wanted: $1"; bad=$((bad + 1))
  elif [[ $out != *"$1"* || $out == *Traceback* ]]; then
    echo "FAIL wanted: $1"; echo "     got: ${out##*$'\n'}"; bad=$((bad + 1))
  else good=$((good + 1)); fi
}
rejects "did you mean 'client'" 'Main: { client = 1; print(cilent) }'
rejects "a condition needs '?'" 'Main: { 1 < 2 { print(1) } }'
rejects "Use == to compare" 'Main: { x = 1; x + 1 = 2 ? { print(1) } }'
rejects "+= needs a variable" 'Main: { 5 += 1 }'
rejects "unknown name 'x'" 'Main: { x += 1 }'
rejects "already the name of a function" 'f: { 1 } Main: { f += 2 }'
rejects "has no field 'n'" 'class P { init: { self | self.n += 1 } } Main: { 1 }'
rejects "n needs a first value" 'class P { n=: { old, new | new } } Main: { 1 }'
rejects "n= would call itself here" 'class P { n: { 1 } n=: { v | Self.n = v } } Main: { 1 }'
rejects "unknown name 'Self'" 'Main: { Self.n }'
rejects "x= takes the old and the new value" 'class P { x=: { self | 1 } } Main: { 1 }'
rejects "either every item has a key" 'Main: { [1: 2, 3] }'
rejects "either every item has a key" 'Main: { [1, 2: 3] }'
rejects "a tuple has at least two" 'Main: { (1,) }'
rejects "for a map make tuples first" 'Main: { [a in [1], b in [2] | a: b] }'
rejects "values of (a, b) come from" 'Main: { [x in [1], (a, b) | a] }'
rejects "same name appears twice" 'Main: { [(a, a) in [1] | a] }'
rejects "cannot assign to this" 'Main: { (a, 1) = (1, 2) }'
rejects "where do the values of b come from" 'Main: { [a in [1], b | a] }'
rejects "1: the text that starts here has no closing" 'Main: { "abc }'
rejects ":4: unknown name" 'Main: { x = "a
b
c"
y }'
rejects "unknown escape" 'Main: { "a\q" }'
rejects "2 is no digit in base 2" 'Main: { 2r102 }'
rejects "8 is no digit in base 8" 'Main: { 0o18 }'
rejects "a base goes from 2 to 36, not 40" 'Main: { 40r1 }'
rejects "0x_ has no digits" 'Main: { 0x_ }'
rejects "[] takes one value" 'class A { []: { self | 1 } } Main: { 1 }'
rejects "[]= takes an index/key value" 'class A { []=: { self, i | 1 } } Main: { 1 }'
rejects "A has two methods []" 'class A { []: { self, i | 1 } []: { self, k | 2 } } Main: { 1 }'
rejects "a range has one" 'Main: { 1..2..3 }'
rejects "class body goes in braces" $'class Person:\n  init: { self | 1 }\nMain: { 1 }'
rejects "f takes 1 argument, not 2" 'f: { a | a } Main: { f(1, 2) }'
rejects "has no field 'nme'" 'class P { init: { self | self.name = 1 } set: { self | self.nme += 2 } } Main: { 1 }'
rejects "For the field write self.name" 'class P { init: { self | self.name = 1 } get: { self | name } } Main: { 1 }'
rejects "call it as self.go" 'class P { go: { self | 1 } run: { self | go() } } Main: { 1 }'
rejects "no self here" 'Main: { self.x }'
rejects "to use super, list it" 'class P is Error { init: { self | super.init() } } Main: { 1 }'
rejects "to use self, list it" 'class P { init: { super | self.x = 1 } } Main: { 1 }'
rejects "no super here" 'class P { init: { super.init() } } Main: { 1 }'
rejects "come before the other" 'class P { f: { a, self | a } } Main: { 1 }'
rejects "only methods of a class take super" 'f: { super | 1 } Main: { 1 }'
rejects "did you mean 'FileError'" 'Main: { read("x") !> FileErorr { 1 } }'
rejects "comes after return" $'Main: { return 1\n print(2) }'
rejects "never closed" 'Main: { print(1)'
rejects "has no closing" 'Main: { print("hi) }'
rejects "comparisons cannot be chained" 'Main: { 1 < 2 < 3 }'
rejects "no Main" 'f: { 1 }'
rejects "is built in" 'print: { x | x } Main: { 1 }'
rejects "defined twice" 'f: { 1 } f: { 2 } Main: { 1 }'
rejects "already the name of a function" 'f: { 1 } Main: { f = 2 }'
rejects "unknown class Foo" 'class P is Foo { } Main: { 1 }'
rejects "p.funk:3:" $'Main: {\n  x = 1\n  y = z\n}'
rejects "Statements belong in Main" 'print(1)'
rejects "inherits from itself" 'class A is B { } class B is A { } Main: { 1 }'
rejects "a handler takes at most one" 'Main: { { 1 } !> { a, b | 2 } }'
rejects "To handle an error write !>" 'Main: { 1 < 2 ! { print(1) } }'
rejects "write !> KeyError" 'Main: { [:][1] ! KeyError { 1 } }'
rejects "write !> KeyError" 'Main: { [:][1] ? 1 ! KeyError { 1 } }'
rejects "a block is no condition" 'Main: { { 1 } ? { 2 } }'
rejects "take no parameters" 'Main: { f = true; f ? { x | 2 } }'
rejects "a condition has one '?'" 'Main: { 1 < 2 ? { 1 } ? { 2 } }'
rejects "write takes 2 arguments, not 1" 'Main: { write("x") }'
rejects "make an object with P.init" 'class P { } Main: { P(1) }'
echo "$good programs rejected correctly, $bad wrong"
[ $bad = 0 ]
