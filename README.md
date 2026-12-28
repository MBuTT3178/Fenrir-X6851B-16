# Fenrir Bootloader Suite — Infinix Note 40 Pro+ 5G (X6851B)

A Little Kernel (LK) patchset and recovery tooling for the **Infinix Note 40 Pro+ 5G (`X6851B`)** running **Android 15 (XOS 15.1.2)** and **Android 16 (XOS 16.3.0)** on the **MediaTek Dimensity 7020 (`MT6855`)** architecture.

This port adapts the Fenrir bootloader engine to bypass verification policies, spoof verified boot state to green, emulate hardware lock state to userspace, and unrestrict fastboot operations while allowing custom kernels, recoveries, and ported ROMs to pass hardware-backed integrity checks.

---

## Target Platform & Build Information

- **Device:** Infinix Note 40 Pro+ 5G
- **Model Number:** `X6851B`
- **SoC:** MediaTek Dimensity 7020 (`MT6855`)
- **OS Base:** Android 15 (XOS 15.1.2) & Android 16 (XOS 16.3.0)
- **Tested Builds:** `15.1.2.155` (A15), `16.3.0.130SP09` (A16) — Confirmed Working
- **Container Structure:** Multi-partition MediaTek GFH (`lk`, `bl2_ext`, `aee`)
- **Signing Mode:** `CertBypass.OVERRIDE`

---

## Supported Firmware Builds

| Android Version | OS Base | Target Build Number | Status |
|---|---|---|---|
| Android 15 | XOS 15.1.2 | `15.1.2.155` | Tested and Working |
| Android 16 | XOS 16.3.0 | `16.3.0.130SP09` | Tested and Working |

---

## Applied Binary Patches

### Android 16 (`16.3.0.130SP09` — `A16/lk-patched.img`)

