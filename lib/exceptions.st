"Exceptions: on:do:, ensure:, signal, return:, retry, pass, resume:.

Each process keeps a chain of active handlers. Handler blocks run on top of the
frame that signalled, so they can still resume it. Leaving is an ordinary
non-local return, and the VM reports the ensure: blocks it passes on the way."

Object subclass: ExceptionHandler [
    | exceptionClass action next returnBlock retryBlock |

    ExceptionHandler class >> for: aClass action: aBlock next: aHandler [
        ^ self basicNew setClass: aClass action: aBlock next: aHandler
    ]
    setClass: aClass action: aBlock next: aHandler [
        exceptionClass := aClass.
        action := aBlock.
        next := aHandler
    ]
    next [ ^ next ]
    returnBlock [ ^ returnBlock ]
    returnBlock: aBlock [ returnBlock := aBlock ]
    retryBlock [ ^ retryBlock ]
    retryBlock: aBlock [ retryBlock := aBlock ]
    handles: anException [ ^ anException isKindOf: exceptionClass ]

    "Run the action with only the outer handlers active, then leave on:do:."
    handle: anException [
        | value |
        anException handler: self.
        Processor activeProcess errorHandler: (HandlerRunning on: anException next: next).
        value := action numArgs = 0
            ifTrue: [action value]
            ifFalse: [action value: anException].
        returnBlock value: value
    ]
]

"Stands in the chain while a handler runs, so that an error raised meanwhile
 knows what it was caused by."
Object subclass: HandlerRunning [
    | exception next |
    HandlerRunning class >> on: anException next: aHandler [ ^ self basicNew setException: anException next: aHandler ]
    setException: anException next: aHandler [ exception := anException. next := aHandler ]
    next [ ^ next ]
    exception [ ^ exception ]
    handles: anException [ ^ false ]
]
ExceptionHandler extend [ exception [ ^ nil ] ]

Block extend [
    on: aClass do: action [
        | process handler result |
        process := Processor activeProcess.
        handler := ExceptionHandler for: aClass action: action next: process errorHandler.
        handler returnBlock: [:value | ^ value].
        [(result := self tryWith: handler in: process) == handler] whileTrue: [].
        ^ result
    ]

    "Answer the handler itself to ask for another try."
    tryWith: handler in: process [
        | saved |
        saved := process errorHandler.
        handler retryBlock: [^ handler].
        process errorHandler: handler.
        ^ self ensure: [process errorHandler: saved]
    ]

    "The primitives always fail, they only mark the frame for the VM. Unwinding
     relies on the order of the variables: aBlock, result, done."
    ensure: aBlock [
        | result done |
        <primitive: 198>
        result := self value.
        done := true.
        aBlock value.
        ^ result
    ]
    ifCurtailed: aBlock [
        | result done |
        <primitive: 198>
        result := self value.
        done := true.
        ^ result
    ]

    "The image's older protocol, now on top of the above."
    ifError: action [
        ^ self on: Error do: [:e |
            action numArgs = 0
                ifTrue: [action value]
                ifFalse: [action value: e messageText value: e receiver]]
    ]
]

MethodContext extend [
    tempAt: index [ <primitive: 210> ^ nil ]
    nextUnwindUpTo: aContext [ <primitive: 195> ^ nil ]
    cutTo: aContext [ <primitive: 196> ^ self ]

    "Run the pending ensure: blocks from here down to aContext."
    unwindFrom: first upTo: aContext [
        | context |
        context := first.
        [context isNil] whileFalse: [
            (context tempAt: 3) isNil ifTrue: [
                context tempAt: 3 put: true.
                (context tempAt: 1) value].
            context := context nextUnwindUpTo: aContext]
    ]

    "Sent by the VM when ^ in a block would jump over an ensure: frame."
    aboutToReturn: result through: firstUnwindContext [
        | home |
        home := self home.
        self unwindFrom: firstUnwindContext upTo: home.
        thisContext cutTo: home sender.
        ^ result
    ]

    "Sent by the VM when the method a block wants to return from is gone."
    cannotReturn: result [
        Error signal: 'the method this block belongs to has already returned'.
        Processor activeProcess stop
    ]

    printTrace [
        | class text |
        class := receiver class.
        text := closureOrNil isNil ifTrue: [''] ifFalse: ['[] in '].
        text := text , class name.
        self method methodClass name = class name ifFalse: [
            text := text , '(' , self method methodClass name , ')'].
        ^ text , '>>' , self method selector
    ]
    "Where this call is in a FunkTalk program: 'in Dog.speak (dog.funk:7)'. Or nil if its
     code is not from one. What was typed at a prompt has no file."
    traceLine [
        | source |
        (source := method sourceFile) isNil ifTrue: [^ nil].
        ^ source path isNil
            ifTrue: ['in ' , method ownName]
            ifFalse: ['in ' , method ownName , ' (' , source path , ':' , (method lineAt: pc) printString , ')']
    ]
]

