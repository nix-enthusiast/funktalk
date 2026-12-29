/* Texts are bytes with UTF-8 in them. These primitives find the letters. A letter is one
 * code point. Bytes that are no UTF-8, from a binary file for example, do no harm: what
 * cannot start a letter belongs to the one before it. Included by sqWasm.c. */
#include <wctype.h>

typedef unsigned char byte;
#define CONTINUES(b) (((b) & 0xC0) == 0x80)

static byte *bytesOf(sqInt oop, size_t *n)
{
	struct VirtualMachine *vm = sqGetInterpreterProxy();
	if (!vm->isBytes(oop)) { vm->primitiveFail(); return 0; }
	*n = vm->stSizeOf(oop);
	return vm->firstIndexableField(oop);
}
static byte *nextLetter(byte *p, byte *end)
{
	for (p++; p < end && CONTINUES(*p); p++) ;
	return p;
}
/* Skips n letters, eight plain ones at a time. *left is how many were missing. */
static byte *skipLetters(byte *p, byte *end, size_t n, size_t *left)
{
	while (n && p < end) {
		unsigned long long eight;
		if (n > 8 && end - p > 8 && (memcpy(&eight, p, 8), !(eight & 0x8080808080808080ull)) && !CONTINUES(p[8])) p += 8, n -= 8;
		else p = nextLetter(p, end), n--;
	}
	*left = n;
	return p;
}
static void answerInteger(sqInt args, sqInt n)
{
	struct VirtualMachine *vm = sqGetInterpreterProxy();
	vm->popthenPush(args + 1, vm->integerObjectOf(n));
}
/* text -> how many letters */
static void textSize(void)
{
	size_t n, left;
	byte *p = bytesOf(sqGetInterpreterProxy()->stackValue(0), &n);
	if (!p) return;
	skipLetters(p, p + n, n, &left);
	answerInteger(0, n - left);
}
/* text from to -> the letters from..to. Fails if they are not all there. */
static void textFromTo(void)
{
	struct VirtualMachine *vm = sqGetInterpreterProxy();
	sqInt from = vm->stackIntegerValue(1), to = vm->stackIntegerValue(0), new;
	size_t n, left, start, size;
	byte *p = bytesOf(vm->stackValue(2), &n), *a, *b;

	if (vm->failed()) return;
	if (from < 1 || to < from) { vm->primitiveFail(); return; }
	a = skipLetters(p, p + n, from - 1, &left);
	if (!left) b = skipLetters(a, p + n, to - from + 1, &left);
	if (left) { vm->primitiveFail(); return; }
	start = a - p, size = b - a;
	if (!(new = newString(0, size))) { vm->primitiveFail(); return; }
	memcpy(vm->firstIndexableField(new), bytesOf(vm->stackValue(2), &n) + start, size);
	vm->popthenPush(3, new);
}
/* text i -> the letter that starts at byte i */
static void textLetterAt(void)
{
	struct VirtualMachine *vm = sqGetInterpreterProxy();
	sqInt i = vm->stackIntegerValue(0), new;
	size_t n, size;
	byte *p = bytesOf(vm->stackValue(1), &n);

	if (vm->failed()) return;
	if (i < 1 || i > n) { vm->primitiveFail(); return; }
	size = nextLetter(p + i - 1, p + n) - (p + i - 1);
	if (!(new = newString(0, size))) { vm->primitiveFail(); return; }
	memcpy(vm->firstIndexableField(new), bytesOf(vm->stackValue(1), &n) + i - 1, size);
	vm->popthenPush(2, new);
}
static byte *decode(byte *p, byte *end, long *code)
{
	int size = *p < 0x80 ? 1 : *p >= 0xC2 && *p < 0xE0 ? 2 : *p >= 0xE0 && *p < 0xF0 ? 3 : *p >= 0xF0 && *p < 0xF5 ? 4 : 0, i;
	static const long least[] = { 0, 0, 0x80, 0x800, 0x10000 };

	*code = -1;
	if (!size || end - p < size) return p + 1;
	long c = size == 1 ? *p : *p & 0x7F >> size;
	for (i = 1; i < size; i++) {
		if (!CONTINUES(p[i])) return p + 1;
		c = c << 6 | p[i] & 0x3F;
	}
	if (c < least[size] || c > 0x10FFFF || c >= 0xD800 && c < 0xE000) return p + 1;
	*code = c;
	return p + size;
}
static int encode(long c, byte *out)
{
	if (c < 0x80) { out[0] = c; return 1; }
	if (c < 0x800) { out[0] = 0xC0 | c >> 6; out[1] = 0x80 | c & 63; return 2; }
	if (c < 0x10000) { out[0] = 0xE0 | c >> 12; out[1] = 0x80 | c >> 6 & 63; out[2] = 0x80 | c & 63; return 3; }
	out[0] = 0xF0 | c >> 18; out[1] = 0x80 | c >> 12 & 63; out[2] = 0x80 | c >> 6 & 63; out[3] = 0x80 | c & 63;
	return 4;
}
/* text upper -> a text in capitals, or in small letters */
static size_t changeCase(byte *p, size_t n, int upper, byte *out)
{
	byte *end = p + n, *next, one[4];
	size_t size = 0;
	for (; p < end; p = next) {
		long c;
		int k = 1;
		next = decode(p, end, &c);
		if (c < 0) one[0] = *p;
		else k = encode(upper ? towupper(c) : towlower(c), one);
		if (out) memcpy(out + size, one, k);
		size += k;
	}
	return size;
}
static void textCase(void)
{
	struct VirtualMachine *vm = sqGetInterpreterProxy();
	int upper = vm->stackValue(0) == vm->trueObject();
	size_t n;
	byte *p = bytesOf(vm->stackValue(1), &n);
	sqInt new;

	if (!p) return;
	if (!(new = newString(0, changeCase(p, n, upper, 0)))) { vm->primitiveFail(); return; }
	p = bytesOf(vm->stackValue(1), &n);
	changeCase(p, n, upper, vm->firstIndexableField(new));
	vm->popthenPush(2, new);
}
/* text other -> 1 if it comes first, 2 if they are the same, 3 */
static void textOrder(void)
{
	struct VirtualMachine *vm = sqGetInterpreterProxy();
	size_t n, m;
	byte *a = bytesOf(vm->stackValue(1), &n), *b = bytesOf(vm->stackValue(0), &m);
	if (vm->failed()) return;
	int d = memcmp(a, b, n < m ? n : m);
	if (!d) d = n < m ? -1 : n > m;
	answerInteger(1, d < 0 ? 1 : d ? 3 : 2);
}
/* text part from -> the byte where part starts, at from or later, or 0 */
static void textFind(void)
{
	struct VirtualMachine *vm = sqGetInterpreterProxy();
	sqInt from = vm->stackIntegerValue(0);
	size_t n, m;
	byte *a = bytesOf(vm->stackValue(2), &n), *b = bytesOf(vm->stackValue(1), &m), *found;
	if (vm->failed()) return;
	found = from < 1 || from > n + 1 ? 0 : memmem(a + from - 1, n - from + 1, b, m);
	answerInteger(2, found ? found - a + 1 : 0);
}
/* text kind -> are there letters in it, and are all of them 1 letters, 2 digits, 3 spaces? */
static void textIs(void)
{
	struct VirtualMachine *vm = sqGetInterpreterProxy();
	sqInt kind = vm->stackIntegerValue(0);
	size_t n;
	byte *p = bytesOf(vm->stackValue(1), &n), *end;
	int all = 1;
	long c;

	if (vm->failed()) return;
	for (end = p + n; p < end && all; ) {
		p = decode(p, end, &c);
		all = c >= 0 && (kind == 1 ? iswalpha(c) : kind == 2 ? c >= '0' && c <= '9' : iswspace(c));
	}
	vm->popthenPush(2, n && all ? vm->trueObject() : vm->falseObject());
}
/* text -> the number of its first letter in Unicode */
static void textCode(void)
{
	size_t n;
	long c;
	byte *p = bytesOf(sqGetInterpreterProxy()->stackValue(0), &n);
	if (!p) return;
	if (!n || (decode(p, p + n, &c), c < 0)) { sqGetInterpreterProxy()->primitiveFail(); return; }
	answerInteger(0, c);
}
/* number -> the letter */
static void textFromCode(void)
{
	struct VirtualMachine *vm = sqGetInterpreterProxy();
	sqInt c = vm->stackIntegerValue(0), new;
	byte one[4];
	if (vm->failed()) return;
	if (c < 0 || c > 0x10FFFF || c >= 0xD800 && c < 0xE000 || !(new = newString(one, encode(c, one)))) { vm->primitiveFail(); return; }
	vm->popthenPush(1, new);
}
/* text -> ByteArray */
static void textBytes(void)
{
	struct VirtualMachine *vm = sqGetInterpreterProxy();
	size_t n;
	sqInt new;
	if (!bytesOf(vm->stackValue(0), &n)) return;
	if (!(new = vm->instantiateClassindexableSize(vm->classByteArray(), n))) { vm->primitiveFail(); return; }
	memcpy(vm->firstIndexableField(new), bytesOf(vm->stackValue(0), &n), n);
	vm->popthenPush(1, new);
}
/* ByteArray -> text. Fails if it is no UTF-8. */
static void textFromBytes(void)
{
	struct VirtualMachine *vm = sqGetInterpreterProxy();
	size_t n;
	sqInt new;
	long c;
	byte *p = bytesOf(vm->stackValue(0), &n), *end;
	if (!p) return;
	for (end = p + n; p < end; ) {
		p = decode(p, end, &c);
		if (c < 0) { vm->primitiveFail(); return; }
	}
	if (!(new = newString(0, n))) { vm->primitiveFail(); return; }
	memcpy(vm->firstIndexableField(new), bytesOf(vm->stackValue(0), &n), n);
	vm->popthenPush(1, new);
}
static sqExport textExports[] = {
	{ "TextPlugin", "setInterpreter", (void *)setInterpreter },
	{ "TextPlugin", "primitiveSize\000\000", (void *)textSize },
	{ "TextPlugin", "primitiveFrom:to:\000\000", (void *)textFromTo },
	{ "TextPlugin", "primitiveLetterAt:\000\000", (void *)textLetterAt },
	{ "TextPlugin", "primitiveCase:\000\000", (void *)textCase },
	{ "TextPlugin", "primitiveOrder:\000\000", (void *)textOrder },
	{ "TextPlugin", "primitiveFind:from:\000\000", (void *)textFind },
	{ "TextPlugin", "primitiveIs:\000\000", (void *)textIs },
	{ "TextPlugin", "primitiveCode\000\000", (void *)textCode },
	{ "TextPlugin", "primitiveFromCode\000\000", (void *)textFromCode },
	{ "TextPlugin", "primitiveBytes\000\000", (void *)textBytes },
	{ "TextPlugin", "primitiveFromBytes\000\000", (void *)textFromBytes },
	{ 0, 0, 0 }
};
