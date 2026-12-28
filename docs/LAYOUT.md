# Flash layout and target image

Confirmed from the running machine: `flashrom -p internal --ifd -i fd -r`
(the descriptor is readable even though the ME region is not) and
`ifdtool -d`.

## Real map (8 MiB W25Q64FV, stock BIOS 0073)

```
0x000000 - 0x000FFF   Flash Descriptor   4 KiB   read-only (descriptor)
0x001000 - 0x002FFF   GbE                8 KiB   read-write (MAC here)
0x003000 - 0x1FFFFF   Intel ME          ~2 MiB   locked, read-protected
0x200000 - 0x7FFFFF   BIOS               6 MiB   read-write (SMM-protected)
```

- **No EC region** in the descriptor (FLREG4 is unused platform data).
  What the task description called an "EC region" is not a flash region on
  this board.
- `PCHSTRP0 = 0x00100000` → HAP (bit 16) is **0**, i.e. the descriptor does
  not disable the ME; the ME is present but not responding in the OS.
- Host access: BIOS region read/write at descriptor level, but the PCH BIOS
  Control register has **SMM BIOS write protection enabled** (see
  `docs/FLASH_PLAN.md`), so Linux cannot write it.

## Target image

`CONFIG_CBFS_SIZE=0x600000` — the whole BIOS region. coreboot places CBFS at
`0x200000..0x7FFFFF`, which is exactly the BIOS region, so:

- the built `coreboot.rom` is 8 MiB with meaningful data only in
  `0x200000..0x7FFFFF` (the rest is 0xFF and must never be written);
- flashing is done with a flashrom **layout** that covers only the BIOS
  region (see `docs/FLASH_PLAN.md`).

## Reading the stock flash

What worked on the live system (read-only):

```bash
# BIOS region (6 MiB) — the only region Linux can read
flashrom -p internal --ifd -i bios -r bios-stock.bin

# descriptor and GbE
flashrom -p internal --ifd -i fd  -r fd.bin
flashrom -p internal --ifd -i gbe -r gbe.bin
```

`bios-stock.bin` in `hwdata/flash/` (not committed: `*.bin` is ignored):
`sha256 68da660260a0fa610dc9e874b9c8008cf5e3ce4e5d0e54e5398e94edeb54ba98`.

The ME region cannot be read from Linux (locked). Only an external
programmer can read the full chip.

## Verifying the descriptor

```bash
make -C coreboot/util/ifdtool
coreboot/util/ifdtool/ifdtool -d hwdata/flash/fd.bin
```

## Full dumps on the owner's machine

`C:\Users\User\Desktop\NUC\` holds the complete history of the board's ME
repair (all 8 MiB):

| File | Contents |
|---|---|
| `da1.bin` = `dump_fixed2.bin` | owner's flash + valid ME 11.8.79.3722, owner MAC `f4:4d:30:62:e1:84` |
| `dump_fixed2_custom.bin` / `_black.bin` | same, with modified boot logos |
| `dump_fixed3.bin` | same BIOS, different ME image |
| `dump_fixed.bin` | clean unconfigured ME variant |
| `NUC6i5SYB-SY0073.bin` | reference dump from the internet (donor MAC) |
| `dump.bin` / `dump2.bin` | original flash with the erased ME (the fault) |

The live BIOS region differs from `da1.bin` only in NVRAM (≈19.8k bytes in
`0x200000-0x24xxxx`); descriptor and GbE are byte-identical. `da1.bin` is
therefore used as the base for `out/nuc6i5syb_coreboot_full.rom`.

