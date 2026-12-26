/* The stack VM only longjmps to recover from exceptions in foreign calls, and
 * this port has none. Trapping keeps us off the Wasm exception proposal.
 * Functions rather than macros: sqSetjmpShim.h undefines macros. */
#pragma once
typedef int jmp_buf[1];
typedef int sigjmp_buf[1];
static inline int _setjmp(jmp_buf b) { return 0; }
static inline _Noreturn void _longjmp(jmp_buf b, int v) { __builtin_trap(); }
#define setjmp _setjmp
#define longjmp _longjmp
