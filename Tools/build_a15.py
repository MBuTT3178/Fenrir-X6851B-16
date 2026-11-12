#!/usr/bin/env python3
"""
Renkai / Fenrir Bootloader Builder - Infinix Note 40 Pro+ 5G (X6851B)
Platform: MediaTek Dimensity 7020 (MT6855) | Android 15 (XOS 15)

Credits:
- Sheikh Mehraan (https://github.com/sheikhmehraann/Renkai-X6871)
- R0rt1z2 (https://github.com/R0rt1z2/fenrir, https://github.com/R0rt1z2/liblk)
- Ported for X6851B by MBuTT3178
"""

import sys, os, hashlib
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parent
REPO_DIR = TOOLS_DIR.parent
sys.path.insert(0, str(TOOLS_DIR))

from liblk.image import LkImage
from cert_bypass import CertBypass, apply_cert_bypass

STOCK_PATH = REPO_DIR / "A15" / "lk-stock-backup.img"
OUTPUT_PATH = REPO_DIR / "A15" / "lk-patched.img"

def h2b(s: str) -> bytes:
    return bytes.fromhex(s.replace(" ", ""))

def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(65536):
            h.update(chunk)
    return h.hexdigest()

def main():
    print("=" * 72)
    print("  RENKAI BOOTLOADER BUILDER - INFINIX NOTE 40 PRO+ 5G (X6851B)")
    print("  Platform: MediaTek Dimensity 7020 (MT6855) | Android 15")
    print("=" * 72)

    if not STOCK_PATH.exists():
        print(f"[-] Error: Stock file not found at {STOCK_PATH}")
        sys.exit(1)

    img = LkImage(str(STOCK_PATH))

    # 1. Force Green State Setter in lk
    lk_data = bytearray(img.partitions["lk"].data)
    p_green = h2b("48 03 00 d0 00 59 03 b9 c0 03 5f d6")
    r_green = h2b("48 03 00 d0 1f 59 03 b9 c0 03 5f d6")
    idx = lk_data.find(p_green)
    assert idx != -1, "Green setter pattern not found"
    lk_data[idx:idx+len(r_green)] = r_green
    print(f"[+] [1] Force Green State: Applied at lk+0x{idx:06X}")

    # 2. AVB Allow Verification Error in lk
    p_avb = h2b("f6 03 1f 2a 60 00 80 52")
    r_avb = h2b("36 00 80 52 60 00 80 52")
    idx = lk_data.find(p_avb)
    assert idx != -1, "AVB verification error pattern not found"
    lk_data[idx:idx+len(r_avb)] = r_avb
    print(f"[+] [2] AVB Allow Verification Error: Applied at lk+0x{idx:06X}")

    # 3. Fastboot Idle Timeout Extension in lk
    p_timeout = h2b("a8 22 40 f9 00 4c 9d 52 00 01 3f d6")
    r_timeout = h2b("a8 22 40 f9 00 f8 84 52 00 01 3f d6")
    idx = lk_data.find(p_timeout)
    assert idx != -1, "Fastboot timeout pattern not found"
    lk_data[idx:idx+len(r_timeout)] = r_timeout
    print(f"[+] [3] Fastboot 10-Min Timeout: Applied at lk+0x{idx:06X}")

    # 4. Vol Down Fastboot Direct Jump in lk
    p_voldown = h2b("50 8b 01 94 80 00 00 36")
    r_voldown = h2b("fb ff ff 17 1f 20 03 d5")
    idx = lk_data.find(p_voldown)
    assert idx != -1, "Vol Down hook pattern not found"
    lk_data[idx:idx+len(r_voldown)] = r_voldown
    print(f"[+] [4] Vol-Down Fastboot Jump: Applied at lk+0x{idx:06X}")

    # 5. DM-Verity Enforcing String Spoof in lk
    p_verity = b"eio\x00ignore_zero_blocks\x00logging\x00"
    r_verity = b"enforcing\x00" + b"\x00" * 11 + b"enforcing\x00"
    assert len(p_verity) == len(r_verity)
    idx = lk_data.find(p_verity)
    assert idx != -1, "Verity strings not found"
    lk_data[idx:idx+len(r_verity)] = r_verity
    print(f"[+] [5] DM-Verity Enforcing Spoof: Applied at lk+0x{idx:06X}")

    img.partitions["lk"].data = bytes(lk_data)

    # 6. Multi-Partition Core Patches
    multi_patches = [
        ("sec_get_vfy_policy",
         "00 01 00 b4 fd 7b bf a9",
         "00 00 80 52 c0 03 5f d6"),
        ("spoof_sboot_state (0x222)",
         "fd 7b be a9 f3 0b 00 f9 fd 03 00 91 f3 03 00 aa 20 00 80 52",
         "48 04 80 52 08 00 00 b9 00 00 80 52 c0 03 5f d6 1f 20 03 d5"),
        ("spoof_lock_state (LKS_LOCK = 4)",
         "20 02 00 b4 fd 7b be a9 f3 0b 00 f9 fd 03 00 91",
         "88 00 80 52 08 00 00 b9 00 00 80 52 c0 03 5f d6"),
        ("dont_relock_seccfg",
         "fd 7b be a9 f3 0b 00 f9 fd 03 00 91 f3 03 00 2a 28 00 80 52",
         "00 00 80 52 c0 03 5f d6 1f 20 03 d5 1f 20 03 d5 1f 20 03 d5"),
        ("bypass_security_control",
         "e8 0b 40 b9 1f 0d 00 71 21 01 00 54",
         "e8 0b 40 b9 1f 0d 00 71 1f 20 03 d5"),
    ]

    for name, pat_hex, repl_hex in multi_patches:
        pat = h2b(pat_hex)
        repl = h2b(repl_hex)
        total = 0
        for pname in ["lk", "bl2_ext", "aee"]:
            d = bytearray(img.partitions[pname].data)
            search = 0
            while True:
                pos = d.find(pat, search)
                if pos == -1:
                    break
                d[pos:pos+len(repl)] = repl
                total += 1
                search = pos + 1
            img.partitions[pname].data = bytes(d)
        print(f"[+] [6] {name:32s}: {total} hit(s)")

    # 7. Container Signature Re-signing
    signed = apply_cert_bypass(img, b"", CertBypass.OVERRIDE)
    print(f"[+] [7] Re-signed Sub-Partitions: {', '.join(signed)}")

    # 8. Output
    with open(OUTPUT_PATH, "wb") as f:
        f.write(bytes(img.contents))

    out_size = OUTPUT_PATH.stat().st_size
    out_hash = sha256_file(OUTPUT_PATH)

    print("=" * 72)
    print("  BUILD COMPLETE")
    print(f"  Output Path: {OUTPUT_PATH}")
    print(f"  File Size:   {out_size:,} bytes")
    print(f"  SHA-256:     {out_hash}")
    print("=" * 72)

if __name__ == "__main__":
    main()
