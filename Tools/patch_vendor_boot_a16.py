#!/usr/bin/env python3
"""Patch stock X6851B A16 vendor_boot.img for DSU and ported ROMs.

Keeps stock vbmeta.img enabled (flags=0) and dm-verity active on stock
partitions (required by X6851B keystore2), while patching the first-stage
ramdisk system/lib64/libfs_mgr.so:
  1. allow_vbmeta_digest_mismatch: ignore AVB digest mismatch on locked state
  2. allow_unknown_pubkey_1/2: allow offline vbmeta keys (e.g. DSU system_gsi)
  3. verity_ignore_corruption: map enforcing to ignore_corruption instead of
     restart_on_corruption
  4. dsu_clear_avb_flag + dsu_empty_avb_keys_loop/synth: in the exported
     TransformFstabForDsu() (stock libfs_mgr.so offset 0x7b5d0), clear
     fs_mgr_flags.avb (bit 14 / 0x4000) and leave avb_keys empty for
     DSU-transformed entries. Unsigned DSU/ported /system images (no AVB
     footer) are then mounted directly instead of falling back to the stock
     built-in hashtree (whose 231,773-block descriptor only covers stock).
     TransformFstabForDsu() only runs when a DSU is actually booting, so
     stock /system keeps its normal built-in hashtree dm-verity.
  5. The same three edits are also applied to the copy of
     TransformFstabForDsu() embedded in first-stage system/bin/init
     (stock offset 0x1a6580). First-stage init resolves the function to its
     own defined copy, so the libfs_mgr.so edits alone are shadowed there.
"""

from __future__ import annotations

import argparse
import hashlib
import struct
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Tuple

VNDRBOOT_MAGIC = b"VNDRBOOT"
LZ4_LEGACY_MAGIC = 0x184C2102


@dataclass(frozen=True)
class RamdiskPatch:
    member: str
    name: str
    pattern_hex: str
    replacement_hex: str


