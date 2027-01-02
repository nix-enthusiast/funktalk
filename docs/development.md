# Working on FunkTalk

How the pieces fit together and how to change them. For using FunkTalk see
the [README](../README.md) and the [language](language.md).

## Layout

    bin/        funk and disco, on the PATH inside `nix develop`
    tools/      the compiler, funk, sessions and disco, in Python
    funkc/      the compiler written anew in FunkTalk. So far only its lexer
    lib/        what every program is built on, in Smalltalk
      funk/     the FunkTalk part of that: built-ins, channels, images, files, help
      core/     the part of the standard library that works everywhere, in FunkTalk
      std/      the rest of it. Nothing in core/ may use files or a network, and the
                compiler makes sure of that
    vm/         the WebAssembly platform layer
      prebuilt/ the VM and the tiny image that everybody uses
    vmmaker/    changing the VM's own source, see its README
    ide/        runs Smalltalk images that have windows, on the same VM
    website/    the console, a server for it, and the whole website for GitHub Pages
      wiki/     how the pages look, for Zola. Their texts come from docs/
    spec/       what the language is, exactly: a book in AsciiDoc, and the grammar
    release/    packs funk and disco for those without Python and wasmtime
    nix/  docs/  examples/  tests/

## Getting started

    nix develop                    # or have python3 (3.11 or newer), wasmtime and git
    funk examples/first.funk
    tests/run.py                   # or only some: tests/run.py core parser

`tests/run.py` needs nothing but Python, git and wasmtime, so it is the same on every system
(on Windows: `python tests\run.py`). Every `.funk`, `.st` and `.py` file in a folder there is a
test, without a list. `nix flake check` runs them all too, in a sandbox.

    tests/
      core/      the language and core, in FunkTalk. Also pass on a VM with 320 KB
      std/       what only std has
      compiler/  programs it must reject (rejected.txt), the limits of the bytecode, and whether
                 the specification is true: its grammar and each of its examples
      funkc/     the compiler in FunkTalk: its tokens and trees
      commands/  funk, disco and sessions
      website/   every example in the docs and on the website, and the page for Squeak
      vm/        is vm/prebuilt up to date?
      data/      a project and a library that tests use

Nothing needs compiling: a Wasm module is the same on every system, so the VM is
kept in git, in `vm/prebuilt`. After a change in `vm/`:

    nix develop .#vm -c vm/update.sh

## The specification

`spec/funktalk.adoc` says what a program means, and `spec/grammar.ebnf` what it looks like.
`nix build .#spec` makes `result/funktalk.pdf` out of them. While writing,
`nix develop .#spec -c spec/build.sh` is quicker and makes `spec/funktalk.pdf`. Whoever changes
the language changes them too, and the tests notice if not:

- `tests/compiler/specification.py` types every example into the prompt.
- `tests/compiler/grammar.py` asks the grammar and the compiler about every `.funk` file, and about
  thousands of programs with a random mistake. `PYTHONPATH=tests tests/compiler/grammar.py 5 100000`
  tries more of them, and others.

## Releases

    git tag -s v0.1.0 -m "FunkTalk 0.1.0"
    git push origin v0.1.0

`.github/workflows/release.yml` then runs all tests, builds everything, and makes a draft of a
release on GitHub that only you see until you publish it. In it are:

- `funk` and `disco` for Linux, macOS and Windows, which need no Python and no wasmtime. They are
  the same Python files, packed by `release/pack.py` with both.
- the specification as a PDF
- the two VMs and `tiny.image`

The container goes to `ghcr.io/nix-enthusiast/funktalk` right away, without waiting for you to
publish the draft. It is `release/Containerfile`: Wolfi, a small Linux with glibc, with `funk`,
`disco`, git and `apk` for whoever builds on top of it.

To see whether it all still builds, start "Release" by hand under Actions: that keeps the files
with the run and releases nothing. To pack the programs for your own system:

    nix shell nixpkgs#uv -c uv run --managed-python release/pack.py 0.1.0

## How it fits together

`tools/funk.py` compiles your source into a small image from SqueakJS, and
`tools/host.py` runs it with wasmtime. Programs are `.funk` files in FunkTalk,
described in `docs/language.md`, or plain Smalltalk `.st` files with a class `Main`
that has a class method `main`.

A program cannot reach out of its sandbox to load or save images. It writes a
request to a file, saves itself and stops. `host.py` does what was asked and starts
the saved image again, which finds the answer and goes on in the middle of the
call. `website/page.js` does the same in the browser.

`tools/stkc.py` is the compiler. The image has none of its own, so stkc writes
new classes and methods straight into the image file. `tools/funktalk.py` is its
front end for `.funk`. For `.st` it reads GNU Smalltalk's bracket syntax.

It writes the Sista V1 bytecodes, with the code of each block in a `CompiledBlock`, as
in Squeak 6. The methods that come with `tiny.image` still use
the older V3 set, and so does code in images saved by older versions. That is fine:
the sign of a method's header says which set it uses, and the VM knows both.
A method can have 4000 names and constants and about 32 KB of code.

