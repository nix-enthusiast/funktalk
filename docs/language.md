# FunkTalk

A small language on a Smalltalk VM. Everything is an object and everything you
do is a message. Almost all syntax is one thing: the block, `{ parameters | body }`.

    # A comment
    ## A doc comment, shown by help(double)
    double: { x | x * 2 }          # a function
    Main: {                        # where the program starts
      print(double(21))
    }

A line ends a statement, unless it stops at an operator, sits inside `( )` or
`[ ]`, or the next line starts with `.`, `?`, `!`, `|>`, `!>`, `and`, `or` or `xor`. A `;`
also separates statements. [The tour](tutorial.md) is a gentler start than this page.

| Elsewhere | Here |
|---|---|
| `if (a) x; else y;` | `a ? { x } ! { y }` |
| `else if` | `a ? x ! b ? y ! z` |
| `for (i = 1; i <= 10; i++)` | `(1..10).for({ i \| ... })` |
| `for (x : list)` | `list.for({ x \| ... })` |
| `while (a)` | `{ a }.while({ ... })` |
| `while (true)` | `(1..).for({ i \| ... })` |
| `break` | `return`, in a function around the loop |
| `try`, `catch` | `{ ... } !> { e \| ... }` |
| `switch` | a chain of `? !`, or a map: `["a": 1, "b": 2][x]` |

Run it with `funk program.funk`. `funk` alone opens a prompt that remembers what you
type, and `funk my.image` runs a saved image.

## Blocks

A block's value is its last expression. `return` leaves the whole function or
method, even from a block inside it.

    add = { a, b | a + b }
    add(1, 2)

Assigning to a new name creates a variable in the current block. Blocks attached
to `?`, and the test of a `while`, share the names around them.

`x += 1` is short for `x = x + 1`. It also works on fields, `self.size += 1`, and on
items, `counts[next()] += 1`, where `next()` runs once. So do `-=` `*=` `/=` `//=` `%=`
`^=` `<<=` and `>>=`. Your own operators work with them too.

## Choices: `?` and `!`

`?` is if and `!` is else. The condition is `true` or `false`, nothing else:

    n < 0 ? { return "negative" }
    size = n > 100 ? "big" ! "small"

## Steps and errors: `|>` and `!>`

`|>` gives a value to the next step, and `!>` says what happens if something goes wrong
on the way. An error anywhere skips the remaining steps:

    text |> parse |> print
    n = parse(text) !> 0
    { 1 + <- net } |> { x | x ^ 2 } |> { y | print(y) } !> { e | eprint("oops: %e", e) }

At the start of the line a block runs and any other value is taken as it is, even `false`
and `nil`. A step can be a block or the name of a function. A step with several parameters
takes a tuple apart: `(1, 2) |> { a, b | a + b }`.

Both bind more tightly than `?` and `!`, so a side of a choice can have its own steps. For
the whole choice use parentheses: `(n > 100 ? "big" ! "small") |> print`.

After a process, the steps run on every value it sends. Each step is a process of
its own, and the result is one too. When a step fails, the rest of the line lets
that value pass and `!>` decides what comes out instead:

    results = readings |> parse |> check !> { e | "bad: " + e.text }
    results.for({ r | print(r) })

Without a `!>`, the error comes up where the value is received.

Raise one with `error("message")`, or make your own kinds:

    class TooHot is Error {
      init: { self, degrees | self.degrees = degrees }
      text: { self | "too hot: " + self.degrees }
    }
    error(TooHot.init(90))

A name after `!>` handles that kind and everything derived from it. The first one
that fits is used, and other errors go on to whoever called:

    settings = load("app.txt")
      !> FileError { defaults }
      !> TooHot { e | e.degrees }
      !> { e | error("cannot start: " + e.text) }

| Kind | Raised by |
|---|---|
| `FileError` | `read`, `write`, `append`, `input` |
| `ImageError` | `load`, `save`, `run` |
| `IndexError`, `KeyError` | lists and texts, maps and `remove` |
| `NumberError` | `"abc".number` |
| `ZeroDivide` | `/` `//` `%` |
| `ChannelError` | sending to or receiving from a process that has ended |

