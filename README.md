# wdm-callgraph-extractor
PyGhidra static analysis script to extract x64 Windows WDM driver IRP dispatch call graphs, decompiled C, and compact ASM.
# Windows x64 WDM Driver Call-Graph Extractor

A lightweight **PyGhidra** static analysis script for reverse engineering compiled x64 Windows Kernel Mode Drivers (`.sys`). Given a target **IRP dispatch handler** (e.g., `IRP_MJ_DEVICE_CONTROL`), the tool traverses its reachable execution paths and exports the complete function call graph alongside decompiled C pseudocode and compact x64 assembly into a single Markdown report.

---

## Why This Exists

Auditing Windows WDM drivers for privilege escalation or **BYOVD (Bring Your Own Vulnerable Driver)** bugs typically starts by locating user-to-kernel entry points (`DriverObject->MajorFunction`) and tracing how untrusted user-mode buffers flow into privileged kernel APIs.

Doing this manually inside Ghidra requires repeatedly jumping across nested helper routines and losing track of context. This tool automates context extraction from a chosen dispatch handler so an analyst—or a downstream static analysis / LLM triage pipeline—can inspect the entire reachable attack surface in one structured file.

## Key Features

* **Automated Call-Graph Traversal (BFS):** Walks all internal callees starting from a selected entry function using breadth-first search with cycle detection (`visited` tracking) and optional depth limiting (`MAX_DEPTH`).
* **Thunk Resolution & Kernel API Tagging:** Unwraps jump thunks and clearly labels imported kernel APIs (marked `EXTERNAL`, such as `IoCompleteRequest` or `MmMapIoSpace`) without attempting to recurse outside the driver binary.
* **Dual-View Function Export:** Dumps both Ghidra's **decompiled C** output and a **cleaned x64 assembly listing** (retaining branch target labels `loc_<addr>` and inline resolved `CALL` symbol annotations to reduce visual noise).
* **Single-File Portable Output:** Produces a clean, version-controllable Markdown report (`callgraph_<driver_name>.md`) saved directly to the active Ghidra project directory.

## Workflow

```text
[1. Load x64 .sys in Ghidra]
             │
             ▼
[2. Locate IRP Dispatch Handler in DriverEntry]
             │
             ▼
[3. Run wdm_callgraph_extractor.py via PyGhidra]
             │
             ▼
[4. Output: Call Graph + Decompiled C + Compact x64 ASM (.md)]
```
## Bonus: Custom x64 WDM Type Archive (`.gdt`) for Clean Decompilation

By default, Ghidra does not ship with Windows Kernel Mode Driver (WDM) structure definitions. Without them, decompiled `.sys` drivers collapse into raw byte offsets and guessed pointer arithmetic (e.g., `*(longlong *)(param_1 + 0x70)`), making exported pseudocode slow to audit.

To solve this, this project includes a workflow for building a **reusable x64 WDM Ghidra Data Type Archive (`.gdt`)**:
* **WDK Header Parsing with a Compatibility Shim:** Parses the official Windows Driver Kit's `ntddk.h` through Ghidra's C Parser using a lightweight shim header to resolve MSVC-specific macros and compiler intrinsics.
* **Accurate Kernel Type Recovery:** Restores standard kernel structs—such as `DRIVER_OBJECT`, `DEVICE_OBJECT`, `IRP`, and `IO_STACK_LOCATION`—directly inside Ghidra's decompiler.
* **Cleaner Call-Graph Reports:** Applying the `.gdt` archive before running `wdm_callgraph_extractor.py` ensures that every function exported in the final Markdown report shows readable Windows kernel types instead of raw offsets.

👉 **Reproduce it on your machine:** Follow the step-by-step setup guide in [`docs/build-wdm-gdt.md`](docs/build-wdm-gdt.md).
