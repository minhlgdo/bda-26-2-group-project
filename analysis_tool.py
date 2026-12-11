"""`save_analysis_image`: a tool the model calls to save the overlay and masks.

The model describes the regions as shapes in PNG pixel coordinates; the tool
rasterises them, applies T = 114 to the original grey values, saves
`overlay.png`, `B.png`, `S.png` and `C.png`, re-opens the masks to verify
C ⊆ S ⊆ V ⊆ B, and returns the pixel counts for the model to copy into its JSON.
"""

import io
import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import Annotated, Any, Literal

import numpy as np
from PIL import Image, ImageDraw
from pydantic import BaseModel, Field

from pydantic_ai import BinaryContent, ModelRetry, RunContext, Tool, ToolReturn

THRESHOLD_T = 114
MAX_OUTSIDE = 1536  # shapes may extend at most this many px past the frame

RED = (255, 0, 0)
LIGHT_BLUE = (100, 200, 255)
ORANGE = (255, 150, 0)
YELLOW = (255, 255, 0)
MAGENTA = (255, 0, 255)
FILL_ALPHA = 0.45
LINE_WIDTH = 3
MISSING_BAND = 8


class Circle(BaseModel):
    kind: Literal["circle"]
    cx: float = Field(description="Centre x (px).")
    cy: float = Field(description="Centre y (px).")
    r: float = Field(gt=0, description="Radius (px).")


class Ellipse(BaseModel):
    kind: Literal["ellipse"]
    cx: float = Field(description="Centre x (px).")
    cy: float = Field(description="Centre y (px).")
    rx: float = Field(gt=0, description="Semi-axis along x before rotation (px).")
    ry: float = Field(gt=0, description="Semi-axis along y before rotation (px).")
    angle_deg: float = Field(0.0, description="Clockwise rotation (degrees, y points down).")


class Polygon(BaseModel):
    kind: Literal["polygon"]
    points: list[Annotated[list[float], Field(min_length=2, max_length=2)]] = Field(
        min_length=3, description="Vertices as [x, y] pairs (px), in order."
    )


Shape = Annotated[Circle | Ellipse | Polygon, Field(discriminator="kind")]


@dataclass
class AnalysisDeps:
    image_path: Path
    out_root: Path  # e.g. results/
    run_dir: Path  # relative to out_root, e.g. 007_01/<model>
    return_overlay: bool = True
    records: list[dict[str, Any]] = field(default_factory=list)


# --- rasterising -------------------------------------------------------------


def _bbox(shape: Circle | Ellipse | Polygon) -> tuple[float, float, float, float]:
    if isinstance(shape, Circle):
        return shape.cx - shape.r, shape.cy - shape.r, shape.cx + shape.r, shape.cy + shape.r
    if isinstance(shape, Ellipse):
        t = math.radians(shape.angle_deg)
        hx = math.hypot(shape.rx * math.cos(t), shape.ry * math.sin(t))
        hy = math.hypot(shape.rx * math.sin(t), shape.ry * math.cos(t))
        return shape.cx - hx, shape.cy - hy, shape.cx + hx, shape.cy + hy
    xs = [p[0] for p in shape.points]
    ys = [p[1] for p in shape.points]
    return min(xs), min(ys), max(xs), max(ys)


def _rasterise(shape: Circle | Ellipse | Polygon, ox: int, oy: int, w: int, h: int) -> np.ndarray:
    """Boolean (h, w) mask of the shape; canvas pixel (i, j) has centre (ox + j, oy + i)."""
    if isinstance(shape, Polygon):
        img = Image.new("1", (w, h), 0)
        ImageDraw.Draw(img).polygon([(x - ox, y - oy) for x, y in shape.points], fill=1, outline=1)
        return np.asarray(img, dtype=bool)
    xs = np.arange(w, dtype=np.float64)[None, :] + ox
    ys = np.arange(h, dtype=np.float64)[:, None] + oy
    dx, dy = xs - shape.cx, ys - shape.cy
    if isinstance(shape, Circle):
        return dx * dx + dy * dy <= shape.r * shape.r
    t = math.radians(shape.angle_deg)
    u = dx * math.cos(t) + dy * math.sin(t)
    v = -dx * math.sin(t) + dy * math.cos(t)
    return (u / shape.rx) ** 2 + (v / shape.ry) ** 2 <= 1.0


def _union(shapes: list, w: int, h: int) -> np.ndarray:
    out = np.zeros((h, w), dtype=bool)
    for s in shapes:
        out |= _rasterise(s, 0, 0, w, h)
    return out


