# Upstream readiness (coreboot)

Status: working board port, not yet an upstream candidate. This file tracks
the gaps left before submitting to review.coreboot.org (Gerrit).

Done:
- self-contained `port/src/mainboard/intel/nuc6i5syh/` (Kconfig auto-globbed);
- SoC patch 0001 only has `SOC_INTEL_SKYLAKE_SKIP_CSE_INIT` (Kconfig + romstage);
- SoC patch 0002 has the SMM fan hook (`mainboard_smi_tco_timeout()` call in
  `smihandler.c`, weak stub, `tco_lockdown()` moved after APM finalize);
- SDXC fixed board-level only: `device ref sdxc` + `device ref uart0` and
  `SerialIoDevMode[Uart0] = PchSerialIoPci` in `devicetree.cb` (LPSS UART0
  is function 0 of PCI device 1e; Linux only scans functions 1-7 when
  function 0 exists); `FORCE_SDCARD` hack removed; verified `mmc0`/`mmcblk0`
  hotplug;
- `HAVE_ACPI_RESUME` removed (S3 untested);
- HDA verbs taken from vendor codec dump; GPIO table from vendor pinctrl.

Remaining gaps:
- **ME workarounds**: `SOC_INTEL_SKYLAKE_SKIP_CSE_INIT`, `DISABLE_HECI1_AT_PRE_BOOT`
  and the FSP-M `DidInitStat=1 / ChipsetInitMessage=0 / SendDidMsg=0` hack are
  needed only because this unit's ME is dead. Needs a clean generic option or
  maintainer agreement; upstream may not accept the board without it.
- **SMM fan controller**: board-specific TCO+SMI fan driver plus generic hook
  changes in SoC code; needs review/redesign (or keep it as a separate optional
  patch). Linux needs `iTCO_wdt` blacklisted so it does not touch TCO.
- **Memory configuration**: `spd/spd_util.c` still uses KBL-U RVP DQ/DQS/RCOMP
  reference values and SPD read from SMBus; real board values should be
  extracted/verified.
- **Devicetree guesses**: gpe0_dw*, deep_s5*, PmConfigSlp* and USB `OC_SKIP`
  mappings still need hardware verification.
- **ACPI**: minimal DSDT; `ec.asl`/`superio.asl` empty; no thermal/fan ACPI.
- **Peripheral coverage**: SD reader works (tested high-speed card; UHS modes
  untested), S3 unsupported, GbE link and mini-DP untested; CIR needs
  userspace daemon because in-kernel `ite-cir` does not handle IT8607
  reliably.
- **Process**: split into Gerrit commits with Signed-off-by, run `util/lint`,
  clean comments/TODOs, add board status/test matrix.
