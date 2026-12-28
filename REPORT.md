# Report

Started / finished: 2026-12-07 21:20 UTC / 2026-12-08 01:15 UTC (approx.)

State: **coreboot + EDK2 runs on the NUC.** WiFi, NVMe, SATA, USB, Bluetooth,
audio, GbE controller, SD card reader, EFI variables and firmware framebuffer
work.

## What builds

Toolchain: coreboot crossgcc `i386-elf-gcc 15.2.0` (v2026-09-24_8b0e34f9),
`iasl 20251212`, local `nasm 2.16.01` for EDK2.

Coreboot 26.09 (`8b0e34f9`), board `intel/nuc6i5syh`, payload **EDK2
(MrChromebox UEFIPAYLOAD 26.09.1)** + SMMSTORE, `CBFS_SIZE=0x600000`.

Images:

```
BIOS only : coreboot/build/coreboot.rom
            sha256 630881a7a74218fb8ed08dd05283b27f2ce63a09b712cd265b5f6f2d2a5a788a
full 8 MiB: out/nuc6i5syb_coreboot_full.rom  (da1.bin + coreboot BIOS)
            sha256 45d58f6d26bbc8ffe8acb50a3c2bddd793a7cab4093545a8d00f457fc53c1de4
```

The port includes a SoC-side patch in `patch/0001-soc-intel-skylake-nuc6i5syh.patch`:
Skylake romstage calls `cse_init()` only when HFSTS1 reports a normal working
state and operation mode. The SD card reader fix is board-level only
(`devicetree.cb`).

## Verified on hardware (coreboot running)