Ported from [Fenrir-X6871-A16](https://github.com/sheikhmehraann/Fenrir-X6871-A16) (`lk` partition only; `bl2_ext` and other partitions untouched):

1. **Volume Down Direct-to-Fastboot (`lk+0x00EB14`):**
   Hooks the Volume Down (`detect_key(1)`) branch inside `boot_mode_check()` to force boot mode `0x63`, so holding `Power + Volume Down` from power-off enters fastboot directly (bypassing factory test screens), mirroring A15 behavior.
2. **Stage 1 Fastboot Hook (`lk+0x002800`, hooked at `lk+0x0119C0`):**
   Hooks `boot_mode == 0x63` directly into fastboot init/handler without modifying `bl2_ext`.
3. **Lock, Secure Boot & Verified Boot State Spoofing:**
   Spoofs `get_lock_state()` -> `4` (`LKS_LOCKED`), `spoof_lock_state`, `spoof_sboot_state` (`0x22`), `bypass_security_control`, `dont_relock_seccfg`, `set_verified_boot_state` -> `GREEN`, `set_avb_boot_state` -> `GREEN`, and `get_avb_boot_state` -> `0`.
4. **TEE Root of Trust & Cmdline Public Key Digest:**
   Injects the stock `X6851B` A16 OEM `vbmeta` public key SHA-256 (`6fdb7dd22bf87c9deeb627b7ea71d39aebf69854779b795344cc9358bd25af2b`) into TEE SMC `0xC2000120` and `androidboot.vbmeta.public_key_digest`, plus `androidboot.vbmeta.device_state=locked`, `androidboot.verifiedbootstate=green`, and `androidboot.veritymode=enforcing` (`ignore_corruption`).
5. **AVB Verification Bypass & Warning Screen Neutralization:**
   Enables `ALLOW_VERIFICATION_ERROR`, forces `validate_vbmeta_public_key` trusted, skips `avb_slot_verify` / MediaTek cert verification halts and `img_auth_required` checks, forces AVB cmdline emission, and disables the Orange/Yellow/Red AVB warning screen (`0x05F054`).
6. **Watchdog, Kernel UART & `cert2` Override:**
   Disables AP watchdog (`disable_ap_watchdog`, `disable_ap_watchdog_doe`), sets `mtk_printk_ctrl.disable_uart=0`, and re-signs `lk` via `CertBypass.OVERRIDE`.

> [!IMPORTANT]
> **Android 16 requires `vbmeta` to be enabled** (`Flags: 0`). Do not flash a `Flags: 2` (`VERIFICATION_DISABLED`) `vbmeta` — it stalls Android 16 `first_stage_init` at the boot logo.

### Android 15 (`15.1.2.155` — `A15/lk-patched.img`)

1. **Verified Boot State Spoofing (`lk`):**
   Patches the boot state writer routine from `STR W0` to `STR WZR`, enforcing `androidboot.verifiedbootstate=green` and eliminating the 5-second unlocked boot warning.
2. **AVB Error Allowance (`lk`):**
   Replaces `MOV W22, WZR` with `MOV W22, #1` to permit bootloader continuation on AVB verification mismatches.
3. **DM-Verity Mode Spoofing (`lk`):**
   Rewrites fallback verity parameter strings (`eio`, `logging`) to `enforcing`.
4. **Hardware Verification Policy Override (`lk`, `bl2_ext`, `aee`):**
   Overrides `sec_get_vfy_policy()` to return `0` (`MOV W0, #0; RET`), preventing boot halts on modified kernels and custom recoveries.
5. **Lock State & Sboot Emulation (`lk`, `bl2_ext`, `aee`):**
   Spoofs secure boot state to `0x222` and lock state to `LKS_LOCK` (`4`), exposing a locked bootloader status to TEE, Keymaster, and Android userspace.
6. **Fastboot Usability Enhancements (`lk`):**
   Directs Volume Down keypress directly to Fastboot mode (bypassing factory test screens) and extends fastboot idle timeout from 60 seconds to 10 minutes.
7. **Clean Container Re-signing:**
   Recomputes header and image SHA-256 hashes and signs modified sub-partitions via dual-mode certificate override.

---

## Flashing Instructions

> [!IMPORTANT]
> **Format Data Required:** Lock state emulation alters key derivation in hardware Keymaster. If migrating from an unlocked bootloader, format userdata in recovery (`Wipe -> Format Data -> type 'yes'`) before booting system.

### Option 1: Multi-Platform Flashable ZIP (Recommended)

Download `Infinix-Note-40-Pro-5G-X6851B-Fenrir-X6851B-Flashable.zip` from [Releases](https://github.com/MBuTT3178/Fenrir-X6851B/releases).

- **In Custom Recovery (OrangeFox / TWRP):**
  Transfer the ZIP to your phone and flash it directly in recovery.
- **In Fastboot (PC / Termux):**
  Extract the ZIP and run the bundled flash script:
  - **Windows:** `flash_windows.bat`
  - **Linux / macOS:** `bash flash_linux.sh`
  - **Termux (Android-to-Android):** `bash flash_termux.sh`

### Option 2: Fastboot Scripts (Repository Clone)

- **Android 16 (`A16/`):**
  1. **VBMeta must be enabled** (`Flags: 0`) — do not flash a disabled `vbmeta`.
  2. Reboot into Fastboot mode: run `adb reboot bootloader`, or on stock LK hold `Power + Volume Up` to enter Stock Recovery -> `Reboot to bootloader`. Once this Fenrir LK is flashed, holding `Power + Volume Down` from power-off enters Fastboot directly.
  3. Navigate to `A16/` and run `flash_a16.bat` (Windows) or `bash flash_a16.sh` (Linux/macOS), or manually from the repo root:
     ```bash
     fastboot flash lk_a A16/lk-patched.img
     fastboot flash lk_b A16/lk-patched.img
     fastboot reboot
     ```
- **Android 15 (`A15/`):**
  1. Reboot the device into Fastboot mode (Power off, hold `Power + Volume Down`).
  2. Navigate to the `A15` directory.
  3. Run the automated script:
     - **Windows:** `flash_a15.bat`
     - **Linux / macOS:** `bash flash_a15.sh`
  4. Reboot into recovery:
     ```bash
     fastboot reboot recovery
     ```
  5. In recovery, format data and reboot to system.

### Option 3: Manual Terminal Commands (A15)

```bash
fastboot flash lk_a A15/lk-patched.img
fastboot flash lk_b A15/lk-patched.img
fastboot reboot recovery
```

---

## Custom ROMs & AVB Flag Removal

When running stock XOS, standard recovery fstabs function directly. When installing GSI or ported ROMs, AVB flags must be removed from the recovery ramdisk so third-party system images mount without signature conflicts.

A dedicated clean stripper is included in `Tools/build_clean_orangefox_avb.py`. It strips all `avb`, `avb=vbmeta_system`, and `avb_keys` flags from `fstab.mt6855` and updates the vendor ramdisk table without trailing whitespace corruption:

```bash
py -3 Tools/build_clean_orangefox_avb.py <input_recovery.img> <output_patched.img>
```

---

## Building & Verification from Source

Requirements: Python 3.8+ with `lz4` and `pyasn1`.

```bash
pip install lz4 pyasn1

# Build & verify Android 16 (16.3.0.130SP09)
py -3 Tools/build_a16.py
py -3 Tools/verify_a16.py

# Build & verify Android 15 (15.1.2.155)
py -3 Tools/build_a15.py
py -3 Tools/verify.py
```

---

## Credits & Acknowledgments

- **[Sheikh Mehraan](https://github.com/sheikhmehraann):** Author of [Renkai-X6871](https://github.com/sheikhmehraann/Renkai-X6871) and [Fenrir-X6871](https://github.com/sheikhmehraann/Fenrir-X6871) for Infinix GT 20 Pro, architecture design, and technical guidance.
- **[R0rt1z2](https://github.com/R0rt1z2):** Upstream [Fenrir](https://github.com/R0rt1z2/fenrir) and [liblk](https://github.com/R0rt1z2/liblk) research, GFH parser implementation, and certificate bypass methodology.
- **MBuTT3178:** Port, patch adaptation, testing, and maintenance for Infinix Note 40 Pro+ 5G (`X6851B`).

---

## License

This project is licensed under the MIT License. See [LICENSE](LICENSE) for details.
