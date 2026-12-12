# Build an x64 WDM type archive for Ghidra

This guide builds a reusable Ghidra data type archive (`.gdt`) from the Windows Driver Kit (WDK) headers. It gives you types such as `DRIVER_OBJECT`, `DEVICE_OBJECT`, and `IRP` to apply while analyzing x64 Windows Driver Model (WDM) drivers.

**Prerequisites.** Ghidra on Windows with the `VisualStudio22_64.prf` parse profile, an installed WDK and matching Windows SDK, and an x64 `.sys` file you can use to verify the archive. The original parse used WDK `10.0.28000.0`. Substitute your installed version in the paths below.

## 1. Find the WDK headers

Open File Explorer and paste `C:\Program Files (x86)\Windows Kits\10\Include` into the address bar. Open the version folder that contains `km\ntddk.h` and `km\wdm.h`, preferably the kit version used to build your driver. If your kit is installed elsewhere, use its actual `Include` directory. [Microsoft’s WDK and SDK version guidance](https://learn.microsoft.com/en-us/windows-hardware/drivers/download-the-wdk)

Confirm these three directories exist under the same version folder.

```text
C:\Program Files (x86)\Windows Kits\10\Include\10.0.28000.0\km
C:\Program Files (x86)\Windows Kits\10\Include\10.0.28000.0\shared
C:\Program Files (x86)\Windows Kits\10\Include\10.0.28000.0\km\crt
```

## 2. Create the parser shim

Save the following as plain text in a writable folder, for example `C:\Users\<you>\Documents\ghidra-wdm\assert_shim.h`. In Notepad’s **Save As** dialog, choose **All files** so the filename ends in `.h`.

```c
#define C_ASSERT(e)
#define NT_ASSERT(e)
#define NT_ASSERTMSG(m,e)
```

The shim suppresses assertion macro expansions during Ghidra’s header parse. Keep it separate from your driver sources and use the installed WDK headers as they are.

## 3. Configure Ghidra’s C parser

1. Import your x64 `.sys` as a **Portable Executable (PE)**, open it in **CodeBrowser**, and run auto-analysis when prompted. Open **Window → Data Type Manager** if the panel is hidden. Check that `windows_vs12_64` is open. You can open it from the panel’s **Standard Archive** menu if needed.
2. In CodeBrowser, choose **File → Parse C Source…** and select `VisualStudio22_64.prf` in the **Parse Configuration** dropdown. If the dialog offers an architecture selector, use x86 64-bit little-endian (`x86:LE:64:default`) with **Visual Studio** (compiler ID `windows`). [Ghidra archive build documentation](https://github.com/NationalSecurityAgency/ghidra/blob/master/DevGuide.md#building-data-type-archives) · [Ghidra x86 language definitions](https://github.com/NationalSecurityAgency/ghidra/blob/master/Ghidra/Processors/x86/data/languages/x86.ldefs)
3. Clear the **Source Files to Parse** list. Add the two files below with the **+** button, in this order. Use the up arrow if you need to move the shim to the top. `ntddk.h` pulls in `wdm.h` through its includes. [Ghidra C parser help](https://github.com/NationalSecurityAgency/ghidra/blob/master/Ghidra/Features/Base/src/main/help/help/topics/CParserPlugin/CParser.htm)

   1. Your `assert_shim.h`
   2. `<WDK version folder>\km\ntddk.h`

4. Add the three directories from step 1 to **Include Paths** in the order shown. Remove stale paths from the template so Ghidra resolves the headers from your installed kit. If your dialog has no separate **Include Paths** list, use one `-I` line per directory in **Parse Options**, following the profile’s existing syntax.
5. Keep the profile’s **Parse Options**, including `-D_AMD64_`, `-D_M_AMD64`, `-D_M_X64`, and `-D_WIN64`. Add `-D_KERNEL_MODE` on its own line if it is missing.

## 4. Generate the archive

1. Click **Parse to File…** and save the output as `wdm_x64.gdt`. If an earlier attempt left an empty archive, use a fresh filename or folder.
2. When Ghidra asks about `windows_vs12_64`, choose **Use Open Archives**. This lets the parser reuse types from the standard Windows archive and can create a dependency on it. [Ghidra C parser API](https://ghidra.re/ghidra_docs/api/ghidra/app/util/cparser/C/CParserUtils.html)
3. Check for a successful completion without parser errors. The original WDK `10.0.28000.0` run reported **17,684 data types added**. The count can vary with your kit and Ghidra version.

## 5. Verify the archive in a driver

1. In **Data Type Manager**, open the panel menu and choose **Open File Archive…**. Select the new `wdm_x64.gdt`. If an earlier empty archive is still listed, close that entry first. [Ghidra Data Type Manager help](https://github.com/NationalSecurityAgency/ghidra/blob/master/Ghidra/Features/Base/src/main/help/help/topics/DataTypeManagerPlugin/data_type_manager_description.htm#open_file_data_type_archive)
2. Filter the tree for `DRIVER_OBJECT`, `DEVICE_OBJECT`, and `IRP`. Under the new archive, open the structure definitions, which may appear as `_DRIVER_OBJECT`, `_DEVICE_OBJECT`, and `_IRP`. Look for `MajorFunction`, `DeviceExtension`, and `IoStatus`, respectively. In the `DRIVER_OBJECT` structure editor, check that the `DriverStart` pointer occupies 8 bytes. [Microsoft’s `DRIVER_OBJECT` reference](https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/wdm/ns-wdm-_driver_object) · [`DEVICE_OBJECT`](https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/wdm/ns-wdm-_device_object) · [`IRP`](https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/wdm/ns-wdm-_irp)
3. In **Symbol Tree → Imports**, find `IoCreateDevice` under the kernel import library. Right-click it and choose **Edit Function…**, sometimes under the **Function** submenu. If the import is listed as an external location, choose **Create External Function** first. Enter the signature below using the type names shown in your archive. [Ghidra external function help](https://github.com/NationalSecurityAgency/ghidra/blob/master/Ghidra/Features/Base/src/main/help/help/topics/FunctionPlugin/Functions.htm#externalfunctions) · [Microsoft’s `IoCreateDevice` reference](https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/wdm/nf-wdm-iocreatedevice)

   ```c
   NTSTATUS IoCreateDevice(DRIVER_OBJECT *DriverObject, ULONG DeviceExtensionSize, UNICODE_STRING *DeviceName, DEVICE_TYPE DeviceType, ULONG DeviceCharacteristics, BOOLEAN Exclusive, DEVICE_OBJECT **DeviceObject)
   ```

4. Click **OK**, then reopen a caller in the Decompiler and confirm that Ghidra uses the updated signature. `DEVICE_OBJECT **` is the output parameter type, equivalent to `PDEVICE_OBJECT *`. If your driver does not import `IoCreateDevice`, apply `DRIVER_OBJECT *` to the first parameter of a known `DriverEntry` routine and check the decompiled result there. [Microsoft’s `DriverEntry` signature](https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/wdm/nc-wdm-driver_initialize)

For future x64 WDM projects, open the same `.gdt` in Data Type Manager and apply the types where needed. Keep `windows_vs12_64` available for any references created during parsing.

## Troubleshooting

| Symptom | What to check |
| --- | --- |
| `DEFINE_ENUM_FLAG_OPERATORS` error in `wtypesbase.h` | Clear the template’s source list and keep only the shim and `ntddk.h`. An extra top-level header introduced the unrelated COM declarations in the original run. |
| `__C_ASSERT__` in the preprocessed output | Confirm `assert_shim.h` is first. The function-like `-D` definitions tried in the original run had no effect. Use the `#define` lines in the shim. |
| A type count appears alongside a parse error, or the `.gdt` is empty | Check the error and the expanded source in `*_CParser.out`, then retry with a fresh output path. The failed run produced a roughly 2 KB archive despite reporting thousands of types. Reopen the resulting `.gdt` and inspect the structures to verify the save. |
