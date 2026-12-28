#!/bin/bash
set -e

echo "========================================================"
echo " Fenrir Bootloader Flash - Infinix Note 40 Pro+ 5G (X6851B)"
echo " Platform: MediaTek Dimensity 7020 (MT6855) - Android 16"
echo "========================================================"
echo

fastboot flash vbmeta_a vbmeta-stock-backup.img
fastboot flash vbmeta_b vbmeta-stock-backup.img
fastboot flash lk_a lk-patched.img
fastboot flash lk_b lk-patched.img

echo
echo "========================================================"
echo " LK and VBMeta flashed to both slots (_a and _b)!"
echo " - Note: Keep stock vbmeta on stock super/OS partitions."
echo " - Fastboot access on A16: adb reboot bootloader or"
echo "   Recovery -> Reboot to bootloader."
echo "========================================================"