**A plain `!>` handles every `Error`, but no `Bug`.** Bugs are mistakes in the program:
a method that does not exist, `1 + nil`, a condition that is not a Boolean. They
stop the program with a trace, so a typo cannot hide behind `!> 0`. Where nothing may
get past, write `!> Bug { ... }` as well, or `!> Exception { ... }` for both.

The trace shows the calls that were running, the latest first, each with its file and line:

    Unhandled Bug: an atom has no bark
        in Dog.speak (dog.funk:7)
        in Main (main.funk:3)

In a handler, `e.text` is the message and `e.cause` the error that was being handled
when this one was raised. `e.retry()`, `e.pass()` and `e.return(value)` work too.
`{ ... }.ensure({ ... })` always runs its second block.

## Operators, weakest first

| | |
|---|---|
| `?` `!` | choice |
| `\|>` `!>` | next step, error |
| `or`, then `xor`, then `and` | logical on Booleans, bitwise on integers |
| `not` | the same |
| `==` `!=` `<` `>` `<=` `>=` `is` | `is` asks for the very same object |
| `<<` `>>` | arithmetic shifts, `>>` keeps the sign and rounds down |
| `+` `-` | `+` also joins texts and lists |
| `*` `/` `//` `%` | `//` rounds down |
| `-x` | |
| `^` | power |

Comparisons can stand in a row, `0 <= x < 10`. That means `0 <= x and x < 10`, but `x` is
worked out only once, and nothing after the first false is. They have to go one way: only
`<` and `<=`, only `>` and `>=`, or only `==`.

`and` binds more loosely than `==`, so bit tests need parentheses:
`(flags and 4) == 4`. On Booleans the right side only runs if it is needed.

## Classes

    class Animal {
      init: { self, name | self.name = name }
      intro: { self | self.name + " says " + self.speak() }
      speak: { self | "..." }
    }
    class Dog is Animal {
      speak: { self | "woof" }
    }
    Dog.init("Rex").intro()

- A method lists `self` before its other parameters if it uses it, and `super` if it
  uses that: `init: { self, super, name | ... }`. Without them it works on the class
  too: `Animal.kinds()`.
- `super.speak()` calls the parent's version.
- Define `text` to choose how `print` shows an object.

### Fields

`self.x = ...` in any method creates a field, for all objects of the class. It is `nil`
until that method runs. `obj.fields` is a map of the names and values, in order. It is a
copy, so changing it does not change the object. `Dog.fields` has the names, with `nil`.

    class Dog {
      init: { self, name | self.name = name }
      birthday: { self | self.age = self.age == nil ? 1 ! self.age + 1 }
    }
    Dog.init("Rex").fields.for({ name, value | print(name, value) })

### Getters and setters

Others read and set a field as `obj.x` and `obj.x = 5`. These are two methods that the
class gets by itself. Write your own to replace them:

    x: { self | ... }                 # what obj.x answers. A field with this name is not needed
    x=: { self, old, new | new }      # the answer is stored in the field
    x=: { self, value | ... }         # with one value it is an ordinary method, it stores nothing

`(obj.x = 5)` has the value that was stored in the end. Inside the class `self.x` is always
the field itself, without these methods.

### Values of the class

A method without `self` belongs to the class, and `Self` is the class. `limit: { 100 }` is a
constant, `Dog.limit`. A value that can change needs a setter that you write:

    class Dog {
      count: { 0 }                                  # the first value, runs once
      count=: { old, new | new < old ? old ! new }  # never goes down
      init: { Self.count += 1 }
    }

Every change goes through that setter, also inside the class. Subclasses share the value.
Without `count=` there, nothing can change `count`.

### Operators of your own

Name a method like the operator: `+: { self, other | ... }`. These work: `+ - * / // % ^ ==
!= < > <= >= << >>`. `a += b` uses your `+`. `!=` follows from `==`. One of `<` `>` `<=` `>=`
is enough, the other three follow from it, and then `sorted` works too.

