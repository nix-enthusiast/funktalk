/* WebAssembly platform layer for the OpenSmalltalk stack VM.
 *
 * Memory policy: the Smalltalk heap is one static block, HEAP_BYTES long. The
 * VM may never extend it, so linear memory keeps the size it was linked with.
 * (Wasm memory can grow but never shrink, so growing by accident is permanent.)
 */
#include <errno.h>
#include <time.h>
#include "sq.h"
#include "sqMemoryAccess.h"

typedef struct { char *pluginName, *primitiveName; void *primitiveAddress; } sqExport;

#ifndef HEAP_BYTES
# define HEAP_BYTES (1024 * 1024)
#endif

extern sqInt readImageFromFileHeapSizeStartingAt(sqImageFile, usqInt, squeakFileOffsetType);
extern sqInt forceInterruptCheck(void);
extern void ioInitExternalSemaphores(void);

static int running;
char imageName[1024];	/* the interpreter reads this directly */
static int argCount;
static char **args;

/* ---- memory ---- */

#ifdef DESKTOP
extern usqInt sqAllocateMemory(usqInt minHeapSize, usqInt desiredHeapSize);	/* there it can grow */
#else
static _Alignas(65536) char heap[HEAP_BYTES];
static int heapTaken;

usqInt sqAllocateMemory(usqInt minHeapSize, usqInt desiredHeapSize)
{
	if (heapTaken || desiredHeapSize > sizeof heap) {
		fprintf(stderr, "heap: need %lu bytes, have %lu\n",
				(unsigned long)desiredHeapSize, (unsigned long)sizeof heap);
		return 0;
	}
	heapTaken = 1;
	return (usqInt)heap;
}

void *allocateMemoryMinimumImageFileHeaderSize(sqInt desired, sqInt minimum, sqImageFile f, sqInt hdr)
{ return (void *)sqAllocateMemory(minimum, desired); }

void *sqAllocateMemorySegmentOfSizeAboveAllocatedSizeInto(usqInt size, void *min, usqInt *got)
{ return 0; }	/* fixed heap: Spur sees "out of memory" and garbage collects */

void sqDeallocateMemorySegmentAtOfSize(void *addr, sqInt sz) {}
#endif

/* ---- time ---- */

#define SqueakEpochDelta 2177452800ULL	/* 1901 -> 1970, seconds */
static usqLong usecNow(clockid_t c)
{
	struct timespec t;
	clock_gettime(c, &t);
	return (usqLong)t.tv_sec * 1000000 + t.tv_nsec / 1000;
}
static usqLong startUsecs;
usqLong ioUTCMicrosecondsNow(void) { return usecNow(CLOCK_REALTIME) + SqueakEpochDelta * 1000000; }
usqLong ioUTCMicroseconds(void) { return ioUTCMicrosecondsNow(); }
#ifdef DESKTOP
sqInt ioLocalSecondsOffset(void)	/* WASI knows no time zones, so the host says it */
{
	char *s = getenv("UTC_OFFSET");
	return s ? atoi(s) : 0;
}
#else
sqInt ioLocalSecondsOffset(void) { return 0; }
#endif
usqLong ioLocalMicrosecondsNow(void) { return ioUTCMicrosecondsNow() + ioLocalSecondsOffset() * 1000000LL; }
usqLong ioLocalMicroseconds(void) { return ioLocalMicrosecondsNow(); }
usqLong ioUTCStartMicroseconds(void) { return startUsecs; }
void ioUpdateVMTimezone(void) {}
void ioInitTime(void) { startUsecs = ioUTCMicrosecondsNow(); }
unsigned int ioMSecs(void) { return usecNow(CLOCK_MONOTONIC) / 1000; }
unsigned int ioMicroMSecs(void) { return ioMSecs(); }
sqInt ioSecondsNow(void) { return ioLocalMicrosecondsNow() / 1000000; }
sqInt ioSeconds(void) { return ioSecondsNow(); }
sqLong ioHighResClock(void) { return usecNow(CLOCK_MONOTONIC); }
void ioGetClockLogSizeUsecsIdxMsecsIdx(sqInt *n, void **a, sqInt *b, void **c, sqInt *d)
{ *n = *b = *d = 0; *a = *c = 0; }

/* There is no second thread to provide a heartbeat. fix_interp.py makes the
 * interpreter look at the clock itself, and an idle image sleeps here. */
