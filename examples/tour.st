"A tour of what the libraries add: funk examples/tour.st"

Object subclass: Main [
    Main class >> main [
        | tries |
        System log: 'now: ' , Time now printString.

        System log: 'caught: ' , ([10 / 0] on: ZeroDivide do: [:e | e messageText]).
        System log: 'caught: ' , ([nil launch] on: Error do: [:e | e messageText]).

        tries := 0.
        [tries := tries + 1. tries < 3 ifTrue: [Error signal: 'flaky']]
            on: Error do: [:e | e retry].
        System log: 'worked after ' , tries printString , ' tries'.

        [[Error signal: 'boom'] ensure: [System log: 'cleaned up']]
            on: Error do: [:e | System log: 'then handled ' , e messageText].

        System log: 'waited ' , (Time millisecondsToRun: [(Delay forMilliseconds: 250) wait]) printString , ' ms'.
        System log: '1 / 3 = ' , (1 / 3) printString
    ]
]
