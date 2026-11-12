#!/usr/bin/env python3
"""
Clean AVB Flag Stripper for OrangeFox Recovery (X6851B - MT6855)
Strips all avb, avb=vbmeta_system, avb_keys, and vbmeta_system lines from fstab.mt6855
Uses clean comment padding at end of file to prevent whitespace corruption in fs_mgr flag parser.
Updates vendor_boot v4 ramdisk header and vendor_ramdisk_table Entry 1 size.
"""

import sys, struct, hashlib
from pathlib import Path
import lz4.block

TOOLS_DIR = Path(__file__).resolve().parent
REPO_DIR = TOOLS_DIR.parent

def patch_recovery(src_img: Path, dst_img: Path):
    print("=" * 72)
    print("  ORANGEFOX CLEAN AVB REMOVAL (NO TRAILING WHITESPACE) - X6851B")
    print(f"  Source: {src_img}")
    print(f"  Target: {dst_img}")
    print("=" * 72)

    with open(src_img, "rb") as f:
        orig = f.read()

    hdr = bytearray(orig[:4096])
    r_sz_orig = struct.unpack("<I", hdr[24:28])[0]

    s0_start = 4096
    s0_sz = 0x2908A2
    s0_bytes = orig[s0_start:s0_start+s0_sz]

    s1_start = s0_start + s0_sz
    s1_sz = r_sz_orig - s0_sz
    s1_bytes = orig[s1_start:s1_start+s1_sz]

    sz0 = int.from_bytes(s1_bytes[4:8], "little")
    c0_orig = s1_bytes[8:8+sz0]
    rest_of_s1 = s1_bytes[8+sz0:]

    d0 = bytearray(lz4.block.decompress(c0_orig, uncompressed_size=8*1024*1024))

    pos = d0.find(b"first_stage_ramdisk/fstab.mt6855")
    assert pos != -1, "fstab.mt6855 not found"
    hdr_pos = pos - 110
    filesize = int(d0[hdr_pos+54:hdr_pos+62], 16)
    header_len = 110 + len(b"first_stage_ramdisk/fstab.mt6855") + 1
    if header_len % 4: header_len += 4 - (header_len % 4)
    data_start = hdr_pos + header_len
    orig_fstab = d0[data_start:data_start+filesize]

    lines = orig_fstab.decode("latin1").split("\n")
    clean_lines = []
    for line in lines:
        stripped = line.strip()
        if stripped.startswith("#") or not stripped:
            clean_lines.append(line)
            continue
        if "/vbmeta_system" in line and line.strip().startswith("/dev/block"):
            clean_lines.append("# " + line)
            continue
        parts = line.split()
        if len(parts) >= 5:
            fs_flags = parts[4].split(",")
            new_fs_flags = [flag for flag in fs_flags if not (flag == "avb" or flag.startswith("avb=") or flag.startswith("avb_keys="))]
            parts[4] = ",".join(new_fs_flags)
            clean_line = "\t".join(parts[:4]) + "\t" + parts[4]
            if len(parts) > 5:
                clean_line += "\t" + "\t".join(parts[5:])
            clean_lines.append(clean_line)
        else:
            clean_lines.append(line)

    clean_text = "\n".join(clean_lines)
    delta = len(orig_fstab) - len(clean_text)
    pad = "\n# " + ("=" * (delta - 3))
    final_fstab = (clean_text + pad).encode("latin1")
    assert len(final_fstab) == len(orig_fstab)
    d0[data_start:data_start+filesize] = final_fstab

    # Recompress Chunk 0 with HC12
    c0_patched = lz4.block.compress(bytes(d0), mode="high_compression", compression=12, store_size=False)
    sz0_new = len(c0_patched)

    new_s1_bytes = bytearray(b"\x02\x21\x4c\x18")
    new_s1_bytes.extend(sz0_new.to_bytes(4, "little"))
    new_s1_bytes.extend(c0_patched)
    new_s1_bytes.extend(rest_of_s1)

    new_s1_sz = len(new_s1_bytes)
    new_r_sz = s0_sz + new_s1_sz

    hdr[24:28] = struct.pack("<I", new_r_sz)
    page_size = 4096
    def align(x): return (x + page_size - 1) & ~(page_size - 1)
    aligned_ramdisk_sz = align(new_r_sz)
    assert aligned_ramdisk_sz == 61825024

    pad_len = aligned_ramdisk_sz - new_r_sz
    padded_ramdisk = s0_bytes + bytes(new_s1_bytes) + (b"\x00" * pad_len)

    dtb_and_rest = bytearray(orig[4096 + 61825024:])
    dtb_size = struct.unpack("<I", hdr[2128-28:2128-24])[0]
    aligned_dtb_size = align(dtb_size)
    table_offset_in_rest = aligned_dtb_size

    # Update Entry 1 size in vendor_ramdisk_table
    entry1_offset = table_offset_in_rest + 108
    dtb_and_rest[entry1_offset:entry1_offset+4] = struct.pack("<I", new_s1_sz)

    final_img = bytes(hdr) + padded_ramdisk + bytes(dtb_and_rest)
    assert len(final_img) == len(orig)

    with open(dst_img, "wb") as f:
        f.write(final_img)

    print(f"[+] Built {dst_img}: {len(final_img):,} bytes")
    print(f"    SHA256: {hashlib.sha256(final_img).hexdigest()}")

if __name__ == "__main__":
    src = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(r"C:\Users\amv31\Downloads\OrangeFox-R11.3_20260131-Unofficial-X6851B-XOS15.img")
    dst = Path(sys.argv[2]) if len(sys.argv) > 2 else Path(r"C:\Users\amv31\Downloads\OrangeFox-R11.3-Patched-Clean-X6851B.img")
    patch_recovery(src, dst)
