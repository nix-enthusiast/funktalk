"Clocks, dates and delays. All times are UTC."

Object subclass: Time [
    "Microseconds since 1901, straight from the VM."
    Time class >> microsecondClock [ <primitive: 240> ^ self error: 'no clock' ]

    Time class >> unixSeconds [ ^ self microsecondClock // 1000000 - 2177452800 ]
    Time class >> now [ ^ DateTime fromUnixSeconds: self unixSeconds ]

    Time class >> microsecondsToRun: aBlock [
        | start |
        start := self microsecondClock.
        aBlock value.
        ^ self microsecondClock - start
    ]
    Time class >> millisecondsToRun: aBlock [
        ^ (self microsecondsToRun: aBlock) // 1000
    ]
]

Object subclass: DateTime [
    | year month day hour minute second |

    DateTime class >> now [ ^ Time now ]
    DateTime class >> fromUnixSeconds: seconds [ ^ self basicNew setSeconds: seconds ]

    "Gregorian calendar, counting years from 1 March so leap days come last."
    setSeconds: seconds [
        | rest z era dayOfEra yearOfEra dayOfYear m |
        rest := seconds \\ 86400.
        hour := rest // 3600.
        minute := rest \\ 3600 // 60.
        second := rest \\ 60.
        z := seconds // 86400 + 719468.
        era := z // 146097.
        dayOfEra := z - (era * 146097).
        yearOfEra := dayOfEra - (dayOfEra // 1460) + (dayOfEra // 36524) - (dayOfEra // 146096) // 365.
        dayOfYear := dayOfEra - (365 * yearOfEra + (yearOfEra // 4) - (yearOfEra // 100)).
        m := 5 * dayOfYear + 2 // 153.
        day := dayOfYear - (153 * m + 2 // 5) + 1.
        month := m < 10 ifTrue: [m + 3] ifFalse: [m - 9].
        year := yearOfEra + (era * 400).
        month <= 2 ifTrue: [year := year + 1]
    ]

    year [ ^ year ]
    month [ ^ month ]
    day [ ^ day ]
    hour [ ^ hour ]
    minute [ ^ minute ]
    second [ ^ second ]

    two: number [
        ^ number < 10 ifTrue: ['0' , number printString] ifFalse: [number printString]
    ]
    printOn: aStream [
        aStream
            nextPutAll: year printString; nextPutAll: '-';
            nextPutAll: (self two: month); nextPutAll: '-';
            nextPutAll: (self two: day); nextPutAll: 'T';
            nextPutAll: (self two: hour); nextPutAll: ':';
            nextPutAll: (self two: minute); nextPutAll: ':';
            nextPutAll: (self two: second); nextPutAll: 'Z'
    ]
]

"The VM has a single timer. A high priority process shares it between all the
 delays, which wait in a list sorted by wake-up time."
Object subclass: Delay [
    | microseconds wakeTime semaphore next |
    Queue := nil.
    Timer := nil.
    Lock := nil.

    Delay class >> forMicroseconds: n [ ^ self basicNew setMicroseconds: n ]
    Delay class >> forMilliseconds: n [ ^ self forMicroseconds: n * 1000 ]
    Delay class >> forSeconds: n [ ^ self forMicroseconds: n * 1000000 ]

    Delay class >> startUp [
        Queue := nil.
        Timer := Semaphore new.
        Lock := Semaphore new.
        Lock signal.
        [self timerLoop] forkAt: Processor highestPriority
    ]
    "The VM forgets its timer when an image is saved."
    Delay class >> resume [ Lock critical: [self setTimer] ]
    Delay class >> isPending [ ^ Queue notNil ]
    Delay class >> timerLoop [
        | now |
        [true] whileTrue: [
            Timer wait.
            Lock critical: [
                now := Time microsecondClock.
                [Queue notNil and: [Queue wakeTime <= now]] whileTrue: [
                    Queue wake.
                    Queue := Queue next].
                self setTimer]]
    ]
    Delay class >> setTimer [
        Queue isNil ifFalse: [self signal: Timer at: Queue wakeTime]
    ]
    Delay class >> signal: aSemaphore at: time [ <primitive: 242> ^ self error: 'cannot set the timer' ]

    Delay class >> schedule: aDelay [
        Lock critical: [
            | previous current |
            current := Queue.
            [current notNil and: [current wakeTime <= aDelay wakeTime]] whileTrue: [
                previous := current.
                current := current next].
            aDelay next: current.
            previous isNil
                ifTrue: [Queue := aDelay. self setTimer]
                ifFalse: [previous next: aDelay]]
    ]

    setMicroseconds: n [ microseconds := n ]
    wakeTime [ ^ wakeTime ]
    next [ ^ next ]
    next: aDelay [ next := aDelay ]
    wake [ semaphore signal ]
    wait [
        semaphore := Semaphore new.
        wakeTime := Time microsecondClock + (microseconds rounded max: 0).
        Delay schedule: self.
        semaphore wait
    ]
]
