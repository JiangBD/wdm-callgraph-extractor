# Building an x64 WDM Type Archive (`.gdt`) for Ghidra from the WDK Headers

Ghidra ships with a large Windows type archive (`windows_vs12_64.gdt`), but it is built from **user-mode** headers. It does not contain the **kernel-mode / WDM** types that every Windows driver uses, such as `DRIVER_OBJECT`, `DEVICE_OBJECT`, `IRP`, and `IO_STACK_LOCATION`. Without them, a decompiled `.sys` file is full of raw pointer arithmetic.

This guide shows how to build a reusable x64 Ghidra Data Type Archive (`.gdt`) by running Ghidra's built-in C parser on the WDK's `ntddk.h`, with a small shim header that works around a parser limitation. The result is a clean parse of **~17,700 data types** that you can open in any future driver project.

```c
// Before: DriverEntry with no kernel types (illustrative)
*(code **)(param_1 + 0x68) = FUN_140001100;
*(code **)(param_1 + 0xe0) = FUN_140001200;

// After: param_1 retyped as PDRIVER_OBJECT using the new archive
DriverObject->DriverUnload = FUN_140001100;
DriverObject->MajorFunction[0xe] = FUN_140001200;   // 0xe = IRP_MJ_DEVICE_CONTROL
```

---

## Contents