X6851B_VENDOR_BOOT_PATCHES: Tuple[RamdiskPatch, ...] = (
    RamdiskPatch(
        member="system/lib64/libfs_mgr.so",
        name="allow_vbmeta_digest_mismatch",
        pattern_hex="80008052e1031faa2741009440070037",
        replacement_hex="80008052e1031faa274100941f2003d5",
    ),
    RamdiskPatch(
        member="system/lib64/libfs_mgr.so",
        name="allow_unknown_pubkey_1",
        pattern_hex="884200b9e2430094e017003756060037",
        replacement_hex="884200b9e2430094e017003732000014",
    ),
    RamdiskPatch(
        member="system/lib64/libfs_mgr.so",
        name="allow_unknown_pubkey_2",
        pattern_hex="884200b9b1430094a0180037f61b0036",
        replacement_hex="884200b9b1430094a01800371f2003d5",
    ),
    RamdiskPatch(
        member="system/lib64/libfs_mgr.so",
        name="verity_ignore_corruption",
        pattern_hex="49fcff902999339148058052",
        replacement_hex="160000142999339148058052",
    ),
    # TransformFstabForDsu() RO-partition loop, stock libfs_mgr.so 0x7bbe8.
    # The compiler loads fs_mgr_flags (offset 0x1e8), sets logical (0x8000),
    # clears slot_select (bit 10), reloads/clears slot_select_other (bit 19),
    # and stores after each step. Rewrite the 11 instructions to also clear
    # fs_mgr_flags.avb (bit 14 / 0x4000) and emit a single store. The NZCV
    # flags from `cmp x26, x27` at 0x7bbe4 (used by b.eq at 0x7bc14) are
    # preserved because all new instructions are flag-neutral.
    RamdiskPatch(
        member="system/lib64/libfs_mgr.so",
        name="dsu_clear_avb_flag",
        pattern_hex=(
            "09e941b92901113209e901b9880340f909e941b929791512"
            "09e901b9880340f909e941b929790c1209e901b9"
        ),
        replacement_hex=(
            "09e941b929011132297911122979151229790c1209e901b9"
            "1f2003d51f2003d51f2003d51f2003d51f2003d5"
        ),
    ),
    # TransformFstabForDsu() assigns entry->avb_keys = "/avb" (kDsuKeysDir).
    # At 0x7baf8 `bl strlen` measures that literal; force its result to 0
    # (`mov x0, xzr`) so the inlined std::string assignment stores an empty
    # avb_keys instead. With avb_keys empty and fs_mgr_flags.avb cleared,
    # first-stage SetUpDmVerity() returns true and mounts the DSU image raw.
    RamdiskPatch(
        member="system/lib64/libfs_mgr.so",
        name="dsu_empty_avb_keys_loop",
        pattern_hex="e00318aa9a0340f9227c0094e10318aaf80300aa",
        replacement_hex="e00318aa9a0340f9e0031faae10318aaf80300aa",
    ),
    # Same `bl strlen` for kDsuKeysDir in the synthesized-entry path
    # (libfs_mgr.so 0x7bfe8), used if the fstab lacks an erofs/ext4 variant.
    RamdiskPatch(
        member="system/lib64/libfs_mgr.so",
        name="dsu_empty_avb_keys_synth",
        pattern_hex="c0020cade67a00941f2000b102540054",
        replacement_hex="c0020cade0031faa1f2000b102540054",
    ),
    # First-stage init embeds and defines its own copy of
    # TransformFstabForDsu() (system/bin/init vaddr 0x1a6580). Calls bind to
    # this copy, shadowing the exported one in libfs_mgr.so, so the DSU
    # bypass edits must also be applied here.
    RamdiskPatch(
        member="system/bin/init",
        name="dsu_init_clear_avb_flag",
        pattern_hex=(
            "09e941b92901113209e901b9880340f909e941b929791512"
            "09e901b9880340f909e941b929790c1209e901b9"
        ),
        replacement_hex=(
            "09e941b929011132297911122979151229790c1209e901b9"
            "1f2003d51f2003d51f2003d51f2003d51f2003d5"
        ),
    ),
    # avb_keys = kDsuKeysDir in the matching-entry loop (init 0x1a6aa8):
    # `ldr x26, [x28]; bl strlen; mov x1, x24` -> force strlen result 0.
    RamdiskPatch(
        member="system/bin/init",
        name="dsu_init_empty_avb_keys_loop",
        pattern_hex="9a0340f9f2060594e10318aa",
        replacement_hex="9a0340f9e0031faae10318aa",
    ),
    # Same kDsuKeysDir length for the synthesized-entry path (0x1a6f98).
    RamdiskPatch(
        member="system/bin/init",
        name="dsu_init_empty_avb_keys_synth",
        pattern_hex="c0020cadb60505941f2000b102540054",
        replacement_hex="c0020cade0031faa1f2000b102540054",
    ),
)


def _align(value: int, page_size: int) -> int:
    return (value + page_size - 1) & ~(page_size - 1)


def _decompress_lz4_block(src: bytes) -> bytes:
    out = bytearray()
    i = 0
    n = len(src)
    while i < n:
        token = src[i]
        i += 1
        lit_len = token >> 4
        if lit_len == 15:
            while i < n:
                b = src[i]
                i += 1
                lit_len += b
                if b != 255:
                    break
        out.extend(src[i : i + lit_len])
        i += lit_len
        if i >= n:
            break
        offset = src[i] | (src[i + 1] << 8)
        i += 2
        if offset == 0:
            raise ValueError("Invalid LZ4 match offset")
        match_len = (token & 0x0F) + 4
        if (token & 0x0F) == 15:
            while i < n:
                b = src[i]
                i += 1
                match_len += b
                if b != 255:
                    break
        start = len(out) - offset
        for k in range(match_len):
            out.append(out[start + k])
    return bytes(out)


def _encode_lz4_literals_block(raw: bytes) -> bytes:
    n = len(raw)
    out = bytearray()
    if n < 15:
        out.append(n << 4)
    else:
        out.append(0xF0)
        rem = n - 15
        while rem >= 255:
            out.append(255)
            rem -= 255
        out.append(rem)
    out.extend(raw)
    return bytes(out)


