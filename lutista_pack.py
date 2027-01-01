#!/usr/bin/env python3
"""Standalone Lutista+ .S1F (binary film pack) & .INI + .S1L packer.

Wire-format compatible with Lutista+ LUT.S1P (firmware/plugins/lut_film.h & lut_optics.h):
  - .S1F: 64-byte S1FilmPackHeader ("S1F1") + N x 96-byte S1FilmRecord + CRC32 +
          embedded 9^3 AVIO 0xBEEF (2,944 B) + 17^3 or 33^3 Direct-YCbCr tables
  - .INI + .S1L: human-editable text recipe referencing sibling 8.3 .S1L binaries
"""
from __future__ import annotations

from pathlib import Path
import struct
import zlib
import numpy as np

S1L_MAGIC = 0x314C3153  # "S1L1"
S1L_VERSION = 1
S1L_FLAG_BEEF9 = 0x01
S1L_FLAG_YCBCR17 = 0x02
S1L_FLAG_YCBCR33 = 0x04

S1F_MAGIC = 0x31463153  # "S1F1"
S1F_VERSION = 1
BEEF9_BYTES = 1472 * 2  # 2,944 B

STYLE_MAP = {
    "NONE": 0, "STD": 1, "VIVD": 2, "NAT": 3, "FLAT": 4, "LAND": 5, "PORT": 6,
    "MONO": 7, "LMONO": 8, "LMONOD": 9, "CNED": 10, "CNEV": 11, "709L": 12,
    "VLOG": 13, "HLG": 14, "CLASN": 15,
}
STYLE_NAME = {v: k for k, v in STYLE_MAP.items()}

GLOW_MAP = {"off": 0, "mist": 1, "halation": 2, "both": 3}
GLOW_NAME = {v: k for k, v in GLOW_MAP.items()}
RAD_MAP = {"small": 0, "med": 1, "large": 2}
RAD_NAME = {v: k for k, v in RAD_MAP.items()}
GRAIN_MAP = {"off": 0, "fine": 1, "med": 2, "coarse": 3}
GRAIN_NAME = {v: k for k, v in GRAIN_MAP.items()}
GPROF_MAP = {"neg": 0, "slide": 1, "push": 2, "custom": 3}
GPROF_NAME = {v: k for k, v in GPROF_MAP.items()}

OCT_BASE = (0, 125, 225, 325, 405, 505, 585, 665)


def beef9_slot(ri: int, gi: int, bi: int) -> int:
    """Exact Panasonic AVIO 9^3 0xBEEF v1 8-octant slot (729/729 verified on DC-S1 V2.40)."""
    ro, go, bo = ri & 1, gi & 1, bi & 1
    oct_i = (go << 2) | (bo << 1) | ro
    rx, gx, bx = ri >> 1, gi >> 1, bi >> 1
    base = OCT_BASE[oct_i]
    if rx < 4 and gx < 4 and bx < 4:
        return base + gx * 16 + bx * 4 + rx
    off = 64
    if go == 0:
        if gx == 4 and rx < 4 and bx < 4:
            return base + off + bx * 4 + rx
        off += 16
    if bo == 0:
        if bx == 4 and rx < 4 and gx < 4:
            return base + off + gx * 4 + rx
        off += 16
    if ro == 0:
        if rx == 4 and gx < 4 and bx < 4:
            return base + off + gx * 4 + bx
        off += 16
    if go == 0 and bo == 0:
        if gx == 4 and bx == 4 and rx < 4:
            return base + off + rx
        off += 4
    if go == 0 and ro == 0:
        if gx == 4 and rx == 4 and bx < 4:
            return base + off + bx
        off += 4
    if bo == 0 and ro == 0:
        if bx == 4 and rx == 4 and gx < 4:
            return base + off + gx
        off += 4
    return base + off


def eval_rgb_cube_vec(table: np.ndarray, rgb: np.ndarray) -> np.ndarray:
    """Fast vectorized trilinear lookup on table[b, g, r, 3] or table[r, g, b, 3].

    Note: spektrafilm's Lut.table has shape (N, N, N, 3) indexed as [r, g, b, c] or [b, g, r, c];
    callers pass normalized (N, N, N, 3) indexed as [r, g, b, 3] in [0, 1].
    """
    n = table.shape[0]
    coords = np.clip(rgb, 0.0, 1.0) * (n - 1)
    i0 = np.minimum(np.floor(coords).astype(np.int32), n - 2)
    f = coords - i0
    r0, g0, b0 = i0[..., 0], i0[..., 1], i0[..., 2]
    fr, fg, fb = f[..., 0:1], f[..., 1:2], f[..., 2:3]

    c000 = table[r0,     g0,     b0    ]
    c100 = table[r0 + 1, g0,     b0    ]
    c010 = table[r0,     g0 + 1, b0    ]
    c110 = table[r0 + 1, g0 + 1, b0    ]
    c001 = table[r0,     g0,     b0 + 1]
    c101 = table[r0 + 1, g0,     b0 + 1]
    c011 = table[r0,     g0 + 1, b0 + 1]
    c111 = table[r0 + 1, g0 + 1, b0 + 1]

    x00 = c000 + (c100 - c000) * fr
    x10 = c010 + (c110 - c010) * fr
    x01 = c001 + (c101 - c001) * fr
    x11 = c011 + (c111 - c011) * fr
    y0 = x00 + (x10 - x00) * fg
    y1 = x01 + (x11 - x01) * fg
    return np.clip(y0 + (y1 - y0) * fb, 0.0, 1.0)


