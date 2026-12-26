"What FunkTalk programs build on: built-in functions, friendlier method names and
 processes with channels. Compiled in whenever a program has a .funk file."

"Kinds of errors. Error is for things that can go wrong in a correct program. Bug
 is for mistakes in the program itself, and is not an Error, so that a plain
 ! { ... } cannot hide one."
Exception subclass: Bug [ isResumable [ ^ false ] ]
Error subclass: FileError [ ]
Error subclass: IndexError [ ]
Error subclass: KeyError [ ]
Error subclass: NumberError [ ]
Error subclass: ChannelError [ ]
Error subclass: ImageError [ ]

Object subclass: Builtins [
    Builtins class >> write: text to: stream [
        <primitive: 'primitiveWrite:to:' module: 'ConsolePlugin'>
        ^ System log: text
    ]
    Builtins class >> print: values [ self write: (self join: values with: ' ') , (String with: Character lf) to: 1. ^ nil ]
    Builtins class >> printf: values [ self write: (self format: values) to: 1. ^ nil ]
    Builtins class >> eprint: values [ self write: (self format: values) , (String with: Character lf) to: 2. ^ nil ]
    "Takes a text, or an error object such as TooHot.init(90)."
    Builtins class >> error: what [
        ^ (what isKindOf: Exception) ifTrue: [what signal] ifFalse: [Error signal: what text]
    ]
    "Primitives answer an Array holding the reason when something is wrong, and
     fail when memory is short. Then collecting garbage may help."
    Builtins class >> readFile: name [
        <primitive: 'primitiveReadFile:' module: 'ConsolePlugin'> ^ nil
    ]
    Builtins class >> writeFile: name text: text append: more [
        <primitive: 'primitiveWriteFile:text:append:' module: 'ConsolePlugin'> ^ nil
    ]
    Builtins class >> readLine [ <primitive: 'primitiveReadLine' module: 'ConsolePlugin'> ^ self ]

    Builtins class >> read: name [
        | result |
        result := self readFile: name text.
        result isNil ifTrue: [System garbageCollect. result := self readFile: name text].
        result isNil ifTrue: [^ FileError signal: 'cannot read ' , name text , ': not enough memory'].
        result class == Array ifTrue: [^ FileError signal: 'cannot read ' , name text , ': ' , (result at: 1)].
        ^ result
    ]
    Builtins class >> write: name _: value [ ^ self store: value in: name append: false ]
    Builtins class >> append: name _: value [ ^ self store: value in: name append: true ]
    Builtins class >> store: value in: name append: more [
        | result |
        result := self writeFile: name text text: value text append: more.
        result class == Array ifTrue: [^ FileError signal: 'cannot write ' , name text , ': ' , (result at: 1)].
        ^ value
    ]
    "A line from the keyboard, or nil when there is no more."
    Builtins class >> input: prompt [
        | line |
        prompt isEmpty ifFalse: [self write: (self join: prompt with: ' ') to: 1].
        line := self readLine.
        line == self ifTrue: [System garbageCollect. line := self readLine].
        line == self ifTrue: [^ FileError signal: 'cannot read the line: not enough memory'].
        ^ line
    ]
    Builtins class >> sleep: seconds [ (Delay forMicroseconds: (seconds * 1000000) rounded) wait. ^ nil ]

    Builtins class >> join: values with: separator [
        | out first |
        out := WriteStream on: (String new: 40).
        first := true.
        values do: [:each |
            first ifFalse: [out nextPutAll: separator].
            first := false.
            out nextPutAll: each text].
        ^ out contents
    ]

    "The first value is the pattern. %x is hexadecimal, %q shows quotes, %% is a
     percent sign, and any other letter inserts the next value as text."
    Builtins class >> format: values [
        | pattern out index size used char value |
        pattern := values at: 1.
        out := WriteStream on: (String new: 40).
        index := 1.
        used := 1.
        size := pattern size.
        [index <= size] whileTrue: [
            char := pattern at: index.
            (char = $% and: [index < size])
                ifFalse: [out nextPut: char]
                ifTrue: [
                    index := index + 1.
                    char := pattern at: index.
                    char = $%
                        ifTrue: [out nextPut: char]
                        ifFalse: [
                            used := used + 1.
                            used > values size ifTrue: [^ Bug signal: 'not enough values for the text "' , pattern , '"'].
                            value := values at: used.
                            out nextPutAll: (char = $x
                                ifTrue: [value hex]
                                ifFalse: [char = $q ifTrue: [value repr] ifFalse: [value text]])]].
            index := index + 1].
        used < values size ifTrue: [^ Bug signal: 'too many values for the text "' , pattern , '"'].
        ^ out contents
    ]
]

