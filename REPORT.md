# Report

Started / finished: 2026-12-07 21:20 UTC / 2026-12-08 01:15 UTC (approx.)

State: **coreboot + EDK2 runs on the NUC.** WiFi, NVMe, SATA, USB, Bluetooth,
audio, GbE controller, EFI variables and firmware framebuffer work. The SD
card reader (00:1e.6) is still not exposed to the OS.

## What builds

Toolchain: coreboot crossgcc `i386-elf-gcc 15.2.0` (v2026-09-24_8b0e34f9),
`iasl 20251212`, local `nasm 2.16.01` for EDK2.

Coreboot 26.09 (`8b0e34f9`), board `intel/nuc6i5syh`, payload **EDK2
(MrChromebox UEFIPAYLOAD 26.09.1)** + SMMSTORE, `CBFS_SIZE=0x600000`.

Images:

```
BIOS only : coreboot/build/coreboot.rom
            sha256 9d816e1d5c625e4bdd0b4ef118ecd004b74e387beeb0e11358b9fd0bfccd6afb
full 8 MiB: out/nuc6i5syb_coreboot_full.rom  (da1.bin + coreboot BIOS)
            sha256 28e9e1f69b814fd06c9a1485958373965b828084fb65d2360228764a9acf9be3
```

The port includes SoC-side workarounds in `patch/0001-soc-intel-skylake-nuc6i5syh.patch`
(`SOC_INTEL_SKYLAKE_SKIP_CSE_INIT` to skip the dead-ME HECI reset timeout, and
`SOC_INTEL_SKYLAKE_FORCE_SDCARD` for the SDXC UPD).

## Verified on hardware (coreboot running)

