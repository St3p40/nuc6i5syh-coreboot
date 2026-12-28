# coreboot for the Intel NUC6i5SYB / NUC6i5SYH

Coreboot port for the Intel NUC6i5SYB board (H81131-504, sold as the
NUC6i5SYH / NUC6i5SYK kits): Skylake-U i5-6260U, 8 MiB W25Q64FV SPI flash.
Payload: **EDK2 (MrChromebox UEFIPAYLOAD) + SMMSTORE**.

**Status: runs on the NUC.** WiFi, NVMe boot, SATA, USB, Bluetooth, audio,
EFI variables, the SD card reader and the firmware framebuffer are verified.
The IT8607 HWM fan is controlled by an **SMM driver in coreboot** (PCH TCO
periodic SMI every 1.2 s, CPU temperature via `IA32_THERM_STATUS`, the same
quiet curve as before); `tools/nuc-fan.py` + `tools/nuc-fan.service` are
retired/disabled (kept only as a userspace fallback). Consumer IR works
through a userspace NEC/NECX decoder (`tools/nuc-ir.py` +
`tools/nuc-ir.service`, tested with the 24-key RGB LED strip remote; the
in-kernel `ite-cir` driver is unreliable on this board). A live decoder is in
`tools/nuc-ir-test.py`. The SD card reader (`00:1e.6`) works through
`sdhci-pci`/`mmc0`; LPSS UART0 (`00:1e.0`) is kept enabled in PCI mode
because otherwise the SDXC function is not exposed (same requirement as
glados/kunimitsu). S3 suspend is disabled (`HAVE_ACPI_RESUME` dropped).
Internal flashing works (no clip); see `docs/FLASH_PLAN.md` and
`docs/UPSTREAM.md` for the remaining gaps to upstream candidacy.

**Boot time (coreboot):** warm boot **~1.8 s** to payload (`FspMemoryInit`
0.12 s, `FspSiliconInit` 0.13 s); first boot after a flash **~11.5 s**
(one-time FSP-M memory training, MRC cache rebuilt). The Management Engine is
dead on this unit; coreboot detects that at runtime from HFSTS1 and skips the
CSE init / FSP-M HECI messages only when the ME is not operational (no 15 s
or 20 s timeouts).

## Repository layout

```
port/                the board port (tracked)
  src/mainboard/intel/nuc6i5syh/
patch/               SoC workarounds + SMM fan hook patch (applied in coreboot/)
configs/             defconfigs (EDK2 default, SeaBIOS, LinuxBoot)
tools/               flash_layout.txt, flash_internal.sh, splice_bios.py,
                     layout.sh, make_full_image.py, gen_gpio_from_pinctrl.py,
                     nuc-fan.py, nuc-fan.service, nuc-ir.py, nuc-ir.service,
                     nuc-ir-test.py
docs/                BASELINE, HARDWARE, LAYOUT, FLASH_PLAN, RISKS, DATA_NEEDED, UPSTREAM
hwdata/              dumps from the stock BIOS (lspci, ACPI, SPD, pinctrl)
blobs/               blob inventory and checksums (no binaries)
scripts/             build.sh, install-port.sh
TASKS.md             task list
REPORT.md            final report
```

Not part of the repository (build artifacts, git-ignored; recreate locally):
`coreboot/` (coreboot checkout + build tree), `out/` and `*.rom` images,
`tools/bin/`, `tools/nasm-root/`, `*.log`.

## Quick start

The build was made with coreboot `8b0e34f9` (26.09 release), EDK2 payload
from coreboot's external payload build (FSP: Kaby Lake package, microcode
from `3rdparty/intel-microcode`).