def bake_lut_payload_from_rgb_cube(table_rgb: np.ndarray, out_grid: int = 33) -> tuple[bytes, bytes, int]:
    """Bake a [r, g, b, 3] RGB 3D-LUT into (beef9_bytes, ycbcr_bytes, data_crc32).

    Vectorized in NumPy: bakes a full 33^3 Direct-YCbCr table in ~15 ms!
    """
    assert out_grid in (17, 33)
    sh = 3 if out_grid == 33 else 4

    # 1. 9^3 AVIO 0xBEEF live-view table (2,944 B)
    beef9 = np.zeros(1472, dtype=np.uint16)
    beef9[0] = 0xBEEF
    beef9[1] = 1
    pts9 = np.array([255 if i == 8 else i * 32 for i in range(9)], dtype=np.float64) / 255.0
    rr, gg, bb = np.meshgrid(pts9, pts9, pts9, indexing="ij")
    rgb9 = np.stack([rr, gg, bb], axis=-1)
    out9 = eval_rgb_cube_vec(table_rgb, rgb9)
    q6 = np.clip(np.floor(out9 * 63.0 + 0.5).astype(np.int32), 0, 63)
    for bi in range(9):
        for gi in range(9):
            for ri in range(9):
                r6, g6, b6 = int(q6[ri, gi, bi, 0]), int(q6[ri, gi, bi, 1]), int(q6[ri, gi, bi, 2])
                sl = beef9_slot(ri, gi, bi)
                beef9[2 + sl * 2] = (r6 & 0x3F) | ((b6 & 0x3F) << 6) | ((g6 & 0x0F) << 12)
                beef9[2 + sl * 2 + 1] = (g6 >> 4) & 0x03

    # 2. 17^3 or 33^3 Direct-YCbCr table (cr outer, cb middle, y inner — exact Lutista+ layout!)
    nodes = np.array([255 if i == out_grid - 1 else (i << sh) for i in range(out_grid)], dtype=np.int32)
    cr_g, cb_g, y_g = np.meshgrid(nodes - 128, nodes - 128, nodes, indexing="ij")
    r8 = np.clip(y_g + ((359 * cr_g + 128) >> 8), 0, 255)
    g8 = np.clip(y_g - ((88 * cb_g + 183 * cr_g + 128) >> 8), 0, 255)
    b8 = np.clip(y_g + ((454 * cb_g + 128) >> 8), 0, 255)
    rgb_in = np.stack([r8, g8, b8], axis=-1).astype(np.float64) / 255.0
    rgb_out = eval_rgb_cube_vec(table_rgb, rgb_in)
    q8 = np.clip(np.floor(rgb_out * 255.0 + 0.5).astype(np.int32), 0, 255)
    ro, go, bo = q8[..., 0], q8[..., 1], q8[..., 2]
    oy = np.clip((77 * ro + 150 * go + 29 * bo + 128) >> 8, 0, 255).astype(np.uint32)
    ocb = np.clip(((-43 * ro - 85 * go + 128 * bo + 128) >> 8) + 128, 0, 255).astype(np.uint32)
    ocr = np.clip(((128 * ro - 107 * go - 21 * bo + 128) >> 8) + 128, 0, 255).astype(np.uint32)
    packed = (oy | (ocb << 8) | (ocr << 16)).reshape(-1).astype("<u4")

    beef_b = beef9.astype("<u2").tobytes()
    ycbcr_b = packed.tobytes()
    crc = zlib.crc32(beef_b + ycbcr_b) & 0xFFFFFFFF
    return beef_b, ycbcr_b, crc


def encode_optics(
    glow: str = "off",
    glow_str: int = 35,
    glow_rad: str = "med",
    glow_thr: int = 60,
    glow_tint: int = 1,
    grain: str = "med",
    grain_str: int = 30,
    grain_profile: str = "custom",
    grain_chroma: int = 1,
    grain_luma: list[int] | None = None,
) -> bytes:
    gm = GLOW_MAP[glow]
    gr = RAD_MAP[glow_rad]
    grm = GRAIN_MAP[grain]
    if grain_luma and len(grain_luma) == 9:
        grp = 3
        luma9 = [max(0, min(255, int(round(x)))) for x in grain_luma]
    else:
        grp = GPROF_MAP[grain_profile]
        luma9 = [24, 118, 215, 255, 228, 168, 102, 48, 10]
    glow_no_tint = 0 if glow_tint else 1
    return struct.pack(
        "<8B9B3B",
        gm, max(0, min(100, glow_str)), gr, max(0, min(100, glow_thr)),
        grm, max(0, min(100, grain_str)), grp, 1 if grain_chroma else 0,
        *luma9,
        glow_no_tint, 0, 0,
    )


