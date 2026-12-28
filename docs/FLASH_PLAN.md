# Flash plan — NUC6i5SYB

**Status: the NUC runs coreboot + EDK2. No programmer is needed any more.**

## 0. Internal flashing (works, verified)

With coreboot running, BIOSWE is set, so the BIOS region can be written from
Linux. The only obstacle is the `intel-spi` kernel driver, which claims the
controller and forces flashrom onto the read-only MTD path. Unbind it first:

```bash
# on the NUC, as root
IMG=/path/to/coreboot-bios-only.rom
echo 0000:00:1f.5 > /sys/bus/pci/drivers/intel-spi/unbind
flashrom -p internal --ifd -i bios --noverify-all -w "$IMG"
flashrom -p internal --ifd -i bios --noverify-all -v "$IMG"
echo 0000:00:1f.5 > /sys/bus/pci/drivers/intel-spi/bind
```

`tools/flash_internal.sh <image>` does exactly this (unbind, write, verify,
rebind, trap for safety). Only the 6 MiB BIOS region is touched; the
descriptor, GbE and ME are never written.

Why the odd flags: without `--noverify-all`, flashrom tries to read the whole
chip (including the ME region, which is read-protected) and aborts before
writing. The MTD path (`-p linux_mtd`) cannot write and is not used.

## 1. Images

| File | What it is | SHA-256 |
|---|---|---|
| `coreboot-bios-only.rom` | 8 MiB, only `0x200000-0x7fffff` meaningful | `8378b5996a3198c40bdba10af6c91c9ad437ddeecc66933f8a5f3440dfdbdee7` |
| `nuc6i5syb_coreboot_full.rom` | full 8 MiB: `da1.bin` + coreboot BIOS | `85596c58ff11c095a4995245ca5c70c682a6b09cf581714419d50006645820ea` |

## 2. External programmer (only as recovery)

The flash is a W25Q64FV, 3.3 V, SOIC-8. Recovery is a full-chip write of a
known-good dump:

```bash
flashrom -p ch341a_spi -w da1.bin
flashrom -p ch341a_spi -v da1.bin
```

`da1.bin` (= `dump_fixed2.bin`) has the owner's MAC and the valid Intel ME
11.8.79.3722. `stock-1.bin` from a fresh read is even better if the chip is
still readable.

## 3. First boot / recovery

- HDMI monitor; EDK2 boot menu (Esc) shows the NVMe and SATA entries.
- If a new image does not boot: from another OS or a live USB, run
  `tools/flash_internal.sh` with the previous image, or use the programmer
  with `da1.bin`.

## 4. Never write

- descriptor `0x000000-0x000fff`
- GbE `0x001000-0x002fff`
- ME `0x003000-0x001fffff`
- anything above `0x7fffff`
