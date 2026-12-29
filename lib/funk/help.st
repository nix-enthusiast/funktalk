"What help(...) prints. The compiler gives every FunkTalk class and module a class
 method helpText, taken from the comments in its source. This covers the rest. It is
 only part of images that use it: the prompt, and programs that call help."

Builtins extend [
    Builtins class >> showHelp: value [
        self write: ((value isBehavior ifTrue: [value] ifFalse: [value class]) helpText trimEnd) , (String with: Character lf) to: 1.
        ^ nil
    ]
    "One entry of a module or class: its line, and the lines of a class below it."
    Builtins class >> showHelp: name in: module [
        | found |
        module helpText lines do: [:line |
            found isNil
                ifTrue: [(self entry: line isFor: name) ifTrue: [found := line trimStart]]
                ifFalse: [self write: found , (String with: Character lf) to: 1. ^ nil]].
        self write: (found ifNil: [name]) , (String with: Character lf) to: 1.
        ^ nil
    ]
    Builtins class >> entry: line isFor: name [
        | text next |
        text := line trimStart.
        text size < name size ifTrue: [^ false].
        (text copyFrom: 1 to: name size) = name ifFalse: [^ false].
        text size = name size ifTrue: [^ true].
        next := text at: name size + 1.
        ^ next = $( or: [next = $ ]
    ]
]
String extend [
    trimStart [
        | i |
        i := 1.
        [i <= self size and: [(self at: i) = $ ]] whileTrue: [i := i + 1].
        ^ self copyFrom: i to: self size
    ]
    trimEnd [
        | i |
        i := self size.
        [i > 0 and: [(self at: i) = $  or: [(self at: i) = Character lf]]] whileTrue: [i := i - 1].
        ^ self copyFrom: 1 to: i
    ]
]
Behavior extend [
    "No text: list the messages this class understands by itself."
    helpText [
        | names |
        names := OrderedCollection new.
        self methodDict keysDo: [:selector | | parts |
            parts := selector asString split: ':'.
            (selector asString first isLetter) ifTrue: [
                names add: '  ' , (parts at: 1) , ((selector asString includes: $:)
                    ifTrue: ['(' , (parts size - 1 = 0 ifTrue: ['_'] ifFalse: [(parts collect: [:p | '_']) join: ', ']) , ')']
                    ifFalse: [''])]].
        ^ self name , (String with: Character lf) , (names sorted join: (String with: Character lf))
    ]
]
Number extend [ Number class >> helpText [ ^ 'a number
  + - * / // % ^         // rounds down, % is the rest, ^ is a power
  abs  sqrt  sign  floor  ceiling  rounded  truncated
  min(n)  max(n)
  sin  cos  tan  arcTan  exp  ln  log(base)
  to(n)                  every number up to n: 1.to(5).for({ i | ... })
  times(block)           3.times({ print("hi") })
Whole numbers also have
  << >> and or xor not   on the bits
  hex  binary  base(n)   as text: 255.hex is "ff", 255.base(8) is "377"' ] ]
String extend [ String class >> helpText [ ^ 'a text
  + text                 joins two, a number is made into text first
  [n]  [2..4]            the letter at n, counted from 1, and a part
  size  upper  lower  reversed  first  last
  for(block)  map(block)  letters
  isLetter  isDigit  isSpace
  code  codes  bytes     Unicode numbers: "a".code, 97.letter, [97].decode
  contains(text)
  split(letters)         the parts between any of these letters
  lines
  number  number(base)   a NumberError if it is not one' ] ]
SequenceableCollection extend [ SequenceableCollection class >> helpText [ ^ 'a list
  [n]  [n] = value       counted from 1
  add(value)  remove(value)
  size  first  last  isEmpty
  for(block)             runs the block on each item
  map(block)  filter(block)  reduce(start, block)
  any(block)  all(block)  contains(value)
  sorted  sorted(block)  reversed
  toMap()                from tuples: (key, value)
  join(text)' ] ]
Tuple extend [ Tuple class >> helpText [ ^ 'a tuple, a few values that belong together
  [n]  [2..]             counted from 1. It never changes
  (a, b) = tuple         gives each name its value
  for({ a, b | ... })    on a list of tuples does so too
  size  first  last  contains(value)' ] ]
Dictionary extend [ Dictionary class >> helpText [ ^ 'a map
  [key]  [key] = value   [:] is an empty one, Map.fixed(9) takes 9 keys at most
  has(key)  remove(key)  + (key, value)
  size  keys  values
  for({ key, value | ... })  map  filter  any  all
  asList()               tuples, and toMap() makes a map of them again' ] ]
Remembering extend [ Remembering class >> helpText [ ^ 'a block that calculates each answer only once
  f(...)                 calculates it, or knows it already
  [value]  has(value)    looks it up
  size  known  forget()' ] ]
True extend [ True class >> helpText [ ^ 'true or false
  and  or  xor  not
  ? yes ! no             x > 3 ? "big" ! "small"' ] ]
False extend [ False class >> helpText [ ^ True helpText ] ]
UndefinedObject extend [ UndefinedObject class >> helpText [ ^ 'nil, which means nothing is there' ] ]
Block extend [ Block class >> helpText [ ^ 'a block, { parameters | body }
  f(...)                 runs it
  while(block)           { x < 3 }.while({ x = x + 1 })
  & name                 runs it as a process
  remember()             knows its answers from then on
  |> step !> handler     { ... } |> { result | ... } !> { error | ... }' ] ]
DateTime extend [ DateTime class >> helpText [ ^ 'a date and time, in UTC
  year  month  day  hour  minute  second' ] ]
Channel extend [ Channel class >> helpText [ ^ 'a process, seen from outside
  value -> it            sends
  <- it                  waits for a value from it
  for(block)             runs the block on everything it still sends
  asList()               waits until it ends
  |> step                a pipeline: each value goes through the step' ] ]
SavedImage extend [ SavedImage class >> helpText [ ^ 'an image, from load(name)
  run()  run(arguments)  runs it, then goes on here. An ImageError if it fails
  open()                 leaves this program for it
  name  size' ] ]
Exception extend [ Exception class >> helpText [ ^ self name , ', an error
  text                   what went wrong
  { ... } !> ' , self name , ' { e | ... }' ] ]