def _dilate(mask: np.ndarray, r: int) -> np.ndarray:
    """8-connected dilation by r pixels; pixels beyond the array count as False."""
    out = mask.copy()
    for _ in range(r):
        p = np.pad(out, 1)
        out = (
            p[:-2, :-2] | p[:-2, 1:-1] | p[:-2, 2:]
            | p[1:-1, :-2] | p[1:-1, 1:-1] | p[1:-1, 2:]
            | p[2:, :-2] | p[2:, 1:-1] | p[2:, 2:]
        )
    return out


def _edge(mask: np.ndarray, width: int) -> np.ndarray:
    """Inner boundary band of the mask, `width` px thick."""
    eroded = ~_dilate(~mask, width)
    return mask & ~eroded


def _check_extent(name: str, shape, w: int, h: int) -> None:
    x0, y0, x1, y1 = _bbox(shape)
    if x0 < -MAX_OUTSIDE or y0 < -MAX_OUTSIDE or x1 > w + MAX_OUTSIDE or y1 > h + MAX_OUTSIDE:
        raise ModelRetry(
            f"{name} extends more than {MAX_OUTSIDE} px past the {w}x{h} image "
            f"(bbox x {x0:.0f}..{x1:.0f}, y {y0:.0f}..{y1:.0f}). Check the coordinates."
        )


# --- the tool ----------------------------------------------------------------


def _pct(n: int, d: int) -> float | None:
    return round(100.0 * n / d, 6) if d else None


def ratio_label(ratio: float | None) -> int | None:
    """Class of a cohesive-area ratio (%): 1 <25, 2 25–50, 3 50–75, 4 ≥75."""
    if ratio is None:
        return None
    return 1 if ratio < 25 else 2 if ratio < 50 else 3 if ratio < 75 else 4


