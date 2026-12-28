# Data needed from the owner's NUC (stock BIOS, running Linux)

Everything here is **read-only**. Run on the NUC with the vendor BIOS
(0073). Root is needed for most of it. Put the files in one directory and
copy it back.

```bash
mkdir -p ~/nuc-data && cd ~/nuc-data
```

## 1. Flash descriptor and regions

Preferred: an external-programmer dump (`nuc-stock-1.bin`, 8 MiB, read
twice, identical SHA-256). Then on any machine:

```bash
tools/layout.sh nuc-stock-1.bin layout-out
```

Without a dump, at least:

```bash
sudo flashrom -p internal --ifd -i bios -r bios-region.bin   # may be locked
sudo ifdtool -d /dev/null 2>/dev/null || true                # (ifdtool needs the image)
```

If internal read is blocked by the descriptor, skip it — the external dump
is the authoritative source.

## 2. GPIO (the single most important dump)

```bash
sudo inteltool -a > inteltool-all.txt
sudo inteltool -g > gpio.txt
```

`inteltool` binary: build from `coreboot/util/inteltool` or use the static
one from the T560 work (`coreboot_work/tools/inteltool`).

## 3. ACPI and SMBIOS

```bash
sudo acpidump -b -o acpi      # writes *.dat
sudo dmidecode > dmidecode.txt
sudo dmesg > dmesg.txt
```

Disassemble the tables you need:

```bash
cd acpi && for f in *.dat; do iasl -d "$f"; done
```

Interesting: DSDT (EC, PCIe root ports, GPE), SSDT (power limits, thermal),
TCPA/TPM2.

## 4. PCI topology

```bash
lspci -nnvv > lspci.txt
lsusb -t > lsusb.txt
```

Needed: which root port hosts the NVMe and the 8260 WLAN, and the GbE/Audio
device IDs.

## 5. Memory

```bash
sudo modprobe i2c-i801
sudo modprobe eeprom
sudo decode-dimms > dimms.txt      # i2c-tools
sudo dmidecode -t 17 > dimm-dmi.txt
```

Also useful: the SPD hex dumps (`decode-dimms --side-by-side` includes them).

## 6. Audio codec

```bash
for c in /proc/asound/card*/codec#*; do echo "== $c"; cat "$c"; done > codecs.txt
```

The ALC283 pin configuration (NID 0x12–0x1b) is the missing piece for
`hda_verb.c`.

## 7. EDID / display

```bash
for f in /sys/class/drm/card*-*/edid; do
    [ -s "$f" ] && echo "== $f" && edid-decode "$f"
done > edid.txt
```

## 8. VBT (optional, only if FSP GOP is ever used)

The VBT is inside the BIOS region of the dump. Extract with:

```bash
# from the stock dump; looks for the $VBT signature
grep -abo '\$VBT' nuc-stock-1.bin
```

Not needed for the libgfxinit configuration in this port.

## 9. EC / board identification

```bash
sudo dmidecode -t 0,1,2,3 > dmi-boards.txt
sudo cat /sys/class/dmi/id/board_version
sudo dmesg | grep -i -e ec -e ite -e nuvoton -e fan
```

## 10. Boot Guard (read-only checks)

```bash
sudo modprobe msr
sudo rdmsr 0x13a 2>/dev/null || true      # Boot Guard capability MSR (IA32_BOOTGUARD?)
me_cleaner -c nuc-stock-1.bin 2>&1 | tee me-cleaner-check.txt
```

See `docs/RISKS.md` §Boot Guard.
