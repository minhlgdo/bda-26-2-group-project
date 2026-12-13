"""Make augmented copies of the test images: rotation, flipping, brighter, higher contrast.

Each procedure writes its own file, one change per image:
    test_images/png/010_02.png -> test_images/png_augmented/010_02_augmented_rot90.png
                                  test_images/png_augmented/010_02_augmented_fliph.png  ...

Rotation is in steps of 90 degrees only: lossless, keeps the image square and adds
no black corners, so the true cohesive ratio stays that of the source image.

The few-shot example images (examples/examples.json) are skipped by default: their
augmented copies would have new names, slip past run.py's exclusion and leak the
answers into the few-shot run.

Usage:
    python image_processing/augment.py                          # test_images/png/ -> test_images/png_augmented/, 5 procedures
    python image_processing/augment.py --only "010_02*"
    python image_processing/augment.py --procedures rot90 flipv --brightness 1.3
Then:
    python run.py --images test_images/png_augmented --variant zero-shot-augmented
"""
import argparse
import json
from fnmatch import fnmatch
from pathlib import Path

from PIL import Image, ImageEnhance

HERE = Path(__file__).resolve().parent
CODE = HERE.parent

TAG = "_augmented_"
DEFAULT_PROCEDURES = ["rot90", "rot180", "fliph", "bright", "contrast"]
ALL_PROCEDURES = ["rot90", "rot180", "rot270", "fliph", "flipv", "bright", "contrast"]

TRANSPOSE = {
    "rot90": Image.Transpose.ROTATE_90,
    "rot180": Image.Transpose.ROTATE_180,
    "rot270": Image.Transpose.ROTATE_270,
    "fliph": Image.Transpose.FLIP_LEFT_RIGHT,
    "flipv": Image.Transpose.FLIP_TOP_BOTTOM,
}


def augment(img: Image.Image, procedure: str, brightness: float, contrast: float) -> Image.Image:
    """One augmented copy of img; the mode (e.g. grayscale L) is kept."""
    if procedure in TRANSPOSE:
        return img.transpose(TRANSPOSE[procedure])
    if procedure == "bright":
        return ImageEnhance.Brightness(img).enhance(brightness)
    if procedure == "contrast":
        return ImageEnhance.Contrast(img).enhance(contrast)
    raise ValueError(f"unknown procedure: {procedure}")


def example_names(manifest: Path) -> set[str]:
    """Stems of the few-shot example images, as run.py reads them."""
    if not manifest.exists():
        return set()
    return {e["name"] for e in json.loads(manifest.read_text(encoding="utf-8"))}


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--src", default=CODE / "test_images" / "png", type=Path, help="folder of test images (top-level *.png)")
    p.add_argument("--dst", default=CODE / "test_images" / "png_augmented", type=Path, help="output folder")
    p.add_argument("--procedures", nargs="+", choices=ALL_PROCEDURES, default=DEFAULT_PROCEDURES,
                   help=f"default: {' '.join(DEFAULT_PROCEDURES)}")
    p.add_argument("--brightness", type=float, default=1.2, help="brightness factor, > 1 is brighter (default 1.2)")
    p.add_argument("--contrast", type=float, default=1.2, help="contrast factor, > 1 is more contrast (default 1.2)")
    p.add_argument("--only", help='glob on the image file name, e.g. "008_*"')
    p.add_argument("--examples", default=CODE / "examples" / "examples.json", type=Path,
                   help="few-shot manifest whose images are skipped")
    p.add_argument("--include-examples", action="store_true", help="also augment the few-shot example images")
    args = p.parse_args()

    if args.brightness <= 1 or args.contrast <= 1:
        p.error("--brightness and --contrast must be > 1 (they increase)")

    skip = set() if args.include_examples else example_names(args.examples)
    images = sorted(f for f in args.src.glob("*.png") if f.is_file() and TAG not in f.stem)
    if args.only:
        images = [f for f in images if fnmatch(f.name, args.only)]
    skipped = [f.name for f in images if f.stem in skip]
    images = [f for f in images if f.stem not in skip]
    if skipped:
        print(f"Skipping few-shot examples: {', '.join(skipped)}")

    args.dst.mkdir(parents=True, exist_ok=True)
    for f in images:
        with Image.open(f) as img:
            img.load()
            for proc in args.procedures:
                out_path = args.dst / f"{f.stem}{TAG}{proc}.png"
                augment(img, proc, args.brightness, args.contrast).save(out_path)
            print(f"{f.name}: {', '.join(args.procedures)}")

    print(f"Done: {len(images)} images x {len(args.procedures)} procedures = "
          f"{len(images) * len(args.procedures)} files in {args.dst}/")


if __name__ == "__main__":
    main()
