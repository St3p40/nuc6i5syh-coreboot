#!/bin/bash
# SPDX-License-Identifier: GPL-2.0-only
#
# Flash the coreboot BIOS region on the NUC from inside Linux (no clip).
#
# Verified on the NUC6i5SYB with coreboot already running: coreboot leaves
# BIOSWE set, but the intel-spi driver claims the controller and flashrom
# then falls back to the read-only MTD path. Unbinding the driver gives
# flashrom hardware sequencing; only the 6 MiB BIOS region is written.
#
# Usage (on the NUC, as root or with sudo):
#   tools/flash_internal.sh /path/to/coreboot-bios-only.rom
#
set -eu

IMG="${1:?usage: flash_internal.sh <coreboot.rom>}"
SPI_DEV=0000:00:1f.5
SPI_DRV=/sys/bus/pci/drivers/intel-spi

flashrom_() {
	flashrom -p internal --ifd -i bios --noverify-all "$@"
}

echo "image: $IMG"
sha256sum "$IMG"

echo "unbinding intel-spi..."
echo "$SPI_DEV" > "$SPI_DRV/unbind"
trap 'echo "$SPI_DEV" > "$SPI_DRV/bind" 2>/dev/null || true' EXIT
sleep 1

echo "writing BIOS region..."
flashrom_ -w "$IMG"

echo "verifying..."
flashrom_ -v "$IMG"

echo "rebinding intel-spi..."
echo "$SPI_DEV" > "$SPI_DRV/bind"
trap - EXIT

echo "done. Reboot to use the new image."
