/* SPDX-License-Identifier: GPL-2.0-only */

#include <stdint.h>
#include <string.h>

#include "spd.h"

/*
 * DQ/DQS byte maps and RCOMP values are board-layout specific.
 *
 * These are not KBL-U RVP placeholders: they match the vendor BIOS 0073
 * default setup data stored in the flash image (NUC6i5SYB-SY0073.bin):
 * DQ/DQS maps and RCOMP resistor at 0x7978dc..0x79790a, RCOMP target at
 * 0x31303c (also duplicated at 0x797a78 / 0x797ab4).
 *
 * The board has one DIMM per channel; romstage.c sets DqPinsInterleaved=1.
 */

void mainboard_fill_dq_map_data(void *dq_map_ch0, void *dq_map_ch1)
{
	const u8 dq_map[2][12] = {
		{ 0x0F, 0xF0, 0x00, 0xF0, 0x0F, 0xF0,
		  0x0F, 0x00, 0xFF, 0x00, 0xFF, 0x00 },
		{ 0x33, 0xCC, 0x00, 0xCC, 0x33, 0xCC,
		  0x33, 0x00, 0xFF, 0x00, 0xFF, 0x00 } };
	memcpy(dq_map_ch0, dq_map[0], sizeof(dq_map[0]));
	memcpy(dq_map_ch1, dq_map[1], sizeof(dq_map[1]));
}

void mainboard_fill_dqs_map_data(void *dqs_map_ch0, void *dqs_map_ch1)
{
	const u8 dqs_map[2][8] = {
		{ 0, 1, 3, 2, 4, 5, 6, 7 },
		{ 1, 0, 4, 5, 2, 3, 6, 7 } };
	memcpy(dqs_map_ch0, dqs_map[0], sizeof(dqs_map[0]));
	memcpy(dqs_map_ch1, dqs_map[1], sizeof(dqs_map[1]));
}

void mainboard_fill_rcomp_res_data(void *rcomp_ptr)
{
	const u16 RcompResistor[3] = { 200, 81, 162 };
	memcpy(rcomp_ptr, RcompResistor, sizeof(RcompResistor));
}

void mainboard_fill_rcomp_strength_data(void *rcomp_strength_ptr)
{
	const u16 RcompTarget[5] = { 100, 40, 40, 23, 40 };
	memcpy(rcomp_strength_ptr, RcompTarget, sizeof(RcompTarget));
}
