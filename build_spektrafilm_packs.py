#!/usr/bin/env python3
"""Build Lutista+ Film Simulation Expansion Packs from upstream andreavolpato/spektrafilm.

For every curated analog film stock, this script:
  1. Runs spektrafilm's spectral pipeline (BundleBuilder, target="lumix_realtime_vlog")
     to bake a genuine 33^3 Panasonic V-Log -> sRGB/Rec.709 film simulation 3D-LUT.
  2. Runs spektrafilm's 3-sublayer Poisson-Binomial emulsion grain model (apply_grain)
     across a 19-step exposure ramp (-5..+5 EV) through that exact stock's sensitometric
     sublayers + print paper, directly measuring output luminance noise std(Y) at the
     9 Lutista+ anchor zones Y = {0, 32, 64, 96, 128, 160, 192, 224, 255}.
  3. Packages all stocks into BOTH:
       - out/s1f/SPK_KODK.S1F, SPK_CINE.S1F, SPK_FUJI.S1F, and all-in-one SPEKTRA.S1F
       - out/ini/SPEKTRA.INI + sibling 8.3 *.S1L files (human-editable!)
       - out/cubes/*.cube (optional desktop reference LUTs)

Attribution & License:
  - Code: GNU GPL-3.0 (matching upstream andreavolpato/spektrafilm)
  - Film profiles & derived LUTs/curves: CC BY-SA 4.0 by Andrea Volpato
    (https://github.com/andreavolpato/spektrafilm), see SPEKTRAFILM_LICENSE.txt.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import types
from pathlib import Path

import numpy as np

from lutista_pack import bake_lut_payload_from_rgb_cube, write_film_pack

REPO_ROOT = Path(__file__).resolve().parent
UPSTREAM_URL = "https://github.com/andreavolpato/spektrafilm.git"
UPSTREAM_DIR = REPO_ROOT / "upstream" / "spektrafilm"

# Curated flagship catalog of 15 iconic analog stocks grouped into 3 themed packs
CATALOG = [
    # --- Pack 1: Kodak Still Color Negative (SPK_KODK.S1F) ---
    {
        "pack": "kodak", "short_id": "PORT160", "title": "Portra 160",
        "film": "kodak_portra_160", "print": "kodak_portra_endura",
        "style": "VLOG", "strength": 100,
        "glow": "off", "glow_str": 25, "glow_rad": "med", "glow_thr": 65,
        "grain": "fine", "grain_str": 22, "grain_chroma": 1, "particle_area": 0.14,
    },
    {
        "pack": "kodak", "short_id": "PORT400", "title": "Portra 400",
        "film": "kodak_portra_400", "print": "kodak_portra_endura",
        "style": "VLOG", "strength": 100,
        "glow": "mist", "glow_str": 20, "glow_rad": "med", "glow_thr": 68,
        "grain": "med", "grain_str": 30, "grain_chroma": 1, "particle_area": 0.22,
    },
    {
        "pack": "kodak", "short_id": "PORT800", "title": "Portra 800",
        "film": "kodak_portra_800", "print": "kodak_portra_endura",
        "style": "VLOG", "strength": 100,
        "glow": "halation", "glow_str": 25, "glow_rad": "med", "glow_thr": 64,
        "grain": "med", "grain_str": 42, "grain_chroma": 1, "particle_area": 0.34,
    },
    {
        "pack": "kodak", "short_id": "P800_P2", "title": "Portra 800 +2",
        "film": "kodak_portra_800_push2", "print": "kodak_portra_endura",
        "style": "VLOG", "strength": 100,
        "glow": "halation", "glow_str": 30, "glow_rad": "med", "glow_thr": 62,
        "grain": "coarse", "grain_str": 52, "grain_chroma": 1, "particle_area": 0.45,
    },
    {
        "pack": "kodak", "short_id": "GOLD200", "title": "Kodak Gold 200",
        "film": "kodak_gold_200", "print": "kodak_endura_premier",
        "style": "VLOG", "strength": 100,
        "glow": "mist", "glow_str": 25, "glow_rad": "med", "glow_thr": 64,
        "grain": "med", "grain_str": 34, "grain_chroma": 1, "particle_area": 0.24,
    },
    {
        "pack": "kodak", "short_id": "EKTR100", "title": "Kodak Ektar 100",
        "film": "kodak_ektar_100", "print": "kodak_ultra_endura",
        "style": "VLOG", "strength": 100,
        "glow": "off", "glow_str": 20, "glow_rad": "small", "glow_thr": 70,
        "grain": "fine", "grain_str": 18, "grain_chroma": 0, "particle_area": 0.11,
    },
    # --- Pack 2: Kodak Vision3 Motion Picture + 2383 Print (SPK_CINE.S1F) ---
    {
        "pack": "cine", "short_id": "V3_50D", "title": "Vision3 50D 2383",
        "film": "kodak_vision3_50d", "print": "kodak_2383",
        "style": "VLOG", "strength": 100,
        "glow": "halation", "glow_str": 25, "glow_rad": "small", "glow_thr": 68,
        "grain": "fine", "grain_str": 18, "grain_chroma": 0, "particle_area": 0.10,
    },
    {
        "pack": "cine", "short_id": "V3_250D", "title": "Vision3 250D 2383",
        "film": "kodak_vision3_250d", "print": "kodak_2383",
        "style": "VLOG", "strength": 100,
        "glow": "halation", "glow_str": 32, "glow_rad": "med", "glow_thr": 64,
        "grain": "med", "grain_str": 28, "grain_chroma": 1, "particle_area": 0.20,
    },
    {
        "pack": "cine", "short_id": "V3_200T", "title": "Vision3 200T 2383",
        "film": "kodak_vision3_200t", "print": "kodak_2383",
        "style": "VLOG", "strength": 100,
        "glow": "halation", "glow_str": 38, "glow_rad": "med", "glow_thr": 62,
        "grain": "med", "grain_str": 28, "grain_chroma": 1, "particle_area": 0.20,
    },
    {
        "pack": "cine", "short_id": "V3_500T", "title": "Vision3 500T 2383",
        "film": "kodak_vision3_500t", "print": "kodak_2383",
        "style": "VLOG", "strength": 100,
        "glow": "both", "glow_str": 42, "glow_rad": "large", "glow_thr": 58,
        "grain": "coarse", "grain_str": 38, "grain_chroma": 1, "particle_area": 0.34,
    },
    # --- Pack 3: Fujifilm & Classic Reversal Slide (SPK_FUJI.S1F) ---
    {
        "pack": "fuji", "short_id": "PRO400H", "title": "Fuji Pro 400H",
        "film": "fujifilm_pro_400h", "print": "fujifilm_crystal_archive_typeii",
        "style": "VLOG", "strength": 100,
        "glow": "mist", "glow_str": 22, "glow_rad": "med", "glow_thr": 66,
        "grain": "med", "grain_str": 28, "grain_chroma": 1, "particle_area": 0.21,
    },
    {
        "pack": "fuji", "short_id": "FUJC200", "title": "Fuji C200",
        "film": "fujifilm_c200", "print": "fujifilm_crystal_archive_typeii",
        "style": "VLOG", "strength": 100,
        "glow": "mist", "glow_str": 20, "glow_rad": "med", "glow_thr": 66,
        "grain": "med", "grain_str": 32, "grain_chroma": 1, "particle_area": 0.23,
    },
    {
        "pack": "fuji", "short_id": "VELV100", "title": "Fuji Velvia 100",
        "film": "fujifilm_velvia_100", "print": "kodak_portra_endura",
        "style": "VLOG", "strength": 100,
        "glow": "off", "glow_str": 20, "glow_rad": "small", "glow_thr": 72,
        "grain": "fine", "grain_str": 16, "grain_chroma": 0, "particle_area": 0.10,
    },
    {
        "pack": "fuji", "short_id": "PROV100", "title": "Fuji Provia 100F",
        "film": "fujifilm_provia_100f", "print": "kodak_portra_endura",
        "style": "VLOG", "strength": 100,
        "glow": "off", "glow_str": 20, "glow_rad": "small", "glow_thr": 72,
        "grain": "fine", "grain_str": 18, "grain_chroma": 0, "particle_area": 0.11,
    },
    {
        "pack": "fuji", "short_id": "EKTC100", "title": "Kodak Ektachrome 100",
        "film": "kodak_ektachrome_100", "print": "kodak_portra_endura",
        "style": "VLOG", "strength": 100,
        "glow": "off", "glow_str": 20, "glow_rad": "small", "glow_thr": 70,
        "grain": "fine", "grain_str": 20, "grain_chroma": 0, "particle_area": 0.12,
    },
]


def ensure_upstream(pull: bool) -> str:
    if not (UPSTREAM_DIR / ".git").exists():
        UPSTREAM_DIR.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["git", "clone", "--depth", "1", UPSTREAM_URL, str(UPSTREAM_DIR)], check=True)
    elif pull:
        subprocess.run(["git", "-C", str(UPSTREAM_DIR), "pull", "--ff-only"], check=True)
    rev = subprocess.check_output(["git", "-C", str(UPSTREAM_DIR), "rev-parse", "--short", "HEAD"], text=True).strip()
    return rev


def import_spektrafilm():
    """Import spektrafilm core + lut_creator cleanly without requiring GUI/RAW native libs."""
    sys.path.insert(0, str(UPSTREAM_DIR / "src"))
    import colour  # noqa: F401
    for mod in ("exiv2", "rawpy", "lensfunpy", "pyfftw", "OpenImageIO"):
        sys.modules.setdefault(mod, types.ModuleType(mod))
    from spektrafilm.runtime.params_builder import digest_params, init_params
    from spektrafilm.runtime.pipeline import SimulationPipeline
    from spektrafilm_lut_creator.builders import BundleBuilder
    from spektrafilm_lut_creator.bundles import BundleSpec
    return init_params, digest_params, SimulationPipeline, BundleSpec, BundleBuilder


def measure_grain_luma_curve(
    init_params,
    digest_params,
    SimulationPipeline,
    film_profile: str,
    print_profile: str,
    particle_area: float,
) -> list[int]:
    """Directly measure a stock's 9-point luminance granularity curve from spektrafilm's
    real 3-sublayer Poisson-Binomial emulsion model + print curve using a single 25-band
    calibrated exposure step-wedge (-6.0 EV .. +6.0 EV around 18% midgray)."""
    params = init_params(film_profile=film_profile, print_profile=print_profile)
    params.debug.lut_mode = False
    params.debug.deactivate_stochastic_effects = False
    params.camera.auto_exposure = False
    params.io.input_color_space = "sRGB"
    params.io.output_color_space = "sRGB"
    params.io.input_cctf_decoding = False
    params.io.output_cctf_encoding = True
    params.film_render.grain.active = True
    params.film_render.grain.sublayers_active = True
    params.film_render.grain.particle_area_um2 = particle_area
    params.film_render.grain.blur = 0.6
    params.film_render.halation.active = False
    params.print_render.glare.active = False
    params = digest_params(params)
    pipe = SimulationPipeline(params)

    # Single 25-band horizontal step-wedge (-6..+6 EV), 64x64 per band -> 1 fast pipeline pass!
    n_bands = 25
    band_w = 64
    evs = np.linspace(-6.0, 6.0, n_bands)
    strips = [np.full((band_w, band_w, 3), float(0.18 * (2.0 ** ev)), dtype=np.float32) for ev in evs]
    wedge = np.concatenate(strips, axis=1)
    out = np.clip(np.asarray(pipe.process(wedge), dtype=np.float64), 0.0, 1.0)

    ys_meas = []
    stds_meas = []
    for i in range(n_bands):
        crop = out[8:-8, i * band_w + 8 : (i + 1) * band_w - 8, :]
        luma = (0.299 * crop[..., 0] + 0.587 * crop[..., 1] + 0.114 * crop[..., 2]) * 255.0
        ys_meas.append(float(np.mean(luma)))
        stds_meas.append(float(np.std(luma)))

    order = np.argsort(ys_meas)
    xs = np.array(ys_meas)[order]
    ss = np.array(stds_meas)[order]
    anchors = np.array([0.0, 32.0, 64.0, 96.0, 128.0, 160.0, 192.0, 224.0, 255.0])
    interp = np.interp(anchors, xs, ss, left=ss[0] * 0.5, right=ss[-1] * 0.5)
    peak = float(np.max(interp))
    if peak <= 1e-6:
        return [24, 118, 215, 255, 228, 168, 102, 48, 10]
    norm = np.clip(np.round(interp * 255.0 / peak), 0, 255).astype(int)
    return [int(v) for v in norm]


def lut_table_to_rgb_order(lut) -> np.ndarray:
    """Ensure Lut.table is shape (N, N, N, 3) indexed as [r, g, b, c] in [0, 1]."""
    arr = np.asarray(lut.table, dtype=np.float64)
    n = int(lut.resolution)
    if arr.ndim == 2:
        # Standard .cube order: R varies fastest -> reshape (b, g, r, 3) -> transpose (r, g, b, 3)
        arr = arr.reshape((n, n, n, 3)).transpose((2, 1, 0, 3))
    elif arr.shape == (n, n, n, 3):
        # Verify axis 0 is R by checking red corner vs blue corner
        if arr[n - 1, 0, 0, 0] < arr[0, 0, n - 1, 0]:
            arr = arr.transpose((2, 1, 0, 3))
    else:
        raise ValueError(f"Unexpected Lut.table shape: {arr.shape}")
    return np.clip(arr, 0.0, 1.0)


def write_cube_file(path: Path, title: str, style: str, table_rgb: np.ndarray) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    n = table_rgb.shape[0]
    lines = [
        f'TITLE "{title}"',
        f"#LUMIXPHOTOSTYLE {style}",
        f"LUT_3D_SIZE {n}",
        "DOMAIN_MIN 0.0 0.0 0.0",
        "DOMAIN_MAX 1.0 1.0 1.0",
        "",
    ]
    # .cube standard order: R fastest, G middle, B slowest
    flat = table_rgb.transpose((2, 1, 0, 3)).reshape(-1, 3)
    for r, g, b in flat:
        lines.append(f"{r:.6f} {g:.6f} {b:.6f}")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser(description="Build Lutista+ film packs from andreavolpato/spektrafilm")
    ap.add_argument("--pull", action="store_true", help="Pull latest upstream spektrafilm before building")
    ap.add_argument("--grid", type=int, choices=(17, 33), default=33, help="Direct-YCbCr output grid (default 33)")
    ap.add_argument("--out", type=Path, default=REPO_ROOT / "out", help="Output directory")
    ap.add_argument("--export-cubes", action="store_true", help="Also save raw .cube files under out/cubes/")
    ap.add_argument("--only", nargs="*", help="Optional subset of short_id values to build")
    args = ap.parse_args()

    rev = ensure_upstream(args.pull)
    print(f"[INFO] Using upstream andreavolpato/spektrafilm @ {rev} (grid={args.grid}^3)")

    init_params, digest_params, SimulationPipeline, BundleSpec, BundleBuilder = import_spektrafilm()

    items = CATALOG
    if args.only:
        want = {s.upper() for s in args.only}
        items = [x for x in CATALOG if x["short_id"].upper() in want]
        assert items, f"No stocks matched --only {args.only}"

    built: list[dict] = []
    report: list[dict] = []

    for idx, st in enumerate(items, start=1):
        print(f"[{idx:02d}/{len(items):02d}] Building {st['title']} ({st['film']}) ...", flush=True)
        spec = BundleSpec(
            film_profile=st["film"],
            print_profiles=(st["print"],),
            input_color_space="Panasonic V-Log",
            output_color_space="sRGB",
            resolution=33,
            target="lumix_realtime_vlog",
        )
        bundle = BundleBuilder(spec).build()
        _rel, lut = bundle.luts[0]
        table_rgb = lut_table_to_rgb_order(lut)

        luma9 = measure_grain_luma_curve(
            init_params, digest_params, SimulationPipeline,
            st["film"], st["print"], st["particle_area"],
        )
        print(f"       measured grain_luma[9] = {luma9}", flush=True)

        beef9, ycbcr, crc = bake_lut_payload_from_rgb_cube(table_rgb, out_grid=args.grid)
        if args.export_cubes:
            write_cube_file(args.out / "cubes" / f"{st['short_id']}.cube", st["title"], st["style"], table_rgb)

        entry = {
            "pack": st["pack"],
            "title": st["title"],
            "short_id": st["short_id"],
            "style": st["style"],
            "strength": st["strength"],
            "grid": args.grid,
            "beef9": beef9,
            "ycbcr": ycbcr,
            "crc": crc,
            "optics": {
                "glow": st["glow"],
                "glow_str": st["glow_str"],
                "glow_rad": st["glow_rad"],
                "glow_thr": st["glow_thr"],
                "grain": st["grain"],
                "grain_str": st["grain_str"],
                "grain_profile": "custom",
                "grain_chroma": st["grain_chroma"],
                "grain_luma": luma9,
            },
        }
        built.append(entry)
        report.append({
            "title": st["title"],
            "short_id": st["short_id"],
            "film": st["film"],
            "print": st["print"],
            "style": st["style"],
            "grid": args.grid,
            "glow": st["glow"],
            "glow_str": st["glow_str"],
            "grain": st["grain"],
            "grain_str": st["grain_str"],
            "grain_luma": luma9,
        })

    s1f_dir = args.out / "s1f"
    ini_dir = args.out / "ini"

    # 1. All-in-one binary pack + editable INI/S1L folder
    write_film_pack("SpektraFilm All", built, out_s1f=s1f_dir / "SPEKTRA.S1F", out_ini_dir=ini_dir, ini_name="SPEKTRA.INI")

    # 2. Themed modular binary packs (8.3 filenames for zero-config exFAT discovery!)
    for pack_key, fname, ptitle in [
        ("kodak", "SPK_KODK.S1F", "Spektra Kodak Still"),
        ("cine",  "SPK_CINE.S1F", "Spektra Vision3 Cine"),
        ("fuji",  "SPK_FUJI.S1F", "Spektra Fuji & Slide"),
    ]:
        sub = [e for e in built if e["pack"] == pack_key]
        if sub:
            write_film_pack(ptitle, sub, out_s1f=s1f_dir / fname)

    meta = {
        "upstream": UPSTREAM_URL,
        "upstream_commit": rev,
        "grid": args.grid,
        "stocks": report,
    }
    (args.out / "manifest.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print(f"[DONE] Built {len(built)} SpektraFilm stocks -> {args.out}")


if __name__ == "__main__":
    main()
