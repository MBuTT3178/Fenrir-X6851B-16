#!/usr/bin/env python3
"""
Structural and Patch Verification Script for Infinix Note 40 Pro+ 5G (X6851B) - Android 16
"""

import hashlib
import sys
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parent
REPO_DIR = TOOLS_DIR.parent
sys.path.insert(0, str(TOOLS_DIR))

from liblk.image import LkImage

STOCK_PATH = REPO_DIR / "A16" / "lk-stock-backup.img"
PATCHED_PATH = REPO_DIR / "A16" / "lk-patched.img"
EXPECTED_SHA256 = "9bdf66e469af8f226e5b61b460b4d07449c3aeb0e70e5146896dbe061f7dfe95"


def main():
    print("=" * 72)
    print("  A16 VERIFICATION SUITE - INFINIX NOTE 40 PRO+ 5G (X6851B)")
    print("=" * 72)

    if not PATCHED_PATH.exists():
        print(f"[-] Error: {PATCHED_PATH} does not exist")
        sys.exit(1)

    actual_hash = hashlib.sha256(PATCHED_PATH.read_bytes()).hexdigest()
    print(f"[*] Target File:   {PATCHED_PATH}")
    print(f"[*] Expected Hash: {EXPECTED_SHA256}")
    print(f"[*] Actual Hash:   {actual_hash}")
    assert actual_hash == EXPECTED_SHA256, "SHA-256 mismatch!"
    print("[+] Checksum: PASS")

    img = LkImage(str(PATCHED_PATH))
    stock = LkImage(str(STOCK_PATH))
    for pname in ("lk", "bl2_ext", "aee"):
        assert pname in img.partitions, f"Missing partition: {pname}"

    lk_data = img.partitions["lk"].data
    assert lk_data[0x119C0:0x119C4] == bytes.fromhex("90c3ff97"), "Stage 1 pivot BL missing"
    assert lk_data[0x2800:0x2804] == bytes.fromhex("002f91d2"), "Stage 1 payload missing"
    print("[+] Stage 1 Hook & Payload: PASS")

    assert stock.partitions["lk"].data[0xEB14:0xEB1C] == bytes.fromhex("05e2019440040036"), "Unexpected stock Vol Down branch"
    assert lk_data[0xEB14:0xEB1C] == bytes.fromhex("fbffff171f2003d5"), "Vol Down -> Fastboot patch missing"
    print("[+] Volume Down -> Fastboot Patch: PASS")

    assert img.partitions["lk"].cert2.data[0] == 0xA0, "lk cert2 override block missing"
    print("[+] Cert2 Override (lk): PASS")

    for pname in img.partitions:
        if pname != "lk":
            assert img.partitions[pname].data == stock.partitions[pname].data, f"{pname} modified!"
            assert img.partitions[pname].cert2.data == stock.partitions[pname].cert2.data, f"{pname} cert2 modified!"
    print("[+] Untouched Partitions (bl2_ext, aee, dtb, ...): PASS")

    assert bytes.fromhex("6fdb7dd22bf87c9deeb627b7ea71d39aebf69854779b795344cc9358bd25af2b") in lk_data
    assert b"mtk_printk_ctrl.disable_uart=0\x00" in lk_data
    print("[+] OEM Pubkey SHA-256 & UART Patch: PASS")

    print("\n[+] ALL A16 TESTS PASSED!")


if __name__ == "__main__":
    main()