- `bios_version = nuc6i5syb-uefi`, DMI board NUC6i5SYH.
- **WiFi 8260 works**: `00:1c.0` (Root Port #5) → `01:00.0`, x1 2.5 GT/s,
  wlan0 up (192.168.2.110), connected 5 GHz 80 MHz.
- NVMe on `00:1d.0` (Root Port #9), x4 8.0 GT/s, boots.
- SATA WD5000LPCX detected, USB keyboard/mouse, Bluetooth 8087:0a2b.
- HD Audio ALC283: analog (headphone 0x21, mic 0x19) + HDMI/DP PCMs.
- Firmware framebuffer: `simple-framebuffer` registered, i915 takes over.
- EFI variables: 43 (SMMSTORE works), boot entries auto-created by EDK2.
- **SD card reader works**: `00:1e.6` (`8086:9d2d`) binds to `sdhci-pci`,
  `mmc0` is created; hotplugging a 480 MiB SD card gave `mmc0: new high speed
  SD card at address 0001`, `mmcblk0: mmc0:0001 asdfg 480 MiB` with partition
  `mmcblk0: p1`, and clean removal. The `failed to setup card detect gpio`
  warning is also present in the stock BIOS dmesg (the controller uses its
  native card detect).
- Temperatures idle: CPU 38 °C, PCH 34 °C, NVMe 25 °C.

## Fixed during bring-up

| Problem | Cause | Fix |
|---|---|---|
| No WiFi | root ports are numbered by LNKCAP port number, not devfn; WLAN is Port #5 at 00:1c.0 | `pcie_rp5` instead of `pcie_rp1` |
| No firmware screen | HDMI is on DDI3 | added `HDMI3` to `gma-mainboard.ads` |
| Internal flashing impossible | `intel-spi` driver claims the controller | unbind it, use `--noverify-all`; see `tools/flash_internal.sh` |

**Internal flashing now works over SSH** — no external programmer needed for
further iterations.


## Boot time (measured with cbmem -t)

Before the tuning: romstage spent **15 s in a HECI/CSE reset** that can never
succeed (the ME is dead), and `FspMemoryInit` took 57 s on the first boot and
~30 s on warm boots. Total coreboot = 74 s cold / 47 s warm.

Now (`patch/0001-soc-intel-skylake-nuc6i5syh.patch` + `SaGv_FixedHigh`):

- HECI init skipped: romstage -> FSP-M call at **165 ms** (was 15.18 s).
- `FspMemoryInit`: **0.12 s warm**, **9.8 s on the first boot after a flash**
  (MRC cache invalidated → full training; cache rebuilt on that boot).
- `FspSiliconInit`: **0.12 s warm**.
- Total coreboot to payload: **1.94 s warm** (was 22 s), **11.56 s** right
  after flashing (was 36 s). Of the warm 1.94 s, ~1.1 s is LZMA decompression
  of the 8 MiB EDK2 payload.
- The coreboot splash/framebuffer appears at ~1.9 s warm; the vendor firmware
  took ~41 s to the same point on this unit.

The remaining warm 20 s was **FSP-M waiting on HECI messages to the absent
ME**: `FspmTestConfig.ChipsetInitMessage=0`, `SendDidMsg=0`,
`DidInitStat=1` fixed it. Do **not** set `DisableHeciRetry`/`DisableMessageCheck`:
those make FSP-S block ~5 s inside `FspSiliconInit`. FSP's default
`MrcFastBoot` is already 1 (from `Fsp.bsf`), so fast boot uses
`RW_MRC_CACHE` automatically; SaGv stays fixed high (2133).

## Consumer IR

The NUC's IR receiver sits behind the ITE IT8607 Super I/O at config port
**0x2e**, logical device **0x0a** (IO 0x3e0, IRQ 10). `mainboard.c` enables
that logical device; `dsdt.asl` adds the `CIR` node with `_HID ITE8713`,
which the Linux `ite-cir` driver matches. Verified: the driver binds.

```
rc rc0: ITE8713 CIR transceiver
Driver: ite-cir, keymap rc-rc6-mce, input event9, /dev/lirc0
```

**IR works via userspace decoder (2026-12-17 late).** The kernel `ite-cir`
driver does not deliver CIR interrupts reliably on this board: after a
short burst the IRQ line stays pending, the FIFO stays full with `0xFF`
samples and `ir-keytable`/raw lirc clients see nothing. Raw FIFO capture
with the driver unbound (CIR at 0x3e0, baud divisor 32, `RCR=0x29`; the
receiver is re-idled after each frame) shows clean NEC frames. The remote is **extended NEC (NECX)**, not RC6:
9 ms pulse + 4.5 ms space, 32 bits, address `0x00`, inverse `0xef`, e.g.
`scancode=0x00ef06` (cmd `0x06`), `0x00ef0e` (cmd `0x0e`), plus NEC repeat
frames (`9 ms + 2.25 ms + 0.56 ms`).

The remote is the common **24-key IR RGB LED strip remote** (extended NEC,
address `0x00EF`): commands `0x00..0x17` are the key indexes - 0x00 Light+,
0x01 Light-, 0x02 Off, 0x03 On, 0x04 Red, 0x05 Green, 0x06 Blue, 0x07 White,
0x08 Scarlet, 0x09 Light green, 0x0A Periwinkle, 0x0B Flash, 0x0C Orange,
0x0D Mint, 0x0E Purple, 0x0F Strobe, 0x10 Tangerine, 0x11 Sky, 0x12 Rose,
0x13 Fade, 0x14 Yellow, 0x15 Aqua, 0x16 Pink, 0x17 Smooth.

Solution: `/usr/local/sbin/nuc-ir.py` + `nuc-ir.service` unbinds `ite-cir`,
drives the CIR registers through `/dev/port`, decodes NEC/NECX and injects
key events through `/dev/uinput` as keyboard `nuc6i5syh-ir`. It uses
baud divisor 32 (8.9 ms FIFO headroom) and re-idles the receiver after each
frame (long space > 15 ms) so the 0xFF stream stops between presses.
Default key map: Light+/Light- -> Volume+/Volume-, Off -> Mute, On ->
Play/Pause, Red -> Home, Green/Blue/Scarlet/Light green -> arrows,
White -> Enter, Periwinkle -> Back, Flash -> Menu, the remaining colours ->
digits 1..0, Pink -> Esc, Smooth -> Tab, unknown -> Enter. Every frame is
logged to the journal with its RGB button name.
`tools/nuc-ir-test.py` (on the NUC as `~/nuc-ir-test.py`) is a standalone
live decoder: `sudo python3 ~/nuc-ir-test.py`, press remote buttons, it
prints `NECX addr=0x00 ~addr=0xef cmd=0x.. (Blue) scancode=0x00ef06 ->
KEY_DOWN`; output is also duplicated to `/tmp/nuc-ir-test.log`, and
non-NEC remotes are shown as raw `unknown IR burst (us): P... S...` timings.
The SD reader (00:1e.6) was still missing at this point; fixed later (see
"SD card reader fixed" below).


## Post-flash iteration (2026-12-17)

- **XBCL ACPI warning fixed**: `dsdt.asl` now includes
  `<drivers/intel/gma/acpi/gma.asl>` plus a `BRIG` brightness package in
  `\_SB.PCI0.GFX0`, so the GMA SSDT's `LCD0._BCL -> ^^XBCL` resolves.
  `dmesg -l err` no longer shows the ACPI error.
- **Fan/HWM first attempt** (superseded): the IT8607 SIO LDN 0x04/0x07
  windows were programmed, but the HWM I/O block still read 0xFF. The real
  cause was the missing PCH LPC generic I/O decode range (see Final state).
- IR: driver binds (`rc0`, `ITE8713 CIR transceiver`), but real remote
  reception is not verified yet (see Consumer IR above); SDXC was fixed later.


## State before the SDXC fix (2026-12-28)

**Fan control fixed (2026-12-17 later):** the IT8607E HWM was reachable all
along — the missing piece was the PCH LPC generic I/O decode range
`0x0a00..0x0a7f` (`gen1_dec = LPC_IO(0xa00, 0x80)` in `devicetree.cb`); without
it the Super I/O windows read 0xFF. `mainboard.c` now programs the SIO LDN
0x04 (HWM at 0x0a40) and LDN 0x07 windows like the stock BIOS, starts HWM
monitoring, enables the tachometers (`FAN_MAIN_CTRL |= 0x70`) and sets
`FAN_CTL = 0x87` (active-high PWM polarity). HWM index/data are at
`0x0a45/0x0a46`; PWM2 manual duty is register 0x6b (0 = off, 255 = full).
Coreboot keeps a safe 50% duty until the OS service takes over.

**Fan control moved into coreboot/SMM (2026-12-28):** the userspace daemon
(`/usr/local/sbin/nuc-fan.py`, kept in `tools/nuc-fan.py` as a fallback) is
disabled; `nuc-fan.service` is inactive/disabled and Linux `iTCO_wdt` is
blacklisted so the OS does not touch the TCO timer. `port/.../fan_smi.c`
(TCO hook patch `patch/0002-smm-fan-tco.patch`) arms the PCH TCO timer
(TMR=2, ~1.2 s) from `mainboard_smi_finalize()` (APM SMI at the end of
coreboot) and `tco_lockdown()` now runs after that SMI. Every TCO timeout
SMI reads the CPU temperature from MSR `IA32_THERM_STATUS` 0x19C and
`IA32_PKG_THERM_STATUS` 0x1B1 (Tjmax from 0x1A2, 100 °C) and runs the same
quiet EMA/curve in SMRAM: off below 65 °C; at 65 °C duty 44 (~1.5k RPM),
70 -> 60, 74 -> 80, 78 -> 112, 82 -> 160, 86 -> 216, 90 -> 255; rate limit
8 steps per tick, min-on 13 ticks (~15.6 s), off when EMA <= 60 °C and
instant <= 65 °C, safety override above 82 °C. `mainboard_smi_sleep()`
halts the TCO timer for S3+/S5.

Tested in SMM: TCO_TMR=2, TCO1_CNT locked/running, TCO_RLD reloading,
SMI_EN has TCO_SMI_EN; after boot the SMM ramped duty 109 -> 168 at CPU
80–82 °C under 4-thread load and ramped back down to 44 after the load, with
fan off when cooled. Warm boot 1.82 s (`FspMemoryInit` 0.116 s,
`FspSiliconInit` 0.190 s). Earlier curve history: v1 (on/off at 65 °C,
duty 128) cycled audibly; v3/v4 (userspace) were smooth but had to run in
Linux; the same quiet curve now lives in firmware.

Image before the SDXC fix (rebuilt on the NUC itself from this repo, Arch
gcc 16.2, 2026-12-28; SDXC/FORCE_SDCARD and HAVE_ACPI_RESUME removed for
upstream cleanliness) flashed and verified:

```
BIOS only  3ccbf2b7527439e0bc7401c114b3e048d0149851f12d5a34dd44373edf476e3e
full 8 MiB eceba4d30022b63347742dd515d9dc33e4b2b376134251752ff9070e89ff0c1d
```

The coreboot stages/config/FSP blobs are byte-identical to the earlier
Ubuntu-built image (`7abb9407…` / `efa6be91…`); only the EDK2 payload
differs because it is compiled with the host gcc. First boot after flashing
took 11.8 s (MRC retrain), the next warm boot 1.85 s
(`FspMemoryInit` 0.116 s, `FspSiliconInit` 0.229 s).

Final boot timing (2 × 16 GB DDR4-2133, ME absent):

- **warm coreboot: ~1.9 s** total (`FspMemoryInit` 0.116 s, `FspSiliconInit`
  0.124 s; ~1.1 s of the rest is LZMA decompression of the EDK2 payload);
- **first boot after a flash: ~11.6 s** coreboot (`FspMemoryInit` 9.8 s —
  one-time full FSP-M DDR training while `RW_MRC_CACHE` is rebuilt).

Verified after the final flash: coreboot `nuc6i5syb-uefi`, WiFi 8260 on
RP5 (wlan0 up, 192.168.2.110), NVMe on RP9, SATA, USB/BT, ALC283 + HDMI
audio, EFI vars 43, Consumer IR `rc0` (ite-cir), no ACPI `XBCL` error,
temperatures 26-41 C. The SDXC controller (00:1e.6) was still not exposed
at this point.

Linux boot-time experiments made while investigating total power-on time
(GRUB timeout, services, initramfs, udev rule) were all reverted to the
original files (`grub.cfg`, `/etc/default/grub` and initramfs hashes match
the backups; `NetworkManager-wait-online.service` and `docker.service` are
enabled again). OS additions now: `nuc-ir.service` (userspace NEC IR decoder)
and `/etc/modprobe.d/blacklist-itco-wdt.conf` (`blacklist iTCO_wdt`,
`install iTCO_wdt /bin/false`) so Linux does not reprogram the TCO timer used
by the SMM fan controller; `nuc-fan.service` is disabled/retired.

## SD card reader fixed (2026-12-28)

Root cause of the missing SDXC (`00:1e.6`): Linux only scans PCI functions
1-7 of a device when function 0 exists. The stock BIOS had `00:1e.0` (LPSS
UART0) enabled, coreboot left it disabled, so `00:1e.6` was never enumerated
by the OS (coreboot/FSP did enable the controller itself; EDK2 was not
involved). Fixed board-level in `port/.../devicetree.cb`:

```
register "SerialIoDevMode" = "{
	[PchSerialIoIndexUart0] = PchSerialIoPci,
}"
...
device ref sdxc on end
device ref uart0 on end
```

The `SOC_INTEL_SKYLAKE_FORCE_SDCARD` hack was removed from the SoC tree
(`patch/0001` only has the ME runtime check now);
`HAVE_ACPI_RESUME` stays removed. After flashing: `00:1e.0` `[8086:9d27]` and
`00:1e.6` `[8086:9d2d]` appear, `sdhci-pci` binds and creates `mmc0`
(ADMA 64-bit). The `failed to setup card detect gpio` warning also appears
with the stock BIOS dmesg, so it is harmless; `GPP_G5` (`SD_CDB`, NF1)
remains as in the vendor GPIO table. Hotplug test with a 480 MiB SD card:

```
mmc0: new high speed SD card at address 0001
mmcblk0: mmc0:0001 asdfg 480 MiB
 mmcblk0: p1
mmc0: card 0001 removed
```

SMM fan control stayed active (`TCO_TMR=2`, `iTCO_wdt` not loaded,
`nuc-fan` inactive, `nuc-ir` active). First boot after flashing took 11.6 s
(FSP-M MRC retrain), warm boot ~1.9 s.

Image with the SDXC fix, before runtime ME detection (built on the NUC
itself, Arch gcc 16.2, 2026-12-28):

```
BIOS only  a35768b3f54c1fca3fd0bed9cf51aa7b6479b07677ef119ddb4591d1d4bbe65f
full 8 MiB 6efce8275fe7e25198eda08b460a47e3283c70f6077042568ab2db8e5fa677f3
```

## Runtime ME detection (2026-12-28)

The dead-ME workaround no longer needs a dedicated Kconfig symbol. A debug
build read the Skylake CSE status in romstage, before `cse_init()`: HECI1 is
visible (`00:16.0`-`00:16.4` = `8086:9d3a`..`9d3e`), but
`HFSTS1 = 0x80032004`: working state 4 (M3, not normal 5), operation mode 3
(Soft Temp Disable), `fw_init_complete` = 0, error code 2; `HFSTS3` SKU =
consumer. This is the same shape a me_cleaner/HAP-disabled ME reports.

Changes:
- `patch/0001` now only touches `src/soc/intel/skylake/romstage/romstage.c`:
  `cse_init(HECI1_BASE_ADDRESS)` runs only if
  `cse_is_hfs1_cws_normal() && cse_is_hfs1_com_normal()`. The
  `SOC_INTEL_SKYLAKE_SKIP_CSE_INIT` Kconfig symbol was removed.
- Board `romstage.c` only clears FSP-M `ChipsetInitMessage`/`SendDidMsg`
  (and forces `DidInitStat=1`) under the same condition; a healthy ME keeps
  the SoC defaults.
- `DISABLE_HECI1_AT_PRE_BOOT` stays (standard board Kconfig; the stock BIOS
  also has no `00:16.0` visible to Linux).

Verified on this unit (dead ME, exercises the skip branch): first boot after
flashing 11.49 s (MRC retrain), warm boot **1.75 s** total (`FspMemoryInit`
116 ms, `FspSiliconInit` 131 ms), no 15 s HECI/CSE wait, `00:1e.0`/`00:1e.6`
and `mmc0` still present, SMM fan active, `iTCO_wdt` not loaded, `nuc-ir`
active. The healthy-ME branch (cse_init called, FSP-M DID/ChipsetInit sent)
has not been run on hardware because this unit's ME is dead; it needs a
second working NUC6i5 or maintainer review.

Final image (built on the NUC itself, Arch gcc 16.2, 2026-12-28):

```
BIOS only  630881a7a74218fb8ed08dd05283b27f2ce63a09b712cd265b5f6f2d2a5a788a
full 8 MiB 45d58f6d26bbc8ffe8acb50a3c2bddd793a7cab4093545a8d00f457fc53c1de4
```

The full image is `tools/splice_bios.py da1.bin coreboot/build/coreboot.rom`:
descriptor, GbE and ME regions are unchanged from `da1.bin`.

## Open issues

1. GbE untested (no cable plugged); controller present, MAC preserved.
2. S3 suspend disabled (`HAVE_ACPI_RESUME` dropped), untested.
3. Healthy-ME path of the runtime detection (`cse_init` + FSP-M
   DID/ChipsetInit) not verified on hardware; needs a second unit with a
   working ME.

## Flash layout (confirmed)

```
0x000000-0x000fff descriptor   (read-only)
0x001000-0x002fff GbE          (MAC f4:4d:30:62:e1:84)
0x003000-0x001fff ME 11.8.79.3722 valid RSA (my_cleaner check), HAP=0
0x200000-0x7fffff BIOS 6 MiB  (coreboot)
```

Boot Guard is **not provisioned** (FIT has no KEY_MANIFEST/BOOT_POLICY).

## Not yet verified

- SD card UHS modes (tested with a 480 MiB high-speed card), healthy-ME path
  (second unit), GbE link, S3 resume, long-run stability.

## Next commands

1. `tools/flash_internal.sh coreboot/build/coreboot.rom` (on the NUC) for
   the next iteration.
2. Optional: test the SD reader with a larger/UHS card and check throughput.
