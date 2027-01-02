"What FunkTalk programs build on: built-in functions, friendlier method names and
 processes with channels. Compiled in whenever a program has a .funk file."

"Kinds of errors. Error is for things that can go wrong in a correct program. Bug
 is for mistakes in the program itself, and is not an Error, so that a plain
 !> { ... } cannot hide one."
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
        result := self writeFile: name text text: (value class == ByteArray ifTrue: [value] ifFalse: [value text]) append: more.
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
        line isNil ifTrue: [^ nil].
        line := line , (String with: Character lf).
        ^ line lineFrom: 1 to: line size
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

    "The first value is the pattern. Between % and its letter may stand - to align to
     the left or 0 to fill up with zeros, a width, and for %f a point and the decimals."
    Builtins class >> format: values [
        | in out used char left zeros width decimals |
        in := ReadStream on: (values at: 1).
        out := WriteStream on: (String new: 40).
        used := 1.
        [in atEnd] whileFalse: [
            char := in next.
            (char ~= $% or: [in atEnd])
                ifTrue: [out nextPut: char]
                ifFalse: [
                    (in peekFor: $%)
                        ifTrue: [out nextPut: $%]
                        ifFalse: [
                            left := in peekFor: $-.
                            zeros := in peekFor: $0.
                            width := self numberFrom: in.
                            decimals := (in peekFor: $.) ifTrue: [(self numberFrom: in) ifNil: [0]] ifFalse: [nil].
                            char := in atEnd ifTrue: [$ ] ifFalse: [in next].
                            used := used + 1.
                            used > values size ifTrue: [
                                self messageFor: char.
                                ^ Bug signal: 'not enough values for the text ' , (values at: 1) repr].
                            self write: (self show: (values at: used) as: char decimals: decimals)
                                on: out width: width left: left zeros: (zeros and: ['dxbf' includes: char])]]].
        used < values size ifTrue: [^ Bug signal: 'too many values for the text ' , (values at: 1) repr].
        ^ out contents
    ]
    Builtins class >> numberFrom: in [
        | number |
        number := nil.
        [in atEnd not and: [in peek isDigit]] whileTrue: [
            number := (number ifNil: [0]) * 10 + in next digitValue].
        ^ number
    ]
    "Each letter is a message, so a class decides itself what it looks like."
    Builtins class >> messageFor: char [
        | index |
        index := 'sdfxbqce' indexOf: char startingAt: 1.
        index = 0 ifTrue: [
            ^ Bug signal: '%' , (String with: char) , ' means nothing here. For a percent sign write %%'].
        ^ #(#text #number #float #hex #binary #repr #class #text) at: index
    ]
    Builtins class >> show: value as: char decimals: decimals [
        | message shown |
        message := self messageFor: char.
        (decimals notNil and: [char ~= $f]) ifTrue: [^ Bug signal: 'only %f takes decimals'].
        (value respondsTo: message) ifFalse: [
            ^ Bug new receiver: value; signal:
                '%' , (String with: char) , ' needs ' , message asString , ', and ' , value kindText , ' has none'].
        shown := value perform: message.
        char = $f ifFalse: [^ shown text].
        (shown isKindOf: Number) ifFalse: [
            ^ Bug new receiver: value; signal: '%f needs a number, not ' , shown repr].
        ^ shown asFloat withDecimals: (decimals ifNil: [6])
    ]
    Builtins class >> write: text on: out width: width left: left zeros: zeros [
        | fill |
        fill := width ifNil: [0] ifNotNil: [width - text _size].
        left ifTrue: [out nextPutAll: text. fill timesRepeat: [out nextPut: $ ]. ^ self].
        zeros ifFalse: [fill timesRepeat: [out nextPut: $ ]. out nextPutAll: text. ^ self].
        (text size > 0 and: [(text at: 1) = $-])
            ifTrue: [out nextPut: $-. fill timesRepeat: [out nextPut: $0]. out nextPutAll: (text copyFrom: 2 to: text size)]
            ifFalse: [fill timesRepeat: [out nextPut: $0]. out nextPutAll: text]
    ]
]

"text is what print shows, and what a class defines to change that. repr is how a
 value looks inside a list."
