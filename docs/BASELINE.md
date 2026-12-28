# Baseline analysis

Tree: coreboot **26.09** (tag `26.09`, commit `8b0e34f9`, shallow clone).
Board: Intel NUC6i5SYH ("Swift Canyon"), Skylake-U i5-6260U, Sunrise Point-LP,
8 MiB SPI (W25Q64FV).

## Is there an existing NUC6 board?

No. `src/mainboard/intel/` in 26.09 contains (relevant subset):

```
apollolake_rvp  coffeelake_rvp  elkhartlake_crb  glkrvp  jasperlake_rvp
kblrvp          kunimitsu       nuc_golden_lake  strago  tglrvp
```

- `nuc_golden_lake` is a **Gemini Lake** NUC — different SoC, not usable.
- There is no Skylake-U NUC, no `sklrvp` (removed with FSP 1.1 support).

## Closest boards

| Board | Why it matters | Verdict |
|---|---|---|
| `intel/kblrvp` (variants rvp3/rvp7/rvp8) | Kaby Lake-U reference: 2× DDR4 SO-DIMM, SPD read over PCH SMBus and handed to FSP-M, FSP 2.0, SATA, PCIe root ports, HDA verb table, ACPI | **primary base** for memory/FSP/PCIe/HDA patterns |
| `google/glados` (chell, lars, …) | Skylake-U, `MAINBOARD_HAS_LIBGFXINIT`, `gma-mainboard.ads`, FSP 2.0, ACPI for SKL-U | reference for libgfxinit and ACPI |
| `intel/kunimitsu` | Skylake-Y reference, ChromeEC, soldered LPDDR3 | no (ChromeEC, -Y) |
| `google/strago` | Braswell | no |

## Copied / adapted from where

| File | Source | Adaptation |
|---|---|---|
| `Kconfig`, `Kconfig.name`, `Makefile.mk` | `intel/kblrvp` | EC/ChromeOS/VBOOT removed, 8 MiB ROM, DDR4 SPD size |
| `romstage.c` | `intel/kblrvp/romstage.c` (rvp7 branch) | `get_spd_smbus()` with 0x50/0x52, no board-id multiplexing |
| `spd/spd_util.c`, `spd/spd.h` | `intel/kblrvp/spd/` | board-id include dropped |
| `devicetree.cb` | `intel/kblrvp` baseboard + `google/glados` | EC/DPTF/camera/UART removed, USB ports enabled, root ports guessed |
| `dsdt.asl` | `intel/kblrvp/dsdt.asl` | DPTF/IPU/camera includes removed |
| `hda_verb.c` | new | ALC283 desktop pin layout, **guessed** (TODO) |
| `gma-mainboard.ads` | `google/glados` + T560 port | HDMI/DP probing, no LFP |
| `mainboard.c` | minimal | deliberately no GPIO/EC hooks |

## FSP: which one and why

`src/soc/intel/skylake/Kconfig` says verbatim:

> Use KabylakeFsp for both Skylake and Kabylake as it supports both.
> SkylakeFsp is FSP 1.1 and therefore incompatible.

So the required binary is `3rdparty/fsp/KabylakeFspBinPkg/Fsp.fd`
(FSP 2.0), **not** `SkylakeFspBinPkg/FspBin/SkylakeFsp.fd` (FSP 1.1, unused
by current coreboot). See `blobs/README.md` for the checksum.

## What is still unknown (not guessable from source)

- Flash descriptor region map (BIOS/EC offsets and sizes) — owner's dump.
- GPIO pad configuration (power button, SATA, M.2, USB, LEDs, fan) — `inteltool -g`.
- Which PCIe root ports the M.2 NVMe and the 8260 WLAN are wired to — `lspci -nnvv` / ACPI.
- HDA pin configuration for the ALC283 — `/proc/asound/card*/codec#0`.
- Boot Guard state — see `docs/RISKS.md`.