"The file a method is from. It is the literal before the selector, see stkc.py."
Object subclass: SourceFile [
    | path isOfFunctions |
    path [ ^ path ]
    "Do these methods belong to no class that the program knows of?"
    isOfFunctions [ ^ isOfFunctions ]
]

CompiledMethod extend [
    outermost [ ^ self ]
    sourceFile [
        | last |
        last := self outermost.
        last numLiterals < 3 ifTrue: [^ nil].
        last := last literalAt: last numLiterals - 2.
        ^ last class == SourceFile ifTrue: [last]
    ]
    "The line of the call that ends before this byte. The table is behind the code, see
     line_table in stkc.py."
    lineAt: index [
        | count line place from |
        count := (self at: self size - 1) + ((self at: self size) * 256).
        line := (self at: self size - 3) + ((self at: self size - 2) * 256).
        from := self size - 3 - (count * 2).
        place := self initialPC.
        0 to: count - 1 do: [:i |
            place := place + (self at: from + (i * 2)).
            place >= index ifTrue: [^ line].
            line := line + (self at: from + (i * 2) + 1) - 128].
        ^ line
    ]
    "speak for a function, Dog.speak for what belongs to a class"
    ownName [
        | name colon |
        name := self selector asString.
        name = 'at:' ifTrue: [name := '[]'].
        name = 'at:put:' ifTrue: [name := '[]='].
        colon := name indexOf: $: startingAt: 1 ifAbsent: [name size + 1].
        name := name copyFrom: 1 to: colon - 1.
        "What runs behind a setter is called 'color= next'."
        name := name copyFrom: 1 to: (name indexOf: $  startingAt: 1 ifAbsent: [name size + 1]) - 1.
        ^ self sourceFile isOfFunctions
            ifTrue: [name]
            ifFalse: [self methodClass theNonMetaClass name , '.' , name]
    ]
]

Process extend [
    "End the running process, but run its ensure: blocks first."
    stop [
        thisContext
            unwindFrom: (thisContext nextUnwindUpTo: nil)
            upTo: nil.
        self terminate
    ]
]