def _find_cpio_members(cpio: bytes) -> Dict[str, Tuple[int, int]]:
    members: Dict[str, Tuple[int, int]] = {}
    pos = 0
    while pos + 110 <= len(cpio):
        if cpio[pos : pos + 6] != b"070701":
            break
        namesize = int(cpio[pos + 94 : pos + 102], 16)
        filesize = int(cpio[pos + 54 : pos + 62], 16)
        name_start = pos + 110
        name = cpio[name_start : name_start + namesize - 1].decode("ascii", errors="replace")
        data_start = (name_start + namesize + 3) & ~3
        if name == "TRAILER!!!":
            break
        members[name] = (data_start, filesize)
        pos = (data_start + filesize + 3) & ~3
    return members


def _parse_vendor_boot_v4(vb: bytes):
    magic, hdr_ver, page_sz, _, _, r_size = struct.unpack_from("<8s5I", vb, 0)
    if magic != VNDRBOOT_MAGIC or hdr_ver != 4:
        raise ValueError(f"Unsupported vendor_boot image: magic={magic!r}, v={hdr_ver}")

    hdr_sz, dtb_sz, _ = struct.unpack_from("<IIQ", vb, 2096)
    vrt_sz, _, vrt_ent_sz, bc_sz = struct.unpack_from("<4I", vb, 2112)

    ramdisk_off = _align(hdr_sz, page_sz)
    dtb_off = ramdisk_off + _align(r_size, page_sz)
    vrt_off = dtb_off + _align(dtb_sz, page_sz)
    bc_off = vrt_off + _align(vrt_sz, page_sz)

    r0_sz, r0_off, _ = struct.unpack_from("<3I", vb, vrt_off)
    r1_sz, r1_off, _ = struct.unpack_from("<3I", vb, vrt_off + vrt_ent_sz)
    raw_lz4_0 = vb[ramdisk_off + r0_off : ramdisk_off + r0_off + r0_sz]
    raw_lz4_1 = vb[ramdisk_off + r1_off : ramdisk_off + r1_off + r1_sz]

    if struct.unpack_from("<I", raw_lz4_0, 0)[0] != LZ4_LEGACY_MAGIC:
        raise ValueError("Expected LZ4 legacy ramdisk[0]")

    pos = 4
    comp_blocks: List[bytes] = []
    u_blocks: List[Tuple[int, bytearray]] = []
    u_off = 0
    while pos + 4 <= len(raw_lz4_0):
        blk_sz = struct.unpack_from("<I", raw_lz4_0, pos)[0]
        if blk_sz == LZ4_LEGACY_MAGIC:
            break
        pos += 4
        c_blk = raw_lz4_0[pos : pos + blk_sz]
        pos += blk_sz
        u_blk = _decompress_lz4_block(c_blk)
        comp_blocks.append(c_blk)
        u_blocks.append((u_off, bytearray(u_blk)))
        u_off += len(u_blk)

    cpio = b"".join(bytes(b) for _, b in u_blocks)
    members = _find_cpio_members(cpio)
    return (
        page_sz, hdr_sz, dtb_sz, dtb_off, vrt_sz, vrt_ent_sz, vrt_off,
        bc_sz, bc_off, r1_sz, raw_lz4_1, comp_blocks, u_blocks, cpio, members,
    )