"text is what print shows, and what a class defines to change that. repr is how a
 value looks inside a list."
Object extend [
    Object class >> init [ ^ self new ]
    text [ ^ self printString ]
    repr [ ^ self text ]
    kindText [ ^ self class name ]
    "For  first ? step : run blocks, take anything else as it is."
    attempt [ ^ self ]
    valueAfter: value [ ^ self ]
    doesNotUnderstand: aMessage [
        | name count |
        count := aMessage arguments size.
        name := aMessage selector asString.
        (name includes: $:) ifTrue: [name := name copyFrom: 1 to: (name indexOf: $: startingAt: 1) - 1].
        ^ Bug new
            receiver: self;
            signal: self kindText , ' has no ' , (self operatorText: name) ,
                (count = 0 ifTrue: [''] ifFalse: [
                    ' taking ' , count printString , (count = 1 ifTrue: [' value'] ifFalse: [' values'])])
    ]
    operatorText: name [
        name = '\\' ifTrue: [^ '%'].
        name = '~=' ifTrue: [^ '!='].
        name = '=' ifTrue: [^ '=='].
        ^ name
    ]
    "A number met something that is not one."
    adaptToInteger: number andSend: operator [ ^ self cannotDo: operator with: number ]
    adaptToFloat: number andSend: operator [ ^ self cannotDo: operator with: number ]
    cannotDo: operator with: number [
        ^ Bug new receiver: self; signal:
            'cannot do ' , number repr , ' ' , (self operatorText: operator asString) , ' ' , self repr
    ]
    comparableWith: aString [
        ^ Bug new receiver: self; signal: 'cannot compare ' , aString repr , ' with ' , self repr
    ]
    errorSubscriptBounds: index [ ^ self noItem: index ]
    errorNonIntegerIndex [ ^ Bug new receiver: self; signal: 'an index must be a whole number' ]
    noItem: index [
        index isInteger ifFalse: [
            ^ Bug new receiver: self; signal: 'an index must be a whole number, not ' , index repr].
        ^ IndexError new receiver: self; signal:
            'no item ' , index printString , ', the size is ' , self size printString
    ]
    mustBeBoolean [ ^ Bug new receiver: self; signal: 'a condition must be true or false, not ' , self repr ]
    andAlso: aBlock [ ^ self notLogical: 'and' ]
    orElse: aBlock [ ^ self notLogical: 'or' ]
    xor: other [ ^ self notLogical: 'xor' ]
    bitAnd: other [ ^ self notLogical: 'and' ]
    bitOr: other [ ^ self notLogical: 'or' ]
    notLogical: name [
        ^ Bug new receiver: self; signal: name , ' works on two Booleans or two integers, not on ' , self repr
    ]
]
Behavior extend [
    text [ ^ self name asString ]
    kindText [ ^ self name asString ]
]
Block extend [
    valueWithArguments: values [
        <primitive: 206>
        ^ Bug new receiver: self; signal:
            'this block takes ' , self numArgs printString , ' values, not ' , values size printString
    ]
]
UndefinedObject extend [ text [ ^ 'nil' ] kindText [ ^ 'nil' ] ]
Exception extend [
    text [ ^ self messageText ]
    "For reports: the kind, then whatever text its class defines."
    description [
        | kind text |
        kind := self class name asString.
        text := self text.
        ^ text = kind ifTrue: [kind] ifFalse: [kind , ': ' , text]
    ]
]

