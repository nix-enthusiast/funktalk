/* Platform header for the single-threaded WebAssembly (WASI) port. */
#pragma once
#include <stdio.h>
#include <setjmp.h>
#define sqOSThread void *
#define ioCurrentOSThread() ((void *)1)
#define ioOSThreadsEqual(a, b) ((a) == (b))
#include "sqImageFileAccess.h"
#define sqFTruncate(f, size) ftruncate(fileno(f), size)	/* for FilePlugin */
