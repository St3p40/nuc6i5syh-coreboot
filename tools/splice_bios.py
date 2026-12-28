#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Splice a coreboot BIOS region into a full 8 MiB NUC dump.

The coreboot image is an 8 MiB file whose BIOS range (0x200000..0x7fffff)
is the only meaningful part. This tool takes a full dump (descriptor + ME +
GbE + BIOS, e.g. the owner's da1.bin) and replaces only the BIOS range.

Usage:
  tools/splice_bios.py <full_dump.bin> <coreboot.rom> <out.rom>

Both inputs must be 8 MiB. The tool verifies that descriptor, ME and GbE
are unchanged in the output.
"""
import hashlib
import sys

BIOS_START = 0x200000
FLASH_SIZE = 0x800000


def sha(b):
    return hashlib.sha256(b).hexdigest()


def main():
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    dump_p, cb_p, out_p = sys.argv[1:4]
    dump = open(dump_p, "rb").read()
    cb = open(cb_p, "rb").read()
    if len(dump) != FLASH_SIZE or len(cb) != FLASH_SIZE:
        sys.exit("both inputs must be 8 MiB")

    out = bytearray(dump)
    out[BIOS_START:] = cb[BIOS_START:]

    assert out[:BIOS_START] == dump[:BIOS_START]
    assert bytes(out[BIOS_START:]) == cb[BIOS_START:]

    open(out_p, "wb").write(out)
    print("base dump       :", dump_p, "sha256", sha(dump))
    print("coreboot        :", cb_p, "sha256", sha(cb))
    print("descriptor same :", out[:0x1000] == dump[:0x1000])
    print("GbE same        :", out[0x1000:0x3000] == dump[0x1000:0x3000])
    print("ME same         :", out[0x3000:BIOS_START] == dump[0x3000:BIOS_START])
    print("wrote", out_p)
    print("sha256", sha(out))


if __name__ == "__main__":
    main()
