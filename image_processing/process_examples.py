"""Prepare few-shot examples from QuPath overlays and write examples/examples.json.

For each QuPath overlay in image_processing/examples/ (e.g.
"007_01.tiff_20261123_200734_854_overlay.png"), this:
  - finds the source TIFF in sem/ whose name the file starts with,
  - resizes the overlay to the scale of the test PNGs in test_images/png/, so a feature is the
    same size in both (the overlay is exported at downsample 2; the PNGs shrink
    the TIFF's square crop to 1536 px),
  - writes examples/<stem>_marked.png and copies test_images/png/<stem>.png to
    examples/<stem>_original.png,
  - rewrites examples/examples.json with each example's ratio and label from truth.csv.

Usage:
    python image_processing/process_examples.py
"""
import argparse
import csv
import json
import re
import shutil
import sys
from pathlib import Path

from PIL import Image

from process_sem import IMAGE_EXTS, SIZE, detect_bar_height

Image.MAX_IMAGE_PIXELS = None  # SEM images are ~8k x 8k

HERE = Path(__file__).resolve().parent
CODE = HERE.parent


def safe(text: str) -> str:
    """QuPath's file-name rule: anything but letters, digits, . _ - becomes _."""
    return re.sub(r"[^A-Za-z0-9._-]", "_", text)


def match_tiff(overlay: Path, tiffs: list[Path]) -> Path | None:
    """The TIFF with the longest stem that the overlay's name starts with."""
    name = overlay.name
    hits = [
        t for t in tiffs
        if re.match(re.escape(safe(t.stem)) + r"(?=[._]|$)", name)
    ]
    return max(hits, key=lambda t: len(t.stem)) if hits else None


def test_scale_side(tiff: Path) -> int:
    """Side of the square that process_sem.py crops from this TIFF before resizing."""
    with Image.open(tiff) as img:
        img.load()
        w, h = img.size
        return min(w, h - detect_bar_height(img))


def load_truth(path: Path) -> dict[str, dict]:
    """truth.csv rows keyed by QuPath-safe TIFF stem."""
    with path.open(encoding="utf-8-sig", newline="") as f:
        return {safe(Path(r["image_file"]).stem): r for r in csv.DictReader(f)}


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--src", default=HERE / "examples", type=Path, help="QuPath overlays")
    p.add_argument("--dst", default=CODE / "examples", type=Path, help="output folder for the prompt")
    p.add_argument("--sem", default=HERE / "sem", type=Path, help="source TIFFs")
    p.add_argument("--png", default=CODE / "test_images" / "png", type=Path, help="test PNGs (the unmarked originals)")
    p.add_argument("--truth", default=CODE / "truth.csv", type=Path)
    p.add_argument("--downsample", type=float, default=2.0, help="downsample the QuPath overlay was exported at")
    args = p.parse_args()

    tiffs = sorted(t for t in args.sem.iterdir() if t.suffix.lower() in {".tif", ".tiff"})
    truth = load_truth(args.truth)
    overlays = sorted(f for f in args.src.iterdir() if f.suffix.lower() in IMAGE_EXTS)
    if not overlays:
        sys.exit(f"No overlays in {args.src}")

    by_stem: dict[str, tuple[Path, Path]] = {}
    for ov in overlays:
        tiff = match_tiff(ov, tiffs)
        if tiff is None:
            print(f"skip {ov.name}: no TIFF in {args.sem} matches its name")
            continue
        if tiff.stem in by_stem:
            print(f"note: several overlays for {tiff.stem}; using {ov.name} (last by name)")
        by_stem[tiff.stem] = (ov, tiff)

    args.dst.mkdir(parents=True, exist_ok=True)
    manifest = []
    for stem, (ov, tiff) in sorted(by_stem.items()):
        row = truth.get(safe(stem))
        if row is None:
            sys.exit(f"{stem}: no row in {args.truth}")
        original = args.png / f"{stem}.png"
        if not original.exists():
            sys.exit(f"{stem}: {original} not found (run process_sem.py first)")

        factor = args.downsample * SIZE / test_scale_side(tiff)
        with Image.open(ov) as img:
            img = img.convert("RGB")
            size = (round(img.width * factor), round(img.height * factor))
            marked = img.resize(size, Image.LANCZOS)
            in_size = img.size
        marked_name, original_name = f"{stem}_marked.png", f"{stem}_original.png"
        marked.save(args.dst / marked_name)
        shutil.copyfile(original, args.dst / original_name)

        ratio, label = float(row["cohesive_ratio"]), int(row["label"])
        manifest.append({
            "name": stem,
            "original": original_name,
            "marked": marked_name,
            "cohesive_area_ratio_percent": ratio,
            "label": label,
        })
        print(f"{stem}: {in_size[0]}x{in_size[1]} -> {size[0]}x{size[1]}  ratio={ratio}%  label={label}")

    out = args.dst / "examples.json"
    out.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Done: {len(manifest)} example(s) -> {out}")


if __name__ == "__main__":
    main()