`[]` and `[]=` are what `grid[place]` and `grid[place] = value` do. The place can be anything:

    class Grid {
      init: { self | self.cells = [:] }
      []: { self, place | self.cells[place] !> 0 }
      []=: { self, place, value | self.cells[place] = value }
    }
    grid = Grid.init()
    grid[(2, 3)] = 10
    grid[(2, 3)] += 5

A range arrives as a range, so `[]: { self, where | self.list[where] }` also does slices.

### Open classes

`class Foo is Open` lets every object get fields of its own while the program runs:

    foo.color = "red"             # a new field, if the class has none with this name
    foo.addField(name, value)     # when the name is a value too
    foo.getField(name)
    foo.removeField(name)

These are slower than ordinary fields. In all other classes an unknown name is an error.

## Loops

    (1..10).for({ i | print(i) })
    list.for({ x | print(x) })
    { n > 0 }.while({ n -= 1 })
    3.times({ print("hi") })

There is no `break`. `return` leaves the function around the loop.

## Numbers

    1_000     3.14     1.5e-3
    0xff     0o17     0b101           # hex, octal and binary, as in C
    16rFF     8r17     36rFUNK        # any base from 2 to 36, as in Smalltalk
    255.hex     5.binary              # "ff" and "101"
    36rFUNK.base(22)                  # "33A0G", the text in any base
    "ff".number(16)                   # and back

Whole numbers have no limit but the memory. `7 / 2` is `3.5` and `7 // 2` is `3`.

## Lists

    list = [3, 1, 2]               # counts from 1, can grow
    list.add(5); list[1] = 4
    list.filter({ x | x > 1 }).map({ x | x * x }).reduce(0, { a, b | a + b })

Lists also have `size contains any all join reversed sorted remove first last`, and
`help([])` shows everything. `$list` is short for `list.size`, for anything with a size.
`$` takes everything up to the next operator: `$self.items + 1` is `(self.items.size) + 1`.

`[... | ...]` makes a list from others. Several go side by side, until the shortest ends:

    [x in 1..5 | x * x]
    [i in 1.., x in list | (i, x)]
    [(name, age) in people | name]        # takes tuples apart

## Texts

`"..."` knows escapes: `\n \t \r \" \\ \0`, and `\e` for the escape character. `'...'` is raw:
everything in it stays as it is, so it is good for paths and patterns, but it cannot
contain a `'`. Both give the same kind of text, and both may have several lines:

    "Dear Ann,\n\tthank you"        'C:\new\table'
    letter = "Dear Ann,
    thank you."

