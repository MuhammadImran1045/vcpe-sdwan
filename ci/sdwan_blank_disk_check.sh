#!/bin/sh
set -eu

root=$(findmnt -n -o SOURCE /)
system_parent=$(lsblk -nro PKNAME "$root")
[ -n "$system_parent" ] || exit 10

candidate=$(readlink -f /dev/disk/by-path/pci-0000:00:04.0-scsi-0:0:0:0)

[ -b "$candidate" ] || exit 11
[ "$candidate" != "/dev/$system_parent" ] || exit 12
[ "$(lsblk -dnro TYPE "$candidate")" = disk ] || exit 13
[ "$(blockdev --getsize64 "$candidate")" = 21474836480 ] || exit 14

# Refuse an existing filesystem, partition, or mount.
if lsblk -nr -o FSTYPE "$candidate" | grep -q '[^[:space:]]'; then
    echo "REFUSED: Existing filesystem detected"
    exit 20
fi

if [ "$(lsblk -nr -o NAME "$candidate" | wc -l)" -ne 1 ]; then
    echo "REFUSED: Existing partitions detected"
    exit 21
fi

if lsblk -nr -o MOUNTPOINTS "$candidate" | grep -q '[^[:space:]]'; then
    echo "REFUSED: Mounted disk detected"
    exit 22
fi

# Inspect existing disk signatures without changing them.
if [ -n "$(wipefs -n "$candidate")" ]; then
    echo "REFUSED: Existing disk signature detected"
    exit 23
fi

if blkid -p "$candidate" >/dev/null 2>&1; then
    echo "REFUSED: Existing block-device signature detected"
    exit 24
fi

echo "BLANK-DISK-CHECK-PASSED"
echo "NO DISK MODIFICATIONS"
