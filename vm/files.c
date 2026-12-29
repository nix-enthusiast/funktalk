/* What std has and core has not: folders, parts of files, the environment, and numbers that
 * nobody can guess. Names are looked up as WASI allows it, so only below the folders that the
 * program was given. Problems are answered as in primitiveReadFile:. Included by sqWasm.c. */
#include <dirent.h>
#include <sys/stat.h>
#include <unistd.h>
#include <wasi/api.h>

static int fileName(int args, int at, char name[1024])
{
	if (nameArgument(sqGetInterpreterProxy()->stackValue(at), name, 1024)) return 1;
	answerError(args, "Not a file name");
	return 0;
}
static void answerText(int args, const char *bytes, size_t n)
{
	sqInt s = newString(bytes, n);
	if (s) sqGetInterpreterProxy()->popthenPush(args + 1, s);
	else sqGetInterpreterProxy()->primitiveFail();
}
/* name -> what is in the folder, a slash behind each, which no name can have in it */
static void filesList(void)
{
	char name[1024], *all = 0, *more;
	size_t used = 0, room = 0, n;
	struct dirent *e;
	DIR *d;

	if (!fileName(1, 0, name)) return;
	if (!(d = opendir(name))) { answerError(1, strerror(errno)); return; }
	while ((e = readdir(d))) {
		if (!strcmp(e->d_name, ".") || !strcmp(e->d_name, "..")) continue;
		n = strlen(e->d_name);
		if (used + n + 1 > room) {
			if (!(more = realloc(all, room = room * 2 + n + 256))) break;
			all = more;
		}
		memcpy(all + used, e->d_name, n);
		used += n;
		all[used++] = '/';
	}
	closedir(d);
	if (e) answerError(1, "The list is too long for this memory");
	else answerText(1, all, used);
	free(all);
}
/* name -> 'folder 0 1798000000': what it is, how many bytes, and when it changed */
static void filesAbout(void)
{
	char name[1024], out[64];
	struct stat s;

	if (!fileName(1, 0, name)) return;
	if (stat(name, &s)) { answerError(1, strerror(errno)); return; }
	answerText(1, out, snprintf(out, sizeof out, "%s %lld %lld", S_ISDIR(s.st_mode) ? "folder" : "file",
			(long long)s.st_size, (long long)s.st_mtime));
}
/* name other what -> self. what: 0 makes a folder, 1 removes, 2 renames to other */
static void filesChange(void)
{
	struct VirtualMachine *vm = sqGetInterpreterProxy();
	char name[1024], other[1024];
	sqInt what = vm->stackIntegerValue(0);
	struct stat s;
	int bad;

	if (vm->failed() || !fileName(3, 2, name) || !fileName(3, 1, other)) return;
	bad = what == 0 ? mkdir(name, 0777) : what == 2 ? rename(name, other)
		: stat(name, &s) || (S_ISDIR(s.st_mode) ? rmdir(name) : unlink(name));
	if (bad) answerError(3, strerror(errno));
	else vm->pop(3);
}
/* name start count -> that many bytes from there on, as text. Fewer at the end. start is from 0
 * and may be a float, since files can be larger than small integers. */
static void filesPart(void)
{
	struct VirtualMachine *vm = sqGetInterpreterProxy();
	char name[1024];
	sqInt count = vm->stackIntegerValue(0), s;
	double start = vm->floatValueOf(vm->stackValue(1));
	struct stat about;
	FILE *f;

	if (vm->failed() || !fileName(3, 2, name)) return;
	if (!(f = fopen(name, "rb"))) { answerError(3, strerror(errno)); return; }
	if (fstat(fileno(f), &about) || fseeko(f, (off_t)start, SEEK_SET)) answerError(3, strerror(errno));
	else {
		if (start + count > about.st_size) count = start < about.st_size ? about.st_size - start : 0;
		if (!(s = newString(0, count))) vm->primitiveFail();
		else if (count && fread(vm->firstIndexableField(s), 1, count, f) != (size_t)count)
			answerError(3, errno ? strerror(errno) : "The file could not be read");
		else vm->popthenPush(4, s);
	}
	fclose(f);
}
/* -> NAME=value, a zero byte behind each. This asks WASI itself, for the C library would copy
 * everything into its own small memory first, and end the program if it does not fit. */
static void environmentAll(void)
{
	struct VirtualMachine *vm = sqGetInterpreterProxy();
	__wasi_size_t count = 0, size = 0;
	sqInt list, s;

	if (__wasi_environ_sizes_get(&count, &size)
	 || !(list = vm->instantiateClassindexableSize(vm->classByteArray(), count * sizeof(byte *) + 1))) { vm->primitiveFail(); return; }
	vm->pushRemappableOop(list);
	s = newString(0, size);
	list = vm->popRemappableOop();
	if (!s || (count && __wasi_environ_get(vm->firstIndexableField(list), vm->firstIndexableField(s)))) vm->primitiveFail();
	else vm->popthenPush(1, s);
}
/* count -> that many bytes from the system's source of randomness */
static void entropyBytes(void)
{
	struct VirtualMachine *vm = sqGetInterpreterProxy();
	sqInt count = vm->stackIntegerValue(0), i, s;
	char *to;

	if (vm->failed() || count < 0 || !(s = newString(0, count))) { vm->primitiveFail(); return; }
	to = vm->firstIndexableField(s);
	for (i = 0; i < count; i += 256)
		if (getentropy(to + i, count - i < 256 ? count - i : 256)) { vm->primitiveFail(); return; }
	vm->popthenPush(2, s);
}
static sqExport filesExports[] = {
	{ "HostPlugin", "setInterpreter", (void *)setInterpreter },
	{ "HostPlugin", "primitiveList:\000\000", (void *)filesList },
	{ "HostPlugin", "primitiveAbout:\000\000", (void *)filesAbout },
	{ "HostPlugin", "primitiveChange:to:what:\000\000", (void *)filesChange },
	{ "HostPlugin", "primitivePart:from:count:\000\000", (void *)filesPart },
	{ "HostPlugin", "primitiveEnvironment\000\000", (void *)environmentAll },
	{ "HostPlugin", "primitiveEntropy:\000\000", (void *)entropyBytes },
	{ 0, 0, 0 }
};
