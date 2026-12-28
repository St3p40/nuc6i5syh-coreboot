#!/bin/bash
# SPDX-License-Identifier: GPL-2.0-only
#
# Copy the tracked board port into the (git-ignored) coreboot checkout and
# prepare the small build helpers.
#
# Usage: scripts/install-port.sh
#
set -eu

HERE="$(cd "$(dirname "$0")/.." && pwd)"
DEST="$HERE/coreboot/src/mainboard/intel/nuc6i5syh"

mkdir -p "$DEST"
cp -a "$HERE/port/src/mainboard/intel/nuc6i5syh/." "$DEST/"

# SeaBIOS' build calls "python"; Ubuntu 24.04 only has python3.
mkdir -p "$HERE/tools/bin"
ln -sf "$(command -v python3)" "$HERE/tools/bin/python"

echo "installed port into $DEST"
find "$DEST" -type f | sort
