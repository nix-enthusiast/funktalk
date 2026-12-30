# Roadmap

FunkTalk should be a small language that you can run, embed in any program, and make your
own. Nothing here has a date, and every step is useful without the next one.

| Step | What | Done when |
|---|---|---|
| 1. Compiler | `funkc`, the compiler written in FunkTalk | it compiles itself |
| 2. Library | the VM as a C library that works in the memory it is given, and `funk`, a program in Rust around it | `funk` runs without wasmtime |
| 3. Package manager | `disco` written in FunkTalk. It has to start `git`, which step 2 makes possible | nobody needs Python. This is 1.0 |
| 4. Variants | 64-bit and 32-bit, with and without a JIT, and Wasm | the same tests pass on all of them |
| 5. Embedding | handles for objects, calls in both directions, base images of your own | a window made with GPUI has FunkTalk inside |
| 6. Memory | the slab allocator. This is 1.1 | the VM's own small pieces live in it |
| 7. Actors | each with a heap of its own. This is 1.2 | they run on several cores |

## The library and its hosts

The library is C and never touches the system itself. Its host gives it functions for output,
input, time and files. `funk` is such a host, and so is a web page, a game or a window.

    libfunk          C: the interpreter, the garbage collector, our primitives
    funk-session     Rust, without a terminal: takes input, runs it, answers what the prompt asks
      funk-cli       draws that in a terminal, with reedline and clap
      funk-web       draws that on a web page

The library never waits for input. It returns to its host and says that it needs some.

## The prompt

Colours, grey hints and completion with Tab, like in fish. The answers come from the image and
from the lexer of `funkc`, so the terminal and the website share them and only draw them
differently.

- Tab completes a single match. It opens a list for several, and goes through it. If there are
  more than fit on the screen, it asks first. Typing makes the list shorter.
- After a dot come the methods of that object. If it is not known what the object is, all
  methods come, each with the kinds of objects that have it.
- The first line of a `##` comment is shown next to a suggestion.
- Completion never runs the program's code.

## Rules for all steps

- Sizes are explicit: `sqInt` for what belongs to Smalltalk, `int32_t` or `int64_t` for the
  rest. Never `long`, which is 4 bytes on some systems and 8 on others.
- The library never calls `exit()`. Its user gets an error and decides.
- A program gives the same result on every VM. An image belongs to one word size.
- `core` and `std` have no special rights. Anybody can make another base.
