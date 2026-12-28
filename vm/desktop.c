/* A screen, a mouse and a keyboard for images that want them, such as Squeak
 * and Cuis. sqWasm.c includes this when built with DESKTOP=1.
 *
 * They are files, so that the same module runs in a browser and in a terminal:
 *   /funktalk/screen  the VM appends what changed: six int32 (width and height of
 *                     the screen, then left, top, right, bottom) and the pixels of
 *                     that part, 32 bits each, 0xAARRGGBB
 *   /funktalk/events  the host appends eight int32 for each event, as in
 *                     sqInputEvent. Type 100 is a new size of the screen.
 */
#include <fcntl.h>
#include <unistd.h>

/* ---- memory: a list of segments, for these images are big and keep growing. Spur
 * wants each one above those it has. Wasm cannot give memory back, so it is kept. */
static struct { char *start; usqInt size; } spare[256];
static int spares;

static char *segment(usqInt size, char *above)
{
	char *p, *start;
	int i;

	size = size + 65535 & ~65535;
	for (i = 0; i < spares; i++) {
		if (spare[i].start >= above && spare[i].size >= size) {
			p = spare[i].start;
			spare[i].start += size;
			spare[i].size -= size;
			if (!spare[i].size) spare[i] = spare[--spares];
			return p;
		}
	}
	return (start = sbrk(size)) == (char *)-1 ? 0 : start;
}
usqInt sqAllocateMemory(usqInt minHeapSize, usqInt desiredHeapSize) { return (usqInt)segment(desiredHeapSize, 0); }
void *allocateMemoryMinimumImageFileHeaderSize(sqInt desired, sqInt minimum, sqImageFile f, sqInt hdr)
{ return segment(desired, 0); }
void *sqAllocateMemorySegmentOfSizeAboveAllocatedSizeInto(usqInt size, void *min, usqInt *got)
{
	*got = size + 65535 & ~65535;
	return segment(size, min);
}
void sqDeallocateMemorySegmentAtOfSize(void *addr, sqInt sz)
{
	if (spares < 256) {
		spare[spares].start = addr;
		spare[spares++].size = sz + 65535 & ~65535;
	}
}

/* ---- screen and input ---- */

#define EVENT_RESIZE 100
#define QUEUE 256
static int queue[QUEUE][8], queued, taken;
static int eventsFile = -2, screenFile = -2;
static int inputSemaphore, screenWidth = 1024, screenHeight = 768;

static void readEvents(void)
{
	extern sqInt signalSemaphoreWithIndex(sqInt);
	int e[8], fresh = 0;

	if (eventsFile == -2) eventsFile = open("/funktalk/events", O_RDONLY);
	if (eventsFile < 0) return;
	while (queued - taken < QUEUE && read(eventsFile, e, sizeof e) == sizeof e) {
		if (e[0] == EVENT_RESIZE) {
			screenWidth = e[2];
			screenHeight = e[3];
			continue;
		}
		e[1] = ioMSecs() & 0x1FFFFFFF;
		memcpy(queue[queued++ % QUEUE], e, sizeof e);
		fresh = 1;
	}
	if (fresh && inputSemaphore) signalSemaphoreWithIndex(inputSemaphore);
}

sqInt ioProcessEvents(void) { readEvents(); return 0; }
sqInt ioSetInputSemaphore(sqInt i) { inputSemaphore = i; return 1; }
sqInt ioGetNextEvent(sqInputEvent *e)
{
	int i, *to = (int *)e;

	if (taken == queued) readEvents();
	memset(e, 0, sizeof *e);
	if (taken == queued) return 0;
	_Static_assert(sizeof *e >= 8 * sizeof(int), "eight fields");
	for (i = 0; i < 8; i++) to[i] = queue[taken % QUEUE][i];
	taken++;
	return 0;
}

sqInt ioScreenSize(void) { readEvents(); return screenWidth << 16 | screenHeight; }
sqInt ioScreenDepth(void) { return 32; }
double ioScreenScaleFactor(void) { return 1.0; }
sqInt ioHasDisplayDepth(sqInt d) { return d == 32; }

static void sendScreen(void *from, size_t n)
{
	while (n > 0) {
		ssize_t done = write(screenFile, from, n);
		if (done <= 0) return;
		from = (char *)from + done;
		n -= done;
	}
}

sqInt ioShowDisplay(sqInt bits, sqInt w, sqInt h, sqInt d, sqInt l, sqInt r, sqInt t, sqInt b)
{
	static unsigned out[32768];	/* few and big writes, every write leaves the VM */
	unsigned *pixels = (unsigned *)bits, *to = out;
	int x, y;

	if (l < 0) l = 0;
	if (t < 0) t = 0;
	if (r > w) r = w;
	if (b > h) b = h;
	if (d != 32 || l >= r || t >= b) return 0;
	if (screenFile == -2) screenFile = open("/funktalk/screen", O_WRONLY | O_CREAT | O_APPEND, 0644);
	if (screenFile < 0) return 0;
	*to++ = w; *to++ = h; *to++ = l; *to++ = t; *to++ = r; *to++ = b;
	for (y = t; y < b; y++) {
		for (x = l; x < r;) {
			int n = out + 32768 - to;
			if (n > r - x) n = r - x;
			memcpy(to, pixels + y * w + x, n * 4);
			to += n;
			x += n;
			if (to == out + 32768) { sendScreen(out, sizeof out); to = out; }
		}
	}
	sendScreen(out, (char *)to - (char *)out);
	return 0;
}

/* The clipboard is a third file, /funktalk/clipboard. */
static char clip[65536];
sqInt clipboardSize(void)
{
	int f = open("/funktalk/clipboard", O_RDONLY);
	ssize_t n = f < 0 ? 0 : read(f, clip, sizeof clip);
	if (f >= 0) close(f);
	return n < 0 ? 0 : n;
}
sqInt clipboardReadIntoAt(sqInt n, sqInt b, sqInt i)
{
	if (n > sizeof clip) n = sizeof clip;
	memcpy((char *)b + i, clip, n);
	return n;
}
sqInt clipboardWriteFromAt(sqInt n, sqInt b, sqInt i)
{
	int f = open("/funktalk/clipboard", O_WRONLY | O_CREAT | O_TRUNC, 0644);
	char *from = (char *)b + i;
	sqInt left = n;

	if (f < 0) return 0;
	while (left > 0) {
		ssize_t done = write(f, from, left);
		if (done <= 0) break;
		from += done;
		left -= done;
	}
	close(f);
	return n;
}

/* For FilePlugin. File names are UTF-8 on both sides. */
static int copyPath(char *from, int n, char *to, int room, int end)
{
	if (n > room - end) n = room - end;
	memcpy(to, from, n);
	if (end) to[n] = 0;
	return n;
}
int sq2uxPath(char *from, int n, char *to, int room, int end) { return copyPath(from, n, to, room, end); }
int ux2sqPath(char *from, int n, char *to, int room, int end) { return copyPath(from, n, to, room, end); }
