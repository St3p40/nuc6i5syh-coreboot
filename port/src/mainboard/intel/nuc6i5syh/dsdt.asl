/* SPDX-License-Identifier: GPL-2.0-only */

#include <acpi/acpi.h>
DefinitionBlock(
	"dsdt.aml",
	"DSDT",
	ACPI_DSDT_REV_2,
	OEM_ID,
	ACPI_TABLE_CREATOR,
	COREBOOT_OEM_REVISION
)
{
	#include <acpi/dsdt_top.asl>
	#include <cpu/intel/common/acpi/cpu.asl>
	#include <soc/intel/common/block/acpi/acpi/platform.asl>
	#include <soc/intel/common/block/acpi/acpi/globalnvs.asl>
	#include <southbridge/intel/common/acpi/sleepstates.asl>

	Scope (\_SB) {
		Device (PCI0)
		{
			#include <soc/intel/skylake/acpi/systemagent.asl>
			#include <soc/intel/skylake/acpi/pch.asl>

			/*
			 * The GMA SSDT generated for this board references
			 * ^^XBCL from LCD0._BCL; pull in the backlight helpers
			 * and a minimal brightness list so the method resolves.
			 */
			#include <drivers/intel/gma/acpi/gma.asl>
			Scope (GFX0)
			{
				Name (BRIG, Package () { 0, 100, 0, 100 })
			}
		}
	}

	/*
	 * Consumer IR receiver: logical device 0x0a of the ITE IT8607.
	 * coreboot enables the SIO logical device (IO 0x3e0, IRQ 10) in
	 * mainboard_init(); this node lets the Linux ite-cir driver bind.
	 */
	Scope (\_SB.PCI0.LPCB)
	{
		Device (CIR)
		{
			Name (_HID, EisaId ("ITE8713"))
			Name (_UID, Zero)
			Name (_CRS, ResourceTemplate ()
			{
				IO (Decode16, 0x03E0, 0x03E0, 0x01, 0x08)
				IRQNoFlags () { 10 }
			})
		}
	}
}
