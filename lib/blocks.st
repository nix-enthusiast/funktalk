"Blocks as Squeak has them: the code of a block is an object of its own, a
CompiledBlock, whose last literal is the method or block around it. The VM knows
FullBlockClosure by its place in the class table, see stkc.py.

What Block calls startpc is the CompiledBlock here."

Block subclass: FullBlockClosure [
    | receiver |
    FullBlockClosure class >> name [ ^ 'Block' ]        "nobody else needs to know"
    receiver [ ^ receiver ]
    method [ ^ startpc ]
    startpc [ ^ startpc initialPC ]
    asContextWithSender: aContext [
        ^ ((MethodContext newForMethod: startpc)
            setSender: aContext receiver: receiver method: startpc closure: self startpc: startpc initialPC)
            privRefresh
    ]
    value [ <primitive: 207> ^ self valueWithArguments: #() ]
    value: a [ <primitive: 207> ^ self valueWithArguments: {a} ]
    value: a value: b [ <primitive: 207> ^ self valueWithArguments: {a. b} ]
    valueWithArguments: anArray [ <primitive: 208> ^ super valueWithArguments: anArray ]
]

CompiledMethod subclass: CompiledBlock [
    outermost [ ^ self outerCode outermost ]
    outerCode [ ^ self literalAt: self numLiterals ]
    selector [ ^ self outerCode selector ]
    methodClass [ ^ self outerCode methodClass ]
    classBinding [ ^ self outerCode classBinding ]
]
