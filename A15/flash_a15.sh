#!/bin/bash
set -e

echo "========================================================"
echo " Fenrir Bootloader Flash - Infinix Note 40 Pro+ 5G (X6851B)"
echo " Platform: MediaTek Dimensity 7020 (MT6855)"
echo "========================================================"
echo

fastboot flash lk_a lk-patched.img
fastboot flash lk_b lk-patched.img

echo
echo "========================================================"
echo " LK flashed successfully to both slots (lk_a and lk_b)!"
echo " Remember: If this is your first time flashing Renkai,"
echo " perform 'Format Data' in recovery to adapt keymaster."
echo "========================================================"