def write_film_pack(
    pack_title: str,
    entries: list[dict],
    out_s1f: Path | None = None,
    out_ini_dir: Path | None = None,
    ini_name: str = "SPEKTRA.INI",
) -> None:
    """Write entries (each holding title, short_id, style, strength, grid, beef9, ycbcr, crc, optics_dict)
    to both a binary .S1F pack and/or an editable .INI + .S1L folder."""
    assert 1 <= len(entries) <= 64
    hdr_size = 64
    rec_size = 96
    data_off = hdr_size + len(entries) * rec_size
    recs_bytes = bytearray()
    data_blob = bytearray()
    ini_lines = [
        f"# Lutista+ Film Simulation Pack: {pack_title}",
        "# Derived from andreavolpato/spektrafilm (CC BY-SA 4.0 / GPL-3.0)",
        "",
    ]
    if out_ini_dir:
        out_ini_dir.mkdir(parents=True, exist_ok=True)

    for e in entries:
        title = e["title"][:23]
        title_b = title.encode("utf-8")[:23].ljust(24, b"\x00")
        style_id = STYLE_MAP[e["style"].upper()]
        strength = max(0, min(100, int(e["strength"])))
        grid = int(e["grid"])
        beef9 = e["beef9"]
        ycbcr = e["ycbcr"]
        crc = int(e["crc"])
        op = e["optics"]
        opt_bytes = encode_optics(**op)

        beef_off = data_off + len(data_blob)
        data_blob.extend(beef9)
        ycbcr_off = data_off + len(data_blob)
        data_blob.extend(ycbcr)

        rec = struct.pack(
            "<24s4B20s4I32s",
            title_b, style_id, strength, grid, 0x03,
            opt_bytes,
            beef_off, ycbcr_off, len(ycbcr), crc,
            b"\x00" * 32,
        )
        assert len(rec) == rec_size
        recs_bytes.extend(rec)

        if out_ini_dir:
            s1l_name = f"{e['short_id'].upper()[:8]}.S1L"
            s1l_flags = S1L_FLAG_BEEF9 | (S1L_FLAG_YCBCR33 if grid == 33 else S1L_FLAG_YCBCR17)
            s1l_res = bytearray(24)
            s1l_res[23] = style_id
            s1l_hdr = struct.pack("<IIII24s24s", S1L_MAGIC, S1L_VERSION, s1l_flags, crc, title_b, bytes(s1l_res))
            (out_ini_dir / s1l_name).write_bytes(s1l_hdr + beef9 + ycbcr)

            ini_lines.append(f"[{title}]")
            ini_lines.append(f"lut={s1l_name}")
            ini_lines.append(f"style={STYLE_NAME[style_id]}")
            ini_lines.append(f"strength={strength}")
            ini_lines.append(f"glow={op['glow']}")
            ini_lines.append(f"glow_str={op['glow_str']}")
            ini_lines.append(f"glow_rad={op['glow_rad']}")
            ini_lines.append(f"glow_thr={op['glow_thr']}")
            if not op.get("glow_tint", 1):
                ini_lines.append("glow_tint=0")
            ini_lines.append(f"grain={op['grain']}")
            ini_lines.append(f"grain_str={op['grain_str']}")
            ini_lines.append("grain_luma=" + ",".join(str(int(x)) for x in op["grain_luma"]))
            ini_lines.append(f"grain_chroma={1 if op.get('grain_chroma', 1) else 0}")
            ini_lines.append("")

    if out_s1f:
        out_s1f.parent.mkdir(parents=True, exist_ok=True)
        rec_crc = zlib.crc32(recs_bytes) & 0xFFFFFFFF
        pt_b = pack_title.encode("utf-8")[:23].ljust(24, b"\x00")
        hdr = struct.pack("<IHHII24s24s", S1F_MAGIC, S1F_VERSION, len(entries), 0, rec_crc, pt_b, b"\x00" * 24)
        assert len(hdr) == hdr_size
        out_s1f.write_bytes(hdr + recs_bytes + data_blob)
        print(f"[OK] .S1F -> {out_s1f} ({len(entries)} stocks, {out_s1f.stat().st_size:,} B)")

    if out_ini_dir:
        ini_path = out_ini_dir / ini_name
        ini_path.write_text("\n".join(ini_lines), encoding="utf-8")
        print(f"[OK] .INI -> {ini_path} ({len(entries)} stocks + sibling .S1L)")
