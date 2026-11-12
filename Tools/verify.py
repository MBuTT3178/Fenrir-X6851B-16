#!/usr/bin/env python3
"""
Structural and Opcode Verification Script for Infinix Note 40 Pro+ 5G (X6851B)
Verifies:
1. GFH Container magic and section table headers
2. Green state opcode (STR WZR, [X20, #0x358])
3. DM-verity enforcing string patches
4. Policy override opcodes (MOV W0, #0; RET)
5. SHA256 checksums
"""

import sys, os, hashlib
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parent
REPO_DIR = TOOLS_DIR.parent
sys.path.insert(0, str(TOOLS_DIR))

from liblk.image import LkImage

PATCHED_PATH = REPO_DIR / "A15" / "lk-patched.img"
EXPECTED_SHA256 = "e63c20d875a99b24597d4cc22857532d88cbd12df024400918493e6b99f291f4"

def main():
    print("=" * 72)
    print("  VERIFICATION SUITE - INFINIX NOTE 40 PRO+ 5G (X6851B)")
    print("=" * 72)

    if not PATCHED_PATH.exists():
        print(f"[-] Error: {PATCHED_PATH} does not exist")
        sys.exit(1)

    with open(PATCHED_PATH, "rb") as f:
        data = f.read()

    actual_hash = hashlib.sha256(data).hexdigest()
    print(f"[*] Target File:   {PATCHED_PATH}")
    print(f"[*] Expected Hash: {EXPECTED_SHA256}")
    print(f"[*] Actual Hash:   {actual_hash}")

    if actual_hash == EXPECTED_SHA256:
        print("[+] Checksum: PASS (Exact Bit-for-Bit Match)")
    else:
        print("[-] Checksum: MISMATCH")
        sys.exit(1)

    img = LkImage(str(PATCHED_PATH))
    assert "lk" in img.partitions
    assert "bl2_ext" in img.partitions
    assert "aee" in img.partitions

    lk_data = img.partitions["lk"].data

    # Verify Green Setter
    r_green = bytes.fromhex("48 03 00 d0 1f 59 03 b9 c0 03 5f d6".replace(" ", ""))
    assert r_green in lk_data, "Green state setter missing in lk"
    print("[+] Green State Setter: PASS")

    # Verify Enforcing string
    assert b"enforcing\x00" in lk_data, "Enforcing string missing"
    assert b"logging\x00" not in lk_data[:0x100000], "Old logging verity string still present"
    print("[+] DM-Verity Mode Spoof: PASS")

    # Verify VFY policy override
    vfy_patch = bytes.fromhex("00 00 80 52 c0 03 5f d6".replace(" ", ""))
    for pname in ["lk", "bl2_ext", "aee"]:
        assert vfy_patch in img.partitions[pname].data, f"VFY policy missing in {pname}"
    print("[+] Policy Overrides (lk, bl2_ext, aee): PASS")

    print("\n[+] ALL TESTS PASSED! Image is verified production-ready.")

if __name__ == "__main__":
    main()
