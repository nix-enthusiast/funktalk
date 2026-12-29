# A tour of FunkTalk

This takes about half an hour and assumes that you have programmed before. Type the
programs into `funk` or [the website](https://nix-enthusiast.github.io/funktalk/), or put
one into a file and run it with `funk file.funk`. In a file, statements belong in
`Main: { ... }`. What a program prints stands below it.

[The language](language.md) has every detail.

## 1. Blocks

Almost everything is a block, `{ parameters | body }`. Its last value is its answer. `:`
gives a block a name for good, that is a function. `=` puts a value into a variable.

```funk
double: { x | x * 2 }
add: { a, b |
  sum = a + b
  sum
}
n = 5
print(double(n), add(n, 1))
```
```text
10 6
```

`return` leaves a function early.

## 2. Printing

`print` takes any values and ends the line. `printf` takes a pattern and ends nothing, so
write `\n` yourself. `format` is the same, but gives you the text.

```funk
printf("%s is %d years old\n", "Ann", 30)
printf("[%5d] [%-5d] [%05d]\n", 42, 42, 42)
printf("%.2f %x %b %q %c\n", 3.14159, 255, 5, "hi", 1.5)
label = format("%s-%03d", "item", 7)
print(label)
```
```text
Ann is 30 years old
[   42] [42   ] [00042]
3.14 ff 101 "hi" Float
item-007
```

Every letter sends a message to the value: `%d` asks it for its `number`, `%s` for its
`text`. Your own classes can answer too, see part 9.

## 3. Choices

There is no `if`. `?` means "if so" and `!` means "if not". Both sides are values or
blocks, and the whole thing has a value.

```funk
size: { n | n > 100 ? "big" ! n > 10 ? "medium" ! "small" }
print(size(500), size(50), size(5))

age = 20
age >= 18 ? { print("come in") } ! { print("too young") }
age == 20 and not (age > 30) ? { print("twenty") }
```
```text
big medium small
come in
twenty
```

A condition is `true` or `false`, nothing else: `1 ? ...` is an error.

## 4. Loops

Loops are messages that take a block.

```funk
(1..3).for({ i | printf("%d ", i) })
["a", "b"].for({ x | printf("%s ", x) })
3.times({ printf("hey ") })
n = 3
{ n > 0 }.while({ printf("%d ", n); n -= 1 })
print()
```
```text
1 2 3 a b hey hey hey 3 2 1
```

There is no `break`. Put the loop into a function and `return` from it, which also gives
you the thing that you were looking for:

```funk
first_square_above: { limit |
  (1..).for({ i | i * i > limit ? { return i * i } })
}
print(first_square_above(50))
```
```text
64
```

`+=` and its family work on everything that `=` works on: `x += 1`, `self.size *= 2`,
`list[i] -= 1`.

## 5. Ranges

`1..5` has both ends in it. A step goes after a colon. Leave out an end and it never
stops, leave out the start and it begins at 1.

```funk
print((1..5).asList, (1..10:3).asList, (5..1:-2).asList)
print((10..).take(3), (..3).asList, (1..9:2).has(4))
print((1..4).map({ i | i * i }), (1..100).sum)

list = [10, 20, 30, 40, 50]
print(list[2..4], list[4..], list[..2], list[..:-1])
print("FunkTalk"[..4])
```
```text
[1, 2, 3, 4, 5] [1, 4, 7, 10] [5, 3, 1]
[10, 11, 12] [1, 2, 3] false
[1, 4, 9, 16] 5050
[20, 30, 40] [40, 50] [10, 20] [50, 40, 30, 20, 10]
Funk
```

## 6. Lists and texts

Both count from 1. Lists can change, texts never do. `$` is the size of anything. Texts in
`""` know escapes such as `\n`, those in `''` are raw. Both may have several lines.

```funk
list = [3, 1, 2]
list.add(5)
list[1] = 4
print(list, $list, list.sorted, list.contains(5))
print(list.filter({ x | x > 1 }).map({ x | x * 10 }))
print([x in list | x + 1])

name = "Ayşe"
print($name, name[3], name.upper, name.reversed, "a,b".split(","))
print("n = " + 5)
print('a raw \n text, "quotes" and all')
```
```text
[4, 1, 2, 5] 4 [1, 2, 4, 5] true
[40, 20, 50]
[5, 2, 3, 6]
4 ş AYŞE eşyA ["a", "b"]
n = 5
a raw \n text, "quotes" and all
```

## 7. Maps

A map finds a value by its key, and keeps the order in which the keys came.

```funk
ages = ["Ann": 30, "Bo": 25]
ages["Cy"] = 41
ages += ("Di", 7)
print(ages["Ann"], $ages, ages.has("Bo"), ages.keys)
ages.for({ name, age | printf("%s:%d ", name, age) })
print()
{ ages["Ed"] } !> KeyError { e | print(e.text) }
```
```text
30 4 true ["Ann", "Bo", "Cy", "Di"]
Ann:30 Bo:25 Cy:41 Di:7
no key "Ed"
```

`("Di", 7)` is a tuple, more on them in the next step. A list of tuples becomes a map with
`toMap()`. Lists go side by side here:

```funk
print([name in ["x", "y", "z"], n in 1.. | (name, n * n)].toMap())

count = [:]
"banana".for({ c | count[c] = count.has(c) ? count[c] + 1 ! 1 })
print(count)
```
```text
["x": 1, "y": 4, "z": 9]
["b": 1, "a": 3, "n": 2]
```

## 8. Tuples

A tuple keeps a few values together: `(1, 4)` or `(1, 4, 5)`. A block with several parameters
takes it apart, and so does `=`.

```funk
sums = [a in 1..3, b in 4..6 | (a, b, a + b)]
sums.for({ a, b, s | printf("%d + %d = %d\n", a, b, s) })
print(sums[1], sums[1][3], sums.toMap())

min_max: { list | (list.sorted.first, list.sorted.last) }
(low, high) = min_max([30, 10, 20])
(low, high) = (high, low)
print(low, high)
```
```text
1 + 4 = 5
2 + 5 = 7
3 + 6 = 9
(1, 4, 5) 5 [1: (4, 5), 2: (5, 7), 3: (6, 9)]
30 10
```

## 9. Atoms

`@red` is a name that stands for itself. Use atoms where a text would only be a label, for
states, kinds and answers. Comparing them is as fast as comparing small numbers.

```funk
next: { light |
  light == @red ? @green ! light == @green ? @yellow ! @red
}
light = @red
4.times({ printf("%q ", light); light = next(light) })
print()
print(@red == "red", @red.text == "red")
```
```text
@red @green @yellow @red
false true
```

## 10. Classes and fields

A method lists `self` first if it uses it. `self.name = ...` creates a field, in any
method. Until then it is `nil`.

```funk
class Dog {
  init: { self, name | self.name = name }
  birthday: { self | self.age = self.age == nil ? 1 ! self.age + 1 }
  text: { self | self.name + " the dog" }
  number: { self | self.age }
}
rex = Dog.init("Rex")
print(rex.age)
rex.birthday(); rex.birthday()
rex.name = "Max"
print(rex, rex.age)
printf("%s, %d, %c\n", rex, rex, rex)
rex.fields.for({ name, value | printf("%s=%q ", name, value) })
print()
```
```text
nil
Max the dog 2
Max the dog, 2, Dog
name="Max" age=2
```

A class can build on another one. `super` is listed like `self`:

```funk
class Animal {
  init: { self, name | self.name = name }
  speak: { self | self.name + " says " }
}
class Cat is Animal {
  speak: { self, super | super.speak() + "meow" }
}
print(Cat.init("Tom").speak())
```
```text
Tom says meow
```

## 11. Getters and setters

`rex.name` and `rex.name = "Max"` are messages. The class gets a method for each by
itself, and you can write your own. A setter receives the old and the new value, and
**what it answers is stored**.

```funk
class Account {
  init: { self | self.balance = 0 }
  balance=: { self, old, new | new < 0 ? old ! new }
  euros: { self | format("%.2f EUR", self.balance / 100) }
}
a = Account.init()
a.balance = 1250
a.balance -= 9999
print(a.balance, a.euros)
```
```text
1250 12.50 EUR
```

From outside, `a.euros` looks like a field, but it is calculated. Inside the class
`self.balance` is always the field itself, so a setter cannot call itself by accident.

## 12. Values of a class

A method without `self` belongs to the class. `limit: { 3 }` is a constant. To let a value
change, you have to say so, by writing its setter. `Self` is the class.

```funk
class Ticket {
  limit: { 3 }
  sold: { 0 }                       # the first value
  sold=: { old, new | new > Self.limit ? { error("sold out") } ! new }
  init: { self | Self.sold += 1; self.number = Self.sold }
}
{ 4.times({ print("ticket", Ticket.init().number) }) } !> { e | print(e.text) }
print(Ticket.sold)
```
```text
ticket 1
ticket 2
ticket 3
sold out
3
```

## 13. Operators

Operators are methods with short names. With `<=` you get `<`, `>` and `>=` as well. Whoever
has `+` and `<=` can also be the end of a
range. `first` says where `..x` starts and `step` how far it goes each time.

```funk
class Time {
  MIN: { 60 }
  init: { self, seconds | self.seconds = seconds }
  number: { self | self.seconds }
  text: { self | format("%02d:%02d", self.seconds // 60, self.seconds % 60) }
  +: { self, seconds | Time.init(self.seconds + seconds) }
  <=: { self, other | self.seconds <= other.seconds }
  ==: { self, other | self.seconds == other.seconds }
  first: { Time.init(0) }
  step: { Self.MIN }
}
noon = Time.init(300)
print(noon + 30, noon == Time.init(300), noon > Time.init(0))
(..noon).for({ t | printf("%s ", t) })
print()
(noon..noon + 20:10).for({ t | printf("%d ", t) })
print()
```
```text
05:30 true true
00:00 01:00 02:00 03:00 04:00 05:00
300 310 320
```

`[]` reads a place and `[]=` writes one. What a place is, you decide:

```funk
class Grid {
  init: { self | self.cells = [:] }
  []: { self, place | self.cells[place] !> 0 }
  []=: { self, place, value | self.cells[place] = value }
}
grid = Grid.init()
grid[(2, 3)] = 10
grid[(2, 3)] += 5
print(grid[(1, 1)], grid[(2, 3)])
```
```text
0 15
```

## 14. Open classes

Objects of an ordinary class have the fields that the class mentions, so a misspelled name
is an error. `is Open` lets each object get more while the program runs, as in Python or
Lua.

```funk
class Thing is Open { }
t = Thing.init()
t.color = @red
t.addField("si" + "de", 4)           # when the name is a value
print(t.color, t.side, t.fields)
t.removeField("color")
print(t.fields.keys)
```
```text
red 4 ["color": @red, "side": 4]
["side"]
```

## 15. Steps and errors

`|>` gives a value to the next step. `!>` gets the error if one of them fails, and a name
after it picks one kind.

```funk
half: { text | text.number / 2 }
"10" |> half |> print
print(half("10"), half("ten") !> 0)
half("ten") !> NumberError { e | print("sorry:", e.text) }

class TooHot is Error { init: { self, degrees | self.degrees = degrees } text: { self | "too hot: " + self.degrees } }
check: { n | n > 60 ? { error(TooHot.init(n)) } ! n }
{ check(90) } |> { n | print("fine", n) } !> TooHot { e | print(e.text, e.degrees - 60) }
```
```text
5
5 0
sorry: "ten" is not a number
too hot: 90 30
```

Mistakes in the program, such as `1 + nil` or a method that does not exist, are `Bug`s. A
plain `!>` does not hide them.

## 16. Processes

`&` runs a block in the background. `->` sends to it, `<-` waits for what it sends.

```funk
{ me |
  question <- me
  question.upper -> me
} & helper
"hello" -> helper
print(<- helper)

{ me | (1..4).for({ n | n -> me }) } & numbers
squares = numbers |> { n | n * n }
print(squares.asList())
```
```text
HELLO
[1, 4, 9, 16]
```

## Where to go from here

- `help()` at the prompt, and `help(x)` for anything you meet
- [Modules, the standard library, files, images and projects](language.md#modules)
- [`examples/`](../examples)
