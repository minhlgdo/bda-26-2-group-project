"""Crop the SEM info bar, resize to 1536x1536, and save as PNG.

Usage (from any folder; default paths are relative to this script):
    python image_processing/process_sem.py                 # image_processing/sem/ -> test_images/png/, center-crop to square
    python image_processing/process_sem.py --mode stretch  # resize without keeping aspect ratio
    python image_processing/process_sem.py --bar 540       # use a fixed bar height instead of detecting it
"""
import argparse
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
CODE = HERE.parent

Image.MAX_IMAGE_PIXELS = None  # SEM images are ~8k x 8k

IMAGE_EXTS = {".tif", ".tiff", ".png", ".jpg", ".jpeg", ".bmp"}
SIZE = 1536


def detect_bar_height(img: Image.Image, black_thresh=20, black_frac=0.5, margin=5, max_search=1500) -> int:
    """Height of the black info bar at the bottom of the image.

    Walks up from the bottom row while rows are mostly black (the bar's
    background); the first row that is not marks the top of the bar.
    """
    a = np.asarray(img.convert("L"))
    bottom = a[-max_search:]
    frac = (bottom < black_thresh).mean(axis=1)
    i = len(frac) - 1
    while i >= 0 and frac[i] > black_frac:
        i -= 1
    height = len(frac) - 1 - i
    return height + margin if height > 0 else 0


def to_square(img: Image.Image, mode: str) -> Image.Image:
    if mode == "crop":  # center-crop to a square, keeping the scale undistorted
        w, h = img.size
        s = min(w, h)
        left, top = (w - s) // 2, (h - s) // 2
        img = img.crop((left, top, left + s, top + s))
    return img.resize((SIZE, SIZE), Image.LANCZOS)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--src", default=HERE / "sem", type=Path, help="folder of SEM TIFFs")
    p.add_argument("--dst", default=CODE / "test_images" / "png", type=Path, help="output folder for the test PNGs")
    p.add_argument("--bar", type=int, default=None, help="fixed bar height in px (default: auto-detect)")
    p.add_argument("--mode", choices=["crop", "stretch"], default="crop",
                   help="crop: center-crop to square before resizing; stretch: resize directly")
    args = p.parse_args()

    src, dst = Path(args.src), Path(args.dst)
    dst.mkdir(parents=True, exist_ok=True)

    files = sorted(f for f in src.iterdir() if f.suffix.lower() in IMAGE_EXTS)
    for f in files:
        with Image.open(f) as img:
            img.load()
            bar = args.bar if args.bar is not None else detect_bar_height(img)
            w, h = img.size
            img = img.crop((0, 0, w, h - bar))
            out = to_square(img, args.mode)
            out_path = dst / (f.stem + ".png")
            out.save(out_path)
            print(f"{f.name}: {w}x{h}, bar {bar}px -> {out_path}")

    print(f"Done: {len(files)} images saved to {dst}/")


if __name__ == "__main__":
    main()