A `\` at the end of a line in `"..."` joins it with the next one.

Texts count letters as you see them: `$"çay"` is 3, `"çay"[1]` is `"ç"` and `$"🤷🏻‍♂️"` is 1, even
if Unicode needs five numbers for it. Texts never change, `+` makes a new one. They have
`upper lower split lines number size contains
reversed letters isLetter isDigit isSpace`. `"ç".bytes` has the bytes in UTF-8 and
`bytes.decode` turns them back. `"ç".code` is 231 and `231.letter` is `"ç"`. `"❤️".codes` has
all numbers of a text, `[10084, 65039]`. Texts are equal if these are the same, so a `ç` made
from `c` and a separate `¸` looks the same but is not equal to `"ç"`.

## Ranges

A range goes from one end to the other, both included:

    1..10     1..10:2     10..1:-1     # with a step
    5..       ..5         ..           # no end, or from 1
    list[2..4]     list[3..]     "hello"[..:-1]
    (1..10).map({ i | i * i })     (1..).take(5)     (1..9:2).has(4)

`..` binds more loosely than `+` and more tightly than `==`: `1..n + 1` ends at `n + 1`.
A range without an end works with `for`, `has` and `take`. Every class that has `+` and
`<=` or `<` can be an end. Add `first`, where `..x` starts, and `step`, for when none is given:

    class Time {
      init: { self, time | self.time = time }
      number: { self | self.time }
      +: { self, seconds | Time.init(self.time + seconds) }
      <=: { self, other | self.time <= other.time }
      first: { Time.init(0) }
      step: { 1 }
    }
    (Time.init(60)..Time.init(360):60).for({ t | printf("%d ", t) })

## Tuples

`(a, b)` is a tuple. It has two or more values and never changes, so it is good for things
that belong together, as a key, and to answer several things at once:

    min_max: { list | (list.sorted.first, list.sorted.last) }
    (low, high) = min_max([3, 1, 2])
    (a, b) = (b, a)
    t = (1, 4, 5)
    t[1]     t[2..]     $t     t.first     t.last

A block with several parameters takes a tuple apart, wherever it is called:

    sums = [a in 1..3, b in 4..6 | (a, b, a + b)]
    sums.for({ a, b, s | printf("%d + %d = %d\n", a, b, s) })
    sums.map({ t | t[3] })                # with one parameter it gets the whole tuple

The number of names has to fit, everything else is a `Bug`. `(a, b) = ...` also takes a
list, and any place that `=` can fill: `(self.x, list[1]) = (1, 2)`.

## Maps

Maps have a key for each value, in the order in which they came:

    ages = ["Ann": 30, "Bo": 25]          # [:] is an empty one
    ages["Ann"]                           # a KeyError if it is not there
    ages.has("Bo")                        # asks for a key
    ages["Cy"] = 41                       # changes it
    ages.remove("Cy")                     # answers what it was, or a KeyError
    more = ages + ("Di", 7)               # a new one, with a tuple or another map
    ages.for({ name, age | ... })         # so do map, filter, any and all
    ages.keys     ages.values     $ages

Loops go over the tuples `(key, value)`. From tuples back to a map is `toMap()`. If a key
comes twice the last one stays, and of longer tuples the rest becomes a tuple:

    [name in names, age in numbers | (name, age)].toMap()
    ages.filter({ name, age | age > 26 }).toMap()
    [(1, 4, 7), (2, 5, 8)].toMap()        # [1: (4, 7), 2: (5, 8)]

`Map.init()` is another way to write `[:]`. `Map.fixed(4)` has room for four keys, and a fifth
one is an error.

The key is a value too: `[x: 1]` uses what is in `x`. A range as a key needs parentheses,
`[(1..3): "low"]`, because its colon would be a step.

## Remembering answers

`block.remember()` answers a block that calculates each answer only once:

    fib = { n | n < 2 ? n ! fib(n - 1) + fib(n - 2) }.remember()
    fib(80)          # at once
    fib[80]          # only looks it up, a KeyError if it is not known
    fib.has(81)     fib.known     $fib     fib.forget()

With several parameters the key is a tuple. `remember(100)` keeps the newest 100 answers. Use
it for blocks that always answer the same for the same values.

## Atoms

`@red` is an atom, a name that only stands for itself, for states and kinds. Comparing
atoms takes one step, however long they are. An atom is never equal to a text:
`@red.text` is `"red"`, and `"red".atom` is `@red`. `@"two words"` works too.

## Printing

`print(a, b)` prints values and a new line. `printf`, `eprint` and `format` take a
pattern. `printf` adds no new line, `eprint` writes to the error output, `format` answers
the text. In a pattern each letter sends a message to its value and inserts the answer, so
a class decides what it looks like:

| | sends | `42` or `"hi"` |
|---|---|---|
| `%s` `%e` | `text`, use `%e` for errors | `42`, `hi` |
| `%d` | `number` | `42` |
| `%f` | `float` | `42.000000`, and `%.2f` is `42.00` |
| `%x` `%b` | `hex` `binary` | `2a`, `101010` |
| `%q` | `repr` | `"hi"` |
| `%c` | `class` | `SmallInteger` |

    class Dog {
      init: { self, age | self.age = age }
      number: { self | self.age }
    }
    printf("%d\n", Dog.init(4))

A width goes before the letter: `%5d` aligns to the right, `%-5d` to the left, `%05d`
fills up with zeros. `%%` is a percent sign.

## Processes

`&` runs a block in the background and names your end of a two-way channel.
`->` sends, `<-` waits for a value:

    { me |
      question <- me
      question.upper -> me
    } & helper
    "hello" -> helper
    answer <- helper

A block without a parameter sends its value when it finishes:

    { slow_sum() } & job
    total <- job

`job.for({ x | ... })` handles everything a process sends until it ends, and
`job.asList()` collects it. An error in the job comes up at `<- job`, so
`(<- job) !> { e | ... }` handles it. Errors nobody receives are printed at the end.

Processes share the time fairly, in slices of about 5 ms, even if one never waits.
A switch can happen at any call, so give each piece of data one owner and send
messages instead of sharing variables. A sender waits while 64 values are
unread. The program ends with `Main`. If everything waits for everything else, it
stops with an error.

## Files and keyboard

    text = read("notes.txt") !> ""
    write("notes.txt", "new contents\n")
    append("notes.txt", "one more line\n")
    name = input("Your name: ")    # nil when there is no more input

More of this is in [`std.files`](#modules), folders for example. Programs only see the folder
they were started from, and the environment variables. `input` makes every process
wait until the line is there.

## Images: `load` and `save`

Everything that is going on can be frozen into a file, sleeping processes included:

    save("later.image")

`funk later.image` thaws it, and it goes on right after the `save`. So `save` comes
back twice: with `true` after saving, and with `false` in a program that was started
from the file.

    save("later.image") ? { print("saved") } ! { print("where was I?") }

`load` gives you another image, to run from this program:

    tool = load("tool.image")           # made by save, or by disco build
    tool.run(["an argument"])           # runs it, then goes on here
    tool.run() !> ImageError { e | print(e.text) }       # it failed
    tool.open()                         # leaves this program for good

This program stands still while the other one runs, all its processes too. An
`ImageError` also says that a file is missing, is not an image or lies outside the
current folder.

## Modules

    std = include("std")
    net = include("dir/net.funk")       # a file, relative to this one
    json = include("json")              # a library from disco.toml, see below
    Random = std.random.Random          # a shorter name for something inside

    Main: { print(std.math.gcd(12, 18), net.hello()) }

A module is an object. `net.hello()` calls a function in it, `net.Client.init()`
uses a class, and `class Mine is net.Client` and `!> net.Timeout { ... }` work too.
`net.hello` without `( )` is the function as a value, if it takes parameters, and
calls it if it takes none. Everything a file defines or includes can be reached
from outside, except its `Main`.

`include` runs while compiling, so its text must be a literal. It works at the top
of a file and inside blocks. Including a file twice gives the same module, and
files may include each other. Only modules that are used take up memory. A module
has no variables of its own: state belongs in an object, like the generator below.

| Module | What is in it |
|---|---|
| `core.math` | `pi e sqrt abs floor ceiling round sin cos tan exp ln log min max clamp sum mean gcd lcm` |
| `core.random` | `generator() seeded(n)`, which have `int(low, high) next pick(list) shuffle(list)` |
| `core.json` | `parse(text) text(value) pretty(value)`, see below |
| `core.time` | `now unix measure(block)` |
| `core.continuations` | `mark(block) capture(block) choose(list) named(name)`, see below |
| `std.files` | `exists isFolder size changed list makeFolder remove rename copy lines writeLines part eachLine` |
| `std.env` | `args`, the texts behind the program's name, and `variables`, a map |
| `std.entropy` | `bytes(count) token int(low, high)`, random and impossible to guess, for passwords and keys |

`std` has everything that `core` has, so `std.math` and `core.math` are the same. At the prompt
of the website only these two can be included.

### `core` and `std`

`core` is what works everywhere, also on a small device without files and a network: the
language, `print` and `input`, and the modules above that begin with `core`. `std` is all of
that and the rest: `read`, `write`, `append`, `load`, `save`, `help`, `std.files`,
`std.env` and `std.entropy`.

A project says in its `disco.toml` which one it needs:

    base = "core"             # or "std", which it is if nothing is said

Then everything it uses has to be in `core`, its libraries too, and the compiler refuses the
rest. A library with `base = "core"` can be used by everybody.

### JSON

    json = include("core").json

    class Dog {
      init: { self, name, age | self.name = name; self.age = age }
    }

    Main: {
      print(json.text(["ok": true, "sizes": [1, 2.5, nil]]))      # {"ok":true,"sizes":[1,2.5,null]}
      print(json.text(Dog.init("Rex", 3)))                        # {"name":"Rex","age":3}
      print(json.parse("{\"name\": \"Rex\"}")["name"])            # Rex
      { json.parse("[1, 2") } !> json.JsonError { e | print(e.text) }
    }

An object is written as its fields. Give its class a method `json` to choose something else:
whatever that answers is written instead.

### Continuations

`std.continuations` gives you the rest of the work as a value. `capture` stops and
hands its block everything that is left to do up to `mark`, and `run` does it, as often
as you like. What the block answers is what `mark` answers:

    co = std.continuations
    co.mark({ 1 + co.capture({ rest | rest.run(10) + rest.run(20) }) })     # 11 + 21
    co.mark({ 1 + co.capture({ rest | 7 }) })                               # 7
    co.mark({ [co.choose([1, 2]) * co.choose([10, 20])] })                  # [10, 20, 20, 40]

    tea = co.named(@tea)
    tea.mark({ 1 + co.mark({ 2 + tea.capture({ rest | rest.run(10) }) }) }) # 13

`capture` stops at the nearest `mark`. If several parts of a program use continuations, each
should have a name of its own, so that they pass over the marks of the others.

`choose` goes on with every item and joins the lists that come out. There may be no `!>`
or `ensure` between `mark` and `capture`. Lists and objects are not copied, so all runs
see the same ones. `examples/continuations.funk` has more.

## Looking around: `help`

    help(std)                      # what is in a module
    help(std.math.clamp)           # what a function does
    help(rex)                      # what an object understands, or its class
    help()                         # where to start

The texts come from doc comments, which start with `##`. They stand right above a
definition, or at the top of a file, followed by an empty line:

    ## Shapes and their sizes.

    ## The area of a circle.
    ##
    ## This second paragraph is only for readers of the source.
    # So is this, a plain comment.
    area: { radius | radius ^ 2 * 3.14159 }

