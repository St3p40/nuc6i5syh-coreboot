#!/bin/bash
# SPDX-License-Identifier: GPL-2.0-only
#
# Build the NUC6i5SYB image.
#
# Usage:
#   scripts/build.sh                   # EDK2 (default)
#   scripts/build.sh seabios           # SeaBIOS fallback
#   scripts/build.sh linuxboot         # LinuxBoot (expected NOT to fit)
#
set -eu

HERE="$(cd "$(dirname "$0")/.." && pwd)"
VARIANT="${1:-edk2}"

# SeaBIOS' build uses "python"; Ubuntu 24.04 only ships python3.
# EDK2's BaseTools need nasm, installed locally under tools/nasm-root.
export PATH="$HERE/tools/bin:$HERE/tools/nasm-root/usr/bin:$PATH"

cd "$HERE/coreboot"

case "$VARIANT" in
edk2)      CFG="$HERE/configs/nuc6i5syh_edk2.config" ;;
seabios)   CFG="$HERE/configs/nuc6i5syh_seabios.config" ;;
linuxboot) CFG="$HERE/configs/nuc6i5syh_linuxboot.config" ;;
*) echo "unknown variant: $VARIANT" >&2; exit 1 ;;
esac

cp "$CFG" .config
make olddefconfig
make -j"$(nproc)"

echo
echo "built: $HERE/coreboot/build/coreboot.rom"
ls -l build/coreboot.rom
