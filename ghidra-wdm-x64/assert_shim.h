/*
 * assert_shim.h
 *
 * Put this file FIRST in Ghidra's "Parse C Source" source-file list, above ntddk.h.
 *
 * The WDK uses compile-time assertions (C_ASSERT) that expand to array typedefs such as
 *     typedef char __C_ASSERT__[(0x0000000000000800UI64 < 0x1000)?1:-1];
 * Ghidra's C parser cannot handle these, so the parse fails. Defining the assertion
 * macros as empty removes them before the parser sees them. They are build-time checks
 * only, so no type information is lost.
 */
#define C_ASSERT(e)
#define NT_ASSERT(e)
#define NT_ASSERTMSG(m, e)