def save_analysis_image(
    ctx: RunContext[AnalysisDeps],
    bonded_boundary: Shape,
    search_area: list[Shape],
    conflict_regions: list[Shape] | None = None,
    boundary_note: str | None = None,
) -> ToolReturn:
    """Save the analysis overlay and B/S/C masks for this image and return the pixel counts.

    Coordinates are pixels of the input PNG: origin at the top-left corner, x to the
    right, y downwards. Parts of the bonded boundary that were cropped off may lie
    outside the image; they are counted as the missing area M. Call again with
    corrected shapes if the returned overlay shows a region in the wrong place; the
    last call's files and counts are the final ones.

    Overlay colours: yellow line = boundary of B; red = C (pixels in S with grey
    value <= 114); light blue = S minus C; orange outline = conflict regions;
    magenta band along the image edge = where B continues outside the image (M).

    Args:
        bonded_boundary: The inner bonding boundary of the resin button (total bonded area B). Exclude the large outer circle.
        search_area: Shapes whose union is the representative search area S, inside B.
        conflict_regions: Regions whose reading conflicts. The conservative ratio excludes them from S, the expanded ratio adds them to S.
        boundary_note: Which arcs were used to fit the boundary, if it is only partly visible.
    """
    deps = ctx.deps
    gray = np.asarray(Image.open(deps.image_path).convert("L"))
    h, w = gray.shape
    conflict_regions = conflict_regions or []

    _check_extent("bonded_boundary", bonded_boundary, w, h)
    for i, s in enumerate(search_area):
        _check_extent(f"search_area[{i}]", s, w, h)
    for i, s in enumerate(conflict_regions):
        _check_extent(f"conflict_regions[{i}]", s, w, h)
    if not search_area:
        raise ModelRetry("search_area is empty: give at least one shape for S.")

    # B on a canvas covering both the frame and B's bounding box (plus a margin),
    # so N(B) includes the parts cropped off the image.
    x0, y0, x1, y1 = _bbox(bonded_boundary)
    ox = min(0, math.floor(x0)) - 2
    oy = min(0, math.floor(y0)) - 2
    cw = max(w, math.ceil(x1) + 1) - ox + 2
    ch = max(h, math.ceil(y1) + 1) - oy + 2
    b_canvas = _rasterise(bonded_boundary, ox, oy, cw, ch)
    fy, fx = -oy, -ox  # where the frame starts on the canvas
    frame = (slice(fy, fy + h), slice(fx, fx + w))

    B = b_canvas[frame]  # == V: B clipped to the image
    V = B
    n_b, n_v = int(b_canvas.sum()), int(V.sum())
    if n_b == 0:
        raise ModelRetry("bonded_boundary covers no pixels. Check its size and position.")
    if n_v == 0:
        raise ModelRetry("bonded_boundary lies entirely outside the image. Check its position.")

    S = _union(search_area, w, h) & V
    K = _union(conflict_regions, w, h) & V
    dark = gray <= THRESHOLD_T
    C = S & dark
    n_s, n_c = int(S.sum()), int(C.sum())
    if n_s == 0:
        raise ModelRetry("search_area does not overlap the visible part of bonded_boundary. S must lie inside B.")

    # --- overlay
    rgb = np.repeat(gray[:, :, None], 3, axis=2).astype(np.float32)

    def blend(mask, colour):
        rgb[mask] = (1 - FILL_ALPHA) * rgb[mask] + FILL_ALPHA * np.array(colour, np.float32)

    def paint(mask, colour):
        rgb[mask] = colour

    blend(C, RED)
    blend(S & ~C, LIGHT_BLUE)
    if conflict_regions:
        paint(_edge(K, LINE_WIDTH), ORANGE)
    paint(_edge(b_canvas, LINE_WIDTH)[frame], YELLOW)
    missing_canvas = b_canvas.copy()
    missing_canvas[frame] = False
    n_m = n_b - n_v
    if n_m:
        paint(_dilate(missing_canvas, MISSING_BAND)[frame] & V, MAGENTA)
    overlay = Image.fromarray(rgb.clip(0, 255).astype(np.uint8), "RGB")

    # --- save
    out_dir = deps.out_root / deps.run_dir
    out_dir.mkdir(parents=True, exist_ok=True)
    overlay_path = out_dir / "overlay.png"
    overlay.save(overlay_path)
    for name, m in (("B", B), ("S", S), ("C", C)):
        Image.fromarray(m).save(out_dir / f"{name}.png")

    # --- re-open and verify
    rb, rs, rc = (np.asarray(Image.open(out_dir / f"{n}.png").convert("L")) > 0 for n in "BSC")
    checks = {
        "C_in_S": bool(not (rc & ~rs).any()),
        "S_in_V": bool(not (rs & ~rb).any()),
        "V_in_B": n_v <= n_b,
        "C_all_dark": bool((gray[rc] <= THRESHOLD_T).all()),
        "counts_match": (int(rb.sum()), int(rs.sum()), int(rc.sum())) == (n_v, n_s, n_c),
    }
    if not all(checks.values()):
        raise RuntimeError(f"Saved masks failed verification: {checks}")

    whole = n_m == 0
    dark_percent = _pct(n_c, n_v)
    ratio = _pct(n_c, n_b) if whole else dark_percent
    if conflict_regions:
        variation = {
            "conservative_percent": _pct(int((S & ~K & dark).sum()), n_v),
            "expanded_percent": _pct(int(((S | K) & dark).sum()), n_v),
        }
    else:
        variation = {"conservative_percent": None, "expanded_percent": None}

    result = {
        "analysis_image": (deps.run_dir / "overlay.png").as_posix(),
        "threshold_T": THRESHOLD_T,
        "circle_pixels": n_b,
        "visible_pixels": n_v,
        "missing_pixels": n_m,
        "search_pixels": n_s,
        "conflict_pixels": int(K.sum()),
        "dark_pixels": n_c,
        "dark_percent": dark_percent,
        "cohesive_area_ratio_percent": ratio,
        "label": ratio_label(ratio),
        "calculation_method": "whole surface measured" if whole else "estimated from visible-area ratio",
        "occlusion_ratio_percent": None if whole else _pct(n_m, n_b),
        "reading_variation": variation,
        "verified": True,
        "checks": checks,
    }
    deps.records.append(
        {
            "call": len(deps.records) + 1,
            "args": {
                "bonded_boundary": bonded_boundary.model_dump(),
                "search_area": [s.model_dump() for s in search_area],
                "conflict_regions": [s.model_dump() for s in conflict_regions],
                "boundary_note": boundary_note,
            },
            "result": result,
        }
    )

    if not deps.return_overlay:
        return ToolReturn(return_value=result)
    buf = io.BytesIO()
    overlay.save(buf, format="PNG")
    return ToolReturn(
        return_value=result,
        content=[
            "Rendered overlay (yellow = B boundary, red = C, light blue = S minus C, "
            "orange = conflict regions, magenta = edge of the missing area):",
            BinaryContent(buf.getvalue(), media_type="image/png"),
        ],
    )


TOOL = Tool(save_analysis_image, takes_ctx=True, max_retries=2)
