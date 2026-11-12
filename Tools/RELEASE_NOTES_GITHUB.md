## Renkai Bootloader Suite v1.0 — Infinix Note 40 Pro+ 5G (X6851B)

Initial release of the Renkai / Fenrir bootloader port for the **Infinix Note 40 Pro+ 5G (`X6851B`)** on **Android 15 (XOS 15.1.2, tested on build `15.1.2.155`)** powered by the **MediaTek Dimensity 7020 (`MT6855`)**.

### Features

- **Green Boot State Spoofing:** Removes the 5-second orange boot warning; kernel bootconfig receives `androidboot.verifiedbootstate="green"`.
- **Hardware Lock State Emulation:** Reports `androidboot.vbmeta.device_state="locked"` to TEE, Keymaster, and userspace.
- **DM-Verity Mode Enforcing:** Ensures verity reports enforcing across sub-partitions.
- **Verification Policy Overrides:** Prevents boot authentication errors on modified kernels and custom recoveries.
- **Fastboot Controls:** Direct Volume Down shortcut to fastboot mode and extended 10-minute idle connection timeout.
- **Verified Working:** Tested on physical Infinix Note 40 Pro+ 5G hardware.

### Flashing Options

1. **Multi-Platform Flashable ZIP (Recommended):**
   Flash `Infinix-Note-40-Pro-5G-X6851B-Fenrir-X6851B-Flashable.zip` directly in OrangeFox / TWRP, or extract and run `flash_windows.bat` / `flash_linux.sh` / `flash_termux.sh` in Fastboot mode.
2. **Fastboot Image Flashing:**
   ```bash
   fastboot flash lk_a lk-patched.img
   fastboot flash lk_b lk-patched.img
   fastboot reboot recovery
   ```

*Note: Format Data in recovery is required on initial installation due to hardware keymaster key derivation changes under emulated locked state.*

### Credits
- **Sheikh Mehraan** ([@sheikhmehraann](https://github.com/sheikhmehraann)) for Renkai-X6871 architecture and reference implementation.
- **R0rt1z2** ([@R0rt1z2](https://github.com/R0rt1z2)) for upstream Fenrir and liblk frameworks.
- **MBuTT3178** for the X6851B MT6855 port and verification.