"and, or, xor and not are logical for Booleans and bitwise for integers."
True extend [
    andAlso: aBlock [ ^ aBlock value logical: 'and' ]
    orElse: aBlock [ ^ true ]
    xor: other [ ^ (other logical: 'xor') == false ]
    logical: name [ ^ self ]
]
False extend [
    andAlso: aBlock [ ^ false ]
    orElse: aBlock [ ^ aBlock value logical: 'or' ]
    xor: other [ ^ other logical: 'xor' ]
]
Object extend [ logical: name [ ^ self notLogical: name ] ]
Integer extend [
    andAlso: aBlock [ ^ self bitAnd: (aBlock value bits: 'and') ]
    orElse: aBlock [ ^ self bitOr: (aBlock value bits: 'or') ]
    xor: other [ ^ self bitXor: (other bits: 'xor') ]
    not [ ^ -1 - self ]
    hex [
        | text |
        self < 0 ifTrue: [^ '-' , self negated hex].
        text := self printStringBase: 16.       "such as 16rFF"
        ^ (text copyFrom: 4 to: text size) lower
    ]
    bits: name [ ^ self ]

    "Arithmetic shifts: << n multiplies by 2^n, >> n divides and rounds down, so
     the sign stays."
    << count [
        (count isInteger) ifFalse: [^ count notShift].
        count < 0 ifTrue: [^ self >> count negated].
        ^ self * (2 raisedToInteger: count)
    ]
    >> count [
        (count isInteger) ifFalse: [^ count notShift].
        count < 0 ifTrue: [^ self << count negated].
        ^ self // (2 raisedToInteger: count)
    ]
]
SmallInteger extend [
    >> count [
        (count isSmallInteger and: [count >= 0]) ifFalse: [^ super >> count].
        count > 30 ifTrue: [^ self < 0 ifTrue: [-1] ifFalse: [0]].
        ^ self bitShift: count negated
    ]
]
Object extend [
    << count [ ^ self notShift ]
    >> count [ ^ self notShift ]
    notShift [ ^ Bug new receiver: self; signal: '<< and >> work on integers, not on ' , self repr ]
]
Object extend [ bits: name [ ^ self notLogical: name ] ]

Number extend [
    times: aBlock [ 1 to: self do: [:i | aBlock numArgs = 0 ifTrue: [aBlock value] ifFalse: [aBlock value: i]]. ^ nil ]
]

Block extend [
    attempt [ ^ self value ]
    valueAfter: value [ ^ self numArgs = 0 ifTrue: [self value] ifFalse: [self value: value] ]
    while: body [ [self value] whileTrue: [body value]. ^ nil ]
    text [ ^ 'a block' ]
]

