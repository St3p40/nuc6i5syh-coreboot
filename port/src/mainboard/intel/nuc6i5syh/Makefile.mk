## SPDX-License-Identifier: GPL-2.0-only

romstage-y += romstage.c
romstage-y += spd/spd_util.c

ramstage-y += mainboard.c
ramstage-y += ramstage.c
ramstage-y += gpio.c
ramstage-y += hda_verb.c
ramstage-$(CONFIG_MAINBOARD_USE_LIBGFXINIT) += gma-mainboard.ads

smm-$(CONFIG_HAVE_SMI_HANDLER) += fan_smi.c
