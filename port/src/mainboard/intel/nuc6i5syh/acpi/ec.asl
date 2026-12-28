/* SPDX-License-Identifier: GPL-2.0-only */

/*
 * The NUC6i5SYH has a self-contained embedded controller that coreboot does
 * not talk to: the vendor EC firmware keeps running the power sequencer,
 * fan and LEDs. There is therefore no EC ACPI device to describe here.
 *
 * This file exists because the SoC ASL (soc/intel/skylake/acpi/lpc.asl)
 * includes <acpi/ec.asl> from the mainboard directory.
 *
 * TODO: if the EC ever needs ACPI control (fan curve, thermal zones, EC
 * mailbox), implement it here after `acpidump` from the stock BIOS.
 */