Object subclass: Exception [
    | messageText receiver handler signalContext resumeBlock cause trace |

    Exception class >> signal [ ^ self new signal ]
    Exception class >> signal: text [ ^ self new signal: text ]

    messageText [ ^ messageText ifNil: [self class name] ]
    messageText: text [ messageText := text ]
    receiver [ ^ receiver ]
    receiver: anObject [ receiver := anObject ]
    handler: aHandler [ handler := aHandler ]
    signalContext [ ^ signalContext ]
    "The error whose handler raised this one, if any."
    cause [ ^ cause ]
    isResumable [ ^ true ]

    description [
        ^ messageText isNil
            ifTrue: [self class name asString]
            ifFalse: [self class name , ': ' , messageText]
    ]
    printOn: aStream [ aStream nextPutAll: self description ]

    signal: text [ messageText := text. ^ self signal ]
    signal [
        | process saved |
        process := Processor activeProcess.
        saved := process errorHandler.
        signalContext := thisContext.
        cause isNil ifTrue: [cause := self causeIn: saved].
        resumeBlock := [:value | process errorHandler: saved. ^ value].
        ^ self signalFrom: saved
    ]
    causeIn: firstHandler [
        | each |
        each := firstHandler.
        [each isNil] whileFalse: [
            each exception isNil ifFalse: [^ each exception == self ifTrue: [nil] ifFalse: [each exception]].
            each := each next].
        ^ nil
    ]
    signalFrom: firstHandler [
        | each |
        each := firstHandler.
        [each isNil] whileFalse: [
            (each handles: self) ifTrue: [each handle: self].
            each := each next].
        ^ resumeBlock value: self defaultAction
    ]

    "For use inside a handler block."
    return [ self return: nil ]
    return: value [ handler returnBlock value: value ]
    retry [ handler retryBlock value ]
    pass [ ^ self signalFrom: handler next ]
    resume [ self resume: nil ]
    resume: value [
        self isResumable ifFalse: [^ Error signal: 'cannot resume ' , self description].
        resumeBlock value: value
    ]

    "Nobody handled it: report it and stop this process. In the main process
     that ends the program with exit code 1."
    defaultAction [
        | each |
        System log: 'Unhandled ' , self description.
        self traceLines do: [:line | System log: '    ' , line].
        each := self.
        [(each := each cause) isNil] whileFalse: [
            System log: 'caused by ' , each description].
        Processor activeProcess == System mainProcess ifTrue: [
            thisContext unwindFrom: (thisContext nextUnwindUpTo: nil) upTo: nil.
            System exit: 1].
        Processor activeProcess stop
    ]
]

Exception extend [
    "Remember where this happened, before it moves to another process."
    keepTrace [ trace := self traceLines. ^ self ]
    traceLines [
        | lines line context |
        trace isNil ifFalse: [^ trace].
        lines := OrderedCollection new.
        context := signalContext.
        [context notNil and: [context receiver == self]] whileTrue: [context := context sender].
        [context notNil and: [lines size < 12]] whileTrue: [
            line := context traceLine.          "a block in a function is at the same place"
            (line isNil or: [lines notEmpty and: [lines last = line]]) ifFalse: [lines add: line].
            context := context sender].
        lines isEmpty ifFalse: [^ lines].
        "Not a program in FunkTalk"
        context := signalContext.
        [context notNil and: [context receiver == self]] whileTrue: [context := context sender].
        [context notNil and: [lines size < 12]] whileTrue: [
            lines add: context printTrace.
            context := context sender].
        ^ lines
    ]
]
Exception subclass: Error [
    isResumable [ ^ false ]
]
Error subclass: ZeroDivide [ ]
Error subclass: MessageNotUnderstood [
    | message |
    message [ ^ message ]
    message: aMessage [ message := aMessage ]
    isResumable [ ^ true ]
]

"Worth telling someone about, but carries on if nobody listens."
Exception subclass: Notification [
    defaultAction [ ^ nil ]
]

"Send the image's own errors through the new machinery."
Object extend [
    error: text [ ^ Error new receiver: self; signal: text ]
    zeroDivide [ ^ ZeroDivide new receiver: self; signal: 'division by zero' ]
    doesNotUnderstand: aMessage [
        ^ MessageNotUnderstood new
            receiver: self;
            message: aMessage;
            signal: self class name , ' does not understand ' , aMessage selector
    ]
]
SmallInteger extend [
    / other [
        <primitive: 10>
        other = 0 ifTrue: [^ self zeroDivide].
        other isSmallInteger ifTrue: [^ self asFloat / other asFloat].
        ^ super / other
    ]
    quo: other [
        <primitive: 13>
        other = 0 ifTrue: [^ self zeroDivide].
        ^ super quo: other
    ]
    // other [
        <primitive: 12>
        other = 0 ifTrue: [^ self zeroDivide].
        ^ super // other
    ]
    \\ other [
        <primitive: 11>
        other = 0 ifTrue: [^ self zeroDivide].
        ^ super \\ other
    ]
]
Float extend [
    / other [
        <primitive: 50>
        other = 0 ifTrue: [^ self zeroDivide].
        ^ other adaptToFloat: self andSend: #/
    ]
]