Object extend [
    Object class >> init [ ^ self new ]
    text [ ^ self printString ]
    repr [ ^ self text ]
    "How messages call this object. Classes of a program keep their name."
    kindText [
        | kinds |
        kinds := {SmallInteger. 'a number'. LargePositiveInteger. 'a number'. LargeNegativeInteger. 'a number'.
            Float. 'a number'. String. 'a text'. Symbol. 'an atom'. OrderedCollection. 'a list'.
            Tuple. 'a tuple'. Map. 'a map'. Range. 'a range'. True. 'true'. False. 'false'.
            Block. 'a block'. FullBlockClosure. 'a block'}.
        1 to: kinds size by: 2 do: [:i | (kinds at: i) == self class ifTrue: [^ kinds at: i + 1]].
        ^ self class name
    ]
    hintFor: selector [ ^ '' ]
    "Each name and its value, as others see it: a getter of your own decides."
    fields [
        | all |
        all := Map new.
        self class fieldNames do: [:each | all at: each put: (self perform: (self class selectorNamed: each))].
        ^ all
    ]
    "For  first |> step : run blocks, take anything else as it is."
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
                ((count = 0 or: [(name at: name size) = $= and: [name size > 1]]) ifTrue: [''] ifFalse: [
                    ' taking ' , count printString , (count = 1 ifTrue: [' value'] ifFalse: [' values'])]) ,
                (self hintFor: aMessage selector asString)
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
    errorNonIntegerIndex [
        (self isKindOf: Collection) ifFalse: [^ self noIndexing].
        ^ Bug new receiver: self; signal: 'an index must be a whole number'
    ]
    at: index put: value [
        <primitive: 61>
        (self isKindOf: Collection) ifFalse: [^ self noIndexing].
        (index isInteger and: [index between: 1 and: self size]) ifFalse: [^ self noItem: index].
        ^ Bug new receiver: self; signal: value repr , ' cannot be stored here'
    ]
    noIndexing [ ^ Bug new receiver: self; signal: self kindText , ' has no []' ]
    noItem: index [
        (self isKindOf: Collection) ifFalse: [^ self noIndexing].
        index isInteger ifFalse: [
            ^ Bug new receiver: self; signal: 'an index must be a whole number, not ' , index repr].
        ^ IndexError new receiver: self; signal:
            'no item ' , index printString , ', the size is ' , self _size printString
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
    hintFor: selector [ ^ (self selectorNamed: selector) isNil ifTrue: [''] ifFalse: [', but its objects do'] ]
    "What an object of this class starts with. The class has no values, only the objects."
    fields [
        | all |
        all := Map new.
        self fieldNames do: [:each | all at: each put: nil].
        ^ all
    ]
    "Those that the compiler gave a setter, so nothing internal. The names are in slot 5 of a class."
    fieldNames [
        | names |
        names := self superclass isNil ifTrue: [OrderedCollection new] ifFalse: [self superclass fieldNames].
        (self instVarAt: 5) do: [:each |
            (self selectorNamed: each , '=') notNil ifTrue: [names add: each]].
        ^ names
    ]
    "The symbol that my objects understand, or nil. asSymbol would make a new one."
    selectorNamed: aString [
        | class |
        class := self.
        [class isNil] whileFalse: [
            class methodDict keysDo: [:each | each asString = aString ifTrue: [^ each]].
            class := class superclass].
        ^ nil
    ]
    text [ ^ self name asString ]
    kindText [ ^ self name asString ]
]
Block extend [
    valueWithArguments: values [
        <primitive: 206>
        | parts |
        (self numArgs > 1 and: [values size = 1 and: [(values at: 1) class == Tuple]]) ifTrue: [
            parts := (values at: 1) items.
            parts size = self numArgs ifTrue: [^ self valueWithArguments: parts].
            ^ Bug new receiver: self; signal: 'this block takes ' , self numArgs printString , ' values, but ' ,
                (values at: 1) text , ' has ' , parts size printString].
        ^ Bug new receiver: self; signal: 'this block takes ' , self numArgs printString ,
            (self numArgs = 1 ifTrue: [' value'] ifFalse: [' values']) , ', not ' , values size printString
    ]
]
UndefinedObject extend [ text [ ^ 'nil' ] kindText [ ^ 'nil' ] ]
Exception extend [
    text [ ^ self messageText ]
    "For reports: the kind, then whatever text its class defines."
    description [
        | kind text |
        kind := self class name asString.
        ^ [text := self text.
            text = kind ifTrue: [kind] ifFalse: [kind , ': ' , text]]
                on: Exception do: [:e | kind , ', and its text failed: ' , e messageText]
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
    binary [
        | text |
        self < 0 ifTrue: [^ '-' , self negated binary].
        text := self printStringBase: 2.        "such as 2r101"
        ^ text copyFrom: 3 to: text size
    ]
    "As text, in any base from 2 to 36: 255.base(16)"
    base: base [
        | text |
        Integer checkBase: base.
        self < 0 ifTrue: [^ '-' , (self negated base: base)].
        text := self printStringBase: base.     "such as 16rFF"
        ^ text copyFrom: (text indexOf: $r startingAt: 1) + 1 to: text size
    ]
    Integer class >> checkBase: base [
        (base isInteger and: [base between: 2 and: 36]) ifFalse: [
            ^ Bug signal: 'a base goes from 2 to 36, not ' , base repr]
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
    << count [
        (self >= 0 and: [count isSmallInteger and: [count >= 0 and: [count <= 24 and: [self <= (16r3FFFFFFF bitShift: count negated)]]]])
            ifFalse: [^ super << count].
        ^ self bitShift: count
    ]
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
    number [ ^ self ]
    float [ ^ self asFloat ]
    times: aBlock [ 1 to: self do: [:i | aBlock numArgs = 0 ifTrue: [aBlock value] ifFalse: [aBlock value: i]]. ^ nil ]
]
Float extend [
    "The shortest text that means exactly this number, so 0.1 is 0.1, but 0.1 + 0.2 is not 0.3."
    text [ <primitive: 'primitiveFloatText' module: 'TextPlugin'> ^ self printString ]
    "Exact, so 1.45 becomes 1.4: it is a little less than its name says. A value in the
     middle goes to the even neighbor, as in C."
    withDecimals: count [
        | whole scale digits rest |
        (self - self) = 0.0 ifFalse: [^ self text].             "inf and nan"
        self < 0.0 ifTrue: [^ '-' , (self negated withDecimals: count)].
        whole := self.
        scale := 1.
        [whole = whole truncated asFloat] whileFalse: [whole := whole * 2.0. scale := scale * 2].
        digits := whole truncated * (10 raisedToInteger: count).
        rest := digits \\ scale * 2.
        digits := digits // scale.
        (rest > scale or: [rest = scale and: [digits \\ 2 = 1]]) ifTrue: [digits := digits + 1].
        digits := digits printString.
        count = 0 ifTrue: [^ digits].
        [digits size <= count] whileTrue: [digits := '0' , digits].
        ^ (digits copyFrom: 1 to: digits size - count) , '.' , (digits copyFrom: digits size - count + 1 to: digits size)
    ]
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
"a..b, a.., ..b, each with :step or without. What is left out is nil. It only knows its
ends: each loop counts for itself. Anything that has + and <= can be an end. Its class
says where ..b starts with a method first, and what the usual step is with step."
Collection subclass: Range [
    | start end step |
    Range class >> start: a end: b step: c [ ^ self new start: a end: b step: c; yourself ]
    Range class >> init: a _: b _: c [ ^ self start: a end: b step: c ]
    start: a end: b step: c [
        c = 0 ifTrue: [^ Bug signal: 'the step of a range cannot be 0'].
        start := a. end := b. step := c
    ]
    start [ ^ start ]
    end [ ^ end ]
    step [ ^ step ]
    from [
        start isNil ifFalse: [^ start].
        (end isNil or: [end isKindOf: Number]) ifTrue: [^ 1].
        (end respondsTo: #first) ifTrue: [^ end first].
        ^ Bug new receiver: self; signal: 'where does ' , self text , ' start? ' , end kindText , ' has no method first'
    ]
    by: item [
        step isNil ifFalse: [^ step].
        (item isKindOf: Number) ifTrue: [^ 1].
        (item respondsTo: #step) ifTrue: [^ item step].
        ^ Bug new receiver: self; signal: self text , ' needs a step, a..b:step, or ' , item kindText , ' a method step'
    ]
    isDown [ ^ (step isKindOf: Number) and: [step < 0] ]
    is: item inside: down [ ^ end isNil or: [down ifTrue: [end <= item] ifFalse: [item <= end]] ]
    for: aBlock [
        | first item by down count |
        first := item := self from.
        by := self by: item.
        down := self isDown.
        ((by isKindOf: Float) and: [item isKindOf: Number]) ifTrue: [       "adding again and again would drift"
            count := 0.
            [self is: item inside: down] whileTrue: [
                aBlock value: item.
                count := count + 1.
                item := first + (count * by)].
            ^ nil].
        [self is: item inside: down] whileTrue: [
            aBlock value: item.
            item := item + by].
        ^ nil
    ]
    do: aBlock [
        end isNil ifTrue: [
            ^ Bug new receiver: self; signal: self text , ' never ends. Loop with for, or use take(n)'].
        ^ self for: aBlock
    ]
    take: count [
        | list |
        list := OrderedCollection new.
        count < 1 ifTrue: [^ list].
        self for: [:each |
            list add: each.
            list size >= count ifTrue: [^ list]].
        ^ list
    ]
    size [
        | count |
        count := 0.
        self do: [:each | count := count + 1].
        ^ count
    ]
    at: index [
        | list |
        (index isInteger and: [index >= 1]) ifFalse: [^ self noItem: index].
        list := self take: index.
        list size < index ifTrue: [^ self noItem: index].
        ^ list at: index
    ]
    "Stops when it is past the thing, so this also works on a range without an end."
    contains: thing [
        | down |
        down := self isDown.
        ((self from isKindOf: Number) and: [(thing isKindOf: Number) not]) ifTrue: [^ false].
        (self is: thing inside: down) ifFalse: [^ false].
        ((self from isInteger and: [thing isInteger]) and: [(self by: thing) isInteger]) ifTrue: [
            (down ifTrue: [thing <= self from] ifFalse: [self from <= thing]) ifFalse: [^ false].
            ^ (thing - self from) \\ (self by: thing) = 0].
        self for: [:each |
            (down ifTrue: [each <= thing] ifFalse: [thing <= each]) ifTrue: [
                ^ down ifTrue: [thing <= each] ifFalse: [each <= thing]]].
        ^ false
    ]
    reversed [ ^ self asList reversed ]
    = other [
        ^ other class == Range and: [start = other start and: [end = other end and: [step = other step]]]
    ]
    hash [ ^ start mapHash * 3 bitXor: end mapHash ]
    text [
        ^ (start isNil ifTrue: [''] ifFalse: [start repr]) , '..' , (end isNil ifTrue: [''] ifFalse: [end repr]) ,
            (step isNil ifTrue: [''] ifFalse: [':' , step repr])
    ]
    "list[2..4]. Here an open end is the end of the list."
    partOf: aCollection [
        | whole list down |
        down := self isDown.
        whole := Range
            start: (start isNil ifTrue: [down ifTrue: [aCollection _size] ifFalse: [1]] ifFalse: [start])
            end: (end isNil ifTrue: [down ifTrue: [1] ifFalse: [aCollection _size]] ifFalse: [end])
            step: step.
        (aCollection isKindOf: String) ifFalse: [^ whole map: [:each | aCollection _at: each]].
        (whole start isInteger and: [whole end isInteger and: [step isNil or: [step = 1]]]) ifTrue: [
            whole end < whole start ifTrue: [^ ''].
            whole start < 1 ifTrue: [^ aCollection noItem: whole start].
            whole end > aCollection _size ifTrue: [^ aCollection noItem: whole end].
            ^ aCollection letters: whole start to: whole end].
        list := aCollection asList.
        ^ (whole map: [:each | list at: each]) join: ''
    ]
]
Collection extend [
    has: thing [ ^ self contains: thing ]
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
        (index isInteger and: [index >= 1 and: [index <= self size]]) ifFalse: [
            ^ index class == Range ifTrue: [index partOf: self] ifFalse: [self noItem: index]].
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
"(a, b), (a, b, c) and so on. They never change. A block with several parameters takes one apart."
SequenceableCollection subclass: Tuple [
    | items |
    Tuple class >> of: anArray [ ^ self basicNew setItems: anArray ]
    setItems: anArray [ items := anArray ]
    items [ ^ items ]
    parts: count [ ^ count = items size ifTrue: [items] ifFalse: [self notParts: count] ]
    size [ ^ items size ]
    at: index [
        index class == Range ifTrue: [^ index partOf: self].
        (index isInteger and: [index >= 1 and: [index <= items size]]) ifFalse: [^ self noItem: index].
        ^ items at: index
    ]
    at: index put: value [ ^ Bug new receiver: self; signal: 'a tuple cannot be changed, but you can make a new one' ]
    do: aBlock [ items do: aBlock ]
    first [ ^ items at: 1 ]
    second [ ^ items at: 2 ]
    last [ ^ items at: items size ]
    = other [
        (other class == Tuple and: [other size = items size]) ifFalse: [^ false].
        1 to: items size do: [:i | (items at: i) = (other at: i) ifFalse: [^ false]].
        ^ true
    ]
    hash [
        | hash |
        hash := items size.
        items do: [:each | hash := (hash * 31 bitXor: each mapHash) bitAnd: 16rFFFFFF].
        ^ hash
    ]
    copy [ ^ self ]
    text [ ^ '(' , (((items collect: [:each | each repr]) asList) join: ', ') , ')' ]
    "In a map: the first value is the key. With more than two, the rest is a tuple too."
    rest [ ^ items size = 2 ifTrue: [items at: 2] ifFalse: [Tuple of: (items copyFrom: 2 to: items size)] ]
]
Object extend [
    "(a, b) = value"
    parts: count [ ^ self notParts: count ]
    notParts: count [
        ^ Bug new receiver: self; signal: 'there are ' , count printString , ' names, but ' , self repr ,
            (((self isKindOf: OrderedCollection) or: [self class == Tuple]) ifTrue: [' has ' , self size printString] ifFalse: [' is no tuple or list'])
    ]
    "Each item as a loop sees it: the letters of a text, the tuples of a map."
    _do: aBlock [ ^ self for: aBlock ]
]
Collection extend [
    _do: aBlock [ self do: aBlock ]
    "From tuples: (key, value). If a key comes twice, the last one stays."
    toMap [
        | map |
        map := Map new.
        self do: [:each | map addTuple: each].
        ^ map
    ]
]
OrderedCollection extend [
    parts: count [ ^ count = self size ifTrue: [self] ifFalse: [self notParts: count] ]
]
Builtins extend [
    "[a in list, b in other | ...]. Side by side, up to the end of the shortest."
    Builtins class >> from: sources do: aBlock into: answer [
        | lists count |
        sources size = 1 ifTrue: [^ (sources at: 1) _do: [:each | answer value: (aBlock value: each)]].
        count := nil.
        sources do: [:each |
            (each class == Range and: [each end isNil]) ifFalse: [
                count := count isNil ifTrue: [each _size] ifFalse: [count min: each _size]]].
        count isNil ifTrue: [^ Bug signal: 'one of these needs an end: ' , sources asList text].
        lists := sources collect: [:each | each class == Range ifTrue: [each take: count] ifFalse: [each asList]].
        1 to: count do: [:i |
            answer value: (aBlock valueWithArguments: (lists collect: [:each | each at: i]))]
    ]
    Builtins class >> listFrom: sources do: aBlock [
        | list |
        list := OrderedCollection new.
        self from: sources do: aBlock into: [:each | list add: each].
        ^ list
    ]
]
Dictionary extend [
    has: key [ ^ self includesKey: key ]
    pairsDo: aBlock [ self associationsDo: [:each | aBlock value: each key value: each value] ]
    "With another map or a tuple. Both stay as they are."
    + other [
        | new |
        new := Map new.
        self pairsDo: [:key :value | new at: key put: value].
        other class == Tuple ifTrue: [new addTuple: other. ^ new].
        (other isKindOf: Dictionary) ifFalse: [
            ^ Bug new receiver: self; signal: 'a map takes + with a map or a tuple, not with ' , other repr].
        other pairsDo: [:key :value | new at: key put: value].
        ^ new
    ]
]
Dictionary extend [
    "Loops get (key, value), so a block with two parameters gets both."
    for: aBlock [
        aBlock numArgs = 2
            ifTrue: [self pairsDo: aBlock]
            ifFalse: [self pairsDo: [:key :value | aBlock value: (Tuple of: {key. value})]].
        ^ nil
    ]
    _do: aBlock [ self for: aBlock ]
    asList [
        | list |
        list := OrderedCollection new: (self size max: 4).
        self for: [:each | list add: each].
        ^ list
    ]
    map: aBlock [ ^ self asList map: aBlock ]
    filter: aBlock [ ^ self asList filter: aBlock ]
    reduce: start _: aBlock [ ^ self asList reduce: start _: aBlock ]
    any: aBlock [ ^ self asList any: aBlock ]
    all: aBlock [ ^ self asList all: aBlock ]
    toMap [ ^ self copy ]
    remove: key [ ^ self removeKey: key ifAbsent: [KeyError new receiver: self; signal: 'no key ' , key repr] ]
    addTuple: thing [
        (thing class == Tuple) ifFalse: [
            ^ Bug new receiver: self; signal: 'a map is made from tuples such as (key, value), not from ' , thing repr].
        ^ self at: thing first put: thing rest
    ]
    values [
        | list |
        list := OrderedCollection new.
        self pairsDo: [:key :value | list add: value].
        ^ list
    ]
    at: key [ ^ self at: key ifAbsent: [KeyError new receiver: self; signal: 'no key ' , key repr] ]
    text [
        | out first |
        self isEmpty ifTrue: [^ '[:]'].
        out := WriteStream on: (String new: 40).
        out nextPutAll: '['.
        first := true.
        self pairsDo: [:key :value |
            first ifFalse: [out nextPutAll: ', '].
            first := false.
            out nextPutAll: key repr; nextPutAll: ': '; nextPutAll: value repr].
        out nextPutAll: ']'.
        ^ out contents
    ]
]

"Smalltalk's own code in this image works with the bytes of a text. Programs in FunkTalk see
letters: the compiler turns their  size at first last  into these messages, which start
with _ . For everything but texts they are the same."
Object extend [
    "Where a key goes in a map. The hash of a text in this image is the same for many of them,
     but it cannot change, since the table of all atoms was made with it."
    mapHash [ ^ self hash ]
    _size [ ^ self size ]
    _at: index [ ^ self at: index ]
    _at: index put: value [ ^ self at: index put: value ]
    _first [ ^ self first ]
    _last [ ^ self last ]
]
OrderedCollection extend [
    _at: index [
        (index isInteger and: [index >= 1 and: [index <= self size]]) ifFalse: [^ self at: index].
        ^ array at: firstIndex + index - 1
    ]
]
"The primitives are in vm/text.c. Those that make a text answer nil when they cannot."
String extend [
    mapHash [ <primitive: 'primitiveHash' module: 'TextPlugin'> ^ self hash ]
    _size [ <primitive: 'primitiveSize' module: 'TextPlugin'> ^ self size ]
    from: a to: b [ <primitive: 'primitiveFrom:to:' module: 'TextPlugin'> ^ nil ]
    letterAt: byte [ <primitive: 'primitiveLetterAt:' module: 'TextPlugin'> ^ nil ]
    upper: aBoolean [ <primitive: 'primitiveCase:' module: 'TextPlugin'> ^ nil ]
    asBytes [ <primitive: 'primitiveBytes' module: 'TextPlugin'> ^ nil ]
    bytesOrder: other [ <primitive: 'primitiveOrder:' module: 'TextPlugin'> ^ self compare: self with: other collated: AsciiOrder ]
    find: part from: byte [ <primitive: 'primitiveFind:from:' module: 'TextPlugin'> ^ 0 ]
    are: kind [ <primitive: 'primitiveIs:' module: 'TextPlugin'> ^ false ]
    codeAt: byte [ <primitive: 'primitiveCodeAt:' module: 'TextPlugin'> ^ nil ]
    "Unicode numbers. What looks like one letter may be several of them, so codes has them all."
    code [ ^ (self codeAt: 1) ifNil: [Bug new receiver: self; signal: self repr , ' does not start with a letter'] ]
    codes [
        | list byte code |
        list := OrderedCollection new: (self size max: 4).
        byte := 1.
        [byte <= self size] whileTrue: [
            code := self codeAt: byte.
            code isNil ifTrue: [^ Error new receiver: self; signal: 'these bytes are not a text in UTF-8'].
            list add: code.
            byte := byte + (code < 128 ifTrue: [1] ifFalse: [code < 2048 ifTrue: [2] ifFalse: [code < 65536 ifTrue: [3] ifFalse: [4]]])].
        ^ list
    ]

    _at: index [
        | letter |
        index class == Range ifTrue: [^ index partOf: self].
        (index isInteger and: [index >= 1]) ifFalse: [^ self noItem: index].
        letter := self from: index to: index.
        letter isNil ifFalse: [^ letter].
        index > self _size ifTrue: [^ self noItem: index].
        ^ Builtins room: [self from: index to: index]
    ]
    _at: index put: value [
        ^ Bug new receiver: self; signal: 'a text cannot be changed, but + makes a new one'
    ]
    _first [ ^ self _at: 1 ]
    _last [ ^ self _at: (self _size max: 1) ]
    letters: from to: to [ ^ Builtins room: [self from: from to: to] ]
    _do: aBlock [ self lettersDo: aBlock ]
    lettersDo: aBlock [
        | byte size letter |
        byte := 1.
        size := self size.
        [byte <= size] whileTrue: [
            letter := Builtins room: [self letterAt: byte].
            byte := byte + letter size.
            aBlock value: letter]
    ]
    letters [ ^ self asList ]
    asList [
        | list |
        list := OrderedCollection new: (self size max: 4).
        self lettersDo: [:each | list add: each].
        ^ list
    ]
    for: aBlock [ self lettersDo: aBlock. ^ nil ]
    map: aBlock [ ^ self asList map: aBlock ]
    filter: aBlock [ ^ self asList filter: aBlock ]
    reduce: start _: aBlock [ ^ self asList reduce: start _: aBlock ]
    any: aBlock [ ^ self asList any: aBlock ]
    all: aBlock [ ^ self asList all: aBlock ]
    sorted [ ^ self asList sorted ]
    join: separator [ ^ self asList join: separator ]
    reversed [ ^ self asList reversed join: '' ]
    contains: part [
        (part isKindOf: String) ifFalse: [^ false].
        ^ part isEmpty or: [(self find: part from: 1) > 0]
    ]
    upper [ ^ Builtins room: [self upper: true] ]
    lower [ ^ Builtins room: [self upper: false] ]
    isLetter [ ^ self are: 1 ]
    isDigit [ ^ self are: 2 ]
    isSpace [ ^ self are: 3 ]
    bytes [ ^ Builtins room: [self asBytes] ]
    "At each of these letters. Several in a row count as one."
    split: separators [
        | list part all |
        separators size = separators _size ifTrue: [^ (self findTokens: separators) asList].
        list := OrderedCollection new.
        all := separators asList.
        part := WriteStream on: (String new: 20).
        self lettersDo: [:each |
            (all contains: each)
                ifFalse: [part nextPutAll: each]
                ifTrue: [
                    part contents isEmpty ifFalse: [list add: part contents].
                    part := WriteStream on: (String new: 20)]].
        part contents isEmpty ifFalse: [list add: part contents].
        ^ list
    ]
]
ByteArray extend [
    asText [ <primitive: 'primitiveFromBytes' module: 'TextPlugin'> ^ nil ]
    decode [ ^ self asText ifNil: [Error new receiver: self; signal: 'these bytes are not a text in UTF-8'] ]
    kindText [ ^ 'bytes' ]
]
OrderedCollection extend [
    "From a list of numbers."
    decode [ ^ self toBytes decode ]
    toBytes [
        | bytes |
        bytes := ByteArray new: self size.
        1 to: self size do: [:i | | each |
            each := self at: i.
            (each isInteger and: [each >= 0 and: [each <= 255]]) ifFalse: [
                ^ Bug new receiver: self; signal: 'a byte is a number from 0 to 255, not ' , each repr].
            bytes at: i put: each].
        ^ bytes
    ]
]
Integer extend [
    fromCode [ <primitive: 'primitiveFromCode' module: 'TextPlugin'> ^ nil ]
    letter [ ^ self fromCode ifNil: [Bug new receiver: self; signal: self text , ' is not the code of a letter'] ]
]
Builtins extend [
    "aBlock answers nil when memory is short. Collecting garbage may help."
    Builtins class >> room: aBlock [
        ^ aBlock value ifNil: [
            System garbageCollect.
            aBlock value ifNil: [Error signal: 'not enough memory']]
    ]
]
String extend [
    text [ ^ self ]
    repr [ ^ '"' , self , '"' ]
    + other [ ^ self , other text ]
    comparableWith: aString [ ^ self ]
    float [ ^ self number float ]
    < other [ ^ (self order: other) = 1 ]
    > other [ ^ (self order: other) = 3 ]
    <= other [ ^ (self order: other) <= 2 ]
    >= other [ ^ (self order: other) >= 2 ]
    order: other [ ^ self bytesOrder: (other comparableWith: self) ]

    primNumber [ <primitive: 'primitiveNumber' module: 'TextPlugin'> ^ nil ]
    "Like -12, 3.5 or 1.5e-3. Spaces around it are fine. The primitive leaves long whole numbers to us."
    number [
        | value first last digit |
        value := self primNumber.
        value isNil ifFalse: [^ value].
        first := 1.
        last := self size.
        [first <= last and: [(self at: first) = Character space]] whileTrue: [first := first + 1].
        [last >= first and: [(self at: last) = Character space]] whileTrue: [last := last - 1].
        (first <= last and: [(self at: first) = $-]) ifTrue: [first := first + 1].
        first > last ifTrue: [^ self notNumber].
        value := 0.
        first to: last do: [:i |
            digit := (self at: i) asInteger - 48.
            (digit >= 0 and: [digit <= 9]) ifFalse: [^ self notNumber].
            value := value * 10 + digit].
        ^ (first > 1 and: [(self at: first - 1) = $-]) ifTrue: [value negated] ifFalse: [value]
    ]
    "A whole number in another base: 'ff' number: 16"
    number: base [
        | value digits negative digit |
        Integer checkBase: base.
        negative := self size > 1 and: [(self at: 1) = $-].
        digits := (negative ifTrue: [self copyFrom: 2 to: self size] ifFalse: [self]) upper.
        digits isEmpty ifTrue: [^ self notNumber].
        value := 0.
        1 to: digits size do: [:i |
            digit := ('0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ' indexOf: (digits at: i) startingAt: 1) - 1.
            (digit >= 0 and: [digit < base]) ifFalse: [
                ^ NumberError new receiver: self; signal: self repr , ' is not a number in base ' , base text].
            value := value * base + digit].
        ^ negative ifTrue: [value negated] ifFalse: [value]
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
            list add: (self lineFrom: start to: end).
            start := end + 1].
        ^ list
    ]
    "The line that ends with the line feed at end. Windows has a carriage return before it."
    lineFrom: start to: end [
        ^ self copyFrom: start to:
            ((end > start and: [end <= self size and: [(self at: end - 1) = Character cr]]) ifTrue: [end - 2] ifFalse: [end - 1])
    ]
]
"In FunkTalk these are atoms, written @red. The same name is always the same object."
Symbol extend [
    text [ ^ self asString ]
    repr [ ^ '@' , (self isPlain ifTrue: [self asString] ifFalse: [self asString repr]) ]
    atom [ ^ self ]
    + other [ ^ self asString + other ]
    isPlain [
        (self size > 0 and: [(self at: 1) isLetter or: [(self at: 1) = $_]]) ifFalse: [^ false].
        self do: [:each | (each isLetter or: [each isDigit or: [each = $_]]) ifFalse: [^ false]].
        ^ true
    ]
]
String extend [
    "An atom is not a text, whichever comes first."
    = other [
        self == other ifTrue: [^ true].
        (other isKindOf: String) ifFalse: [^ false].
        (self class == Symbol) == (other class == Symbol) ifFalse: [^ false].
        ^ self size = other size and: [(self bytesOrder: other) = 2]
    ]
    "The atom with this name, the one that is there already if there is one."
    atom [
        Symbol allInstances do: [:each | (each size = self size and: [each asString = self]) ifTrue: [^ each]].
        ^ self asSymbol
    ]
]
Behavior extend [ allInstances [ <primitive: 177> ^ Bug signal: 'not enough memory to look through it' ] ]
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
"What a class keeps for  count: { 0 }  when it has a setter that assigns Self.count."
Object subclass: StoredValue [
    | known value |
    get: aBlock [ known isNil ifTrue: [self set: aBlock value]. ^ value ]
    set: anObject [ known := true. value := anObject. ^ value ]
]

"Keys and values are in two arrays side by side, in the order they came. slots is a table of
small numbers that says where: its place comes from the hash of the key, and it holds the
place in keys, nil for nothing yet. So a map has no object for each entry, a loop goes straight
through two arrays, and a key that is not there is soon known. After a remove, Map class
stands in for the key until the arrays are made anew. It is no key anybody could have."
Dictionary subclass: Map [
    | slots keys values used limit |
    Map class >> new [ ^ self basicNew room: 4 ]
    Map class >> new: count [ ^ self basicNew room: count ]
    "Has room for so many keys and takes no more."
    Map class >> fixed: count [
        (count isInteger and: [count >= 0]) ifFalse: [^ Bug signal: 'Map.fixed takes a number of keys, not ' , count repr].
        ^ (self new: (count max: 1)) limit: count
    ]
    limit: count [ limit := count ]
    limit [ ^ limit ]
    Map class >> of: items [
        | new |
        new := self new: items size // 2.
        1 to: items size by: 2 do: [:i | new at: (items at: i) put: (items at: i + 1)].
        ^ new
    ]
    "Empty arrays for so many keys. At least half of slots stays free, that keeps it fast."
    room: count [
        | size |
        size := 8.
        [size < (count * 2)] whileTrue: [size := size * 2].
        slots := Array new: size.
        keys := Array new: size // 2.
        values := Array new: size // 2.
        tally := used := 0
    ]
    "Where in slots the key is, or the free place where it would go"
    slotOf: key [
        | mask slot place found |
        mask := slots size - 1.
        slot := self firstSlotOf: key.
        [(place := slots at: slot + 1) == nil or: [(found := keys at: place) == key or: [found = key]]] whileFalse: [
            slot := slot + 1 bitAnd: mask].
        ^ slot + 1
    ]
    "Numbers in a row, or 256 apart, should not end up in the same corner."
    firstSlotOf: key [
        | hash |
        hash := key class == SmallInteger ifTrue: [key] ifFalse: [key mapHash].
        ^ ((hash + (hash bitShift: -11) bitAnd: 16r1FFFFF) * 421 bitShift: -6) bitAnd: slots size - 1
    ]
    "For a new key: the first place that is free, or whose key was removed"
    freeSlotOf: key [
        | mask slot place |
        mask := slots size - 1.
        slot := self firstSlotOf: key.
        [(place := slots at: slot + 1) == nil or: [(keys at: place) == Map class]] whileFalse: [slot := slot + 1 bitAnd: mask].
        ^ slot + 1
    ]
    size [ ^ tally ]
    isEmpty [ ^ tally = 0 ]
    includesKey: key [ ^ (slots at: (self slotOf: key)) notNil ]
    at: key [
        | place |
        place := slots at: (self slotOf: key).
        place == nil ifTrue: [^ KeyError new receiver: self; signal: 'no key ' , key repr].
        ^ values at: place
    ]
    at: key ifAbsent: aBlock [
        | place |
        place := slots at: (self slotOf: key).
        ^ place == nil ifTrue: [aBlock value] ifFalse: [values at: place]
    ]
    at: key put: value [
        | slot place |
        slot := self slotOf: key.
        place := slots at: slot.
        place == nil ifFalse: [^ values at: place put: value].
        (limit notNil and: [tally >= limit]) ifTrue: [
            ^ Error new receiver: self; signal: 'no room for the key ' , key repr , ', this map holds ' , limit printString].
        used = keys size ifTrue: [self rebuild].
        slot := self freeSlotOf: key.
        used := used + 1.
        tally := tally + 1.
        keys at: used put: key.
        slots at: slot put: used.
        ^ values at: used put: value
    ]
    "Leaves out what was removed, and makes room for as many again."
    rebuild [
        | oldKeys oldValues count |
        oldKeys := keys.
        oldValues := values.
        count := used.
        self room: tally * 2.
        1 to: count do: [:i | | key |
            key := oldKeys at: i.
            key == Map class ifFalse: [
                used := used + 1.
                keys at: used put: key.
                values at: used put: (oldValues at: i).
                slots at: (self freeSlotOf: key) put: used]].
        tally := used
    ]
    removeKey: key ifAbsent: aBlock [
        | place value |
        place := slots at: (self slotOf: key).
        place == nil ifTrue: [^ aBlock value].
        value := values at: place.
        keys at: place put: Map class.
        values at: place put: nil.
        tally := tally - 1.
        "Many holes make loops slow, for example when the oldest key goes again and again."
        (used > 8 and: [tally * 2 < used]) ifTrue: [self rebuild].
        ^ value
    ]
    removeOldest [ self removeKey: self oldest ifAbsent: [nil] ]
    oldest [ 1 to: used do: [:i | (keys at: i) == Map class ifFalse: [^ keys at: i]]. ^ nil ]
    "What is added during the loop does not come up in it."
    pairsDo: aBlock [
        | theKeys theValues |
        theKeys := keys.
        theValues := values.
        1 to: used do: [:i | | key |
            key := theKeys at: i.
            key == Map class ifFalse: [aBlock value: key value: (theValues at: i)]]
    ]
    associationsDo: aBlock [ self pairsDo: [:key :value | aBlock value: key -> value] ]
    keysDo: aBlock [ self pairsDo: [:key :value | aBlock value: key] ]
    do: aBlock [ self pairsDo: [:key :value | aBlock value: value] ]
    keys [
        | list |
        list := OrderedCollection new: (tally max: 4).
        self pairsDo: [:key :value | list add: key].
        ^ list
    ]
    = other [
        other class == Map ifFalse: [^ false].
        other size = tally ifFalse: [^ false].
        self pairsDo: [:key :value |
            (other includesKey: key) ifFalse: [^ false].
            value = (other at: key) ifFalse: [^ false]].
        ^ true
    ]
    hash [ ^ tally ]
    copy [
        | new |
        new := Map new: tally.
        new limit: limit.
        self pairsDo: [:key :value | new at: key put: value].
        ^ new
    ]
]

"What block.remember() answers. It is called like the block, but calculates each answer
 only once. The key is what it was called with, a tuple if that are several values."
Object subclass: Remembering [
    | block known limit |
    Remembering class >> block: aBlock limit: count [ ^ self basicNew setBlock: aBlock limit: count ]
    setBlock: aBlock limit: count [ block := aBlock. known := Map new. limit := count ]
    numArgs [ ^ block numArgs ]
    value [ ^ self valueWithArguments: #() ]
    value: a [ ^ self valueWithArguments: {a} ]
    value: a value: b [ ^ self valueWithArguments: {a. b} ]
    valueWithArguments: values [
        | key answer |
        (values size = 1 and: [block numArgs > 1 and: [(values at: 1) class == Tuple]]) ifTrue: [
            ^ self valueWithArguments: (values at: 1) items].
        "A list may change later, so the key is a copy."
        key := values collect: [:each | (each isKindOf: OrderedCollection) ifTrue: [each asList] ifFalse: [each]].
        key := key size = 1 ifTrue: [key at: 1] ifFalse: [Tuple of: key].
        (known includesKey: key) ifTrue: [^ known at: key].
        answer := block valueWithArguments: values.
        (limit notNil and: [known size >= limit and: [(known includesKey: key) not]]) ifTrue: [known removeOldest].
        ^ known at: key put: answer
    ]
    attempt [ ^ self numArgs = 0 ifTrue: [self value] ifFalse: [self] ]
    valueAfter: value [ ^ self numArgs = 0 ifTrue: [self value] ifFalse: [self value: value] ]
    at: key [ ^ known at: key ]
    has: key [ ^ known includesKey: key ]
    size [ ^ known size ]
    "The answers so far, as a map of its own."
    known [ ^ known copy ]
    forget [ known := Map new. ^ nil ]
    text [ ^ 'a block that remembers' ]
    kindText [ ^ self text ]
]
Block extend [
    remember [ ^ Remembering block: self limit: nil ]
    "Keeps the newest answers only."
    remember: count [
        (count isInteger and: [count >= 1]) ifFalse: [^ Bug new receiver: self; signal: 'remember takes a number of answers, not ' , count repr].
        ^ Remembering block: self limit: count
    ]
]

"class Foo is Open: its objects can get more fields while the program runs."
Object subclass: Open [
    | added |
    fields [
        | all |
        all := super fields.
        added isNil ifFalse: [added pairsDo: [:key :value | all at: key put: value]].
        ^ all
    ]
    addField: name _: value [
        | setter |
        (name isKindOf: String) ifFalse: [^ Bug new receiver: self; signal: 'the name of a field is a text, not ' , name repr].
        (added notNil and: [added includesKey: name]) ifTrue: [^ added at: name put: value].
        setter := self class selectorNamed: name , '='.
        setter notNil ifTrue: [^ self perform: setter with: value].
        (self class selectorNamed: name) notNil ifTrue: [
            ^ Bug new receiver: self; signal: self kindText , ' has a method ' , name , ' already'].
        added isNil ifTrue: [added := Map new].
        ^ added at: name copy put: value
    ]
    getField: name [
        (added notNil and: [added includesKey: name]) ifTrue: [^ added at: name].
        ((name isKindOf: String) and: [(self class selectorNamed: name , '=') notNil]) ifTrue: [
            ^ self perform: (self class selectorNamed: name)].
        ^ KeyError new receiver: self; signal: 'no field ' , name repr
    ]
    removeField: name [
        (added notNil and: [added includesKey: name]) ifFalse: [^ KeyError new receiver: self; signal: 'no field ' , name repr].
        ^ added removeKey: name
    ]
    "foo.color and foo.color = 1, when the class has no such field."
    doesNotUnderstand: aMessage [
        | name count |
        name := aMessage selector asString.
        count := aMessage arguments size.
        (count = 0 and: [added notNil and: [added includesKey: name]]) ifTrue: [^ added at: name].
        (count = 1 and: [(name at: name size) = $=]) ifTrue: [
            ^ self addField: (name copyFrom: 1 to: name size - 1) _: (aMessage arguments at: 1)].
        ^ super doesNotUnderstand: aMessage
    ]
]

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
        ^ Bug new receiver: self; signal: 'a process is no condition. To do something with its values write |>'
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

    "start |> step |> step !> kind { handler }"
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
        Channel startUp.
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
            (line beginsWith: 'in ') ifTrue: [Builtins eprint: {'    %s'. line}]]
    ]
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
