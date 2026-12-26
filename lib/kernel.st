"Startup and shutdown. Programs define Main class >> main."

System extend [
    MainProcess := nil.

    System class >> start [
        Processor isNil ifTrue: [Processor := (SpecialObjectsArray at: 4) value].
        MainProcess := Processor activeProcess.
        Float initialize.
        String initialize.
        Processor installIdleProcess.
        Delay startUp.
        Main main.
        self exit: 0
    ]

    "What followed the image name on the command line."
    System class >> arguments [
        | all each index |
        all := OrderedCollection new.
        index := 2.
        [(each := self attribute: index) isNil] whileFalse: [
            all add: each.
            index := index + 1].
        ^ all
    ]
    System class >> attribute: index [ <primitive: 149> ^ nil ]

    System class >> mainProcess [ ^ MainProcess ]

    "Leave the VM with an exit code."
    System class >> exit: code [ <primitive: 113> ^ self quit ]
]

ProcessorScheduler extend [
    "Runs when nothing else can. The VM sleeps until the next timer is due."
    idleProcess [
        [true] whileTrue: [
            "Only timers can wake anyone up here. With none due, nothing ever will."
            Delay isPending ifFalse: [
                System log: 'Stuck: every process is waiting for another one'.
                System exit: 1].
            self relinquish: 1000000]
    ]
    relinquish: microseconds [ <primitive: 230> ]
]

Block extend [
    "A process must end itself: there is nothing below its block to return to."
    forkAt: priority [
        | process |
        process := Process for: [self value. Processor activeProcess terminate] priority: priority.
        process resume.
        ^ process
    ]
    fork [ ^ self forkAt: Processor activeProcess priority ]
]

Semaphore extend [
    Semaphore class >> new [ ^ self basicNew initialize ]
    critical: aBlock [ self wait. ^ aBlock ensure: [self signal] ]
]

"Float printing sends this to a string, but the base image lacks it."
SequenceableCollection extend [
    truncateTo: count [ ^ count >= self size ifTrue: [self] ifFalse: [self copyFrom: 1 to: count] ]
]
