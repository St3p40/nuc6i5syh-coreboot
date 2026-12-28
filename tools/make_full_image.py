#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Splice a coreboot image into the owner's stock NUC dump.

coreboot.rom is a full-size image in which only the top CBFS_SIZE bytes are
meaningful (coreboot places CBFS at ROM_SIZE - CBFS_SIZE). This script copies
the stock dump and overwrites exactly that top range, so the flash descriptor,
ME, GbE and EC regions stay byte-identical.

Usage:
  tools/make_full_image.py <stock_dump> <coreboot.rom> <out.bin> [cbfs_size]

Defaults: cbfs_size = 0x300000 (must match CONFIG_CBFS_SIZE).
"""
import hashlib
import struct
import sys

DESC_SIG = 0x0FF0A55A


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def parse_regions(dump):
    """Return {name: (start, end)} from the flash descriptor."""
    if struct.unpack_from("<I", dump, 0x10)[0] != DESC_SIG:
        sys.exit("not an Intel flash image: bad descriptor signature at 0x10")

    f0, _f1, _f2, _ = struct.unpack_from("<IIII", dump, 0x14)
    frba = ((f0 >> 16) & 0xFF) * 0x10
    names = ["descriptor", "bios", "me", "gbe", "pdr", "ec"]
    regions = {}
    for i, name in enumerate(names):
        raw = struct.unpack_from("<I", dump, frba + 4 * i)[0]
        if raw in (0, 0xFFFFFFFF):
            continue
        base = (raw & 0x1FFF) * 0x1000
        limit = ((raw >> 16) & 0x1FFF) * 0x1000
        if base >= len(dump):
            continue
        regions[name] = (base, min(limit + 0x1000, len(dump)))
    return regions


def main():
    if len(sys.argv) < 4:
        sys.exit(__doc__)
    dump_path, cb_path, out_path = sys.argv[1:4]
    cbfs_size = int(sys.argv[4], 0) if len(sys.argv) > 4 else 0x300000

    dump = open(dump_path, "rb").read()
    cb = open(cb_path, "rb").read()

    flash_size = len(dump)
    if flash_size < 0x100000 or flash_size & (flash_size - 1):
        sys.exit(f"dump size {flash_size} is not a power of two")
    if len(cb) != flash_size:
        sys.exit(
            f"coreboot.rom is {len(cb)} bytes but the flash is {flash_size}; "
            "the coreboot ROM must be built with the same ROM size"
        )
    if cbfs_size > flash_size:
        sys.exit("cbfs_size larger than the flash")

    regions = parse_regions(dump)
    print("regions:", {k: "0x%06x-0x%06x" % v for k, v in regions.items()})

    start = flash_size - cbfs_size
    if "bios" not in regions:
        sys.exit("no BIOS region in the descriptor")
    bios_start, bios_end = regions["bios"]
    if bios_end != flash_size:
        sys.exit(f"unexpected BIOS region end 0x{bios_end:x} != 0x{flash_size:x}")
    if start < bios_start:
        sys.exit(
            "CONFIG_CBFS_SIZE is too big: coreboot needs 0x%06x-0x%06x, "
            "but the BIOS region starts at 0x%06x" % (start, flash_size, bios_start)
        )

    img = bytearray(dump)
    img[start:flash_size] = cb[start:flash_size]

    assert img[:start] == dump[:start], "regions below CBFS changed"

    open(out_path, "wb").write(img)

    print("bios region      : 0x%06x-0x%06x" % (bios_start, bios_end))
    print("coreboot range   : 0x%06x-0x%06x" % (start, flash_size))
    print("descriptor same  :", img[:0x1000] == dump[:0x1000])
    for region in ("me", "gbe", "ec"):
        if region in regions:
            s, e = regions[region]
            print("%-4s same        : %s" % (region, img[s:e] == dump[s:e]))
    print("wrote", out_path)
    print("sha256", sha256(img))


if __name__ == "__main__":
    main()
