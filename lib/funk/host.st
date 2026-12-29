"What std needs from the system around the VM: folders, parts of files, the environment and
real randomness. The primitives are in vm/files.c. They answer their result, or an Array with
what went wrong, or fail when memory is short. Programs get at this through lib/std, and those
for core not at all."

Object subclass: Host [
    Host class >> primList: name [ <primitive: 'primitiveList:' module: 'HostPlugin'> ^ nil ]
    Host class >> primAbout: name [ <primitive: 'primitiveAbout:' module: 'HostPlugin'> ^ nil ]
    Host class >> primChange: name to: other what: number [ <primitive: 'primitiveChange:to:what:' module: 'HostPlugin'> ^ nil ]
    Host class >> primPart: name from: start count: count [ <primitive: 'primitivePart:from:count:' module: 'HostPlugin'> ^ nil ]
    Host class >> primEnvironment [ <primitive: 'primitiveEnvironment' module: 'HostPlugin'> ^ nil ]
    Host class >> primEntropy: count [ <primitive: 'primitiveEntropy:' module: 'HostPlugin'> ^ nil ]

    "Run the block, which calls a primitive. problem is how the message for an error begins."
    Host class >> try: aBlock or: problem [
        | result |
        result := aBlock value.
        result isNil ifTrue: [System garbageCollect. result := aBlock value].
        result isNil ifTrue: [^ FileError signal: problem , ': not enough memory'].
        result class == Array ifTrue: [^ FileError signal: problem , ': ' , (result at: 1)].
        ^ result
    ]
    Host class >> list: name [
        | all names start |
        all := self try: [self primList: name text] or: 'cannot list ' , name text.
        names := OrderedCollection new.
        start := 1.
        1 to: all size do: [:i |
            (all at: i) = $/ ifTrue: [names add: (all copyFrom: start to: i - 1). start := i + 1]].
        ^ names sorted
    ]
    "(folder or file, bytes, seconds since 1970), or nil if there is no such thing"
    Host class >> about: name [
        | result parts |
        result := self primAbout: name text.
        result class == String ifFalse: [^ nil].
        parts := result split: ' '.
        ^ Tuple of: {(parts at: 1) = 'folder' ifTrue: [#folder] ifFalse: [#file]. (parts at: 2) number. (parts at: 3) number}
    ]
    Host class >> change: name to: other what: number problem: verb [
        self try: [self primChange: name text to: other text what: number] or: 'cannot ' , verb , ' ' , name text.
        ^ nil
    ]
    Host class >> makeFolder: name [ ^ self change: name to: '' what: 0 problem: 'make' ]
    Host class >> remove: name [ ^ self change: name to: '' what: 1 problem: 'remove' ]
    Host class >> rename: name _: other [ ^ self change: name to: other what: 2 problem: 'rename' ]
    Host class >> part: name _: start _: count [
        ^ self try: [self primPart: name text from: start asFloat count: count] or: 'cannot read ' , name text
    ]
    Host class >> copy: name _: other [
        | start piece |
        piece := self part: name _: 0 _: 4096.
        Builtins write: other _: piece.
        start := piece size.
        [piece isEmpty] whileFalse: [
            piece := self part: name _: start _: 4096.
            Builtins append: other _: piece.
            start := start + piece size].
        ^ nil
    ]
    Host class >> eachLineOf: name do: aBlock [
        | start piece all from end |
        start := 0.
        all := ''.
        [(piece := self part: name _: start _: 4096) isEmpty] whileFalse: [
            start := start + piece size.
            all := all , piece.
            from := 1.
            [(end := all indexOf: Character lf startingAt: from) > 0] whileTrue: [
                aBlock value: (all copyFrom: from to: end - 1).
                from := end + 1].
            all := all copyFrom: from to: all size].
        all isEmpty ifFalse: [aBlock value: all].
        ^ nil
    ]
    Host class >> environment [
        | all map start equals |
        all := self try: [self primEnvironment] or: 'cannot read the environment'.
        map := Map new.
        start := 1.
        1 to: all size do: [:i |
            (all at: i) asInteger = 0 ifTrue: [
                equals := all indexOf: $= startingAt: start.
                (equals > start and: [equals < i]) ifTrue: [
                    map at: (all copyFrom: start to: equals - 1) put: (all copyFrom: equals + 1 to: i - 1)].
                start := i + 1]].
        ^ map
    ]
    Host class >> entropy: count [ ^ (self try: [self primEntropy: count] or: 'no randomness') bytes ]
]
