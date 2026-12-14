"""Build comparison grids of the analysis overlays, for visual review and report figures.

Reads summary/results_summary.csv (run summarize_results.py first) and writes
  summary/contact_sheets/original/<image>.jpg    2 x 5: rows zero-/few-shot; columns input, Claude, GPT, Qwen, Inkling
  summary/contact_sheets/augmented/<source>.jpg  6 x 4: rows original + 5 procedures; columns zero/GPT, zero/Qwen, few/GPT, few/Qwen

Each overlay is taken from the folder of the result the summary used (the newest run).

Run with:
  python3 docs/analysis/make_contact_sheets.py [--tile 480]
"""

import argparse
from pathlib import Path

import pandas as pd
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]  # the code/ folder
SUMMARY = ROOT / "summary" / "results_summary.csv"
OUT = ROOT / "summary" / "contact_sheets"
PNG_DIRS = {"original": ROOT / "test_images" / "png", "augmented": ROOT / "test_images" / "png_augmented"}

MODELS = [  # (column label, model name as in the summary CSV)
    ("Claude", "claude-opus-5-5"),
    ("GPT", "gpt-6.2-sol"),
    ("Qwen", "Qwen4-35B-A3B-GGUF_UD-IQ4_XS"),
    ("Inkling", "Inkling-2-Mini-4bit"),
]
AUG_MODELS = [m for m in MODELS if m[0] in ("GPT", "Qwen")]
SHOTS = ["zero-shot", "few-shot"]
AUG_PROCS = ["original", "rot90", "rot180", "fliph", "bright", "contrast"]
CAPTION_H = 64
STATUS_COLOUR = {"valid": (230, 230, 230), "valid (warning)": (255, 200, 80), "invalid": (255, 110, 110)}


def font(size: int) -> ImageFont.ImageFont:
    return ImageFont.load_default(size=size)


def tile(img_path: Path | None, lines: list[str], size: int, colour=(230, 230, 230)) -> Image.Image:
    """One grid cell: a caption bar on top of the (resized) image, or a grey placeholder."""
    cell = Image.new("RGB", (size, size + CAPTION_H), (40, 40, 40))
    if img_path is not None and img_path.exists():
        with Image.open(img_path) as im:
            cell.paste(im.convert("RGB").resize((size, size), Image.LANCZOS), (0, CAPTION_H))
    else:
        d = ImageDraw.Draw(cell)
        d.text((size // 2, CAPTION_H + size // 2), "no overlay", fill=(200, 200, 200), font=font(28), anchor="mm")
    d = ImageDraw.Draw(cell)
    for i, line in enumerate(lines[:2]):
        d.text((8, 6 + i * 28), line, fill=colour, font=font(22))
    return cell


def overlay_path(row: pd.Series | None) -> Path | None:
    if row is None or not isinstance(row.result_path, str):
        return None
    p = ROOT / Path(row.result_path).parent / "overlay.png"
    return p if p.exists() else None


def input_path(row: pd.Series, kind: str) -> Path:
    folder = Path(row.result_path).parent.parent.name  # real image stem, e.g. "035_01_no pt"
    return PNG_DIRS[kind] / f"{folder}.png"


def caption(label: str, row: pd.Series | None, base_pred: float | None = None) -> tuple[list[str], tuple]:
    if row is None:
        return [label, "not run"], (200, 200, 200)
    if row.status == "failed":
        return [label, "FAILED (no ratio)"], (255, 110, 110)
    pred, true = row.pred_ratio, row.true_ratio
    first = f"{label}  pred {pred:.1f}  true {true:.1f}"
    if base_pred is None:
        second = f"d {pred - true:+.1f} pp  label {int(row.pred_label)}/{int(row.true_label)}"
    else:
        second = f"shift {pred - base_pred:+.1f} pp  d {pred - true:+.1f}  label {int(row.pred_label)}/{int(row.true_label)}"
    if row.status != "valid":
        second += f"  [{row.status}]"
    return [first, second], STATUS_COLOUR.get(row.status, (230, 230, 230))


def grid(cells: list[list[Image.Image]], title: str, size: int) -> Image.Image:
    rows, cols = len(cells), len(cells[0])
    pad, title_h = 6, 48
    w = cols * size + (cols + 1) * pad
    h = title_h + rows * (size + CAPTION_H) + (rows + 1) * pad
    sheet = Image.new("RGB", (w, h), (15, 15, 15))
    ImageDraw.Draw(sheet).text((pad + 4, 10), title, fill=(255, 255, 255), font=font(28))
    for r, row in enumerate(cells):
        for c, cell in enumerate(row):
            sheet.paste(cell, (pad + c * (size + pad), title_h + pad + r * (size + CAPTION_H + pad)))
    return sheet


def find(df: pd.DataFrame, **kw) -> pd.Series | None:
    m = df
    for k, v in kw.items():
        m = m[m[k] == v]
    return None if m.empty else m.iloc[0]


def original_sheets(df: pd.DataFrame, size: int) -> int:
    out = OUT / "original"
    out.mkdir(parents=True, exist_ok=True)
    orig = df[df.procedure == "original"]
    n = 0
    for image in sorted(orig.image.unique()):
        sub = orig[orig.image == image]
        any_row = sub[sub.result_path.notna()].iloc[0]
        cells = []
        for shot in SHOTS:
            row_cells = [tile(input_path(any_row, "original"), [f"{shot}: input", f"true {any_row.true_ratio:.1f}%  label {int(any_row.true_label)}"], size)]
            for label, model in MODELS:
                r = find(sub, shot=shot, model=model)
                lines, colour = caption(label, r)
                row_cells.append(tile(overlay_path(r), lines, size, colour))
            cells.append(row_cells)
        grid(cells, f"{image}  (rows: zero-shot, few-shot)", size).save(out / f"{image}.jpg", quality=88)
        n += 1
    return n


def augmented_sheets(df: pd.DataFrame, size: int) -> int:
    out = OUT / "augmented"
    out.mkdir(parents=True, exist_ok=True)
    aug = df[df.variant.str.endswith("-augmented")]
    n = 0
    for src in sorted(aug.source_image.unique()):
        cells = []
        for proc in AUG_PROCS:
            row_cells = []
            for shot in SHOTS:
                for label, model in AUG_MODELS:
                    base = find(df, variant=shot, model=model, image=src)
                    if proc == "original":
                        r, base_pred = base, None
                    else:
                        r = find(aug, shot=shot, model=model, source_image=src, procedure=proc)
                        base_pred = None if base is None else base.pred_ratio
                    lines, colour = caption(f"{proc} | {shot[:4]} {label}", r, base_pred)
                    row_cells.append(tile(overlay_path(r), lines, size, colour))
            cells.append(row_cells)
        grid(cells, f"{src}  augmented (columns: zero/GPT, zero/Qwen, few/GPT, few/Qwen)", size).save(out / f"{src}.jpg", quality=88)
        n += 1
    return n


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--tile", type=int, default=480, help="tile size in px")
    args = p.parse_args()
    df = pd.read_csv(SUMMARY)
    n_o = original_sheets(df, args.tile)
    n_a = augmented_sheets(df, args.tile)
    print(f"Wrote {n_o} original and {n_a} augmented grids to {OUT}/")


if __name__ == "__main__":
    main()
