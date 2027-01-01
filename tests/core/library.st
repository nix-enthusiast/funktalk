"Self-checking tests: funk tests/core/library.st. Exit code 1 if any fail."

Object subclass: Main [
    Passed := nil.
    Failed := nil.
    Log := nil.

    Main class >> check: name that: actual is: expected [
        actual = expected
            ifTrue: [Passed := Passed + 1]
            ifFalse: [
                Failed := Failed + 1.
                System log: 'FAIL ' , name , ': got ' , actual printString , ', wanted ' , expected printString]
    ]
    Main class >> note: text [ Log := Log , text ]

    Main class >> main [
        Passed := 0.
        Failed := 0.
        self compiler; floats; handling; unwinding; dates; delays; memory.
        System log: Passed printString , ' passed, ' , Failed printString , ' failed'.
        Failed = 0 ifFalse: [System exit: 1]
    ]

    Main class >> compiler [
        | counter blocks n s |
        self check: 'precedence' that: 2 + 3 * 4 is: 20.
        self check: 'big' that: 3000000000 + 1 is: 3000000001.
        self check: 'negative' that: -7 // 2 is: -4.
        self check: 'cascade' that: (OrderedCollection new add: 1; add: 2; yourself) size is: 2.
        self check: 'brace' that: {1 + 1. 'a'. nil} size is: 3.
        self check: 'literal array' that: (#(1 $a #b 'c' (2 3) true) at: 5) size is: 2.
        self check: 'or' that: (nil isNil or: [1 / 0]) is: true.
        self check: 'and' that: (nil notNil and: [1 / 0]) is: false.
        self check: 'ifNil' that: (nil ifNil: [5]) is: 5.
        self check: 'ifNotNil' that: (4 ifNotNil: [:x | x + 1]) is: 5.
        self check: 'ifNotNil nil' that: (nil ifNotNil: [:x | x + 1]) is: nil.
        self check: 'if without else' that: (false ifTrue: [1]) is: nil.
        counter := 0.
        #(1 2 3) do: [:x | counter := counter + x].
        self check: 'shared variable' that: counter is: 6.
        blocks := OrderedCollection new.
        1 to: 3 do: [:i | blocks add: [i * 10]].
        self check: 'loop variable is fresh' that: (blocks inject: 0 into: [:a :b | a + b value]) is: 60.
        n := 0.
        1 to: 10 do: [:i | n := n + i].
        self check: 'to:do:' that: n is: 55.
        s := 5.
        n := 0.
        1 to: s do: [:i | n := n + i].
        self check: 'to: variable' that: n is: 15.
        [n > 3] whileTrue: [n := n - 1].
        self check: 'while' that: n is: 3.
        self check: 'non-local return' that: (self firstOver: 2 in: #(1 2 3 4)) is: 3.
        self check: 'nested closures' that: (((self adder: 1) value: 2) value: 3) is: 6
    ]
    Main class >> firstOver: limit in: list [
        list do: [:x | x > limit ifTrue: [^ x]].
        ^ nil
    ]
    Main class >> adder: a [ ^ [:b | [:c | a + b + c]] ]

    Main class >> floats [
        self check: 'print' that: 0.5 printString is: '0.5'.
        self check: 'print big' that: 1.5e10 printString is: '1.5e10'.
        self check: 'IEEE 754' that: 0.1 + 0.2 = 0.3 is: false.
        self check: 'sqrt' that: 2.25 sqrt is: 1.5.
        self check: 'divide' that: 1 / 4 is: 0.25.
        self check: 'floor' that: -1.5 floor is: -2.
        self check: 'float by zero' that: ([1.0 / 0] on: ZeroDivide do: [:e | #caught]) is: #caught
    ]

    Main class >> handling [
        | count order |
        self check: 'no error' that: ([42] on: Error do: [:e | 0]) is: 42.
        self check: 'value' that: ([Error signal: 'x'. 1] on: Error do: [:e | 7]) is: 7.
        self check: 'no-argument handler' that: ([Error signal. 1] on: Error do: [8]) is: 8.
        self check: 'return:' that: ([Error signal. 1] on: Error do: [:e | e return: 9. 10]) is: 9.
        self check: 'resume:' that: ([Notification signal + 1] on: Notification do: [:e | e resume: 5]) is: 6.
        self check: 'unheard notification' that: [Notification signal] value is: nil.
        self check: 'subclass' that: ([1 / 0] on: Error do: [:e | e class name]) is: 'ZeroDivide'.
        self check: 'not mine' that: ([[1 / 0] on: MessageNotUnderstood do: [:e | 1]] on: ZeroDivide do: [:e | 2]) is: 2.
        self check: 'pass' that: ([[1 / 0] on: Error do: [:e | e pass]] on: ZeroDivide do: [:e | 3]) is: 3.
        self check: 'error in handler' that: ([[1 / 0] on: Error do: [:e | nil foo]] on: MessageNotUnderstood do: [:e | 4]) is: 4.
        self check: 'errors cannot resume' that: ([[1 / 0] on: ZeroDivide do: [:e | e resume: 1]] on: Error do: [:e | 5]) is: 5.
        count := 0.
        self check: 'retry' that: ([count := count + 1. count < 4 ifTrue: [Error signal]. count] on: Error do: [:e | e retry]) is: 4.
        self check: 'dnu resume' that: ([nil foo + 1] on: MessageNotUnderstood do: [:e | e resume: 1]) is: 2.
        order := 0.
        1 to: 300 do: [:i | order := order + ([1 / 0] on: ZeroDivide do: [:e | 1])].
        self check: 'many' that: order is: 300.
        self check: 'chain is empty again' that: Processor activeProcess errorHandler is: nil.
        self check: 'old ifError:' that: ([nil foo] ifError: [:text :who | who]) is: nil.
        self check: 'missing key' that: ([Dictionary new at: 1] on: Error do: [:e | e messageText]) is: 'key not found'.
        self check: 'wrong arguments' that: ([[:a | a] value] on: Error do: [:e | #caught]) is: #caught
    ]

    Main class >> unwinding [
        Log := ''.
        [self note: 'a'] ensure: [self note: 'b'].
        self check: 'ensure' that: Log is: 'ab'.
        Log := ''.
        self check: 'ensure value' that: ([3] ensure: [4]) is: 3.
        self check: '^ through ensure' that: self leave is: 1.
        self check: 'ran inner first' that: Log is: 'xy'.
        Log := ''.
        [[Error signal] ensure: [self note: 'e']] on: Error do: [:e | self note: 'h'].
        self check: 'handler then cleanup' that: Log is: 'he'.
        Log := ''.
        [self note: 'a'] ifCurtailed: [self note: 'c'].
        [[Error signal] ifCurtailed: [self note: 'd']] on: Error do: [:e | nil].
        self check: 'ifCurtailed' that: Log is: 'ad'.
        self check: 'dead home' that: ([self escaped value. 0] on: Error do: [:e | 6]) is: 6
    ]
    Main class >> leave [
        [[^ 1] ensure: [self note: 'x']] ensure: [self note: 'y'].
        ^ 2
    ]
    Main class >> escaped [ ^ [^ 1] ]

    Main class >> dates [
        self check: 'epoch' that: (DateTime fromUnixSeconds: 0) printString is: '1970-01-01T00:00:00Z'.
        self check: 'leap day' that: (DateTime fromUnixSeconds: 1709210096) printString is: '2024-02-29T12:34:56Z'.
        self check: 'century' that: (DateTime fromUnixSeconds: 951782400) printString is: '2000-02-29T00:00:00Z'.
        self check: 'new year' that: (DateTime fromUnixSeconds: 4102444799) printString is: '2099-12-31T23:59:59Z'.
        self check: 'before 1970' that: (DateTime fromUnixSeconds: -1) printString is: '1969-12-31T23:59:59Z'
    ]

    Main class >> delays [
        | elapsed done |
        "A busy computer may wake us late, but never early."
        elapsed := Time millisecondsToRun: [(Delay forMilliseconds: 60) wait].
        self check: 'delay' that: (elapsed between: 60 and: 5000) is: true.
        Log := ''.
        done := Semaphore new.
        #(90 30 60) do: [:ms |
            [(Delay forMilliseconds: ms) wait.
             self note: (ms // 30) printString.
             done signal] forkAt: 2].
        elapsed := Time millisecondsToRun: [done wait; wait; wait].
        self check: 'overlapping delays' that: Log is: '123'.
        self check: 'run together' that: (elapsed between: 90 and: 5000) is: true.
        Log := ''.
        [[self note: 'p'. nil foo] ensure: [self note: 'q'. done signal]] forkAt: 4.
        done wait.
        self check: 'a failing process cleans up and only stops itself' that: Log is: 'pq'.
        self check: 'zero' that: [(Delay forMilliseconds: 0) wait. 1] value is: 1
    ]

    "Allocate many times the whole heap, keeping a little of it alive."
    Main class >> memory [
        | kept sum |
        kept := Array new: 50.
        1 to: 60000 do: [:i |
            kept at: i \\ 50 + 1 put: (Array with: i with: i printString)].
        sum := 0.
        kept do: [:each | sum := sum + (each at: 1). (each at: 2) = (each at: 1) printString ifFalse: [sum := -1000000]].
        self check: 'survivors intact' that: sum is: 2998775.
        System garbageCollect.
        self check: 'after a full GC' that: ((kept at: 50) at: 2) is: '59999'
    ]
]
