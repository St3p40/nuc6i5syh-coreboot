/* SPDX-License-Identifier: GPL-2.0-only */

#include <device/azalia_device.h>

/*
 * Realtek ALC283 — NUC6i5SYB/SYH (board H81131-504).
 *
 * Pin configuration taken verbatim from the running stock BIOS 0073:
 *   /proc/asound/card0/codec#0
 *
 *   Subsystem Id: 0x80862063
 *   0x12: 0x40000000   0x14: 0x411111f0   0x17: 0x411111f0
 *   0x18: 0x411111f0   0x19: 0x01a11020   0x1a: 0x411111f0
 *   0x1b: 0x411111f0   0x1d: 0x40500001   0x1e: 0x411111f0
 *   0x21: 0x01211010
 *
 * Only NID 0x19 (mic, combo jack) and 0x21 (headphone out) are real jacks.
 */

static const u32 alc283_verbs[] = {
	AZALIA_SUBVENDOR(0, 0x80862063),

	AZALIA_PIN_CFG(0, 0x12, 0x40000000),
	AZALIA_PIN_CFG(0, 0x14, 0x411111f0),
	AZALIA_PIN_CFG(0, 0x17, 0x411111f0),
	AZALIA_PIN_CFG(0, 0x18, 0x411111f0),
	AZALIA_PIN_CFG(0, 0x19, 0x01a11020),
	AZALIA_PIN_CFG(0, 0x1a, 0x411111f0),
	AZALIA_PIN_CFG(0, 0x1b, 0x411111f0),
	AZALIA_PIN_CFG(0, 0x1d, 0x40500001),
	AZALIA_PIN_CFG(0, 0x1e, 0x411111f0),
	AZALIA_PIN_CFG(0, 0x21, 0x01211010),
};

const u32 pc_beep_verbs[0] = {};

struct azalia_codec mainboard_azalia_codecs[] = {
	{
		.name         = "Realtek ALC283",
		.vendor_id    = 0x10ec0283,
		.subsystem_id = 0x80862063,
		.address      = 0,
		.verbs        = alc283_verbs,
		.verb_count   = ARRAY_SIZE(alc283_verbs),
	},
};

AZALIA_ARRAY_SIZES;