void ioInitHeartbeat(void) {}
int ioHeartbeatMilliseconds(void) { return 0; }
void ioSetHeartbeatMilliseconds(int ms) {}
unsigned long ioHeartbeatFrequency(int reset) { return 0; }
void ioInitThreads(void) {}
#ifndef DESKTOP
sqInt ioProcessEvents(void) { return 0; }
#else
extern sqInt ioProcessEvents(void);
#endif
sqInt ioRelinquishProcessorForMicroseconds(sqInt us)
{
	extern usqLong getNextWakeupUsecs(void);
	usqLong due = getNextWakeupUsecs(), now = ioUTCMicroseconds();

	if (due) {	/* never sleep past the next timer */
		sqLong left = due > now ? due - now : 0;
		if (left < us) us = left;
	}
	if (us > 0) {
		struct timespec t = { us / 1000000, (us % 1000000) * 1000 };
		nanosleep(&t, 0);
	}
#ifdef DESKTOP
	ioProcessEvents();
#endif
	forceInterruptCheck();
	return 0;
}

/* ---- image name, arguments, exit ---- */

char *getImageName(void) { return imageName; }
sqInt imageNameSize(void) { return strlen(imageName); }
sqInt imageNameGetLength(sqInt dst, sqInt n)
{
	sqInt len = strlen(imageName);
	if (n > len) n = len;
	memcpy((void *)dst, imageName, n);
	return n;
}
sqInt imageNamePutLength(sqInt src, sqInt n)
{
	if (n >= sizeof imageName) n = sizeof imageName - 1;
	memcpy(imageName, (void *)src, n);
	imageName[n] = 0;
	return n;
}
sqInt vmPathSize(void) { return 1; }
sqInt vmPathGetLength(sqInt dst, sqInt n) { if (n > 0) *(char *)dst = '/'; return n > 0; }

const char *getAttributeString(sqInt id)
{
	if (id < 0) return 0;	/* no VM options */
	switch (id) {
	case 0: return "stk.wasm";
	case 1: return imageName;
	case 1001: return "unix";	/* '/' separated paths, lf */
	case 1002: return "wasi";
	case 1003: return "wasm32";
	case 1004: return "OpenSmalltalk stack VM on WebAssembly";
	case 1005: return "null";
	case 1006: return __DATE__;
	case 1007: return "CoInterpreter: none (StackInterpreter)";
	}
	return id >= 2 && id < 1000 && id < argCount ? args[id] : 0;
}

sqInt sqGetFilenameFromString(char *dst, char *src, sqInt n, sqInt resolve)
{ memcpy(dst, src, n); dst[n] = 0; return 0; }

sqInt ioExitWithErrorCode(int code) { fflush(0); exit(code); }
sqInt ioExit(void) { return ioExitWithErrorCode(0); }
sqInt crashInThisOrAnotherThread(sqInt flags) { abort(); }
sqInt ioDisablePowerManager(sqInt d) { return 0; }
char *ioGetLogDirectory(void) { return ""; }
sqInt ioSetLogDirectoryOfSize(void *p, sqInt n) { return 0; }

void error(const char *msg)
{
	fprintf(stderr, "\nVM error: %s\n", msg);
	if (running) printCallStack();	/* needs a loaded image */
	fflush(0);
	abort();
}

/* ---- no screen, no input ---- */

sqInt ioBeep(void) { return 0; }
#ifdef DESKTOP
#include "desktop.c"
#else
sqInt ioScreenSize(void) { return (640 << 16) | 480; }
sqInt ioScreenDepth(void) { return 32; }
double ioScreenScaleFactor(void) { return 1.0; }
sqInt ioHasDisplayDepth(sqInt d) { return 1; }
sqInt ioShowDisplay(sqInt b, sqInt w, sqInt h, sqInt d, sqInt l, sqInt r, sqInt t, sqInt bt) { return 0; }
sqInt ioSetInputSemaphore(sqInt i) { return 1; }
sqInt ioGetNextEvent(sqInputEvent *e) { memset(e, 0, sizeof *e); return 0; }
sqInt clipboardSize(void) { return 0; }
sqInt clipboardReadIntoAt(sqInt n, sqInt b, sqInt i) { return 0; }
sqInt clipboardWriteFromAt(sqInt n, sqInt b, sqInt i) { return 0; }
#endif
sqInt ioSetDisplayMode(sqInt w, sqInt h, sqInt d, sqInt f) { return 0; }
sqInt ioSetFullScreen(sqInt f) { return 0; }
sqInt ioForceDisplayUpdate(void) { return 0; }
void ioNoteDisplayChangedwidthheightdepth(void *b, int w, int h, int d) {}
sqInt ioFormPrint(sqInt b, sqInt w, sqInt h, sqInt d, double hs, double vs, sqInt l) { return 0; }
sqInt ioSetCursor(sqInt b, sqInt x, sqInt y) { return 0; }
sqInt ioSetCursorWithMask(sqInt b, sqInt m, sqInt x, sqInt y) { return 0; }
sqInt ioSetCursorARGB(sqInt b, sqInt w, sqInt h, sqInt x, sqInt y) { return 0; }