"Lists count from 1 and can grow."
Collection extend [
    asList [
        | list |
        list := OrderedCollection new: (self size max: 4).
        self do: [:each | list add: each].
        ^ list
    ]
    for: aBlock [ self do: aBlock. ^ nil ]
    map: aBlock [
        | list |
        list := OrderedCollection new: (self size max: 4).
        self do: [:each | list add: (aBlock value: each)].
        ^ list
    ]
    filter: aBlock [
        | list |
        list := OrderedCollection new.
        self do: [:each | (aBlock value: each) ifTrue: [list add: each]].
        ^ list
    ]
    reduce: start _: aBlock [
        | value |
        value := start.
        self do: [:each | value := aBlock value: value value: each].
        ^ value
    ]
    contains: thing [
        self do: [:each | each = thing ifTrue: [^ true]].
        ^ false
    ]
    any: aBlock [
        self do: [:each | (aBlock value: each) ifTrue: [^ true]].
        ^ false
    ]
    all: aBlock [
        self do: [:each | (aBlock value: each) ifFalse: [^ false]].
        ^ true
    ]
    join: separator [ ^ Builtins join: self with: separator ]
    text [
        | out first |
        out := WriteStream on: (String new: 40).
        out nextPutAll: '['.
        first := true.
        self do: [:each |
            first ifFalse: [out nextPutAll: ', '].
            first := false.
            out nextPutAll: each repr].
        out nextPutAll: ']'.
        ^ out contents
    ]
]
SequenceableCollection extend [
    reversed [
        | list |
        list := OrderedCollection new.
        self size to: 1 by: -1 do: [:i | list add: (self at: i)].
        ^ list
    ]
    sorted [ ^ self sorted: [:a :b | a <= b] ]
    sorted: aBlock [
        | array |
        array := self asArray copy.
        array size < 2 ifFalse: [array sort: aBlock].
        ^ array asList
    ]
]
Collection extend [
    errorEmptyCollection [ ^ IndexError new receiver: self; signal: 'nothing there, the size is 0' ]
    remove: thing [
        ^ self remove: thing ifAbsent: [
            KeyError new receiver: self; signal: thing repr , ' is not in here']
    ]
]
OrderedCollection extend [
    at: index [
        (index isInteger and: [index >= 1 and: [index <= self size]]) ifFalse: [^ self noItem: index].
        ^ array at: firstIndex + index - 1
    ]
    at: index put: value [
        (index isInteger and: [index >= 1 and: [index <= self size]]) ifFalse: [^ self noItem: index].
        ^ array at: firstIndex + index - 1 put: value
    ]
    + other [
        | list |
        list := self asList.
        other do: [:each | list add: each].
        ^ list
    ]
    = other [
        (other isKindOf: OrderedCollection) ifFalse: [^ false].
        self size = other size ifFalse: [^ false].
        1 to: self size do: [:i | (self at: i) = (other at: i) ifFalse: [^ false]].
        ^ true
    ]
    hash [ ^ self size ]
]
Dictionary extend [
    values [
        | list |
        list := OrderedCollection new.
        self associationsDo: [:each | list add: each value].
        ^ list
    ]
    at: key [ ^ self at: key ifAbsent: [KeyError new receiver: self; signal: 'no key ' , key repr] ]
    text [
        | out first |
        out := WriteStream on: (String new: 40).
        out nextPutAll: '['.
        first := true.
        self associationsDo: [:each |
            first ifFalse: [out nextPutAll: ', '].
            first := false.
            out nextPutAll: each key repr; nextPutAll: ': '; nextPutAll: each value repr].
        out nextPutAll: ']'.
        ^ out contents
    ]
]

String extend [
    text [ ^ self ]
    repr [ ^ '"' , self , '"' ]
    + other [ ^ self , other text ]
    upper [ ^ self mapped: [:c | c asUppercase] ]
    lower [ ^ self mapped: [:c | c asLowercase] ]
    contains: part [
        | first |
        (part isKindOf: String) ifFalse: [^ self includes: part].
        part isEmpty ifTrue: [^ true].
        first := part at: 1.
        1 to: self size - part size + 1 do: [:i |
            ((self at: i) = first and: [(self copyFrom: i to: i + part size - 1) = part]) ifTrue: [^ true]].
        ^ false
    ]
    reversed [
        | result |
        result := String new: self size.
        1 to: self size do: [:i | result at: i put: (self at: self size + 1 - i)].
        ^ result
    ]
    mapped: aBlock [
        | new |
        new := String new: self size.
        1 to: self size do: [:i | new at: i put: (aBlock value: (self at: i))].
        ^ new
    ]
    split: separators [ ^ (self findTokens: separators) asList ]
    comparableWith: aString [ ^ self ]
    < other [ ^ (self order: other) = 1 ]
    > other [ ^ (self order: other) = 3 ]
    <= other [ ^ (self order: other) <= 2 ]
    >= other [ ^ (self order: other) >= 2 ]
    order: other [ ^ self compare: self with: (other comparableWith: self) collated: AsciiOrder ]

    "Like -12, 3.5 or 1.5e-3. Spaces around it are fine."
    number [
        | stream value sign scale digits |
        stream := ReadStream on: self , ' '.
        [stream atEnd not and: [stream peek = Character space]] whileTrue: [stream next].
        sign := (stream peekFor: $-) ifTrue: [-1] ifFalse: [1].
        digits := self digitsFrom: stream.
        value := digits at: 1.
        (stream peekFor: $.) ifTrue: [
            digits := self digitsFrom: stream.
            value := value + ((digits at: 1) / (10.0 raisedToInteger: (digits at: 2)))].
        (stream peekFor: $e) ifTrue: [
            scale := (stream peekFor: $-) ifTrue: [-1] ifFalse: [1].
            digits := self digitsFrom: stream.
            value := value * (10.0 raisedToInteger: scale * (digits at: 1))].
        [stream atEnd] whileFalse: [stream next = Character space ifFalse: [^ self notNumber]].
        ^ value * sign
    ]
    digitsFrom: stream [
        | value count |
        value := count := 0.
        [stream atEnd not and: [stream peek isDigit]] whileTrue: [
            value := value * 10 + stream next digitValue.
            count := count + 1].
        count = 0 ifTrue: [self notNumber].
        ^ {value. count}
    ]
    notNumber [ ^ NumberError new receiver: self; signal: self repr , ' is not a number' ]
    "Without the line ends, and without an empty last line."
    lines [
        | list start end |
        list := OrderedCollection new.
        start := 1.
        [start <= self size] whileTrue: [
            end := start.
            [end <= self size and: [(self at: end) ~= Character lf]] whileTrue: [end := end + 1].
            list add: (self copyFrom: start to: end - 1).
            start := end + 1].
        ^ list
    ]
]
Symbol extend [ text [ ^ self asString ] ]
Character extend [
    text [ ^ String with: self ]
    repr [ ^ '"' , self text , '"' ]
]

