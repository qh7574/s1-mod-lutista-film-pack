#!/usr/bin/env python3
"""Build Lutista+ Film Simulation Expansion Packs from upstream andreavolpato/spektrafilm.

Produces TWO calibrated editions (each in BOTH .S1F binary pack & .INI + .S1L formats):
  1. STD edition (out/std/): Panasonic Standard (sRGB, ISO 100 base, stops_above_midgray=2.8)
     - 0 EV accurate midgray exposure, clean 8-bit shadows, effortless daylight f/1.4 shooting.
  2. V-Log edition (out/vlog/): Panasonic V-Log (ISO 640 base, target="lumix_realtime_vlog")
     - Maximum 14+ stop dynamic range & authentic film highlight shoulder roll-off.

Positive / Slide reversal stocks (Velvia 100, Provia 100F, Ektachrome 100) properly enable
`params.io.scan_film = True` so they scan directly as positives without negative-paper inversion!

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

# Curated flagship catalog of 15 iconic analog stocks grouped into 3 themed packs.
# Glow/Halation & Grain parameters are calibrated directly against upstream spektrafilm:
#   - Diffusion filter (Black Mist) is OFF by default in upstream spektrafilm (never adds lens fog).
#   - Halation follows upstream _HALATION_PRESETS[(use, antihalation)]:
#       * strong (Portra 160/400, Ektar, Vision3 50D, Pro 400H, Slides): OFF (1.5% / ~11px micro-edge)
#       * weak   (Gold 200, Fuji C200): tight high-threshold specular halation (small, thr=76, str=20)
#       * high-ISO / cine (Portra 800/+2, Vision3 250D/200T/500T): restrained specular-only halation
#   - Grain mode/strength calibrated to upstream 24MP (6.0 um/px) Y RMS & 9-point grain_luma curve.
CATALOG = [
    # --- Pack 1: Kodak Still Color Negative ---
    {
        "pack": "kodak", "code": "P160", "title": "Portra 160",
        "film": "kodak_portra_160", "print": "kodak_portra_endura",
        "strength": 100,
        "glow": "off", "glow_str": 15, "glow_rad": "small", "glow_thr": 84,
        "grain": "fine", "grain_str": 32, "grain_chroma": 1, "particle_area": 0.14,
    },
    {
        "pack": "kodak", "code": "P400", "title": "Portra 400",
        "film": "kodak_portra_400", "print": "kodak_portra_endura",
        "strength": 100,
        "glow": "off", "glow_str": 15, "glow_rad": "small", "glow_thr": 84,
        "grain": "med", "grain_str": 36, "grain_chroma": 1, "particle_area": 0.20,
    },
    {
        "pack": "kodak", "code": "P800", "title": "Portra 800",
        "film": "kodak_portra_800", "print": "kodak_portra_endura",
        "strength": 100,
        "glow": "halation", "glow_str": 12, "glow_rad": "small", "glow_thr": 84,
        "grain": "med", "grain_str": 40, "grain_chroma": 1, "particle_area": 0.26,
    },
    {
        "pack": "kodak", "code": "P8P2", "title": "Portra 800 +2",
        "film": "kodak_portra_800_push2", "print": "kodak_portra_endura",
        "strength": 100,
        "glow": "halation", "glow_str": 15, "glow_rad": "small", "glow_thr": 82,
        "grain": "coarse", "grain_str": 42, "grain_chroma": 1, "particle_area": 0.32,
    },
    {
        "pack": "kodak", "code": "G200", "title": "Kodak Gold 200",
        "film": "kodak_gold_200", "print": "kodak_endura_premier",
        "strength": 100,
        "glow": "halation", "glow_str": 20, "glow_rad": "small", "glow_thr": 76,
        "grain": "med", "grain_str": 42, "grain_chroma": 1, "particle_area": 0.22,
    },
    {
        "pack": "kodak", "code": "E100", "title": "Kodak Ektar 100",
        "film": "kodak_ektar_100", "print": "kodak_ultra_endura",
        "strength": 100,
        "glow": "off", "glow_str": 15, "glow_rad": "small", "glow_thr": 85,
        "grain": "fine", "grain_str": 26, "grain_chroma": 0, "particle_area": 0.11,
    },
    # --- Pack 2: Kodak Vision3 Motion Picture + 2383 Print ---
    {
        "pack": "cine", "code": "V50D", "title": "Vision3 50D",
        "film": "kodak_vision3_50d", "print": "kodak_2383",
        "strength": 100,
        "glow": "off", "glow_str": 12, "glow_rad": "small", "glow_thr": 86,
        "grain": "fine", "grain_str": 26, "grain_chroma": 0, "particle_area": 0.10,
    },
    {
        "pack": "cine", "code": "V250", "title": "Vision3 250D",
        "film": "kodak_vision3_250d", "print": "kodak_2383",
        "strength": 100,
        "glow": "halation", "glow_str": 12, "glow_rad": "small", "glow_thr": 84,
        "grain": "med", "grain_str": 36, "grain_chroma": 1, "particle_area": 0.20,
    },
    {
        "pack": "cine", "code": "V200", "title": "Vision3 200T",
        "film": "kodak_vision3_200t", "print": "kodak_2383",
        "strength": 100,
        "glow": "halation", "glow_str": 14, "glow_rad": "small", "glow_thr": 82,
        "grain": "med", "grain_str": 35, "grain_chroma": 1, "particle_area": 0.20,
    },
    {
        "pack": "cine", "code": "V500", "title": "Vision3 500T",
        "film": "kodak_vision3_500t", "print": "kodak_2383",
        "strength": 100,
        "glow": "halation", "glow_str": 18, "glow_rad": "small", "glow_thr": 80,
        "grain": "med", "grain_str": 46, "grain_chroma": 1, "particle_area": 0.26,
    },
    # --- Pack 3: Fujifilm & Classic Positive Slide Reversal ---
    {
        "pack": "fuji", "code": "F400", "title": "Fuji Pro 400H",
        "film": "fujifilm_pro_400h", "print": "fujifilm_crystal_archive_typeii",
        "strength": 100,
        "glow": "off", "glow_str": 15, "glow_rad": "small", "glow_thr": 84,
        "grain": "med", "grain_str": 38, "grain_chroma": 1, "particle_area": 0.20,
    },
    {
        "pack": "fuji", "code": "F200", "title": "Fuji C200",
        "film": "fujifilm_c200", "print": "fujifilm_crystal_archive_typeii",
        "strength": 100,
        "glow": "halation", "glow_str": 20, "glow_rad": "small", "glow_thr": 76,
        "grain": "med", "grain_str": 44, "grain_chroma": 1, "particle_area": 0.22,
    },
    {
        "pack": "fuji", "code": "VELV", "title": "Fuji Velvia 100",
        "film": "fujifilm_velvia_100", "print": "kodak_portra_endura",
        "strength": 100,
        "glow": "off", "glow_str": 15, "glow_rad": "small", "glow_thr": 86,
        "grain": "fine", "grain_str": 28, "grain_chroma": 0, "particle_area": 0.12,
    },
    {
        "pack": "fuji", "code": "PROV", "title": "Fuji Provia 100F",
        "film": "fujifilm_provia_100f", "print": "kodak_portra_endura",
        "strength": 100,
        "glow": "off", "glow_str": 15, "glow_rad": "small", "glow_thr": 86,
        "grain": "fine", "grain_str": 26, "grain_chroma": 0, "particle_area": 0.12,
    },
    {
        "pack": "fuji", "code": "EKTC", "title": "Ektachrome 100",
        "film": "kodak_ektachrome_100", "print": "kodak_portra_endura",
        "strength": 100,
        "glow": "off", "glow_str": 15, "glow_rad": "small", "glow_thr": 86,
        "grain": "fine", "grain_str": 30, "grain_chroma": 0, "particle_area": 0.14,
    },
]

EDITIONS = {
    "std": {
        "subdir": "std",
        "style": "STD",
        "input_cs": "sRGB",
        "target": None,
        "stops_above_midgray": 2.8,  # Matches 0 EV midgray to V-Log film curve & touches shoulder
        "title_suffix": "",
        "file_prefix": "S_",
        "all_s1f": "SPK_STD.S1F",
        "all_ini": "SPK_STD.INI",
        "all_title": "SpektraFilm STD",
        "pack_files": {
            "kodak": ("STD_KODK.S1F", "Spektra Kodak STD"),
            "cine":  ("STD_CINE.S1F", "Spektra Cine STD"),
            "fuji":  ("STD_FUJI.S1F", "Spektra Fuji STD"),
        },
    },
    "vlog": {
        "subdir": "vlog",
        "style": "VLOG",
        "input_cs": "Panasonic V-Log",
        "target": "lumix_realtime_vlog",
        "stops_above_midgray": "auto",
        "title_suffix": "",
        "file_prefix": "V_",
        "all_s1f": "SPK_VLOG.S1F",
        "all_ini": "SPK_VLOG.INI",
        "all_title": "SpektraFilm V-Log",
        "pack_files": {
            "kodak": ("VLG_KODK.S1F", "Spektra Kodak VLog"),
            "cine":  ("VLG_CINE.S1F", "Spektra Cine VLog"),
            "fuji":  ("VLG_FUJI.S1F", "Spektra Fuji VLog"),
        },
    },
}


def ensure_upstream(pull: bool) -> str:
    if not (UPSTREAM_DIR / ".git").exists():
        UPSTREAM_DIR.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["git", "clone", "--depth", "1", UPSTREAM_URL, str(UPSTREAM_DIR)], check=True)
    elif pull:
        subprocess.run(["git", "-C", str(UPSTREAM_DIR), "pull", "--ff-only"], check=True)
    return subprocess.check_output(["git", "-C", str(UPSTREAM_DIR), "rev-parse", "--short", "HEAD"], text=True).strip()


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

    class PositiveAwareBundleBuilder(BundleBuilder):
        """Fixes upstream BundleBuilder for positive/slide reversal films by setting
        params.io.scan_film = True so slides scan directly instead of inverting onto negative paper."""

        def _make_pipeline(self, spec, in_entry, out_entry, print_stock):
            params = init_params(film_profile=spec.film_profile, print_profile=print_stock)
            params.debug.lut_mode = True
            if params.film.is_positive:
                params.io.scan_film = True
            params.io.input_color_space = in_entry.primaries
            params.io.output_color_space = out_entry.primaries
            params.io.input_cctf_decoding = False
            params.io.output_cctf_encoding = False
            params.io.input_gamut_compress = spec.input_gamut_compress
            params.io.output_gamut_compress = spec.output_gamut_compress
            params = digest_params(params)
            return SimulationPipeline(params)

    return init_params, digest_params, SimulationPipeline, BundleSpec, PositiveAwareBundleBuilder


def measure_grain_luma_curve(
    init_params,
    digest_params,
    SimulationPipeline,
    film_profile: str,
    print_profile: str,
    particle_area: float,
) -> list[int]:
    """Directly measure a stock's 9-point luminance granularity curve from spektrafilm's
    real 3-sublayer Poisson-Binomial emulsion model using a single 25-band step-wedge."""
    n_bands = 25
    band_w = 64
    params = init_params(film_profile=film_profile, print_profile=print_profile)
    params.debug.lut_mode = False
    params.debug.deactivate_stochastic_effects = False
    params.camera.auto_exposure = False
    # Exact DC-S1 full-frame 24MP pixel pitch (36mm / 6000px = 6.0 um/px)!
    params.camera.film_format_mm = (n_bands * band_w) * 6.0 / 1000.0
    params.scanner.preview_resize_factors = 1.0
    if params.film.is_positive:
        params.io.scan_film = True
    params.io.input_color_space = "sRGB"
    params.io.output_color_space = "sRGB"
    params.io.input_cctf_decoding = False
    params.io.output_cctf_encoding = True
    params.film_render.grain.active = True
    params.film_render.grain.sublayers_active = True
    params.film_render.grain.particle_area_um2 = particle_area
    params.film_render.grain.blur = 0.65
    params.film_render.halation.active = False
    params.print_render.glare.active = False
    params = digest_params(params)
    pipe = SimulationPipeline(params)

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
        arr = arr.reshape((n, n, n, 3)).transpose((2, 1, 0, 3))
    elif arr.shape == (n, n, n, 3):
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
    flat = table_rgb.transpose((2, 1, 0, 3)).reshape(-1, 3)
    for r, g, b in flat:
        lines.append(f"{r:.6f} {g:.6f} {b:.6f}")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser(description="Build Lutista+ STD & V-Log film packs from andreavolpato/spektrafilm")
    ap.add_argument("--pull", action="store_true", help="Pull latest upstream spektrafilm before building")
    ap.add_argument("--grid", type=int, choices=(17, 33), default=33, help="Direct-YCbCr output grid (default 33)")
    ap.add_argument("--editions", nargs="+", choices=("std", "vlog"), default=["std", "vlog"],
                    help="Which editions to build (default: both std and vlog)")
    ap.add_argument("--out", type=Path, default=REPO_ROOT / "out", help="Output directory")
    ap.add_argument("--export-cubes", action="store_true", help="Also save raw .cube files")
    ap.add_argument("--only", nargs="*", help="Optional subset of stock codes (e.g. P400 VELV)")
    args = ap.parse_args()

    rev = ensure_upstream(args.pull)
    print(f"[INFO] Upstream andreavolpato/spektrafilm @ {rev} | grid={args.grid}^3 | editions={args.editions}")

    init_params, digest_params, SimulationPipeline, BundleSpec, FixedBundleBuilder = import_spektrafilm()

    items = CATALOG
    if args.only:
        want = {s.upper() for s in args.only}
        items = [x for x in CATALOG if x["code"].upper() in want]
        assert items, f"No stocks matched --only {args.only}"

    # Measure each stock's physical 9-point grain_luma curve ONCE (independent of V-Log/STD input encoding!)
    grain_curves: dict[str, list[int]] = {}
    for idx, st in enumerate(items, start=1):
        print(f"[GRAIN {idx:02d}/{len(items):02d}] Measuring {st['title']} ({st['film']}) ...", flush=True)
        luma9 = measure_grain_luma_curve(
            init_params, digest_params, SimulationPipeline,
            st["film"], st["print"], st["particle_area"],
        )
        grain_curves[st["film"]] = luma9
        print(f"               grain_luma[9] = {luma9}", flush=True)

    full_meta = {
        "upstream": UPSTREAM_URL,
        "upstream_commit": rev,
        "grid": args.grid,
        "editions": {},
    }

    for ed_key in args.editions:
        ed = EDITIONS[ed_key]
        ed_out = args.out / ed["subdir"]
        s1f_dir = ed_out / "s1f"
        ini_dir = ed_out / "ini"
        built: list[dict] = []
        ed_report: list[dict] = []

        print(f"\n=== Building {ed_key.upper()} edition ({ed['input_cs']} -> sRGB, style={ed['style']}) ===", flush=True)
        for idx, st in enumerate(items, start=1):
            title = (st["title"] + ed["title_suffix"])[:23]
            short_id = (ed["file_prefix"] + st["code"])[:8]
            print(f"[{ed_key.upper()} {idx:02d}/{len(items):02d}] {title} ...", flush=True)

            spec = BundleSpec(
                film_profile=st["film"],
                print_profiles=(st["print"],),
                input_color_space=ed["input_cs"],
                output_color_space="sRGB",
                resolution=33,
                target=ed["target"],
                stops_above_midgray=ed["stops_above_midgray"],
            )
            bundle = FixedBundleBuilder(spec).build()
            _rel, lut = bundle.luts[0]
            table_rgb = lut_table_to_rgb_order(lut)

            # Sanity-check non-inversion! Bright corner MUST exceed dark corner on every single stock!
            dark_l = float(np.mean(table_rgb[1, 1, 1]))
            bright_l = float(np.mean(table_rgb[-2, -2, -2]))
            assert bright_l > dark_l + 0.35, f"INVERSION DETECTED in {title}: dark={dark_l:.3f} bright={bright_l:.3f}"

            beef9, ycbcr, crc = bake_lut_payload_from_rgb_cube(table_rgb, out_grid=args.grid)
            if args.export_cubes:
                write_cube_file(ed_out / "cubes" / f"{short_id}.cube", title, ed["style"], table_rgb)

            luma9 = grain_curves[st["film"]]
            built.append({
                "pack": st["pack"],
                "title": title,
                "short_id": short_id,
                "style": ed["style"],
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
            })
            ed_report.append({
                "title": title,
                "short_id": short_id,
                "film": st["film"],
                "style": ed["style"],
                "dark_luma": round(dark_l, 3),
                "bright_luma": round(bright_l, 3),
                "grain_luma": luma9,
            })

        write_film_pack(
            ed["all_title"], built,
            out_s1f=s1f_dir / ed["all_s1f"],
            out_ini_dir=ini_dir,
            ini_name=ed["all_ini"],
        )
        for pack_key, (fname, ptitle) in ed["pack_files"].items():
            sub = [e for e in built if e["pack"] == pack_key]
            if sub:
                write_film_pack(ptitle, sub, out_s1f=s1f_dir / fname)

        full_meta["editions"][ed_key] = ed_report

    (args.out / "manifest.json").write_text(json.dumps(full_meta, indent=2), encoding="utf-8")
    print(f"\n[DONE] Built {len(args.editions)} edition(s) x {len(items)} stocks -> {args.out}")


if __name__ == "__main__":
    main()