1. [Requirements](#requirements)
2. [Quick reference](#quick-reference)
3. [Step-by-step](#step-by-step)
4. [Verify the archive](#step-10--verify-the-archive)
5. [Apply it to a driver](#step-11--apply-it-to-a-driver)
6. [Reusing the archive](#reusing-the-archive)
7. [Troubleshooting](#troubleshooting)
8. [What went wrong the first time (and why)](#what-went-wrong-the-first-time-and-why)
9. [Limitations](#limitations)
10. [Appendix: full parse options](#appendix-full-parse-options)
11. [References](#references)

---

## Requirements

| Item | Notes |
|---|---|
| Windows machine | Paths below assume the default install locations. |
| **Windows Driver Kit (WDK)** | Must include the kernel-mode headers (`km\ntddk.h`, `km\wdm.h`). The Windows SDK on its own does **not** include the `km` folder. |
| **Ghidra** | A recent release that ships the `VisualStudio22_64.prf` parser profile. |
| An x64 driver (`.sys`) | Used to test the archive. Any x64 WDM driver works, including one you built yourself. |
| `assert_shim.h` | Included in this repo (or create it yourself in Step 2). |

**Tested with:**

| Component | Version |
|---|---|
| WDK | 10.0.28000.0 |
| Ghidra | *(add your version: Help → About Ghidra)* |

Placeholders used below:

- `<INC>` is your WDK include folder for one version, e.g. `C:\Program Files (x86)\Windows Kits\10\Include\10.0.28000.0`
- `<GHIDRA>` is your Ghidra install folder, e.g. `C:\ghidra_12.0_PUBLIC`

---

## Quick reference

If you already know Ghidra, this is the complete working configuration:

| Setting | Value |
|---|---|
| Menu | CodeBrowser → **File → Parse C Source…** |
| Base profile | `VisualStudio22_64.prf` (then **Save As** your own profile) |
| Source files (in this order) | 1. `assert_shim.h`  2. `<INC>\km\ntddk.h`. **Nothing else.** |
| Include paths (only these) | `<INC>\km`, `<INC>\km\crt`, `<INC>\shared` |
| Parse options | Keep the profile defaults and add `-D_KERNEL_MODE` |
| Architecture | `x86:LE:64:default`, compiler `windows` (set by the profile) |
| Output | **Parse to File…** → `wdm_x64.gdt` |
| "Archives currently open" prompt | **Use Open Archives** (with `windows_vs12_64` open) |
| Success looks like | `17684 Data Types added.` followed by a list of headers, with **no** "Encountered errors" block |

---

## Step-by-step

### Step 1: Find your WDK include folder

Open **PowerShell** and run:

```powershell
Get-ChildItem "C:\Program Files (x86)\Windows Kits\10\Include\*\km\ntddk.h"
```

This lists every installed version that has the kernel-mode headers. Example output:

```
    Directory: C:\Program Files (x86)\Windows Kits\10\Include\10.0.28000.0\km
```

The version folder (`10.0.28000.0` here) is your `<INC>`. If you see more than one, use the one that matches the WDK you build drivers with, which is usually the newest.

> If the command finds nothing, the WDK is either not installed or not in the default location. Version folders that have only `um`, `ucrt`, and `shared` come from the Windows SDK alone, which is not enough.

Write down these three folders. You will need them in Step 6:

```
<INC>\km
<INC>\km\crt
<INC>\shared
```

### Step 2: Create the shim header

Create a working folder, e.g. `C:\ghidra-wdm\`, and in it create a file named **`assert_shim.h`** with this content (or copy the one from this repo):

```c
#define C_ASSERT(e)
#define NT_ASSERT(e)
#define NT_ASSERTMSG(m, e)
```

> **Watch the extension.** Notepad may save it as `assert_shim.h.txt`. In File Explorer, turn on **View → Show → File name extensions** and make sure the file ends in `.h`.

**Why:** The WDK uses `C_ASSERT(...)` compile-time checks that expand to `typedef char __C_ASSERT__[(cond)?1:-1];`. Ghidra's parser fails on these. Defining the macros as empty removes them before parsing. They are only build-time checks, so no types are lost. See [What went wrong](#what-went-wrong-the-first-time-and-why) for details.

### Step 3: Open Ghidra with a Windows driver loaded

1. Start Ghidra, create or open a project, and import your x64 `.sys` file.
2. Open it in the **CodeBrowser** and let auto-analysis finish.
3. Make sure the **Data Type Manager** panel is visible (**Window → Data Type Manager**). It is usually docked at the bottom-left.
4. Check that **`windows_vs12_64`** is listed in it. Ghidra normally opens it automatically for Windows PE files.
   - If it isn't listed, click the **drop-down arrow** in the Data Type Manager's title bar → **Open File Archive…** → browse to
     `<GHIDRA>\Ghidra\Features\Base\data\typeinfo\win32\windows_vs12_64.gdt`

**Why:** In Step 9, Ghidra offers to link your new archive to the archives that are already open. Linking to `windows_vs12_64` keeps shared base types (`LIST_ENTRY`, `LARGE_INTEGER`, `UNICODE_STRING`, …) consistent with the types Ghidra has already applied to your program.

### Step 4: Open Parse C Source and load the base profile

1. In the CodeBrowser menu: **File → Parse C Source…**
2. In the profile drop-down at the top of the dialog, select **`VisualStudio22_64.prf`**.
   > There is no `windows_vs12_64.prf`. The archive and the parser profile have different names.
3. The dialog now shows the profile's source files, include paths, and parse options. They are set up for parsing **user-mode** `windows.h`. You will replace most of them in the next steps.
4. Use the dialog's **Save As** button to save a copy under a new name, e.g. `WDK_km_x64`. This keeps your changes and leaves the built-in profile untouched.

### Step 5: Set the source files

In the **Source files to parse** list:

1. **Remove every entry** the profile added.
2. Click **Add** (the `+` button) and add, in this order:
   1. `C:\ghidra-wdm\assert_shim.h`
   2. `<INC>\km\ntddk.h`
3. Make sure **`assert_shim.h` is first**. Use the up/down arrow buttons next to the list, or remove both and re-add them in the right order.

Do **not** add `wdm.h` separately, because `ntddk.h` already includes it.

**Why:** Ghidra parses every file in this list as one combined unit. The profile's user-mode headers (COM/OLE, etc.) are not needed for a driver, and they broke the parse (see [Troubleshooting](#troubleshooting)).

### Step 6: Set the include paths

In the **Include paths** list:

1. **Remove every entry** the profile added. They point to user-mode SDK and MSVC folders.
2. Add these three, in this order:
   ```
   <INC>\km
   <INC>\km\crt
   <INC>\shared
   ```
   Example with real paths:
   ```
   C:\Program Files (x86)\Windows Kits\10\Include\10.0.28000.0\km
   C:\Program Files (x86)\Windows Kits\10\Include\10.0.28000.0\km\crt
   C:\Program Files (x86)\Windows Kits\10\Include\10.0.28000.0\shared
   ```

**Why:** Kernel-mode code must use the kernel CRT headers in `km\crt`, not the user-mode CRT. In the successful parse, every header Ghidra opened came from these three folders.

### Step 7: Set the parse options

The **Parse Options** box is a single text area with one `-D` option per line.

1. **Keep everything the profile put there.** It already defines the x64 target, including `-D_AMD64_`, `-D_M_AMD64`, `-D_M_X64`, `-D_WIN64`, `-D_WIN32`, `-D_MSC_VER=1924`, `-DWINVER=0x0a00`, and `-D_WIN32_WINNT=0x0a00`.
2. Add one line at the end:
   ```
   -D_KERNEL_MODE
   ```

That is the only change. The full list that worked is in the [Appendix](#appendix-full-parse-options).

> Don't try to neutralize `C_ASSERT` here with `-DC_ASSERT(e)=`. In testing it had no effect, and the shim header from Step 2 is what fixed the problem.

### Step 8: Check the architecture and save the profile

1. If your Ghidra version shows a **program architecture** (language / compiler) field in the dialog, it should read **`x86:LE:64:default`** with the **`windows`** compiler. The `VisualStudio22_64` profile sets this. It controls pointer size (8 bytes) and `long` size (4 bytes), so a wrong value gives wrong struct layouts.
2. Click **Save** so the profile keeps all your changes.

### Step 9: Parse to File

1. Click **Parse to File…** and choose an output file, e.g. `C:\ghidra-wdm\wdm_x64.gdt`.
   > Use a **new file name for each attempt** (`wdm_x64_v2.gdt`, …). This way an old, empty archive can't be confused with a new one.
2. Ghidra asks:
   > *The following archives are currently open: windows_vs12_64 … the new archive will be dependent …*

   Choose **Use Open Archives**.
3. Wait for the parse to finish. **A successful result** looks like this:
   ```
   17684 Data Types added.

   PreProcessor Messages:
   C:\Program Files (x86)\Windows Kits\10\Include\10.0.28000.0\km\wdm.h
   C:\Program Files (x86)\Windows Kits\10\Include\10.0.28000.0\km\crt\excpt.h
   ...
   C:\Program Files (x86)\Windows Kits\10\Include\10.0.28000.0\shared\devpropdef.h
   ```
   It shows the type count and the list of headers it read. There is **no** `C Parser: Encountered errors during parse.` block. (The exact count may differ with another WDK version.)

Ghidra also writes a file named **`wdm_x64.gdt_CParser.out`** next to the archive. It contains the **preprocessed** source the parser actually read, and you will need it if you have to debug an error.

### Step 10: Verify the archive

1. **Check the file size** in File Explorer. A working archive is several **megabytes**. If `wdm_x64.gdt` is about **2 KB**, it is empty and the parse failed, even if the message reported thousands of types added.
2. **Open it in the CodeBrowser** if it isn't already listed in the Data Type Manager: drop-down arrow → **Open File Archive…** → select your `.gdt`. If an older, empty attempt is still listed, close it (right-click → Close Archive).
3. **Find the core types.** Type in the Data Type Manager's filter box at the bottom of the panel:
   - `DRIVER_OBJECT`, `DEVICE_OBJECT`, `IRP`, `IO_STACK_LOCATION`, `UNICODE_STRING`
   - and the pointer typedefs `PDRIVER_OBJECT`, `PDEVICE_OBJECT`, `PIRP`
4. **Check the layout.** Double-click `_DRIVER_OBJECT` to open it in the Structure Editor. On x64 you should see:

   | Check | Expected |
   |---|---|
   | Structure size | `0x150` (336 bytes) |
   | `DriverUnload` offset | `0x68` |
   | `MajorFunction` offset | `0x70`, an array of 28 pointers |

   If the size is different, the architecture was probably wrong (32-bit pointers). Fix Step 8 and parse again. To cross-check other structures, run `dt nt!_DRIVER_OBJECT` in WinDbg or look up the structure on the [Vergilius Project](https://www.vergiliusproject.com/).

### Step 11: Apply it to a driver

**Option A: apply all matching prototypes at once.**
In the Data Type Manager, right-click the `wdm_x64` archive → **Apply Function Data Types**. Ghidra applies the archive's function prototypes to every function in the program with a matching name, such as `IoCreateDevice`, `IoCreateSymbolicLink`, and `IofCompleteRequest`. The parameter types then carry through into the decompiler.

**Option B: retype key functions by hand.**

1. Find `DriverEntry`. Ghidra labels the PE entry point `entry`. In WDK-built drivers this is normally `GsDriverEntry`, which sets up the security cookie and then calls the real `DriverEntry`. (In KMDF drivers the call chain goes through `FxDriverEntry` first.)
2. In the Decompiler, right-click the function name → **Edit Function Signature**, and enter:
   ```c
   NTSTATUS DriverEntry(PDRIVER_OBJECT DriverObject, PUNICODE_STRING RegistryPath)
   ```
3. For IRP dispatch routines (the functions assigned to `DriverObject->MajorFunction[...]`):
   ```c
   NTSTATUS DispatchDeviceControl(PDEVICE_OBJECT DeviceObject, PIRP Irp)
   ```
   Once `Irp` is typed, the inline expansion of `IoGetCurrentIrpStackLocation(Irp)` shows up as `Irp->Tail.Overlay.CurrentStackLocation`, and you can type that local as `PIO_STACK_LOCATION`.

> If a `P…` typedef isn't recognized, write the pointer out (`DRIVER_OBJECT *`, `IRP *`). The decompiler output is the same. Types are only found if the archive is **open in this CodeBrowser window**.

---

## Reusing the archive

- The `.gdt` is a standalone file. In any future project with an x64 driver, open it with **Data Type Manager → Open File Archive…** and apply it as in Step 11. You don't need to parse again.
- Because of **Use Open Archives**, it depends on `windows_vs12_64`. That archive ships with every Ghidra install and is opened automatically for analyzed Windows PE files.
- Keep the saved parser profile (`WDK_km_x64`) so you can rebuild the archive quickly when you install a new WDK version.
- Ghidra's developer guide notes that a generated archive can be added to an installation by copying it into `<GHIDRA>\Ghidra\Features\Base\data\typeinfo`.

---

## Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `Encountered errors during parse` in **`shared\wtypesbase.h`**, `Possibly Undefined : DEFINE_ENUM_FLAG_OPERATORS` | The profile's user-mode (COM/OLE) headers are still in **Source files to parse**. | Leave only `assert_shim.h` and `ntddk.h` in the list (Step 5). |
| Error near `[` with `Possibly Undefined : 0x…U` and `Last Valid Datatype: char` | A `C_ASSERT` expansion: `typedef char __C_ASSERT__[...]`. | Add `assert_shim.h` and make sure it is **first** in the source list (Steps 2 and 5). |
| The error says `near line N` in a header, but that line looks harmless | `near line` is only an approximate pointer into the original header. The real position is `at line M`, which refers to the preprocessed **`.gdt_CParser.out`** file. | Open the `.out` file in VS Code or Notepad++ and go to line M, or search for the token named in the error. |
| `.gdt` is about **2 KB** and expands to nothing | The parse ended with errors and no usable types were saved. | Fix the error and parse again to a **new** file name. |
| Types don't appear in the Data Type Chooser or Edit Function Signature | The archive isn't open in this CodeBrowser window, or it's empty. | **Open File Archive…** in this window and check the file size. |
| `_DRIVER_OBJECT` is not `0x150` bytes | Wrong architecture or data organization. | Set `x86:LE:64:default` / `windows` (Step 8) and parse again. |
| The shim seems to do nothing | The file is really `assert_shim.h.txt`, or it is listed below `ntddk.h`. | Show file extensions, rename it, and move it to the top. |
| No "archives currently open" prompt | No archive was open because no Windows binary was loaded. | Do Step 3 first. |

---

## What went wrong the first time (and why)

Three parse attempts, each failing for a different reason:

1. **20,376 types reported, but the archive was 2 KB.** The parse stopped in `shared\wtypesbase.h` on `DEFINE_ENUM_FLAG_OPERATORS`. That header had nothing to do with drivers. It was pulled in by the user-mode source files that `VisualStudio22_64.prf` adds. A parse that ends with errors gave no usable archive, so the "types added" count was misleading.
   **Fix:** reduce the source list to `ntddk.h`.

2. **10,217 types, then an error inside `wdm.h`.** The `.out` file showed the failing line:
   ```c
   typedef char __C_ASSERT__[(0x0000000000000800UI64 < 0x1000)?1:-1];
   ```
   This is a `C_ASSERT` sanity check (here, near the pool-flag definitions). The parser appears to stop at the MSVC-specific `UI64` integer suffix: the error reports the token as `0x0000000000000800U`, with the `I64` part left over. Adding `-DC_ASSERT(e)=` to Parse Options gave exactly the same error at the same line. Defining the macro as empty in a header placed **before** `ntddk.h` fixed it.
   **Lesson:** the error's `near line` value points at the original header and was misleading. `at line` refers to the preprocessed `.out` file, and searching that file for the reported token found the real problem in one step.

3. **Clean parse: 17,684 types**, with the shim first in the source list and only the three kernel include paths.

---

## Limitations

- **x64 only.** A 32-bit archive would need x86 defines (`_X86_`, `_M_IX86`, no `_WIN64`/`_AMD64_`) and a 32-bit architecture (`x86:LE:32:default`). This has not been tested.
- **Windows 10 baseline API set.** With `_WIN32_WINNT=0x0a00` and no `NTDDI_VERSION`, `sdkddkver.h` defaults to the base Windows 10 `NTDDI` value. Declarations that the headers only enable for later versions are left out. Core structures such as `DRIVER_OBJECT` and `IRP` are not affected. To include newer APIs, add `-DNTDDI_VERSION=<value>` with a constant from `shared\sdkddkver.h` (untested).
- **`ntddk.h` only.** File-system and minifilter headers (`ntifs.h`, `fltKernel.h`) and KMDF types (`WDFDEVICE`, `WDFQUEUE`, … under `km\wdf\kmdf\<version>`) are not included. The same approach should extend to them by adding a source file and an include path, but this has not been tested.
- **Public headers only.** Structures that the WDK leaves opaque (e.g. the internals of `EPROCESS` or `KTHREAD`) are not defined. Use the Vergilius Project or WinDbg with symbols for those.
- **Licensing.** The generated `.gdt` is derived from Microsoft's WDK headers. Check the WDK license terms before publishing the `.gdt` file itself. This repo documents the process rather than redistributing the archive.

---

## Appendix: full parse options

These are the `VisualStudio22_64.prf` defaults (copied exactly, including their quirks) plus the one added line, `-D_KERNEL_MODE`, at the end:

```
-D_MSC_VER=1924
-D_INTEGRAL_MAX_BITS=64
-DWINVER=0x0a00
-D_WIN32_WINNT=0x0a00
-D_AMD64_
-D_M_AMD64
-D_M_X64
-D_WIN64
-D_WIN32
-D_USE_ATTRIBUTES_FOR_SAL
-D_CRTBLD
-D_OPENMP_NOFORCE_MANIFEST
-DSTRSAFE_LIB
-DSTRSAFE_LIB_IMPL
-DLPSKBINFO=LPARAM
-DCONST=const
-D_CRT_SECURE_NO_WARNINGS
-D_CRT_NONSTDC_NO_DEPRECATE
-D_CRT_NONSTDC_NO_WARNINGS
-D_CRT_OBSOLETE_NO_DEPRECATE
-D_ALLOW_KEYWORD_MACROS
-D_ASSERT_OK
-DSTRSAFE_NO_DEPRECATE
-D__possibly_notnullterminated
"-Dtype_info=\"void *\"",
-D_ThrowInfo=ThrowInfo
-D__unaligned=
-v0
-D__inner_checkReturn=
-DWINAPI_PARTITION_APP=1
-DWINAPI_PARTITION_SYSTEM=1
-DWINAPI_PARTITION_GAMES=1
-DSECURITY_WIN32
-D_KERNEL_MODE
```

---

## References

- Ghidra Developer Guide, "Building Data Type Archives": <https://github.com/NationalSecurityAgency/ghidra/blob/master/DevGuide.md>
- Ghidra API, `CParserUtils` (how parsing with open archives works): <https://ghidra.re/ghidra_docs/api/ghidra/app/util/cparser/C/CParserUtils.html>
- clearbluejar, *Everyday Ghidra: Creating Custom GDTs From Windows Headers (Part 2)*: <https://medium.com/@clearbluejar/everyday-ghidra-ghidra-data-types-creating-custom-gdts-from-windows-headers-part-2-39b8121e1d82>
- Cisco Talos, *Ghidra Data Type Archive for Windows Drivers* (a prebuilt alternative): <https://blog.talosintelligence.com/ghidra-data-type-archive-for-windows-drivers/>
- Vergilius Project (kernel structure layouts for each Windows build): <https://www.vergiliusproject.com/>
- Microsoft, *Download the Windows Driver Kit (WDK)*: <https://learn.microsoft.com/en-us/windows-hardware/drivers/download-the-wdk>