A program only carries these texts if one of its own files calls `help`.

## Projects and `disco`

    disco new app                       # a program. --lib makes a library, --core one for devices
    disco add json --git https://example.com/json --tag v1.2.0
    disco add greet --path ../greet
    disco run -- arguments
    disco test                          # runs every program in tests/
    disco build                         # target/app.image, for `funk target/app.image`

`disco remove`, `install` and `update` do what they say. `disco.toml` describes the
project:

    [package]
    name = "app"
    version = "0.1.0"
    base = "std"              # or "core", see above

    [dependencies]
    json = { git = "https://example.com/json", tag = "v1.2.0" }     # or branch, or rev
    greet = { path = "../greet" }

A program starts in `src/main.funk`, a library in `src/lib.funk`. `include("json")`
gives you the library, whose name must be in `disco.toml`. A test passes unless it
ends with an error, and can include its own library by name.

`disco.lock` holds the exact commit of everything from git, so that everybody builds
the same program. Keep it in git. `disco update` moves branches forward. Packages are
kept in `~/.disco/lib/<name>/<tag>-<commit>`, or in `$DISCO_HOME/lib`. So two
libraries may use different versions of a third one.

A script without a `disco.toml` can use a library that you copied to
`~/.disco/lib/<name>` yourself.

## Calling Smalltalk

Every method of the image is available. Extra arguments get labels:
`dict.at("bob", put: 25)` is Smalltalk's `dict at: 'bob' put: 25`.

## Not there yet

Networking, timeouts for `<-`, a registry of libraries.