"{ me | ... } & worker  starts a process. Both sides hold one end of a two-way
 channel, so  value -> worker  comes out of  x <- me  and the other way round.

 A mailbox holds what is on its way in one direction. Senders wait while it is
 full, so a fast process cannot fill the memory."
Object subclass: Mailbox [
    | items ready space lock closed |
    Mailbox class >> new [ ^ self basicNew setUp ]
    setUp [
        items := OrderedCollection new.
        ready := Semaphore new.
        space := Semaphore new.
        64 timesRepeat: [space signal].
        lock := Semaphore new.
        lock signal.
        closed := false
    ]
    put: value [
        | shut |
        space wait.
        lock wait.
        (shut := closed) ifFalse: [items add: value].
        lock signal.
        shut ifTrue: [
            space signal.
            ^ ChannelError signal: 'cannot send, the process has ended'].
        ready signal
    ]
    "Answer the next value, or Mailbox itself when there will be no more."
    take [
        | value |
        ready wait.
        lock wait.
        value := items isEmpty ifTrue: [Mailbox] ifFalse: [items removeFirst].
        lock signal.
        value == Mailbox ifTrue: [ready signal] ifFalse: [space signal].
        ^ value
    ]
    close [
        lock wait.
        closed := true.
        lock signal.
        ready signal.
        space signal
    ]
]

"What travels through a pipeline once a step has failed on it: either the error,
 or the value the handler gave instead. The remaining steps let it pass."
Object subclass: Outcome [
    | value error |
    Outcome class >> value: anObject [ ^ self basicNew setValue: anObject error: nil ]
    Outcome class >> error: anError [
        | new |
        new := self basicNew setValue: nil error: anError.
        Channel heard: false of: new.
        ^ new
    ]
    setValue: anObject error: anError [ value := anObject. error := anError ]
    error [ ^ error ]
    settle [
        error isNil ifTrue: [^ value].
        Channel heard: true of: self.
        ^ error signal
    ]
]
Object extend [
    settle [ ^ self ]
    isChannel [ ^ false ]
]

