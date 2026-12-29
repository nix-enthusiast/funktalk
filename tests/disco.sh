#!/usr/bin/env bash
# disco: projects, libraries from paths and git, the lock file, build and test.
# Needs no network, the repositories are made here.
set -uo pipefail
root=$(cd "$(dirname "$0")/.." && pwd)
tmp=$(cd "$(mktemp -d)" && pwd -P); trap 'rm -rf "$tmp"' EXIT
export DISCO_HOME=$tmp/home HOME=$tmp GIT_CONFIG_NOSYSTEM=1
git config --global user.name t; git config --global user.email t@example.com
git config --global init.defaultBranch main
disco() { "$root/bin/disco" "$@"; }
good=0 bad=0
expect() { # what, wanted part of the output, command...
  local what=$1 want=$2 got; shift 2
  got=$("$@" 2>&1)
  if [[ $got == *"$want"* && $got != *Traceback* ]]; then good=$((good + 1)); else
    echo "FAILED $what, wanted: $want"; echo "${got:-nothing}" | tail -5 | sed 's/^/       /'; bad=$((bad + 1)); fi
}
last() { "$@" 2>&1 | tail -1; }
exits() { "$@" > /dev/null 2>&1; echo "code $?"; }
commit() { git -C "$1" add -A && git -C "$1" commit -qm "$2"; }

cd "$tmp" || exit
expect "new" "program app" disco new app
expect "new twice" "exists already" disco new app
expect "bad name" "a name has letters" disco new 1x
expect "new library" "library words" disco new --lib words
cd app
expect "run" "Hello from app" disco run
expect "run from a folder below" "Hello from app" bash -c "cd src && '$root/bin/disco' run"
expect "no tests" "there are no tests" disco test
cd ../words
expect "library runs" "is a library" disco run
expect "library test" "1 passed, 0 failed" disco test
echo 'Main: { print("seen"); error("broken") }' > tests/bad.funk
expect "failing test" "1 passed, 1 failed" disco test
expect "failing test shows output" "seen" disco test
expect "failing test exit code" "code 1" exits disco test
rm tests/bad.funk

# Two versions of words, and a library that needs the old one.
git init -q .; commit . one; git tag v1
echo 'hello: { name | "Good day, " + name }' > src/lib.funk; commit . two; git tag v2
cd ..; disco new --lib polite 2> /dev/null; cd polite
expect "add from git" "Added words" disco add words --git "file://$tmp/words" --tag v1
echo 'words = include("words")
greet: { name | words.hello(name) + " How are you?" }' > src/lib.funk
rm -r tests; git init -q .; commit . one
cd ../app
expect "add another" "Added polite" disco add polite --git "file://$tmp/polite"
expect "add a second version" "Added words" disco add words --git "file://$tmp/words" --tag v2
cat > src/main.funk <<'F'
words = include("words")
polite = include("polite")
Main: {
  args = include("std").env.args
  print(polite.greet("Ada"))
  print(words.hello("Ada"))
  print(args.size)
}
F
expect "two versions together" $'Hello, Ada! How are you?\nGood day, Ada\n2' disco run -- one two
expect "store" "v1-" ls "$DISCO_HOME/lib/words"
expect "store has both" "v2-" ls "$DISCO_HOME/lib/words"
expect "lock" 'ref = "tag v2"' cat disco.lock
expect "nothing to fetch" "3 packages from git" disco install
expect "no network needed" "Good day" env GIT_ALLOW_PROTOCOL=none "$root/bin/disco" run

# A branch stays where the lock says, until update.
echo 'words = include("words")
greet: { name | "New " + words.hello(name) }' > ../polite/src/lib.funk; commit ../polite two
expect "locked" "Hello, Ada! How are you?" disco run
rm -r "$DISCO_HOME"
expect "locked after a fresh install" "Hello, Ada! How are you?" disco run
disco update 2> /dev/null
expect "updated" "New Hello, Ada!" disco run

expect "build" "funktalk.wasm /app/app.image" disco build
expect "built program" "Good day, Ada" wasmtime run --dir . --dir target::/app target/funktalk.wasm /app/app.image
expect "session image" "Import image" disco build --session
expect "ignored by git" "/target" cat .gitignore

