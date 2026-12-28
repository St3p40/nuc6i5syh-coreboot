# TASKS

Legend: todo / doing / done / blocked. One line per task.

- [done] T1 clone coreboot 26.09 + baseline board analysis (docs/BASELINE.md)
- [done] T2 layout tool (tools/layout.sh, tools/make_full_image.py) + docs/LAYOUT.md
- [done] T3 blobs inventory (blobs/README.md, real sizes + sha256)
- [done] T4 board port src/mainboard/intel/nuc6i5syh
- [done] T5 configs + build (MAKE_EXIT=0) + scoped lint
- [done] T6 docs/FLASH_PLAN.md
- [done] T7 docs/RISKS.md
- [done] T8 REPORT.md
- [done] T9 SSH access + hardware survey (docs/HARDWARE.md)
- [done] T10 root-only data: GPIO table, ACPI, SPD, dmidecode
- [done] T11 live flash layout, region reads, Boot Guard heuristic
- [blocked] T12 external flash + first boot (needs the programmer; cannot be done over SSH)
