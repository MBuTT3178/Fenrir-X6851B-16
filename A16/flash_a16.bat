@echo off
echo ========================================================
echo  Fenrir Bootloader Flash - Infinix Note 40 Pro+ 5G (X6851B)
echo  Platform: MediaTek Dimensity 7020 (MT6855) - Android 16
echo ========================================================
echo.

fastboot flash vbmeta_a vbmeta-stock-backup.img
if errorlevel 1 goto error

fastboot flash vbmeta_b vbmeta-stock-backup.img
if errorlevel 1 goto error

fastboot flash lk_a lk-patched.img
if errorlevel 1 goto error

fastboot flash lk_b lk-patched.img
if errorlevel 1 goto error

echo.
echo ========================================================
echo  LK and VBMeta flashed to both slots (_a and _b)!
echo  - Note: Keep stock vbmeta on stock super/OS partitions.
echo  - Fastboot access on A16: adb reboot bootloader or
echo    Recovery -^> Reboot to bootloader.
echo ========================================================
pause
exit /b 0

:error
echo.
echo [!] Flashing failed! Check fastboot connection.
pause
exit /b 1
