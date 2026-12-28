#!/bin/bash
# SPDX-License-Identifier: GPL-2.0-only
#
# Dump the Intel flash descriptor and extract every region from a full
# 8 MiB SPI image. Read-only: it never writes to hardware.
#
# Usage:
#   tools/layout.sh /path/to/nuc-stock-1.bin [outdir]
#
# Requires ifdtool (build it once):
#   make -C coreboot/util/ifdtool
#
set -eu

DUMP="${1:?usage: layout.sh <dump.bin> [outdir]}"
OUT="${2:-layout-out}"
IFDTOOL="${IFDTOOL:-$HOME/agent-work/coreboot-nuc/coreboot/util/ifdtool/ifdtool}"

if [ ! -x "$IFDTOOL" ]; then
	echo "ifdtool not found at $IFDTOOL" >&2
	echo "build it with: make -C $HOME/agent-work/coreboot-nuc/coreboot/util/ifdtool" >&2
	exit 1
fi
if [ ! -f "$DUMP" ]; then
	echo "no such dump: $DUMP" >&2
	exit 1
fi

SIZE=$(stat -c %s "$DUMP")
echo "image: $DUMP ($SIZE bytes)"

mkdir -p "$OUT"

echo "=== descriptor ==="
"$IFDTOOL" -d "$DUMP" | tee "$OUT/descriptor.txt"

echo "=== regions ==="
(
	cd "$OUT"
	"$IFDTOOL" -x "$DUMP"
)
ls -l "$OUT"
