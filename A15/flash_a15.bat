@echo off
echo ========================================================
echo  Renkai Bootloader Flash - Infinix Note 40 Pro+ 5G (X6851B)
echo  Platform: MediaTek Dimensity 7020 (MT6855)
echo ========================================================
echo.

fastboot flash lk_a lk-patched.img
if errorlevel 1 goto error

fastboot flash lk_b lk-patched.img
if errorlevel 1 goto error

echo.
echo ========================================================
echo  LK flashed successfully to both slots (lk_a and lk_b)!
echo  Remember: If this is your first time flashing Renkai,
echo  perform 'Format Data' in recovery to adapt keymaster.
echo ========================================================
pause
exit /b 0

:error
echo.
echo [!] Flashing failed! Check fastboot connection.
pause
exit /b 1