Object subclass: Channel [
    | incoming outgoing |
    Unheard := nil.
    Lock := nil.

    Channel class >> startUp [
        Unheard := OrderedCollection new.
        Lock := Semaphore new.
        Lock signal
    ]
    Channel class >> in: a out: b [ ^ self basicNew setIn: a out: b ]
    setIn: a out: b [ incoming := a. outgoing := b ]
    isChannel [ ^ true ]
    kindText [ ^ 'a process' ]
    text [ ^ 'a process' ]
    mustBeBoolean [
        ^ Bug new receiver: self; signal: 'a step for a process takes its values: { x | ... }'
    ]

    post: value [ outgoing put: value. ^ value ]
    receive [
        | value |
        value := incoming take.
        value == Mailbox ifTrue: [^ ChannelError signal: 'nothing to receive, the process has ended'].
        ^ value settle
    ]
    "Everything it still sends, until it ends."
    for: aBlock [
        | value |
        [(value := incoming take) == Mailbox] whileFalse: [aBlock value: value settle].
        ^ nil
    ]
    asList [
        | list |
        list := OrderedCollection new.
        self for: [:each | list add: each].
        ^ list
    ]

    "{ ... } & name. A block without a parameter sends its value when it is done,
     or its error, which then comes up where the value is received."
    Channel class >> run: aBlock [
        | there back |
        there := Mailbox new.
        back := Mailbox new.
        [[aBlock numArgs = 0
            ifTrue: [back put: ([aBlock value] on: Exception do: [:e | Outcome error: e keepTrace])]
            ifFalse: [aBlock value: (self in: there out: back)]]
                ensure: [there close. back close]] fork.
        ^ self in: back out: there
    ]
    "{ ... } &  without a name: nobody can receive from it, so errors are printed."
    Channel class >> start: aBlock [
        [aBlock numArgs = 0
            ifTrue: [aBlock value]
            ifFalse: [aBlock value: (self in: Mailbox new out: Mailbox new)]] fork.
        ^ nil
    ]

    "start ? step ? step ! kind { handler }"
    Channel class >> flow: start steps: steps kind: kind handler: handler [
        | run |
        run := [ | value |
            value := start value.
            value isChannel
                ifTrue: [value through: steps kind: kind handler: handler]
                ifFalse: [
                    steps do: [:step | value := step valueAfter: value].
                    value]].
        handler isNil ifTrue: [^ run value].
        ^ run on: kind do: [:e | handler valueAfter: e]
    ]
    "One process for each step, in a row."
    through: steps kind: kind handler: handler [
        | source target |
        source := incoming.
        (steps isEmpty ifTrue: [{[:x | x]}] ifFalse: [steps]) do: [:step |
            target := Mailbox new.
            self stage: step from: source to: target kind: kind handler: handler first: source == incoming.
            source := target].
        ^ Channel in: source out: outgoing
    ]
    stage: step from: source to: target kind: kind handler: handler first: first [
        [[ | item |
            [(item := source take) == Mailbox] whileFalse: [
                target put: (self run: step on: item kind: kind handler: handler first: first)]]
                    ensure: [target close]] fork
    ]
    "Errors of other kinds, and errors in the handler, travel on."
    run: step on: item kind: kind handler: handler first: first [
        | value |
        value := item.
        (item isKindOf: Outcome) ifTrue: [
            first ifFalse: [^ item].
            item error isNil
                ifTrue: [value := item settle]
                ifFalse: [
                    (handler notNil and: [item error isKindOf: kind]) ifFalse: [^ item].
                    Channel heard: true of: item.
                    ^ [Outcome value: (handler valueAfter: item error)]
                        on: Exception do: [:e | Outcome error: e keepTrace]]].
        ^ [handler isNil
            ifTrue: [step valueAfter: value]
            ifFalse: [[step valueAfter: value] on: kind do: [:e | Outcome value: (handler valueAfter: e)]]]
                on: Exception do: [:e | Outcome error: e keepTrace]
    ]

    "Errors that were sent to someone who never looked. Mentioned at the end."
    Channel class >> heard: aBoolean of: anOutcome [
        Lock critical: [
            aBoolean
                ifTrue: [Unheard remove: anOutcome ifAbsent: [nil]]
                ifFalse: [Unheard add: anOutcome]]
    ]
    Channel class >> reportUnheard [
        Unheard do: [:each |
            Builtins eprint: {'nobody received this error: %s'. each error text}]
    ]
]

"The prompt of the website. Main input holds what was typed. After running it the
 whole image is saved and the VM stops. The next input is compiled into that
 image, which then continues right here, with everything still in place."
