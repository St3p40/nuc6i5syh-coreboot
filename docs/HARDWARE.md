# Verified hardware (stock BIOS, live system)

Collected over SSH from `st3p40@st3p40-nuc` (EndeavourOS, kernel 7.3.6) with
the stock BIOS still in place. Read-only. Raw output: `hwdata/noroot.txt` and
`hwdata/root/` (ACPI tables, dmidecode, full lspci, pinctrl).

## Identification

| Field | Value |
|---|---|
| DMI board | **NUC6i5SYB**, version **H81131-504** (same PCB for SYH/SYK kits) |
| BIOS | `SYSKLi35.86A.0073.2020.0909.1625`, 2020-09-09 |
| CPU | i5-6260U, microcode **0xf0** |
| RAM | ChannelA: 16 GB SK Hynix DDR4-2133 (2R); ChannelB: 4 GB Patriot PSD44G266682S DDR4-2133 (2R) |
| ME | **no MEI device at 00:16.0** — matches "ME not responding" |

SPD is on the PCH SMBus, EEPROMs at 0x50 (channel A) and 0x52 (channel B),
512-byte DDR4 SPD (`decode-dimms` reads them through `ee1004`). The port's
`romstage.c` reads exactly those two addresses and passes 512-byte blocks to
FSP-M.

## PCI topology (relevant devices)

| Address | Device | Notes |
|---|---|---|
| 00:02.0 | Iris Graphics 540 [8086:1926] | subsystem 8086:2063 |
| 00:14.0 | Sunrise Point-LP xHCI | 4× USB3 + internal BT 8087:0a2b |
| 00:17.0 | SATA AHCI | controller present (tall kit has the 2.5" bay) |
| **00:1c.0** | **RP1 → 01:00.0 Intel 8260 WLAN** | x1, 2.5 GT/s |
| **00:1d.0** | **RP9 → 02:00.0 Micron 2400 NVMe** | **x4, 8.0 GT/s**, ASPM L1, LTR |
| 00:1e.0 | Serial IO UART0 | not externally accessible |
| 00:1e.6 | SDXC host controller | `mmc0` present, card reader works |
| 00:1f.3 | HD Audio | Realtek ALC283, subsystem **0x80862063** |
| 00:1f.4 | SMBus | SPD here |
| 00:1f.6 | I219-V GbE | MAC from the GbE flash region |

Consequences for the port:

- `devicetree.cb` enables only `pcie_rp1` (WLAN) and `pcie_rp9` (NVMe, x4)
  plus `sdxc`.
- USB list stays "all ports, OC_SKIP" (4 external + BT is a subset).

## GPIO

`/sys/kernel/debug/pinctrl/INT344B:00/pins` exposes the raw PAD_CFG DW0/DW1
values for all 152 pads. `tools/gen_gpio_from_pinctrl.py` turns that dump
into `gpio.c` (148 pads; pad 11/38 were reprogrammed by Linux ACPI, pad 12 is
locked, pads 54/55 do not exist on this PCH SKU and are skipped).

`ramstage.c` programs the table in `mainboard_silicon_init_params()` before
FSP-SiliconInit. This is the vendor configuration, not a guess.

## Audio (ALC283), from `/proc/asound/card0/codec#0`

```
Subsystem Id: 0x80862063
0x12: 0x40000000   0x14: 0x411111f0   0x17: 0x411111f0
0x18: 0x411111f0   0x19: 0x01a11020   0x1a: 0x411111f0
0x1b: 0x411111f0   0x1d: 0x40500001   0x1e: 0x411111f0
0x21: 0x01211010
```

`hda_verb.c` carries exactly these values (0x19 = mic combo jack,
0x21 = headphone out).

## EC

The vendor DSDT has `\_SB.PCI0.LPCB.H_EC` (PNP0C09, UID 1) but its `_STA`
returns **Zero** — the vendor firmware itself disables the ACPI EC device.
Linux therefore never drives it, and the fan/power/LED behaviour comes from
the EC firmware alone. The port's empty `acpi/ec.asl` matches this.

## ACPI

Full DSDT + 7 SSDTs are in `hwdata/root/acpi/` (disassemble with
`iasl -d DSDT` after `cp DSDT DSDT.aml`). Notable: RP05/RP09/RP10… root port
devices, FAN0–FAN4 thermal devices (DPTF), H_EC with `CFAN`.

## Still missing

- The stock flash dump (descriptor/region map) and Boot Guard status.
- VBT (inside the BIOS region) — only needed if FSP GOP is ever enabled.


## Consumer IR

- ITE **IT8607** Super I/O/EC, config port **0x2e** (chip ID 0x8607 rev 0x07).
- CIR is logical device **0x0a**: IO **0x3e0**, IRQ **10** (vendor BIOS used
  the same values).
- coreboot `mainboard_init()` enables the logical device; ACPI exposes a
  `CIR` node with `_HID ITE8713`.
- Linux binds `ite-cir`: `rc0`, keymap `rc-rc6-mce`, `/dev/lirc0`,
  input `event9`.
- Remote reception is not verified yet: only driver bind + one burst of
  `receive overflow` on IRQ 10; no scancodes/raw pulses seen during tests.
