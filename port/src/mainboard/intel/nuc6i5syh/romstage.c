/* SPDX-License-Identifier: GPL-2.0-only */

#include <console/console.h>
#include <fsp/api.h>
#include <soc/romstage.h>
#include <spd_bin.h>

#include "spd/spd.h"

/*
 * DDR4 SO-DIMM memory init for the NUC6i5SYH.
 *
 * Two slots, one per channel:
 *   channel 0 slot 0 -> SMBus 0x50
 *   channel 1 slot 0 -> SMBus 0x52
 *
 * SPD is read over the PCH SMBus by coreboot and handed to FSP-M. DDR4 SPD
 * is 512 bytes (CONFIG_DIMM_SPD_SIZE=512).
 */
void mainboard_memory_init_params(FSPM_UPD *mupd)
{
	FSP_M_CONFIG *mem_cfg = &mupd->FspmConfig;
	FSP_M_TEST_CONFIG *tcfg = &mupd->FspmTestConfig;
	struct spd_block blk = {
		.addr_map = { 0x50, 0x51, 0x52, 0x53 },
	};

	mainboard_fill_dq_map_data(&mem_cfg->DqByteMapCh0,
				   &mem_cfg->DqByteMapCh1);
	mainboard_fill_dqs_map_data(&mem_cfg->DqsMapCpu2DramCh0,
				    &mem_cfg->DqsMapCpu2DramCh1);
	mainboard_fill_rcomp_res_data(&mem_cfg->RcompResistor);
	mainboard_fill_rcomp_strength_data(&mem_cfg->RcompTarget);

	/* One DIMM per channel on this board. */
	mem_cfg->DqPinsInterleaved = 1;

	get_spd_smbus(&blk);

	if (!blk.spd_array[0])
		printk(BIOS_WARNING, "No SPD found on channel 0 (0x50)\n");
	if (!blk.spd_array[2])
		printk(BIOS_WARNING, "No SPD found on channel 1 (0x52)\n");

	mem_cfg->MemorySpdDataLen = blk.len;
	mem_cfg->MemorySpdPtr00 = (uintptr_t)blk.spd_array[0];
	mem_cfg->MemorySpdPtr10 = (uintptr_t)blk.spd_array[2];

	/*
	 * The Management Engine is not running on this board (the vendor
	 * firmware does not start it either). Do not send the ChipsetInit/DID
	 * HECI messages to the ME; otherwise FSP-M blocks for ~20 seconds
	 * inside FspMemoryInit waiting for the missing ME.
	 *
	 * Do NOT set DisableHeciRetry/DisableMessageCheck: with those flags
	 * FSP-S later blocks for ~5 seconds inside FspSiliconInit.
	 */
	tcfg->ChipsetInitMessage = 0;
	tcfg->SendDidMsg = 0;
	tcfg->DidInitStat = 1;		/* Force ME DID init status = success */
}