Object subclass: Repl [
    Repl class >> loop [
        [true] whileTrue: [
            self run.
            self snapshot == true
                ifTrue: [Delay resume]
                ifFalse: [System exit: 0]]
    ]
    "Answers false after saving, and true when the saved image starts."
    Repl class >> snapshot [
        <primitive: 97>
        Builtins eprint: {'The session could not be saved'}.
        System exit: 3
    ]
    Repl class >> run [
        [ | value |
            value := Main input.
            value isNil ifFalse: [Builtins print: {'=>'. value repr}]]
                on: Exception do: [:e | self report: e]
    ]
    "The error, and which functions it went through."
    Repl class >> report: anError [
        | cause lines |
        Builtins eprint: {'%s'. anError description}.
        cause := anError.
        [(cause := cause cause) isNil] whileFalse: [Builtins eprint: {'caused by %s'. cause description}].
        lines := anError traceLines.
        lines do: [:line |
            line = 'Main class>>input' ifTrue: [^ nil].
            (self ownFrame: line) ifNotNil: [:where | Builtins eprint: {'    in %s'. where}]]
    ]
    "Turns 'Main class>>area:' into 'area' and 'Dog(Animal)>>speak' into 'Dog.speak'.
     Answers nil for library code. The compiler generates ownClasses."
    Repl class >> ownFrame: line [
        | parts owner method |
        (line at: 1) = $[ ifTrue: [^ nil].
        parts := line split: '>>'.
        parts size = 2 ifFalse: [^ nil].
        owner := ((parts at: 1) split: ' ') first.
        method := ((parts at: 2) split: ':') first.
        (self ownClasses includes: ((owner split: '(') last split: ')') first) ifFalse: [^ nil].
        owner = 'Main' ifTrue: [^ method].
        ^ ((owner split: '(') first , '.') , method
    ]
    Repl class >> ownClasses [ ^ #() ]
]

"Other images. The sandbox cannot start them, so ask whoever started this one, see
 tools/host.py: write the request, save this image and stop. When the image starts
 again it is right here, with the answer waiting in a file."
Builtins extend [
    Builtins class >> ask: what about: name with: values [
        | text |
        (self readFile: '/funktalk/host') class == Array ifTrue: [
            ^ ImageError signal: 'only funk, disco and the website can load and save images'].
        text := WriteStream on: (String new: 40).
        text nextPutAll: what; nextPutAll: (String with: Character lf); nextPutAll: name text.
        values do: [:each | text nextPutAll: (String with: Character lf); nextPutAll: each text].
        self store: text contents in: '/funktalk/request' append: false.
        Repl snapshot == true ifFalse: [System exit: 0].
        Delay resume.
        text := self read: '/funktalk/answer'.
        (text at: 1) = $- ifTrue: [^ ImageError signal: (text copyFrom: 2 to: text size)].
        ^ text
    ]
    Builtins class >> load: name [
        | answer |
        answer := self ask: 'load' about: name with: #().
        ^ SavedImage named: name text size: (answer copyFrom: 2 to: answer size) number
    ]
    "Answers true after saving, and false when the saved image is started."
    Builtins class >> save: name [ ^ ((self ask: 'save' about: name with: #()) at: 1) = $+ ]
]
Object subclass: SavedImage [
    | name size |
    SavedImage class >> named: aString size: aNumber [ ^ self basicNew setName: aString size: aNumber ]
    setName: aString size: aNumber [ name := aString. size := aNumber ]
    name [ ^ name ]
    size [ ^ size ]
    text [ ^ 'the image ' , name ]
    kindText [ ^ 'an image' ]
    run [ ^ self run: #() ]
    run: arguments [
        | answer code |
        answer := Builtins ask: 'run' about: name with: arguments.
        code := (answer copyFrom: 2 to: answer size) number.
        code = 0 ifFalse: [^ ImageError signal: name , ' ended with exit code ' , code printString].
        ^ nil
    ]
    open [ ^ self open: #() ]
    open: arguments [ Builtins ask: 'open' about: name with: arguments. ^ nil ]
]
