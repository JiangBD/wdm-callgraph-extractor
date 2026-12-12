# Exports Call Graph, Decompilation, and Assembly for a target function and its callees.
# @category AI_Export
# @runtime PyGhidra
# @category WindowsKernel
# @runtime PyGhidra

import os
from collections import deque
from ghidra.app.decompiler import DecompInterface

# ================= CONFIGURATION =================

TARGET_FUNC_NAME = None  # Optional override (e.g., "FUN_140001080"); None = use cursor
TARGET_ADDRESS   = None  # Optional fallback hex address
MAX_DEPTH        = None  # None = full call graph; set an int (e.g., 2) to bound depth

BIN_NAME = os.path.splitext(currentProgram.getName())[0]
PROJECT_DIR = str(state.getProject().getProjectLocator().getProjectDir())
OUTPUT_FILE = os.path.join(PROJECT_DIR, f"callgraph_{BIN_NAME}.md")

def get_target_function(prog, name, addr_str):
    # 1. Prefer the function currently selected in Ghidra
    if not name and not addr_str and currentAddress is not None:
        func = getFunctionContaining(currentAddress)
        if func:
            return func

    fm = prog.getFunctionManager()
    if name:
        funcs = getGlobalFunctions(name)
        if funcs:
            return funcs[0]
    if addr_str:
        addr = prog.getAddressFactory().getAddress(addr_str)
        if addr:
            return fm.getFunctionAt(addr)
    return None

def get_assembly_listing(prog, func):
    """Compact assembly: only shows addresses for jump targets and resolves CALL names."""
    listing = prog.getListing()
    fm = prog.getFunctionManager()
    instructions = listing.getInstructions(func.getBody(), True)
    
    asm_lines = []
    for instr in instructions:
        # 1. Only print address label if a JMP/branch actually lands here
        if instr.getReferenceIteratorTo().hasNext():
            asm_lines.append(f"loc_{instr.getAddress()}:")
            
        line = f"  {instr.toString()}"
        
        # 2. If this instruction CALLs a helper function, append the function's name
        if instr.getFlowType().isCall():
            flows = instr.getFlows()
            if flows:
                callee = fm.getFunctionAt(flows[0])
                if callee:
                    line += f"  ; -> {callee.getName()}"
                    
        asm_lines.append(line)
    return "\n".join(asm_lines)

def get_decompilation(decomp_interface, func, timeout=60):
    """Decompiles a function and returns the raw C code."""
    res = decomp_interface.decompileFunction(func, timeout, monitor)
    if res and res.decompileCompleted():
        decomp_func = res.getDecompiledFunction()
        if decomp_func:
            return decomp_func.getC()
    return "// Decompilation failed or timed out."

def main():
    root_func = get_target_function(currentProgram, TARGET_FUNC_NAME, TARGET_ADDRESS)
    if not root_func:
        print(f"[!] Could not find function {TARGET_FUNC_NAME} at {TARGET_ADDRESS}")
        return

    # Initialize the Decompiler
    decomp = DecompInterface()
    decomp.openProgram(currentProgram)

    # BFS Traversal to build Call Graph and collect unique functions
    # Queue stores tuples of: (Function, current_depth)
    queue = deque([(root_func, 0)])
    visited = {root_func.getEntryPoint(): root_func}
    call_graph = {}  # { caller_name: [callee_name, ...] }
    ordered_funcs = []

    print(f"[*] Traversing call graph starting at {root_func.getName()} (Max Depth: {MAX_DEPTH})...")

    while queue and not monitor.isCancelled():
        curr_func, depth = queue.popleft()
        ordered_funcs.append((curr_func, depth))
        
        caller_label = f"{curr_func.getName()} (0x{curr_func.getEntryPoint()})"
        call_graph[caller_label] = []

        # Get all functions called by curr_func
        called_funcs = curr_func.getCalledFunctions(monitor)
        for callee in called_funcs:
            # Resolve thunks if desired (e.g., jump stubs)
            if callee.isThunk():
                callee = callee.getThunkedFunction(True)

            callee_type = "EXTERNAL" if callee.isExternal() else f"0x{callee.getEntryPoint()}"
            callee_label = f"{callee.getName()} ({callee_type})"
            call_graph[caller_label].append(callee_label)

            # Only queue internal functions within MAX_DEPTH that haven't been visited
            if not callee.isExternal() and depth < MAX_DEPTH:
                entry = callee.getEntryPoint()
                if entry not in visited:
                    visited[entry] = callee
                    queue.append((callee, depth + 1))

    # Write everything to a structured Markdown file for the AI Assistant
    print(f"[*] Extracting decompilation and assembly for {len(ordered_funcs)} functions...")
    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        f.write(f"# Reverse Engineering Context: `{root_func.getName()}`\n\n")
        
        # 1. Write the Call Graph
        f.write("## 1. Function Call Graph\n```text\n")
        for caller, callees in call_graph.items():
            f.write(f"{caller}\n")
            if callees:
                for c in sorted(callees):
                    f.write(f"  └──> {c}\n")
            else:
                f.write("  └──> (Leaf function / No calls)\n")
        f.write("```\n\n---\n\n")

        # 2. Write Decompilation & Assembly for each function
        f.write("## 2. Function Details (Decompilation & Assembly)\n\n")
        for func, depth in ordered_funcs:
            if monitor.isCancelled():
                break
            
            func_name = func.getName()
            entry_addr = func.getEntryPoint().toString()
            
            print(f"    -> Processing {func_name} @ 0x{entry_addr} (Depth {depth})")
            c_code = get_decompilation(decomp, func)
            asm_code = get_assembly_listing(currentProgram, func)

            f.write(f"### Function: `{func_name}` (Entry: `0x{entry_addr}`, Call Depth: {depth})\n\n")
            f.write("#### Decompiled C\n```c\n")
            f.write(c_code.strip() + "\n```\n\n")
            f.write("#### Assembly Listing\n```x86asm\n")
            f.write(asm_code + "\n```\n\n---\n\n")

    decomp.dispose()
    print(f"[+] Done! Exported full context to: {OUTPUT_FILE}")

if __name__ == "__main__":
    main()
