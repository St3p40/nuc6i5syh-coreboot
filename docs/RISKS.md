# Risk register — NUC6i5SYH coreboot port

Severity: **H** = may brick / destroy data, **M** = may not boot / lose
function, **L** = cosmetic or recoverable.

| # | Risk | Sev | Why | Mitigation |
|---|---|---|---|---|
| 1 | **Boot Guard is fused** | H | If the PCH/ME verifies the BIOS region with a Boot Guard key, a coreboot BIOS region will not execute at all. The board would appear dead after flashing and only the stock dump restores it. | Determine the state *before* flashing (see below). Keep two verified copies of the stock dump. |
| 2 | Wrong flash range written | H | Writing beyond the BIOS region destroys ME/EC/descriptor. | `tools/make_full_image.py` refuses when `8 MiB - CBFS_SIZE < BIOS base`; always flash with `--ifd -i bios`. |
| 3 | 5 V programmer / powered board | H | W25Q64FV is 3.3 V; 5 V on VCC or I/O can kill the flash or the PCH. | 3.3 V only, board unplugged, clip seated, verify with multimeter. The previous verify errors were contact/power, not chip damage. |
| 4 | **EC/fan behaviour differs** | M/H | The vendor DSDT's EC device (`H_EC`, PNP0C09) has `_STA` returning **Zero** — even the vendor firmware hides it from the OS, so the fan/power/LEDs are managed by EC firmware alone. coreboot does not touch the EC, which matches vendor behaviour, but the EC's default fan curve is unverified. | First boot: watch temperatures/fan for 1–2 minutes; be ready to power off. |
| 5 | Memory training fails (no boot, black screen) | M | Live system has **16 GB SK Hynix (channel A) + 4 GB Patriot (channel B)**, both DDR4-2133 dual-rank. Mixed sizes/ranks train on the vendor BIOS, but FSP-M with our SPD path is untested. `spd/spd_util.c` still carries KBL-U RVP DQ/DQS/RCOMP values. | Test with one module first (channel A, 0x50); the vendor SPD dumps are in `hwdata/root/dimms.txt`. |
| 6 | ME "not responding" state | M | No MEI device at 00:16.0 on the live system. ME is **kept untouched**; HECI1 is hidden at pre-boot (`DISABLE_HECI1_AT_PRE_BOOT`). If the owner later runs me_cleaner: HAP=1 only, and a wrong FPF cleanup can cause the ~30-minute shutdown. | Do not touch ME. Keep the dump. |
| 7 | GPIO configuration | L/M | The table was extracted from the vendor firmware via the Linux pinctrl debugfs (148 pads, raw DW0/DW1) and is programmed before FSP-S. 5 pads are skipped: A11/B14 were reprogrammed by Linux ACPI, A12 is locked, C6/C7 do not exist on this SKU. | Compare SATA/M.2/USB/power after the first boot; the skipped pads can be filled from a vendor dump if needed. |
| 8 | PCIe root-port mapping wrong | M | `devicetree.cb` enables RP1–RP6 and RP9. If NVMe/WLAN are on other ports, they will not appear; a wrongly enabled port with bad CLKREQ wiring can hang (seen on T560: "Timeout for driver own"). | CLKREQ support is off by default; confirm mapping from `lspci -nnvv` on the stock BIOS and trim the list. |
| 9 | S3 resume broken | M | coreboot S3 on SKL needs FSP S3 data + MRC cache; other SKL boards work but this one is untested. | Test after first successful boot; if broken, disable `HAVE_ACPI_RESUME` (remove the select) and use S5/suspend-to-idle. |
| 10 | No display on boot | M | libgfxinit probes HDMI1/DP1/DP2/HDMI2/DP3. The physical DDI mapping is unknown; HDMI should work on DDI1 for a NUC, but this is a guess. | Try both HDMI and mini-DP; the OS (i915) will still drive both later. |
| 11 | Audio silent / wrong pins | L | ALC283 verb table is a generic desktop layout. | Dump the vendor codec verbs and replace `hda_verb.c`. |
| 12 | GbE MAC lost | M | Only if the GbE region is overwritten (it is not, by design). | Never whole-chip flash; the tool keeps GbE byte-identical. |
| 13 | Cold-start reboot loop | L/M | The board has a known "power on → off → on again" behaviour. A new firmware may change or hide it. | Note the symptom before/after; not a porting bug per se. |
| 14 | TPM/Intel PTT | L | NUC6 may expose firmware TPM via ME. With ME not responding, PTT is unavailable; coreboot does not enable a TPM. | Expected; document as lost feature. |
| 15 | Watchdog / thermal shutdown during tests | L | EC may enforce a watchdog if the BIOS is expected to pet it. | Keep the first boot short (power off if no video after ~60 s). |

## Boot Guard: how to determine it (before flashing)

Not verified in this project — no dump was available. In order of
reliability, on the owner's dump (read-only):

1. `me_cleaner -c nuc-stock-1.bin` — reports ME/FPF information including
   Boot Guard state if the FPF manifest is present.
2. `ifdtool -d nuc-stock-1.bin` — shows the descriptor and PCH straps; a
   Boot Guard/Measured Boot configuration may be visible in the straps.
3. `chipsec` (`chipsec_util bootguard` / `chipsec_main -m bootguard`) on the
   running stock system.
4. Behavioural test: the vendor firmware was recovered by an external
   reflash of a **full stock image**; that says nothing about Boot Guard.

If Boot Guard is fused, **stop**: coreboot cannot be booted on this board
without the vendor key, and the BIOS region replacement is a no-op that
recovery must undo.

## What can brick the board

- Writing a foreign descriptor or ME region (wrong offsets/sizes).
- Interrupting a whole-chip erase/write.
- 5 V or powered-board programming.
- Flashing a BIOS region larger than the real one.

Everything else (no video, no SATA, no fan control) is recoverable by
re-flashing the stock dump with the clip.
