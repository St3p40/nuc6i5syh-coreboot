#!/bin/bash
# nuc-collect.sh — зібрати діагностику NUC на цю флешку.
#
# Використання (на NUC, з флешки):
#     sudo bash /run/media/$USER/<МІТКА>/nuc-collect.sh
# або, якщо вже стоїш у теці зі скриптом:
#     sudo bash ./nuc-collect.sh
#
# Результат: тека nuc-report-<дата> поруч зі скриптом (на флешці).
# Нічого не змінює в системі; тільки читає.

set -u

if [ "$(id -u)" -ne 0 ]; then
    echo "Потрібен root (dmesg, ACPI, pinctrl). Запитую sudo..."
    exec sudo -E bash "$0" "$@"
fi

SELF_DIR="$(cd "$(dirname "$0")" && pwd)"
STAMP="$(date +%Y%m%d-%H%M%S)"
OUT="$SELF_DIR/nuc-report-$STAMP"

if ! mkdir -p "$OUT" 2>/dev/null || [ ! -w "$OUT" ]; then
    OUT="/root/nuc-report-$STAMP"
    mkdir -p "$OUT"
    echo "Флешка недоступна для запису, пишу в $OUT"
fi

mkdir -p "$OUT/acpi" "$OUT/pinctrl" "$OUT/edid" "$OUT/codec"

run() {
    local name="$1"; shift
    {
        echo "# $*"
        "$@" 2>&1 || true
    } > "$OUT/$name"
}

echo "Збираю дані в $OUT ..."

# --- system ---------------------------------------------------------------
{
    echo "date: $(date -Is)"
    echo "kernel: $(uname -srm)"
    echo "hostname: $(hostname)"
    echo "uptime: $(uptime -p)"
    echo "cmdline: $(cat /proc/cmdline 2>/dev/null)"
    echo
    cat /etc/os-release 2>/dev/null
} > "$OUT/system.txt"

# --- DMI ------------------------------------------------------------------
for f in /sys/class/dmi/id/*; do
    [ -f "$f" ] || continue
    v=$(cat "$f" 2>/dev/null | tr -d '\0')
    [ -n "$v" ] && printf '%-28s %s\n' "$(basename "$f")" "$v"
done > "$OUT/dmi.txt"
run dmidecode.txt dmidecode
run dimm-dmi.txt dmidecode -t 17

# --- PCI / USB / block / net ---------------------------------------------
run lspci-nnvv.txt lspci -nnvv
run lspci-tree.txt lspci -t
run lsusb.txt lsusb
run lsusb-tree.txt lsusb -t
run lsblk.txt lsblk -o NAME,SIZE,TYPE,MODEL
run ip.txt ip -br a
run rfkill.txt rfkill list
run iw.txt sh -c 'command -v iw >/dev/null && iw dev || echo "iw not installed"'
run modules.txt lsmod

{
    echo "# PCI links"
    for d in /sys/bus/pci/devices/*; do
        [ -f "$d/current_link_width" ] || continue
        dev=$(basename "$d")
        printf '%-14s cur=%s/%s max=%s/%s\n' "$dev" \
            "$(cat "$d/current_link_width" 2>/dev/null)" \
            "$(cat "$d/current_link_speed" 2>/dev/null)" \
            "$(cat "$d/max_link_width" 2>/dev/null)" \
            "$(cat "$d/max_link_speed" 2>/dev/null)"
    done
    echo
    echo "# PCI devices"
    ls -l /sys/bus/pci/devices/
} > "$OUT/pci-links.txt"

for dev in 00:1c.0 00:1d.0 01:00.0 02:00.0; do
    lspci -xxx -s "$dev" > "$OUT/lspci-config-${dev//:/-}.txt" 2>&1 || true
done

# --- logs -----------------------------------------------------------------
run dmesg.txt dmesg
run dmesg-pcie.txt sh -c "dmesg | grep -iE 'pcie|iwlwifi|0000:00:1c|0000:01:00|thunderbolt|aer' | tail -200"
run journal-kernel.txt journalctl -k -b --no-pager

# --- EFI ------------------------------------------------------------------
run efibootmgr.txt efibootmgr -v
{
    echo "# efivars count: $(ls /sys/firmware/efi/efivars 2>/dev/null | wc -l)"
    ls /sys/firmware/efi/efivars 2>/dev/null
} > "$OUT/efivars.txt"

# --- ACPI / pinctrl / sensors --------------------------------------------
cp /sys/firmware/acpi/tables/* "$OUT/acpi/" 2>/dev/null || true
for f in /sys/kernel/debug/pinctrl/*/pins \
         /sys/kernel/debug/pinctrl/*/pinconf-pins \
         /sys/kernel/debug/pinctrl/*/pinmux-pins \
         /sys/kernel/debug/pinctrl/*/gpio-ranges; do
    [ -r "$f" ] || continue
    cp "$f" "$OUT/pinctrl/$(echo "$f" | tr '/' '_')" 2>/dev/null || true
done
cp /sys/kernel/debug/gpio "$OUT/gpio-debugfs.txt" 2>/dev/null || true

run sensors.txt sensors
{
    for h in /sys/class/hwmon/hwmon*; do
        n=$(cat "$h/name" 2>/dev/null)
        t=$(cat "$h/temp1_input" 2>/dev/null)
        [ -n "$t" ] && echo "$n: $((t/1000))C"
    done
} > "$OUT/thermals.txt"

# --- display / audio ------------------------------------------------------
for f in /sys/class/drm/*/status; do
    [ -f "$f" ] || continue
    echo "$(basename "$(dirname "$f")"): $(cat "$f")"
done > "$OUT/drm-status.txt"
for f in /sys/class/drm/*/edid; do
    [ -s "$f" ] || continue
    cp "$f" "$OUT/edid/$(basename "$(dirname "$f")").bin"
done

for c in /proc/asound/card*/codec#*; do
    [ -r "$c" ] || continue
    cp "$c" "$OUT/codec/$(echo "$c" | tr '/' '_')" 2>/dev/null || true
done

# --- summary --------------------------------------------------------------
{
    echo "BIOS:     $(cat /sys/class/dmi/id/bios_version 2>/dev/null)"
    echo "Board:    $(cat /sys/class/dmi/id/board_name 2>/dev/null)"
    echo "Kernel:   $(uname -r)"
    echo
    echo "== network interfaces =="
    ip -br a 2>/dev/null
    echo
    echo "== wifi rfkill =="
    rfkill list 2>/dev/null
    echo
    echo "== pcie root ports =="
    lspci -nn 2>/dev/null | grep -E 'PCI bridge|Network controller|Non-Volatile'
} > "$OUT/summary.txt"

find "$OUT" -type f > "$OUT/MANIFEST.txt"
chmod -R a+r "$OUT" 2>/dev/null || true

echo
echo "Готово: $OUT"
echo "Скопіюй усю теку nuc-report-* назад на цей ПК (флешкою) і скажи мені."
echo "Якщо тека в /root — скопіюй її на флешку сам:"
echo "    sudo cp -r $OUT /run/media/\$USER/<МІТКА>/"