/* Everything is linked in; there are no loadable modules. */
void *ioLoadModule(char *name) { return 0; }
void *ioFindExternalFunctionInAccessorDepthInto(char *f, void *m, sqInt *d) { return 0; }
void *ioFindExternalFunctionInMetadataInto(char *f, void *m, sqInt *d) { return 0; }
sqInt ioFreeModule(void *m) { return 0; }
sqInt ioCanCatchFFIExceptions(void) { return 0; }
void ioClearProfile(void) {}
void ioNewProfileStatus(sqInt *r, long *n) { *r = 0; *n = 0; }
long ioNewProfileSamplesInto(void *b) { return 0; }
long ioControlNewProfile(int on, unsigned long n) { return 0; }

int main(int argc, char **argv)
{
	sqImageFile f;

	if (argc < 2) {
		fprintf(stderr, "usage: stk.wasm image [arguments]\n");
		return 2;
	}
	args = argv;
	argCount = argc;
	strncpy(imageName, argv[1], sizeof imageName - 1);

	if (!(f = sqImageFileOpen(imageName, "rb"))) {
		perror(imageName);
		return 1;
	}
	ioInitTime();
	ioInitExternalSemaphores();
#ifdef EDEN_BYTES
	{ extern sqInt desiredEdenBytes; desiredEdenBytes = EDEN_BYTES; }
#endif
#ifdef STACK_PAGES
	{ extern sqInt desiredNumStackPages; desiredNumStackPages = STACK_PAGES; }
#endif
	readImageFromFileHeapSizeStartingAt(f, 0, 0);
	sqImageFileClose(f);
	running = 1;
	interpret();
	return 0;
}

/* ---- built-in named primitives ---- */

static void logTo(FILE *f, sqInt oop)
{
	struct VirtualMachine *vm = sqGetInterpreterProxy();
	if (vm->isBytes(oop)) {
		fwrite(vm->firstIndexableField(oop), 1, vm->stSizeOf(oop), f);
		fputc('\n', f);
	}
}
/* ConsolePlugin primitiveLog:level: message level -> self */
/* Wasm checks the type of every indirect call: primitives must be void(void). */
static void consoleLogLevel(void)
{
	struct VirtualMachine *vm = sqGetInterpreterProxy();
	if (vm->methodArgumentCount() != 2 || !vm->isBytes(vm->stackValue(1)))
		{ vm->primitiveFail(); return; }
	logTo(stdout, vm->stackValue(1));
	vm->pop(2);
}
/* ConsolePlugin primitiveWrite:to: text fd -> self. No newline is added. */
static void consoleWriteTo(void)
{
	struct VirtualMachine *vm = sqGetInterpreterProxy();
	sqInt text = vm->stackValue(1);

	if (vm->methodArgumentCount() != 2 || !vm->isBytes(text)) { vm->primitiveFail(); return; }
	fflush(stdout);	/* keep the two streams in order */
	fwrite(vm->firstIndexableField(text), 1, vm->stSizeOf(text),
			vm->stackIntegerValue(0) == 2 ? stderr : stdout);
	vm->pop(2);
}
/* File names come as Smalltalk strings. */
static int nameArgument(sqInt oop, char *buf, size_t size)
{
	struct VirtualMachine *vm = sqGetInterpreterProxy();
	size_t n = vm->isBytes(oop) ? vm->stSizeOf(oop) : size;

	if (n >= size || memchr(vm->firstIndexableField(oop), 0, n)) return 0;
	memcpy(buf, vm->firstIndexableField(oop), n);
	buf[n] = 0;
	return 1;
}
/* Answer text, or the error text wrapped in a one-element Array. */
static void answerError(sqInt args, const char *why)
{
	struct VirtualMachine *vm = sqGetInterpreterProxy();
	sqInt text = vm->stringForCString(why), box;

	if (!text) { vm->primitiveFail(); return; }
	vm->pushRemappableOop(text);
	box = vm->instantiateClassindexableSize(vm->classArray(), 1);
	text = vm->popRemappableOop();
	if (!box) { vm->primitiveFail(); return; }
	vm->storePointerofObjectwithValue(0, box, text);
	vm->popthenPush(args + 1, box);
}
static sqInt newString(const char *bytes, size_t n)
{
	struct VirtualMachine *vm = sqGetInterpreterProxy();
	sqInt s = vm->instantiateClassindexableSize(vm->classString(), n);

	if (s && bytes) memcpy(vm->firstIndexableField(s), bytes, n);
	return s;
}
/* primitiveReadFile: name -> text. Fails when memory is short. */
static void consoleReadFile(void)
{
	struct VirtualMachine *vm = sqGetInterpreterProxy();
	char name[1024];
	FILE *f;
	long size;
	sqInt s;

	if (!nameArgument(vm->stackValue(0), name, sizeof name)) { answerError(1, "Not a file name"); return; }
	if (!(f = fopen(name, "rb"))) { answerError(1, strerror(errno)); return; }
	if (fseek(f, 0, SEEK_END) || (size = ftell(f)) < 0 || fseek(f, 0, SEEK_SET)) {
		answerError(1, strerror(errno));
	}
	else if (size > HEAP_BYTES / 2) answerError(1, "The file is too big for this memory");
	else if (!(s = newString(0, size))) vm->primitiveFail();
	else if (size && fread(vm->firstIndexableField(s), 1, size, f) != (size_t)size)
		answerError(1, errno ? strerror(errno) : "The file could not be read");
	else vm->popthenPush(2, s);
	fclose(f);
}
/* primitiveWriteFile:text:append: name text aBoolean -> self */
static void consoleWriteFile(void)
{
	struct VirtualMachine *vm = sqGetInterpreterProxy();
	char name[1024];
	sqInt text = vm->stackValue(1);
	size_t n;
	FILE *f;
	int bad;

	if (!vm->isBytes(text)) { vm->primitiveFail(); return; }
	if (!nameArgument(vm->stackValue(2), name, sizeof name)) { answerError(3, "Not a file name"); return; }
	if (!(f = fopen(name, vm->stackValue(0) == vm->trueObject() ? "ab" : "wb"))) {
		answerError(3, strerror(errno));
		return;
	}
	n = vm->stSizeOf(text);
	bad = fwrite(vm->firstIndexableField(text), 1, n, f) != n;
	if (fclose(f) || bad) answerError(3, strerror(errno));
	else vm->pop(3);
}
/* primitiveReadLine -> the next line without its end, or nil when there is no more.
 * Everything waits meanwhile, there is only one thread. */
