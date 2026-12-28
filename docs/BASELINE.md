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
| `spd/spd_util.c`, `spd/spd.h` | `intel/kblrvp/spd/` | board-id include dropped; DQ/DQS/RCOMP values verified byte-identical to vendor BIOS defaults |
| `devicetree.cb` | `intel/kblrvp` baseboard + `google/glados` | EC/DPTF/camera removed; RP5 (WLAN) / RP9 (NVMe) from vendor lspci; SDXC + LPSS UART0 (PCI mode) enabled; USB port/OC mapping still TODO |
| `dsdt.asl` | `intel/kblrvp/dsdt.asl` | DPTF/IPU/camera includes removed; CIR node added |
| `hda_verb.c` | new | ALC283 pin config from stock BIOS `/proc/asound/card0/codec#0` (SSID 0x80862063) |
| `gma-mainboard.ads` | `google/glados` + T560 port | HDMI/DP probing, no LFP |
| `mainboard.c` | minimal | IT8607 SIO CIR + HWM windows, same values as stock BIOS |

## FSP: which one and why

`src/soc/intel/skylake/Kconfig` says verbatim:

> Use KabylakeFsp for both Skylake and Kabylake as it supports both.
> SkylakeFsp is FSP 1.1 and therefore incompatible.

So the required binary is `3rdparty/fsp/KabylakeFspBinPkg/Fsp.fd`
(FSP 2.0), **not** `SkylakeFspBinPkg/FspBin/SkylakeFsp.fd` (FSP 1.1, unused
by current coreboot). See `blobs/README.md` for the checksum.

## Resolved from the owner's dumps (originally unknown)

- Flash descriptor region map and Boot Guard state — owner's flash dumps
  (`dump.bin` / `NUC6i5SYB-SY0073.bin`), see `docs/LAYOUT.md`; Boot Guard is
  not provisioned.
- GPIO pad configuration — `/sys/kernel/debug/pinctrl/INT344B:00/pins`
  (`hwdata/root/pinctrl-pins.txt`), generated `gpio.c`.
- PCIe root ports — vendor `lspci -nnvv`: 8260 WLAN is Port #5 (`00:1c.0`),
  NVMe is Port #9 (`00:1d.0`).
- HDA pin configuration — `/proc/asound/card0/codec#0` (`hda_verb.c`).
- Memory DQ/DQS/RCOMP values — vendor BIOS 0073 default setup data (see
  `spd/spd_util.c`).

Still unverified: GPE wake routing and USB over-current mapping (vendor
ACPI tables are generic Intel reference), mini-DP, GbE link, S3, SD UHS
modes, and the healthy-ME path (needs a second NUC6i5).
