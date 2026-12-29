#!/usr/bin/env python3
"""Adapt VMMaker's generated interp.c to a VM with a fixed heap and no heartbeat.

usage: fix_interp.py interp.c > fixed.c

On a desktop a second thread makes the VM look for pending work every few
milliseconds, which hides requests that were raised but not delivered, and the
heap can always grow. Neither holds here. These changes belong in Slang, the
methods are named below. Stops if the generated code no longer matches.
"""
import re, sys

src = open(sys.argv[1]).read()

def replace(what, pattern, new, count):
    global src
    src, n = re.subn(pattern, new, src, flags=re.S)
    if n != count and not (count is None and n):
        sys.exit(f"fix_interp.py: {what}: expected {count or 'some'} matches, found {n}")

# StackInterpreter>>setStackPageAndLimit:
# A GC request lives in the stack limit. Keep it when switching stack pages, but
# not in restoreStackLimit, which is where it gets answered.
keep = "GIV(stackLimit) = (GIV(stackPage)->realStackLimit);"
src = re.sub(r"(begin restoreStackLimit \*/[^;]*;\s*)GIV\(stackLimit\) = \(GIV\(stackPage\)->stackLimit\);",
             lambda m: m[1] + keep, src)
if keep not in src:
    sys.exit("fix_interp.py: restoreStackLimit not found")
replace("page switches", r"GIV\(stackLimit\) = \(GIV\(stackPage\)->stackLimit\);",
        "GIV(stackLimit) = GIV(needGCFlag) ? (char *)(usqInt)-1 : GIV(stackPage)->stackLimit;", None)

# SpurMemoryManager>>growOldSpaceByAtLeast:
# Refusing to grow asks for a GC. Ask in a way that is noticed.
replace("refused growth", r"GIV\(needGCFlag\) = 1;(\s*)return null;",
        r"GIV(needGCFlag) = 1;\1forceInterruptCheck();\1return null;", 3)

# SpurMemoryManager>>sufficientSpaceAfterGC:
# This has just collected, so it needs no second request. But a heap that cannot
# grow must be fully collected while old space still has room for everything in
# eden and for the collector's own mark stack, which it allocates there.
replace("fixed heap", r"(\t+)/\* Answer false if space is low \*/",
        lambda m: f"""{m[1]}if (GIV(needGCFlag)) {{
{m[1]}	GIV(needGCFlag) = 0;
{m[1]}	if (GIV(totalFreeOldSpace) < (usqInt)(GIV(eden).limit - GIV(eden).start) + 2 * ObjStackPageSlots * BytesPerWord) {{
{m[1]}		fullGC();
{m[1]}	}}
{m[1]}}}

{m[0]}""", 1)

# SpurMemoryManager>>scavengingGCTenuringIf:
# Deep recursion takes contexts from the reserve in eden, which is what it is for. The VM
# then prints three numbers for its developers into the output of the program.
replace("quiet reserve", r"if \(!\(asserta\((?=[^\n]*interpreterAllocationReserveBytes\(\)[^\n]*\{\s*/\* begin tab)",
        "if (0 && !(asserta(", 1)

# StackInterpreter>>checkForInterrupts and friends
# Stand in for the heartbeat thread. The interpreter already compares with the
# stack limit at every call and every backward jump, so count those, and look at
# the clock once in a while. A beat also ends the running process's time slice.
replace("polling points", r"localSP < GIV\(stackLimit\)", "localSP < GIV(stackLimit) || heartbeatDue()", 3)
replace("polling helper", r"(\nsqInt\ninterpret\(void\)\n\{)", r"""
#define POLLS_PER_CLOCK 1000
#define BEAT_USECS 5000
static int pollsLeft = POLLS_PER_CLOCK;
static usqLong nextBeat;

static sqInt NeverInline
heartbeat(void)
{
	usqLong now = ioUTCMicroseconds();

	pollsLeft = POLLS_PER_CLOCK;
	if (now >= nextBeat) {
		nextBeat = now + BEAT_USECS;
		sliceEnded = 1;
	}
	else if (!GIV(nextWakeupUsecs) || now < GIV(nextWakeupUsecs)) {
		return 0;
	}
	forceInterruptCheck();
	return 1;
}
#define heartbeatDue() (--pollsLeft <= 0 && heartbeat())
\1""", 1)

# StackInterpreter>>checkForEventsMayContextSwitch:
# Let the next process of the same priority run when the slice is over.
replace("time slices", r"(/\* signal all semaphores in semaphoresToSignal \*/\s*if \(signalExternalSemaphores\(\)\) \{\s*switched = 1;\s*\})",
        r"""\1
	if (sliceEnded) {
		sliceEnded = 0;
		if (!switched) {
			sqInt before = runningProcess();
			primitiveYield();
			switched = before != runningProcess();
		}
	}""", 1)
replace("slice state", r"\nstatic NoDbgRegParms sqInt\ncheckForEventsMayContextSwitch\(",
        r"""
static sqInt
runningProcess(void)
{
	sqInt scheduler = longAt((void *)(((longAt((void *)((GIV(specialObjectsOop) + BaseHeaderSize) + (((usqInt)(SchedulerAssociation) << (shiftForWord())))))) + BaseHeaderSize) + (((usqInt)(ValueIndex) << (shiftForWord())))));
	return longAt((void *)((scheduler + BaseHeaderSize) + (((usqInt)(ActiveProcessIndex) << (shiftForWord())))));
}
\g<0>""", 1)
replace("slice flag", r"\n/\*\*\* Function Prototypes \*\*\*/", r"\nstatic int sliceEnded;\g<0>", 1)

# StackInterpreter>>bytecodePrimValue, bytecodePrimValueWithArg
# Sending value is quick for blocks whose code is inside a method. Make it as quick
# for full blocks, which are the class right after.
replace("quick blocks", r"isBlock = ClassBlockClosureCompactIndex == ccIndex;(.*?)primitiveClosureValue\(\);",
        r"isBlock = ccIndex == ClassBlockClosureCompactIndex || ccIndex == ClassFullBlockClosureCompactIndex;\1"
        r"if (ccIndex == ClassFullBlockClosureCompactIndex) primitiveFullClosureValue(); else primitiveClosureValue();", 2)

# The interpreter proxy
# Its table says that these answer a number, but they answer nothing. Most machines
# do not care, Wasm refuses such a call.
for f in ("popthenPush", "push", "pushBool", "pushFloat", "pushRemappableOop",
          "ioFilenamefromStringofLengthresolveAliases"):
    replace(f, rf"\nextern void {f}\(", f"\nextern sqInt {f}(", 1)
    replace(f, rf"\nvoid\n({f}\([^)]*\)\n\{{.*?)\n\}}\n", r"\nsqInt\n\1\n\treturn 0;\n}\n", 1)

# Named primitives are called as void(void), but some answer a number nobody reads.
named = re.findall(r"\nEXPORT\(sqInt\)\n(primitive\w+)\(void\)\n\{", src)
for f in named:
    src = src.replace(f"\nEXPORT(sqInt) {f}(void);", f"\nstatic sqInt answering_{f}(void);\nEXPORT(void) {f}(void);")
    src = src.replace(f"\nEXPORT(sqInt)\n{f}(void)\n{{", f"\nEXPORT(void) {f}(void) {{ answering_{f}(); }}\nstatic sqInt\nanswering_{f}(void)\n{{")
if len(named) < 20:
    sys.exit("fix_interp.py: named primitives not found")

sys.stdout.write(src)