```bash
# once: coreboot 26.09 tag (8b0e34f9) + board SoC patch.
# Check out the tag (not just the commit) so the version string is "26.09".
# The coreboot stages/config are reproducible; the EDK2 payload is compiled
# with the host gcc, so its exact bytes (and the final SHA-256) depend on
# the build host/compiler (see the Images section).
git clone --depth 1 --branch 26.09 https://review.coreboot.org/coreboot.git coreboot
git -C coreboot apply ../patch/0001-soc-intel-skylake-nuc6i5syh.patch \
                      ../patch/0002-smm-fan-tco.patch
git -C coreboot submodule update --init --depth 1 --checkout 3rdparty/fsp \
    3rdparty/intel-microcode 3rdparty/blobs 3rdparty/libgfxinit \
    3rdparty/libhwbase 3rdparty/vboot 3rdparty/ffs
make -C coreboot crossgcc-i386 CPUS=$(nproc)

# EDK2 BaseTools need nasm; install locally under tools/nasm-root/usr/bin
mkdir -p tools/nasm-root
(cd /tmp && apt-get download nasm && dpkg-deb -x nasm_*.deb "$OLDPWD/tools/nasm-root")

# every build (EDK2 by default; "seabios" as fallback)
scripts/install-port.sh
scripts/build.sh

# on the NUC: write the BIOS region from Linux (no programmer)
tools/flash_internal.sh coreboot/build/coreboot.rom
```

The clean repository does not contain `coreboot/`, build outputs or ROM
images; the built images used on the NUC are kept outside git (see the
table below for their SHA-256).

## Images

Current image, **built on the NUC itself** (Arch Linux, gcc 16.2, 2026-12-28)
with the SMM fan controller, SD card reader and runtime ME detection, flashed
and verified (warm boot 1.75 s; SD card hotplug: `mmc0` -> `mmcblk0`):

| File (build output, not tracked) | SHA-256 |
|---|---|
| `coreboot/build/coreboot.rom` (BIOS only) | `630881a7a74218fb8ed08dd05283b27f2ce63a09b712cd265b5f6f2d2a5a788a` |
| `out/nuc6i5syb_coreboot_full.rom` (full 8 MiB) | `45d58f6d26bbc8ffe8acb50a3c2bddd793a7cab4093545a8d00f457fc53c1de4` |

Earlier images: SDXC build without runtime ME detection = `a35768b3f54c1fca3fd0bed9cf51aa7b6479b07677ef119ddb4591d1d4bbe65f` /
`6efce8275fe7e25198eda08b460a47e3283c70f6077042568ab2db8e5fa677f3`; upstream-cleanup build without SDXC = `3ccbf2b7527439e0bc7401c114b3e048d0149851f12d5a34dd44373edf476e3e` /
`eceba4d30022b63347742dd515d9dc33e4b2b376134251752ff9070e89ff0c1d`; first SMM build (with SDXC select and HAVE_ACPI_RESUME) =
`910ac525f593522a02b915ac79407aa03c08584e1e005ca1e8178c02b37e4708` /
`bf0746071eafe4088cf93ce901b71754304a710f52696506d015871750acc659`; NUC-built
without SMM fan = `9d816e1d5c625e4bdd0b4ef118ecd004b74e387beeb0e11358b9fd0bfccd6afb` /
`28e9e1f69b814fd06c9a1485958373965b828084fb65d2360228764a9acf9be3`; Ubuntu 24.04
(gcc 13.3) build = `7abb9407e8daed0312abb97cca0715c7205877798366038ac24c3b2e3c4560a7` /
`efa6be91eb4b278397cc8bf9de556a08c765a3f0f0e67d0f788606b299733445` (identical
coreboot stages/FSP; EDK2 payload differs with the host compiler).

## Board data provenance

| Piece | Source |
|---|---|
| GPIO (148 pads) | `/sys/kernel/debug/pinctrl/INT344B:00/pins` on stock BIOS |
| PCIe root ports | vendor `lspci`: WLAN is Port #5 (00:1c.0), NVMe Port #9 (00:1d.0) |
| HDA pins | `/proc/asound/card0/codec#0` (ALC283, SSID 0x80862063) |
| ACPI | DSDT + 7 SSDTs in `hwdata/root/acpi/` |
| Memory | `dmidecode` + `decode-dimms` (2 × 16 GB SK Hynix DDR4-2133) |
| ME / Boot Guard | full dumps in the owner's NUC folder; ME RSA valid, no BG manifests |

Everything still unverified is marked `TODO: verify on hardware`.
