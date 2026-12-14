"""Render a Mermaid diagram to SVG, PNG and (optionally) PDF, with straight arrows into the output boxes.

Mermaid bends an arrow where it enters a group box (subgraph). This script renders
the .mmd to SVG with mermaid-cli, redraws the arrows that end at the given nodes as
straight lines at the height (LR) or x position (TB) of their label, and then
screenshots / prints the SVG with headless Chromium.

    python docs/figures/render_diagram.py docs/figures/framework_diagram_paper_lr.mmd --straight ANS PIC
    python docs/figures/render_diagram.py docs/figures/framework_diagram_paper_lr.mmd --straight ANS PIC --pdf

Needs node/npx (mermaid-cli is fetched by npx) and a Chromium. Set CHROME to the
Chromium binary, or leave it unset to use the Playwright headless shell.
"""

import argparse
import os
import re
import subprocess
import tempfile
from pathlib import Path

DEFAULT_CHROME = Path.home() / (
    "Library/Caches/ms-playwright/chromium_headless_shell-1234/"
    "chrome-headless-shell-mac-arm64/chrome-headless-shell"
)
NUM = r"-?\d+(?:\.\d+)?"


def points(d: str) -> list[tuple[float, float]]:
    return [(float(x), float(y)) for x, y in re.findall(rf"({NUM}),({NUM})", d)]


def straighten(svg: str, targets: list[str], vertical: bool) -> str:
    """Redraw each arrow that ends at a target node as one straight segment.

    The line goes at the label's height (LR) or x position (TB), moved if needed so
    that it still touches both boxes; the label is moved onto the line.
    """
    labels = _label_positions(svg)
    spans = _node_spans(svg, vertical)
    for m in list(re.finditer(r'<path[^>]*id="L_([A-Za-z0-9]+)_([A-Za-z0-9]+)_\d+"[^>]*>', svg)):
        tag, src, dst = m.group(0), m.group(1), m.group(2)
        if dst not in targets:
            continue
        d = re.search(r' d="([^"]+)"', tag).group(1)
        pts = points(d)
        (x0, y0), (x1, y1) = pts[0], pts[-1]
        lab = labels.get(f"{src}_{dst}")
        axis = 0 if vertical else 1  # the coordinate that stays fixed along the line
        want = lab[axis] if lab else pts[0][axis]
        lo = max(spans[src][0], spans[dst][0])
        hi = min(spans[src][1], spans[dst][1])
        if lo <= hi:
            want = min(max(want, lo), hi)
        new_d = f"M{want},{y0}L{want},{y1}" if vertical else f"M{x0},{want}L{x1},{want}"
        svg = svg.replace(tag, tag.replace(f' d="{d}"', f' d="{new_d}"'))
        if lab:
            nx, ny = (want, lab[1]) if vertical else (lab[0], want)
            svg = re.sub(
                rf'(<g class="edgeLabel"[^>]*transform=")translate\({NUM}, {NUM}\)("[^>]*>\s*<g class="label" data-id="L_{src}_{dst}_\d+")',
                rf"\g<1>translate({nx}, {ny})\g<2>", svg, count=1,
            )
    return svg


def _node_spans(svg: str, vertical: bool, margin: float = 12) -> dict[str, tuple[float, float]]:
    """Node id -> range of y (LR) or x (TB) where an arrow can touch its side.

    A box gives its height (or width) less a margin; a diamond only its tip.
    """
    out = {}
    for m in re.finditer(
        rf'<g class="node[^"]*" id="[^"]*flowchart-([A-Za-z0-9]+)-\d+"[^>]*transform="translate\(({NUM}), ({NUM})\)"[^>]*><(rect|polygon)([^>]*)>',
        svg,
    ):
        name, cx, cy, kind, attrs = m.group(1), float(m.group(2)), float(m.group(3)), m.group(4), m.group(5)
        c = cx if vertical else cy
        if kind == "rect":
            a = dict(re.findall(rf'\b(x|y|width|height)="({NUM})"', attrs))
            start = float(a["x" if vertical else "y"])
            size = float(a["width" if vertical else "height"])
            out[name] = (c + start + margin, c + start + size - margin)
        else:
            out[name] = (c, c)
    return out


def _label_positions(svg: str) -> dict[str, tuple[float, float]]:
    """Edge id (SRC_DST) -> label centre, from the edgeLabel groups."""
    out = {}
    for m in re.finditer(
        rf'<g class="edgeLabel"[^>]*transform="translate\(({NUM}), ({NUM})\)"[^>]*>\s*<g class="label" data-id="L_([A-Za-z0-9]+_[A-Za-z0-9]+)_\d+"',
        svg,
    ):
        out[m.group(3)] = (float(m.group(1)), float(m.group(2)))
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("mmd", type=Path)
    ap.add_argument("--straight", nargs="*", default=[], help="node ids whose incoming arrows are straightened")
    ap.add_argument("--scale", type=float, default=3, help="PNG pixels per SVG pixel")
    ap.add_argument("--pdf", action="store_true", help="also write a vector PDF")
    args = ap.parse_args()

    chrome = os.environ.get("CHROME", str(DEFAULT_CHROME))
    env = {**os.environ, "PUPPETEER_EXECUTABLE_PATH": chrome}
    stem = args.mmd.with_suffix("")
    svg_path = stem.with_suffix(".svg")

    subprocess.run(
        ["npx", "-y", "@mermaid-js/mermaid-cli", "-i", str(args.mmd), "-o", str(svg_path), "-b", "white"],
        check=True, env=env, stdout=subprocess.DEVNULL,
    )
    vertical = re.search(r"^\s*flowchart\s+(TB|TD|BT)\b", args.mmd.read_text(), re.M) is not None
    svg = straighten(svg_path.read_text(), args.straight, vertical)

    vb = [float(v) for v in re.search(r'viewBox="([^"]+)"', svg).group(1).split()]
    w, h = vb[2], vb[3]
    # fixed size instead of width="100%" so the page and the picture match
    svg = re.sub(r'<svg id="my-svg" width="100%"', f'<svg id="my-svg" width="{w}" height="{h}"', svg, count=1)
    svg = re.sub(r'style="max-width: [^;]+;', 'style="', svg, count=1)
    svg_path.write_text(svg)

    html = (
        f"<!DOCTYPE html><html><head><style>@page{{size:{w}px {h}px;margin:0}}"
        f"html,body{{margin:0;padding:0;background:#fff}}svg{{display:block}}</style></head>"
        f"<body>{svg}</body></html>"
    )
    with tempfile.TemporaryDirectory() as tmp:
        page = Path(tmp) / "page.html"
        page.write_text(html)
        base = [chrome, "--headless", "--disable-gpu", "--hide-scrollbars", "--no-pdf-header-footer"]
        png = stem.with_suffix(".png").resolve()
        subprocess.run(
            base + [f"--force-device-scale-factor={args.scale}", f"--window-size={int(w + 1)},{int(h + 1)}",
                    f"--screenshot={png}", page.as_uri()],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        print("wrote", svg_path, png)
        if args.pdf:
            pdf = stem.with_suffix(".pdf").resolve()
            subprocess.run(
                base + [f"--print-to-pdf={pdf}", page.as_uri()],
                check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
            print("wrote", pdf)


if __name__ == "__main__":
    main()