static void consoleReadLine(void)
{
	struct VirtualMachine *vm = sqGetInterpreterProxy();
	static char *line;		/* kept if memory is short, so a retry sees it */
	static size_t room;
	static ssize_t n = -1;
	sqInt s;

	fflush(stdout);
	if (n < 0) n = getline(&line, &room, stdin);
	if (n < 0) { vm->popthenPush(1, vm->nilObject()); return; }
	while (n > 0 && (line[n - 1] == '\n' || line[n - 1] == '\r')) n--;
	if (!(s = newString(line, n))) { vm->primitiveFail(); return; }
	n = -1;
	vm->popthenPush(1, s);
}
static sqInt setInterpreter(struct VirtualMachine *vm) { return 1; }
#include "text.c"
#include "files.c"
/* A module exists if it exports setInterpreter. Two bytes of primitive metadata
 * follow each name's terminating NUL. */
static sqExport consoleExports[] = {
	{ "ConsolePlugin", "setInterpreter", (void *)setInterpreter },
	{ "ConsolePlugin", "primitiveLog:level:\000\000", (void *)consoleLogLevel },
	{ "ConsolePlugin", "primitiveWrite:to:\000\000", (void *)consoleWriteTo },
	{ "ConsolePlugin", "primitiveReadFile:\000\000", (void *)consoleReadFile },
	{ "ConsolePlugin", "primitiveWriteFile:text:append:\000\000", (void *)consoleWriteFile },
	{ "ConsolePlugin", "primitiveReadLine\000\000", (void *)consoleReadLine },
	{ 0, 0, 0 }
};
extern sqExport vm_exports[];
static sqExport os_exports[] = { { 0, 0, 0 } };
#ifdef DESKTOP
# define PLUGIN(name) extern sqExport name##_table[];
# include "plugins.h"
# undef PLUGIN
#endif
static sqExport *exportTable[] = { vm_exports, os_exports, consoleExports, textExports, filesExports,
#ifdef DESKTOP
# define PLUGIN(name) name##_table,
# include "plugins.h"
# undef PLUGIN
#endif
	0 };
sqExport **pluginExports = exportTable;