`lib/` is compiled into every program:

- `exceptions.st`: `on:do:`, `ensure:`, `ifCurtailed:`, `signal:`, `return:`,
  `retry`, `pass`, `resume:`. Unhandled errors print a stack trace: behind the
  code of each method from a `.funk` file is a table of its lines. In the main
  process they exit with code 1, elsewhere they only stop that process.
- `time.st`: `Time`, `DateTime` (UTC) and `Delay`
- `kernel.st`: startup, `System exit:`, `fork`

Memory is fixed when linking: `PAGES=20` means 1280 KB, and neither Spur nor malloc
can go past it. `vm/build.sh` has the sizes, `vm/fix_interp.py` explains what a fixed
heap and a missing heartbeat thread need from the VM. For another size, in
`nix develop .#vm`:

    HEAP=327680 PAGES=9 vm/build.sh small.wasm
    HEAP=327680 FUNK_VM=$PWD/small.wasm funk program.funk

### Images with windows

`vm/prebuilt/desktop.wasm` is the same VM with a screen, a mouse, a keyboard and memory
that grows (`DESKTOP=1 vm/build.sh`, see `vm/desktop.c`). It loads 32-bit Spur images,
such as those of Cuis and Squeak 5 or 6:

    nix run .#ide                       # Cuis, copied to ~/.funktalk/ide
    nix run .#ide -- Squeak.image       # another one, which stays where it is

The VM runs in the browser, and `ide/ide.py` only gives it the files next to the image.
Saving in the image saves there. The drawing comes from VMMaker's own plugins. Wasm is
strict about the types of functions, so `vm/plugins.py` and `vm/fix_interp.py` correct
some that other machines let pass. Without a browser the screen is a file, which is how
the tests look at it.

Texts are Smalltalk strings with UTF-8 in them. Smalltalk's own code in the image works with
their bytes. FunkTalk's compiler turns `size`, `at`, `first` and `last` into `_size` and so
on, which count letters, with primitives from `vm/text.c`.

The website has the same pages under `squeak/`, for its button "Run Squeak". There is no
`ide.py` behind them: the browser downloads Squeak once, unpacks it and keeps the files in
IndexedDB (`ide/disk.js`). `SQUEAK` in `website/server.py` says which. squeak.org does not
let other websites download it, so `static.py` puts a copy on the site and `server.py`
passes it on.

### Files

A program can use the files in the folder you run it from, and no others. It can read the
environment variables too, `tools/host.py` hands them over. The primitives for both are in
`vm/files.c`, and `lib/funk/host.st` calls them. The website has its own version of the WASI
calls behind them, in `website/vm.js`.

Limits: reading a line from the keyboard makes every process wait. Running
completely out of memory stops the VM, it cannot be caught.

## disco

The package manager and build tool, in the manner of Cargo:

    nix profile add .     # funk, disco and the website. Or use `nix develop`
    disco new hello && cd hello && disco run

See Projects in `docs/language.md`. The parts are `tools/disco.py` (commands),
`tools/packages.py` (disco.toml, disco.lock, where packages live) and
`tools/modules.py` (`include`). `funk folder` also runs a project, but fetches
nothing.
Tests: `tests/commands/disco.py` and `tests/compiler/programs.py`.

## The website

    nix run .#website                          # http://localhost:7117
    nix run .#website -- --host 0.0.0.0        # open to other computers

- The VM runs in the browser, in memory that cannot grow. The compiler is Python, so
  the server compiles each input, in a process that is stopped after 10 seconds. It
  keeps no sessions and never runs programs.
- Browsers only share memory between threads on https and localhost. On plain http
  `sleep` and `input` wait for a request to the server instead.
- `python3 website/static.py folder` writes the site for hosts without Python, such as
  GitHub Pages, with the console in `try/`. There the compiler runs in the browser as
  well, in Pyodide, which comes from a CDN. `sw.js` adds the headers for shared memory.
  `.github/workflows/pages.yml` publishes it on every push.
- `website/wiki.py` makes the pages around it: each part of `docs/` that begins with `##`
  becomes a page. So change the texts there. It needs [Zola](https://www.getzola.org)
  0.23.6 or newer, which `nix develop` has. A program in the tour with its output gets a Run button.
- To look at it: `python3 website/static.py site --url http://localhost:8000 --no-squeak`,
  then `python3 -m http.server -d site`.
- `website/wiki/AUTHORING.md` shows the blocks that a page can have, such as callouts.
- The session is a Smalltalk image. An input is compiled into it, the VM runs it and
  saves itself, and the next input continues from there: variables, classes and
  background processes included. A program that is stopped or crashes changes nothing.
- `website/llms.txt` tells language models how to write FunkTalk. Keep its rules true.
- Every `website/examples/*.funk` is a button. `16-word-count.funk` would be "Word count".
- `disco build --session` makes an image for **Import**.
  **Export** saves the session as one, but not the files a program wrote.
- `tests/run.py sessions` tests all of this without a browser.