- `bios_version = nuc6i5syb-uefi`, DMI board NUC6i5SYH.
- **WiFi 8260 works**: `00:1c.0` (Root Port #5) → `01:00.0`, x1 2.5 GT/s,
  wlan0 up (192.168.2.110), connected 5 GHz 80 MHz.
- NVMe on `00:1d.0` (Root Port #9), x4 8.0 GT/s, boots.
- SATA WD5000LPCX detected, USB keyboard/mouse, Bluetooth 8087:0a2b.
- HD Audio ALC283: analog (headphone 0x21, mic 0x19) + HDMI/DP PCMs.
- Firmware framebuffer: `simple-framebuffer` registered, i915 takes over.
- EFI variables: 43 (SMMSTORE works), boot entries auto-created by EDK2.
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
The SD reader (00:1e.6) is still missing as well.


## Post-flash iteration (2026-12-17)

- **XBCL ACPI warning fixed**: `dsdt.asl` now includes
  `<drivers/intel/gma/acpi/gma.asl>` plus a `BRIG` brightness package in
  `\_SB.PCI0.GFX0`, so the GMA SSDT's `LCD0._BCL -> ^^XBCL` resolves.
  `dmesg -l err` no longer shows the ACPI error.
- **Fan/HWM first attempt** (superseded): the IT8607 SIO LDN 0x04/0x07
  windows were programmed, but the HWM I/O block still read 0xFF. The real
  cause was the missing PCH LPC generic I/O decode range (see Final state).
- IR: driver binds (`rc0`, `ITE8713 CIR transceiver`), but real remote
  reception is not verified yet (see Consumer IR above); SDXC still absent.


## Final state (2026-12-17)

**Fan control fixed (2026-12-17 later):** the IT8607E HWM was reachable all
along — the missing piece was the PCH LPC generic I/O decode range
`0x0a00..0x0a7f` (`gen1_dec = LPC_IO(0xa00, 0x80)` in `devicetree.cb`); without
it the Super I/O windows read 0xFF. `mainboard.c` now programs the SIO LDN
0x04 (HWM at 0x0a40) and LDN 0x07 windows like the stock BIOS, starts HWM
monitoring, enables the tachometers (`FAN_MAIN_CTRL |= 0x70`) and sets
`FAN_CTL = 0x87` (active-high PWM polarity). HWM index/data are at
`0x0a45/0x0a46`; PWM2 manual duty is register 0x6b (0 = off, 255 = full).
Coreboot keeps a safe 50% duty until the OS service takes over.

`/usr/local/sbin/nuc-fan.py` (from `tools/nuc-fan.py`, v4) runs as
`nuc-fan.service`: it monitors `coretemp`/`pch_skylake` hwmon and keeps PWM2
off (duty 0) while the EMA-smoothed temperature is below 65 °C. At 65 °C the
fan starts very gently at duty 44 (~1.5k RPM) and follows a quiet
piecewise-linear curve: 70 °C -> 60, 74 °C -> 80, 78 °C -> 112, 82 °C -> 160,
86 °C -> 216, 90 °C -> 255 (duty changes rate-limited to 8 steps/s; measured
fan ~2.6k RPM at duty 80, ~3.3k at 112, ~4.25k at 160, ~5.2k at 216,
~6.0k at 255). An instant-temperature safety override uses the hotter of
EMA/instant above 82 °C. The fan switches off only when EMA <= 60 °C, the
instant temperature is <= 65 °C and it has been on for at least 15 s, which
prevents rapid on/off cycling under bursty CPU load. Only transitions and
large duty changes are logged.

Tested (v4): idle fan 0 RPM; 4-thread load -> starts at EMA 65 °C
(duty 44–45), holds ~1.5–2.6k RPM while CPU stays 70–73 °C (vs ~3.5–4.5k on
the old linear v3 curve), then ramps down and switches off ~14 s after the
load ends once EMA <= 60 °C. v1 (on/off at 65 °C, duty 128) cycled audibly;
v3 was already smooth but noticeably louder in the 68–78 °C range. In-kernel `it87` 7.3.6 does not yet know IT8607; the service uses
`/dev/port` directly and needs no extra module. Disable with
`sudo systemctl disable --now nuc-fan.service` (coreboot then leaves the fan
at 50%).

Final image (rebuilt on the NUC itself from this repo, Arch gcc 16.2,
2026-12-28) flashed and verified:

```
BIOS only  9d816e1d5c625e4bdd0b4ef118ecd004b74e387beeb0e11358b9fd0bfccd6afb
full 8 MiB 28e9e1f69b814fd06c9a1485958373965b828084fb65d2360228764a9acf9be3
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
temperatures 26-41 C. The SDXC controller (00:1e.6) is still not exposed.

Linux boot-time experiments made while investigating total power-on time
(GRUB timeout, services, initramfs, udev rule) were all reverted to the
original files (`grub.cfg`, `/etc/default/grub` and initramfs hashes match
the backups; `NetworkManager-wait-online.service` and `docker.service` are
enabled again). The only intentional OS addition is the fan-control unit
`nuc-fan.service` (`/usr/local/sbin/nuc-fan.py`).

## Open issues

1. **SDXC (00:1e.6) not exposed.** Diagnostic builds showed coreboot sees
   it (`8086:9d2d`, id `0x9d2d8086`) through FSP-S, all FspNotify phases and
   finalize; it disappears only after the EDK2 payload runs, so the EDK2
   payload is hiding/disabling the controller. Deferred.
2. GbE untested (no cable plugged); controller present, MAC preserved.

## Flash layout (confirmed)

```
0x000000-0x000fff descriptor   (read-only)
0x001000-0x002fff GbE          (MAC f4:4d:30:62:e1:84)
0x003000-0x001fff ME 11.8.79.3722 valid RSA (my_cleaner check), HAP=0
0x200000-0x7fffff BIOS 6 MiB  (coreboot)
```

Boot Guard is **not provisioned** (FIT has no KEY_MANIFEST/BOOT_POLICY).

## Not yet verified

- SD card reader (see above), GbE link, S3 resume, long-run stability.

## Next commands

1. `tools/flash_internal.sh coreboot/build/coreboot.rom` (on the NUC) for
   the next iteration.
2. Optional: plug an SD card and confirm whether 1e.6 appears after a fix.