cp disco.toml before.toml
expect "unknown tag" "has no tag v9" disco add words --git "file://$tmp/words" --tag v9
expect "failed add changes nothing" "" cmp disco.toml before.toml
expect "really nothing" "code 0" exits cmp disco.toml before.toml
expect "wrong name" "is called words, not verbs" disco add verbs --git "file://$tmp/words"
expect "no repository" "git: " disco add nope --git "file://$tmp/nope"
expect "ext::" "not allowed" disco add evil --git "ext::sh -c touch% $tmp/evil"
expect "option as an address" "not the address" disco add evil --git=--upload-pack=x
expect "option as a ref" "bad rev" disco add words --git "file://$tmp/words" --rev=--output=x
expect "nothing ran" "code 1" exits test -e "$tmp/evil"
expect "remove" "Removed words" disco remove words
expect "removed" "does not list words" disco run
expect "remove twice" "does not list words" disco remove words

# By path, without the lock file.
expect "add a path" "Added words" disco add words --path ../words
expect "path" 'words = { path = "../words" }' cat disco.toml
expect "path runs" "Good day, Ada" disco run
echo 'hello: { name | "Changed" }' > ../words/src/lib.funk
expect "path is live" "Changed" disco run

expect "unlisted" "disco add json" bash -c "echo 'x = include(\"json\") Main: { 1 }' > src/main.funk; '$root/bin/disco' run"
echo 'json = "1.2"' >> disco.toml
expect "registry" "there is no registry yet" disco run
cp before.toml disco.toml; echo '[[package]]' > disco.lock
expect "damaged lock" "disco.lock is damaged" disco install
echo 'name = "x' > disco.toml
expect "damaged toml" "disco.toml: " disco install
expect "no project" "there is no disco.toml" bash -c "cd / && '$root/bin/disco' run"

# A library may not reach outside its repository.
cd ..; disco new --lib sly 2> /dev/null; cd sly
printf 'words = { path = "../words" }\n' >> disco.toml; rm -r tests; git init -q .; commit . one
cd ..; disco new clean 2> /dev/null; cd clean; mkdir -p "$DISCO_HOME/lib/sly/words"; cp "$tmp/words/disco.toml" "$DISCO_HOME/lib/sly/words/"
expect "path out of a repository" "outside its own repository" disco add sly --git "file://$tmp/sly"

# core and std
cd "$tmp"; disco new tiny --core 2> /dev/null; disco new pure --lib --core 2> /dev/null; disco new big --lib 2> /dev/null; cd tiny
program() { echo "$1" > src/main.funk; }
program 'Main: { print(include("core").math.gcd(12, 18)) }'; expect "core runs" "6" disco run
program 'Main: { all = include("core"); print([all].size) }'; expect "all of core is core" "1" disco run
program 'Main: { include("std").math.pi }'; expect "no std in core" 'std is not for packages with base = "core"' disco run
program 'Main: { include("core").files.exists("x") }'; expect "no files in core" "files is not in core, only in std" disco run
program 'Main: { read("x") }'; expect "no read in core" "read is only in std" disco run
program 'Main: { ["x"].map(read) }'; expect "not as a value either" "read is only in std" disco run
program 'Main: { help(1) }'; expect "no help in core" "help is only in std" disco run
expect "no std library" 'big has base = "std", but tiny has base = "core"' disco add big --path ../big
program 'Main: { include("../../big/src/lib.funk").hello("you") }'; expect "no std file" 'has base = "std"' disco run
disco add pure --path ../pure 2> /dev/null; program 'Main: { print(include("pure").hello("you")) }'; expect "core library" "Hello, you!" disco run
sed 's/base = "core"/base = "tiny"/' disco.toml > new.toml; mv new.toml disco.toml; expect "unknown base" 'base is "core" or "std"' disco run
cd ../big; disco add pure --path ../pure 2> /dev/null; echo 'hello: { name | include("pure").hello(name) }' > src/lib.funk; expect "core in std" "passed" disco test

echo "$good passed, $bad failed"
[ "$bad" = 0 ]