def patch_vendor_boot(input_path: Path, output_path: Path) -> List[str]:
    vb = Path(input_path).read_bytes()
    (
        page_sz, hdr_sz, dtb_sz, dtb_off, vrt_sz, vrt_ent_sz, vrt_off,
        bc_sz, bc_off, r1_sz, raw_lz4_1, comp_blocks, u_blocks, cpio, members,
    ) = _parse_vendor_boot_v4(vb)

    dirty_blocks: set[int] = set()
    applied: List[str] = []
    for patch in X6851B_VENDOR_BOOT_PATCHES:
        if patch.member not in members:
            raise RuntimeError(f"Missing {patch.member} in vendor_boot ramdisk")
        m_off, m_sz = members[patch.member]
        needle = bytes.fromhex(patch.pattern_hex)
        repl = bytes.fromhex(patch.replacement_hex)
        if len(needle) != len(repl):
            raise ValueError(f"Patch length mismatch in {patch.name}")

        rel_off = cpio.find(needle, m_off, m_off + m_sz)
        if rel_off == -1:
            raise RuntimeError(f"Pattern not found for {patch.name} in {patch.member}")

        for idx, (b_start, u_blk) in enumerate(u_blocks):
            if b_start <= rel_off and rel_off + len(repl) <= b_start + len(u_blk):
                b_rel = rel_off - b_start
                u_blk[b_rel : b_rel + len(repl)] = repl
                dirty_blocks.add(idx)
                applied.append(patch.name)
                break
        else:
            raise RuntimeError(f"Patch {patch.name} crosses LZ4 block boundary")

    new_lz4_0 = bytearray(struct.pack("<I", LZ4_LEGACY_MAGIC))
    for idx, c_blk in enumerate(comp_blocks):
        blk = _encode_lz4_literals_block(bytes(u_blocks[idx][1])) if idx in dirty_blocks else c_blk
        new_lz4_0.extend(struct.pack("<I", len(blk)))
        new_lz4_0.extend(blk)

    new_r0_sz = len(new_lz4_0)
    new_r_size = new_r0_sz + r1_sz
    new_ramdisk = bytes(new_lz4_0) + raw_lz4_1

    dtb_bytes = vb[dtb_off : dtb_off + dtb_sz]
    vrt_bytes = bytearray(vb[vrt_off : vrt_off + vrt_sz])
    bc_bytes = vb[bc_off : bc_off + bc_sz]

    new_vb = bytearray(len(vb))
    new_vb[:hdr_sz] = vb[:hdr_sz]
    struct.pack_into("<I", new_vb, 24, new_r_size)
    struct.pack_into("<I", vrt_bytes, 0, new_r0_sz)
    struct.pack_into("<I", vrt_bytes, vrt_ent_sz + 4, new_r0_sz)

    new_ramdisk_off = _align(hdr_sz, page_sz)
    new_dtb_off = new_ramdisk_off + _align(new_r_size, page_sz)
    new_vrt_off = new_dtb_off + _align(dtb_sz, page_sz)
    new_bc_off = new_vrt_off + _align(vrt_sz, page_sz)
    if new_bc_off + _align(bc_sz, page_sz) > len(new_vb):
        raise RuntimeError("Repacked vendor_boot exceeds original partition size")

    new_vb[new_ramdisk_off : new_ramdisk_off + new_r_size] = new_ramdisk
    new_vb[new_dtb_off : new_dtb_off + dtb_sz] = dtb_bytes
    new_vb[new_vrt_off : new_vrt_off + vrt_sz] = vrt_bytes
    new_vb[new_bc_off : new_bc_off + bc_sz] = bc_bytes

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_bytes(new_vb)
    return applied


def verify_vendor_boot(path: Path) -> bool:
    vb = path.read_bytes()
    *_, cpio, members = _parse_vendor_boot_v4(vb)
    ok = True
    for patch in X6851B_VENDOR_BOOT_PATCHES:
        if patch.member not in members:
            print(f"[FAIL] missing {patch.member}")
            ok = False
            continue
        m_off, m_sz = members[patch.member]
        repl = bytes.fromhex(patch.replacement_hex)
        if cpio.find(repl, m_off, m_off + m_sz) != -1:
            print(f"[PASS] {patch.name}")
        else:
            print(f"[FAIL] {patch.name} not found")
            ok = False
    return ok


def main() -> int:
    parser = argparse.ArgumentParser(description="Patch X6851B A16 vendor_boot.img for DSU / ported ROMs")
    parser.add_argument("input", type=Path, help="Input stock vendor_boot.img")
    parser.add_argument("-o", "--output", type=Path, default=Path("A16/vendor_boot-patched.img"), help="Output patched vendor_boot.img")
    parser.add_argument("--verify", action="store_true", help="Verify an already-patched vendor_boot.img")
    args = parser.parse_args()

    if args.verify:
        return 0 if verify_vendor_boot(args.input) else 1

    applied = patch_vendor_boot(args.input, args.output)
    digest = hashlib.sha256(args.output.read_bytes()).hexdigest()
    print(f"Applied ({len(applied)}): {', '.join(applied)}")
    print(f"Wrote {args.output} ({args.output.stat().st_size} bytes, sha256={digest})")
    return 0 if verify_vendor_boot(args.output) else 1


if __name__ == "__main__":
    sys.exit(main())
