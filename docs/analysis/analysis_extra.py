"""Extra statistics and figures for docs/analysis/results_analysis.md.

Reads summary/results_summary.csv (run summarize_results.py first), the saved
B/S masks of each run, the test PNGs and the original TIFFs, and writes
  summary/extra_stats.csv   long table: table, group, model, metric, value, ci_low, ci_high, n, note
  summary/figures/*.png     confusion matrices, Bland-Altman plots, threshold and resolution checks

Sections (the `table` column of extra_stats.csv):
  bootstrap        MAE and bias with 95% bootstrap CIs per version and model
  paired           few-shot vs zero-shot on the same images (Wilcoxon + bootstrap of the mean change)
  sensitivity      MAE with and without the five hardest images
  bland_altman     bias, limits of agreement and proportional-bias slope
  drawing_style    how each model draws B and S (shape kinds, S/B area, conflict regions)
  retries          Inkling and Gemini tool calls: redraws, extra requests, first vs final ratio
  threshold_check  fixed T=114 vs automatic thresholds, on the model's own masks (no new LLM runs)
  resolution_check ratio counted on the 1536 px PNG vs on the full-resolution TIFF, same masks

Run with:
  python3 docs/analysis/analysis_extra.py [--skip-tiff]
"""

import argparse
import glob
import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from PIL import Image
from scipy import stats

ROOT = Path(__file__).resolve().parents[2]  # the code/ folder
sys.path.insert(0, str(ROOT / "image_processing"))
from process_sem import detect_bar_height  # noqa: E402

Image.MAX_IMAGE_PIXELS = None
SUMMARY = ROOT / "summary" / "results_summary.csv"
OUT_CSV = ROOT / "summary" / "extra_stats.csv"
FIG = ROOT / "summary" / "figures"
PNG = ROOT / "test_images" / "png"
PNG_AUG = ROOT / "test_images" / "png_augmented"
TIFF = ROOT / "image_processing" / "sem"
T = 114
HARD = ["008_02", "014_01", "014_03", "035_01_no_pt", "010_01"]
VALID = ("valid", "valid (warning)")
MODELS = {  # summary name -> short label, in report order
    "claude-opus-5-5": "Claude",
    "gpt-6.2-sol": "GPT",
    "Qwen4-35B-A3B-GGUF_UD-IQ4_XS": "Qwen",
    "Inkling-2-Mini-4bit": "Inkling",
}
SHOTS = ["zero-shot", "few-shot"]
RNG = np.random.default_rng(0)
N_BOOT = 10000

# reference palette (dataviz skill): text inks, categorical slots 1-3, sequential blue ramp
INK, INK2, GRID = "#191919", "#666666", "#e6e6e6"
C1, C2, C3 = "#257de0", "#f47230", "#00b894"
SHOT_COLOUR = {"zero-shot": C1, "few-shot": C2}
SEQ = ["#ffffff", "#cce3fd", "#9dc8f7", "#6aabf1", "#338ced", "#2370cd", "#1757ac", "#0e3d7e"]

plt.rcParams.update({
    "font.size": 10, "axes.edgecolor": INK2, "axes.labelcolor": INK, "xtick.color": INK2,
    "ytick.color": INK2, "text.color": INK, "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.8, "axes.axisbelow": True,
    "figure.dpi": 150, "savefig.bbox": "tight", "legend.frameon": False,
})

rows: list[dict] = []


def add(table, group, model, metric, value, lo=None, hi=None, n=None, note=""):
    rows.append({"table": table, "group": group, "model": model, "metric": metric,
                 "value": None if value is None else round(float(value), 4),
                 "ci_low": None if lo is None else round(float(lo), 4),
                 "ci_high": None if hi is None else round(float(hi), 4), "n": n, "note": note})


def boot_ci(x, fn, n=N_BOOT):
    x = np.asarray(x, float)
    idx = RNG.integers(0, len(x), (n, len(x)))
    b = fn(x[idx], axis=1)
    return np.percentile(b, [2.5, 97.5])


def load() -> pd.DataFrame:
    d = pd.read_csv(SUMMARY)
    d["valid"] = d.status.isin(VALID)
    d["m"] = d.model.map(MODELS)
    return d


def masks(row) -> tuple[np.ndarray, np.ndarray] | None:
    folder = ROOT / Path(row.result_path).parent
    if not (folder / "B.png").exists():
        return None
    b = np.asarray(Image.open(folder / "B.png")) > 0
    s = np.asarray(Image.open(folder / "S.png")) > 0
    return b, s


def grey(path: Path) -> np.ndarray:
    return np.asarray(Image.open(path).convert("L"))


def image_path(row, augmented: bool) -> Path:
    folder = Path(row.result_path).parent.parent.name
    return (PNG_AUG if augmented else PNG) / f"{folder}.png"


# --- 1. bootstrap, paired, sensitivity ------------------------------------------------

def accuracy_stats(d: pd.DataFrame):
    v = d[d.valid]
    for (variant, model), g in v.groupby(["variant", "model"]):
        e = g.ratio_diff.values
        lo, hi = boot_ci(np.abs(e), np.mean)
        add("bootstrap", variant, MODELS[model], "MAE_pp", np.abs(e).mean(), lo, hi, len(e))
        lo, hi = boot_ci(e, np.mean)
        add("bootstrap", variant, MODELS[model], "bias_pp", e.mean(), lo, hi, len(e))
    for image_set, (zv, fv) in {"original": ("zero-shot", "few-shot"),
                                "augmented": ("zero-shot-augmented", "few-shot-augmented")}.items():
        for model in MODELS:
            z = v[(v.variant == zv) & (v.model == model)].set_index("image").abs_ratio_diff
            f = v[(v.variant == fv) & (v.model == model)].set_index("image").abs_ratio_diff
            common = z.index.intersection(f.index)
            if len(common) < 5:
                continue
            delta = (f[common] - z[common]).values
            lo, hi = boot_ci(delta, np.mean)
            p = stats.wilcoxon(f[common], z[common]).pvalue
            add("paired", image_set, MODELS[model], "MAE_change_few_minus_zero_pp", delta.mean(), lo, hi,
                len(common), f"Wilcoxon signed-rank p={p:.3f}")
    o = v[v.procedure == "original"]
    for (variant, model), g in o.groupby(["variant", "model"]):
        keep = g[~g.image.isin(HARD)]
        add("sensitivity", variant, MODELS[model], "MAE_all_pp", g.abs_ratio_diff.mean(), n=len(g))
        add("sensitivity", variant, MODELS[model], "MAE_without_5_hard_pp", keep.abs_ratio_diff.mean(),
            n=len(keep), note="hard = " + ", ".join(HARD))


# --- 2. figures: confusion and Bland-Altman -------------------------------------------

def confusion(g: pd.DataFrame) -> np.ndarray:
    m = np.zeros((4, 4), int)
    for t, p in zip(g.true_label.astype(int), g.pred_label.astype(int)):
        m[t - 1, p - 1] += 1
    return m


def draw_cm(ax, m, title):
    vmax = max(m.max(), 1)
    cmap = matplotlib.colors.ListedColormap(SEQ)
    ax.imshow(m, cmap=cmap, vmin=0, vmax=vmax)
    for i in range(4):
        row_n = m[i].sum()
        for j in range(4):
            if m[i, j] == 0:
                continue
            dark = m[i, j] / vmax > 0.55
            pct = f"\n{100 * m[i, j] / row_n:.0f}%" if row_n else ""
            ax.text(j, i, f"{m[i, j]}{pct}", ha="center", va="center", fontsize=8,
                    color="#ffffff" if dark else INK)
    ax.set_xticks(range(4), [1, 2, 3, 4])
    ax.set_yticks(range(4), [1, 2, 3, 4])
    ax.set_xlabel("predicted label")
    ax.set_ylabel("true label")
    ax.set_title(title, fontsize=10)
    ax.grid(False)
    for i in range(4):  # diagonal outline = correct
        ax.add_patch(plt.Rectangle((i - 0.5, i - 0.5), 1, 1, fill=False, ec=INK, lw=1.2))


def confusion_figures(d: pd.DataFrame):
    v = d[d.valid]
    fig, axes = plt.subplots(2, 4, figsize=(13, 6.6))
    for r, shot in enumerate(SHOTS):
        for c, (model, label) in enumerate(MODELS.items()):
            g = v[(v.variant == shot) & (v.model == model)]
            draw_cm(axes[r, c], confusion(g), f"{label} - {shot} (n={len(g)})")
    fig.suptitle("Label confusion, original test set (rows: true label, cells: count and row %)", x=0.01, ha="left")
    fig.tight_layout()
    fig.savefig(FIG / "confusion_original.png")
    plt.close(fig)

    aug_models = {k: v_ for k, v_ in MODELS.items() if v_ in ("GPT", "Qwen")}
    fig, axes = plt.subplots(2, 2, figsize=(7, 6.6))
    for r, shot in enumerate(SHOTS):
        for c, (model, label) in enumerate(aug_models.items()):
            g = v[(v.variant == f"{shot}-augmented") & (v.model == model)]
            draw_cm(axes[r, c], confusion(g), f"{label} - {shot}-augmented (n={len(g)})")
    fig.suptitle("Label confusion, augmented copies", x=0.01, ha="left")
    fig.tight_layout()
    fig.savefig(FIG / "confusion_augmented.png")
    plt.close(fig)

    sources = v[v.variant.str.endswith("-augmented")].source_image.unique()
    fig, axes = plt.subplots(2, 4, figsize=(13, 6.6))
    for r, (model, label) in enumerate(aug_models.items()):
        for k, shot in enumerate(SHOTS):
            orig = v[(v.variant == shot) & (v.model == model) & v.image.isin(sources)]
            aug = v[(v.variant == f"{shot}-augmented") & (v.model == model)]
            draw_cm(axes[r, 2 * k], confusion(orig), f"{label} {shot}: 10 originals")
            draw_cm(axes[r, 2 * k + 1], confusion(aug), f"{label} {shot}: their 50 copies")
    fig.suptitle("Same surfaces, before and after augmentation", x=0.01, ha="left")
    fig.tight_layout()
    fig.savefig(FIG / "confusion_paired.png")
    plt.close(fig)


def bland_altman(d: pd.DataFrame):
    v = d[d.valid & (d.procedure == "original")]
    fig, axes = plt.subplots(1, 4, figsize=(15, 4.2), sharey=True)
    for ax, (model, label) in zip(axes, MODELS.items()):
        for shot in SHOTS:
            g = v[(v.variant == shot) & (v.model == model)]
            mean = (g.pred_ratio + g.true_ratio) / 2
            diff = g.pred_ratio - g.true_ratio
            bias, sd = diff.mean(), diff.std(ddof=1)
            slope, _, _, p_slope, _ = stats.linregress(mean, diff)
            add("bland_altman", shot, label, "bias_pp", bias, n=len(g))
            add("bland_altman", shot, label, "LoA_low_pp", bias - 1.96 * sd)
            add("bland_altman", shot, label, "LoA_high_pp", bias + 1.96 * sd)
            add("bland_altman", shot, label, "prop_bias_slope", slope, note=f"p={p_slope:.3f}")
            col = SHOT_COLOUR[shot]
            ax.scatter(mean, diff, s=28, color=col, edgecolor="white", linewidth=0.8, label=shot, zorder=3)
            ax.axhline(bias, color=col, lw=1.6)
            for lim in (bias - 1.96 * sd, bias + 1.96 * sd):
                ax.axhline(lim, color=col, lw=1, ls="--")
        ax.axhline(0, color=INK2, lw=0.8)
        ax.set_title(label)
        ax.set_xlabel("mean of predicted and true ratio (%)")
    axes[0].set_ylabel("predicted - true (pp)")
    axes[0].legend(loc="upper left")
    fig.suptitle("Bland-Altman, original test set (solid = bias, dashed = 95% limits of agreement)", x=0.01, ha="left")
    fig.tight_layout()
    fig.savefig(FIG / "bland_altman_original.png")
    plt.close(fig)

    # augmented copy vs its own original reading (same model, same shot)
    a = d[d.valid & d.variant.str.endswith("-augmented")].copy()
    a["shot"] = a.variant.str.replace("-augmented", "")
    base = d[d.valid & (d.procedure == "original")][["variant", "model", "image", "pred_ratio"]]
    base = base.rename(columns={"variant": "shot", "image": "source_image", "pred_ratio": "orig_pred"})
    a = a.merge(base, on=["shot", "model", "source_image"])
    groups = {"rotation / flip": (a.procedure.isin(["rot90", "rot180", "fliph"]), C1),
              "bright x1.2": (a.procedure == "bright", C2), "contrast x1.2": (a.procedure == "contrast", C3)}
    fig, axes = plt.subplots(2, 2, figsize=(10, 7.5), sharex=True, sharey=True)
    for r, label in enumerate(["GPT", "Qwen"]):
        for c, shot in enumerate(SHOTS):
            ax = axes[r, c]
            g = a[(a.m == label) & (a.shot == shot)]
            for name, (mask, col) in groups.items():
                h = g[mask.loc[g.index]]
                ax.scatter((h.pred_ratio + h.orig_pred) / 2, h.pred_ratio - h.orig_pred, s=28, color=col,
                           edgecolor="white", linewidth=0.8, label=name, zorder=3)
                if len(h) > 1:
                    sh = h.pred_ratio - h.orig_pred
                    add("bland_altman", f"{shot}-augmented", label, f"shift_mean_pp[{name}]", sh.mean(),
                        n=len(h), note=f"SD {sh.std(ddof=1):.2f}")
            ax.axhline(0, color=INK2, lw=0.8)
            ax.set_title(f"{label} - {shot}")
            if r == 1:
                ax.set_xlabel("mean of original and augmented reading (%)")
            if c == 0:
                ax.set_ylabel("augmented - original reading (pp)")
    axes[0, 0].legend(loc="lower left")
    fig.suptitle("Agreement between a reading of the original and of its augmented copy", x=0.01, ha="left")
    fig.tight_layout()
    fig.savefig(FIG / "bland_altman_augmented.png")
    plt.close(fig)


# --- 3. drawing style and retries -----------------------------------------------------

def last_call(result_path: str) -> tuple[dict | None, dict]:
    j = json.load(open(ROOT / result_path))
    calls = j.get("analysis_calls") or []
    return (calls[-1] if calls else None), j


def drawing_style(d: pd.DataFrame):
    v = d[d.valid & (d.procedure == "original")]
    recs = []
    for _, r in v.iterrows():
        call, _ = last_call(r.result_path)
        if call is None:
            continue
        a, res = call["args"], call["result"]
        recs.append({"shot": r.variant, "m": r.m, "b_kind": a["bonded_boundary"]["kind"],
                     "n_s": len(a["search_area"]), "has_conflict": bool(a.get("conflict_regions")),
                     "s_over_b": res["search_pixels"] / res["visible_pixels"],
                     "s_is_b": res["search_pixels"] / res["visible_pixels"] > 0.97,
                     "missing": res["missing_pixels"] > 0})
    s = pd.DataFrame(recs)
    for (shot, m), g in s.groupby(["shot", "m"]):
        n = len(g)
        add("drawing_style", shot, m, "S_area_as_%_of_B_median", 100 * g.s_over_b.median(), n=n)
        add("drawing_style", shot, m, "runs_with_S_~=_B_%", 100 * g.s_is_b.mean(), n=n, note="S covers >97% of B")
        add("drawing_style", shot, m, "runs_with_conflict_regions_%", 100 * g.has_conflict.mean(), n=n)
        add("drawing_style", shot, m, "B_polygon_%", 100 * (g.b_kind == "polygon").mean(), n=n)
        add("drawing_style", shot, m, "B_circle_or_ellipse_%", 100 * g.b_kind.isin(["circle", "ellipse"]).mean(), n=n)
        add("drawing_style", shot, m, "mean_S_shapes", g.n_s.mean(), n=n)
        add("drawing_style", shot, m, "runs_with_missing_area_%", 100 * g.missing.mean(), n=n)


def retries(d: pd.DataFrame):
    targets = [(r.variant, "Inkling", r.result_path, r.error if isinstance(r.error, str) else "")
               for _, r in d[(d.m == "Inkling") & (d.procedure == "original")].iterrows()]
    for img_dir in sorted(glob.glob(str(ROOT / "results/zero-shot/*/gemini-4-neon"))):
        newest = sorted(glob.glob(f"{img_dir}/result_*.json"))[-1]
        targets.append(("zero-shot", "Gemini", str(Path(newest).relative_to(ROOT)), ""))
    recs = []
    for shot, m, path, err in targets:
        j = json.load(open(ROOT / path))
        calls = j.get("analysis_calls") or []
        ratios = [c["result"]["cohesive_area_ratio_percent"] for c in calls]
        s_eq_b = [c["result"]["search_pixels"] / c["result"]["visible_pixels"] > 0.97 for c in calls]
        recs.append({"shot": shot, "m": m, "image": Path(path).parent.parent.name,
                     "requests": j["requests"], "tool_calls": len(calls),
                     "redraws": max(len(calls) - 1, 0),
                     "other_requests": j["requests"] - len(calls) - 1,
                     "first_ratio": ratios[0] if ratios else np.nan,
                     "final_ratio": ratios[-1] if ratios else np.nan,
                     "first_call_S_eq_B": s_eq_b[0] if s_eq_b else None,
                     "failed": bool(j.get("error")), "error": str(j.get("error") or "")[:80],
                     "output_tokens": j["output_tokens"], "elapsed_s": j["elapsed_s"]})
    s = pd.DataFrame(recs)
    s.to_csv(ROOT / "summary" / "retries_detail.csv", index=False)
    for (shot, m), g in s.groupby(["shot", "m"]):
        ok = g[~g.failed]
        n = len(g)
        add("retries", shot, m, "runs", n)
        add("retries", shot, m, "failed_runs", g.failed.sum(), n=n, note="; ".join(sorted(set(g.error[g.failed]))))
        add("retries", shot, m, "mean_successful_tool_calls", g.tool_calls.mean(), n=n)
        add("retries", shot, m, "mean_redraws_after_first_call", g.redraws.mean(), n=n,
            note="each logged call is a complete, accepted drawing")
        add("retries", shot, m, "mean_other_requests", g.other_requests.mean(), n=n,
            note="requests beyond tool calls + final answer: rejected tool calls or output retries")
        add("retries", shot, m, "runs_first_call_S_eq_B_%", 100 * ok.first_call_S_eq_B.mean(), n=len(ok))
        add("retries", shot, m, "mean_abs_change_first_to_final_pp", (ok.final_ratio - ok.first_ratio).abs().mean(),
            n=len(ok))
        add("retries", shot, m, "mean_output_tokens", g.output_tokens.mean(), n=n)
        add("retries", shot, m, "mean_elapsed_s", g.elapsed_s.mean(), n=n)


# --- 4. threshold check ---------------------------------------------------------------

def otsu(values: np.ndarray) -> int:
    hist = np.bincount(values.ravel(), minlength=256).astype(float)
    p = hist / hist.sum()
    omega, mu = np.cumsum(p), np.cumsum(p * np.arange(256))
    with np.errstate(divide="ignore", invalid="ignore"):
        sb = (mu[-1] * omega - mu) ** 2 / (omega * (1 - omega))
    return int(np.nanargmax(sb))


def ratio_methods(g: np.ndarray, b: np.ndarray, s: np.ndarray, p90_ref: float) -> dict:
    nb = b.sum()
    out = {"fixed_114": (s & (g <= T)).sum() / nb * 100}
    tb, ts = otsu(g[b]), otsu(g[s])
    out["otsu_in_B"] = (s & (g <= tb)).sum() / nb * 100
    out["otsu_in_S"] = (s & (g <= ts)).sum() / nb * 100
    p90 = np.percentile(g[b], 90)  # zirconia (bright-class) peak inside B
    gn = g.astype(float) * (p90_ref / p90)
    out["zirconia_peak_norm_114"] = (s & (gn <= T)).sum() / nb * 100
    out["_T_otsu_B"], out["_T_otsu_S"], out["_T_norm"] = tb, ts, T * p90 / p90_ref
    return out


def threshold_check(d: pd.DataFrame):
    o = d[d.valid & (d.procedure == "original")]
    imgs = {}
    for img in o.image.unique():
        r = o[o.image == img].iloc[0]
        imgs[img] = grey(image_path(r, False))
    # reference zirconia peak: median over images of the 90th percentile inside B (each image's first valid run)
    p90s = []
    for img, g in imgs.items():
        mk = masks(o[o.image == img].iloc[0])
        p90s.append(np.percentile(g[mk[0]], 90))
    p90_ref = float(np.median(p90s))
    add("threshold_check", "setup", "-", "zirconia_peak_reference_grey", p90_ref,
        note="median over test images of the 90th percentile grey inside B")

    recs = []
    for _, r in o.iterrows():
        mk = masks(r)
        if mk is None:
            continue
        res = ratio_methods(imgs[r.image], *mk, p90_ref)
        res.update({"shot": r.variant, "m": r.m, "image": r.image, "true": r.true_ratio, "pred": r.pred_ratio})
        recs.append(res)
    acc = pd.DataFrame(recs)
    add("threshold_check", "sanity", "-", "max_abs(fixed_114 - reported ratio)_pp", (acc.fixed_114 - acc.pred).abs().max(),
        note="recomputing T=114 on the saved masks reproduces the tool's ratio")
    methods = ["fixed_114", "otsu_in_B", "otsu_in_S", "zirconia_peak_norm_114"]
    for meth in methods:
        for (shot, m), g in acc.groupby(["shot", "m"]):
            add("threshold_check", f"accuracy {shot}", m, f"MAE_pp[{meth}]", (g[meth] - g.true).abs().mean(), n=len(g))
        add("threshold_check", "accuracy all", "all", f"MAE_pp[{meth}]", (acc[meth] - acc.true).abs().mean(), n=len(acc))
    for key in ["_T_otsu_B", "_T_otsu_S", "_T_norm"]:
        add("threshold_check", "chosen T", "all", f"median{key}", acc[key].median(), acc[key].quantile(0.1),
            acc[key].quantile(0.9), len(acc), note="ci columns = 10th/90th percentile")

    # invariance: the augmented run's own masks on the original and on the bright / contrast copy
    a = d[d.valid & d.procedure.isin(["bright", "contrast"])]
    inv = []
    for _, r in a.iterrows():
        mk = masks(r)
        if mk is None:
            continue
        g_aug = grey(image_path(r, True))
        g_org = imgs.get(r.source_image)
        if g_org is None:
            g_org = grey(PNG / f"{r.source_image}.png")
        ra, ro = ratio_methods(g_aug, *mk, p90_ref), ratio_methods(g_org, *mk, p90_ref)
        for meth in methods:
            inv.append({"proc": r.procedure, "m": r.m, "shot": r.shot, "method": meth, "shift": ra[meth] - ro[meth]})
    inv = pd.DataFrame(inv)
    for (proc, meth), g in inv.groupby(["proc", "method"]):
        add("threshold_check", f"invariance {proc}", "GPT+Qwen", f"mean_shift_pp[{meth}]", g["shift"].mean(), n=len(g),
            note=f"mean |shift| {g['shift'].abs().mean():.2f}; same masks on original vs copy")

    # figure: accuracy (left) and brightness invariance (right) per method
    labels = {"fixed_114": "fixed T = 114 (current)", "otsu_in_B": "Otsu inside B", "otsu_in_S": "Otsu inside S",
              "zirconia_peak_norm_114": "normalise zirconia peak, T = 114"}
    fig, axes = plt.subplots(1, 2, figsize=(12, 3.8), sharey=True)
    y = np.arange(len(methods))[::-1]
    for i, (shot, col) in enumerate(SHOT_COLOUR.items()):
        vals = [(acc[acc.shot == shot][mt] - acc[acc.shot == shot].true).abs().mean() for mt in methods]
        axes[0].scatter(vals, y + (0.12 if i == 0 else -0.12), s=60, color=col, edgecolor="white", label=shot, zorder=3)
    axes[0].set_yticks(y, [labels[mt] for mt in methods])
    axes[0].set_xlabel("MAE vs truth on the original set (pp), all models' masks")
    axes[0].legend(loc="upper right")
    for i, (proc, col) in enumerate({"bright": C2, "contrast": C3}.items()):
        vals = [inv[(inv.proc == proc) & (inv.method == mt)]["shift"].mean() for mt in methods]
        axes[1].scatter(vals, y + (0.12 if i == 0 else -0.12), s=60, color=col, edgecolor="white", label=f"{proc} x1.2", zorder=3)
    axes[1].axvline(0, color=INK2, lw=0.8)
    axes[1].set_xlabel("mean shift, copy - original, same masks (pp)")
    axes[1].legend(loc="upper center")
    fig.suptitle("Fixed vs automatic thresholds, recomputed on the models' saved masks (no new LLM runs)", x=0.01, ha="left")
    fig.tight_layout()
    fig.savefig(FIG / "threshold_check.png")
    plt.close(fig)
    acc.to_csv(ROOT / "summary" / "threshold_check_detail.csv", index=False)


# --- 5. resolution check (TIFF vs PNG) --------------------------------------------------

def tiff_crop(stem: str) -> tuple[np.ndarray, float]:
    """The square crop of the TIFF that became the PNG, and how well re-making the PNG matches the stored one."""
    path = next(TIFF.glob(f"{stem.replace('_no_pt', '_no pt')}.tif*"))
    with Image.open(path) as im:
        im.load()
        bar = detect_bar_height(im)
        w, h = im.size
        im = im.crop((0, 0, w, h - bar))
        w, h = im.size
        s = min(w, h)
        left, top = (w - s) // 2, (h - s) // 2
        sq = im.crop((left, top, left + s, top + s)).convert("L")
    remade = np.asarray(sq.resize((1536, 1536), Image.LANCZOS), dtype=float)
    stored = grey(PNG / f"{stem.replace('_no_pt', '_no pt')}.png").astype(float)
    return np.asarray(sq), float(np.abs(remade - stored).mean())


def resolution_check(d: pd.DataFrame):
    o = d[d.valid & (d.procedure == "original")]
    recs = []
    for img in sorted(o.image.unique()):
        big, mad = tiff_crop(img)
        s = big.shape[0]
        dark_big = big <= T
        g_png = None
        for _, r in o[o.image == img].iterrows():
            mk = masks(r)
            if mk is None:
                continue
            b, sm = mk
            if g_png is None:
                g_png = grey(image_path(r, False))
            png_ratio = (sm & (g_png <= T)).sum() / b.sum() * 100
            bu = np.asarray(Image.fromarray(b).resize((s, s), Image.NEAREST))
            su = np.asarray(Image.fromarray(sm).resize((s, s), Image.NEAREST))
            tiff_ratio = (su & dark_big).sum() / bu.sum() * 100
            recs.append({"image": img, "shot": r.variant, "m": r.m, "true": r.true_ratio, "png": png_ratio,
                         "tiff": tiff_ratio, "remake_mad": mad})
        print(f"  resolution {img}: PNG remake mean |diff| {mad:.2f} grey levels", flush=True)
    rc = pd.DataFrame(recs)
    rc.to_csv(ROOT / "summary" / "resolution_check_detail.csv", index=False)
    rc["diff"] = rc.tiff - rc.png
    add("resolution_check", "setup", "-", "max_PNG_remake_mean_abs_diff_grey", rc.remake_mad.max(),
        note="re-making each PNG from its TIFF reproduces the stored PNG")
    lo, hi = boot_ci(rc["diff"].values, np.mean)
    add("resolution_check", "all", "all", "mean_TIFF_minus_PNG_pp", rc["diff"].mean(), lo, hi, len(rc))
    add("resolution_check", "all", "all", "median_TIFF_minus_PNG_pp", rc["diff"].median(), n=len(rc))
    add("resolution_check", "all", "all", "share_TIFF_higher_%", 100 * (rc["diff"] > 0).mean(), n=len(rc))
    for (shot, m), g in rc.groupby(["shot", "m"]):
        add("resolution_check", shot, m, "MAE_vs_truth_PNG_pp", (g.png - g.true).abs().mean(), n=len(g))
        add("resolution_check", shot, m, "MAE_vs_truth_TIFF_pp", (g.tiff - g.true).abs().mean(), n=len(g))
        add("resolution_check", shot, m, "bias_vs_truth_PNG_pp", (g.png - g.true).mean(), n=len(g))
        add("resolution_check", shot, m, "bias_vs_truth_TIFF_pp", (g.tiff - g.true).mean(), n=len(g))
    lab1 = rc[rc.true < 25]
    add("resolution_check", "true label 1", "all", "mean_TIFF_minus_PNG_pp", lab1["diff"].mean(), n=len(lab1))

    fig, axes = plt.subplots(1, 2, figsize=(11, 4.4))
    ax = axes[0]
    ax.scatter(rc.png, rc.tiff, s=22, color=C1, edgecolor="white", linewidth=0.6, zorder=3)
    lim = max(rc.png.max(), rc.tiff.max()) * 1.05
    ax.plot([0, lim], [0, lim], color=INK2, lw=0.8)
    ax.set_xlabel("ratio counted on the 1536 px PNG (%)")
    ax.set_ylabel("same masks, counted on the TIFF (%)")
    ax.set_title("Each dot = one model run")
    ax = axes[1]
    ax.hist(rc["diff"], bins=30, color=C1, edgecolor="white")
    ax.axvline(0, color=INK2, lw=0.8)
    ax.axvline(rc["diff"].mean(), color=INK, lw=1.4)
    ax.set_xlabel("TIFF - PNG (pp)")
    ax.set_ylabel("runs")
    ax.set_title(f"mean {rc['diff'].mean():+.2f} pp (line)")
    fig.suptitle("Does downscaling the TIFF to 1536 px change the count?", x=0.01, ha="left")
    fig.tight_layout()
    fig.savefig(FIG / "resolution_check.png")
    plt.close(fig)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--skip-tiff", action="store_true", help="skip the slow TIFF resolution check (keeps its rows from an earlier full run)")
    args = p.parse_args()
    FIG.mkdir(parents=True, exist_ok=True)
    d = load()
    steps = [("accuracy", accuracy_stats), ("confusion", confusion_figures), ("bland-altman", bland_altman),
             ("drawing style", drawing_style), ("retries", retries), ("threshold check", threshold_check)]
    if not args.skip_tiff:
        steps.append(("resolution check", resolution_check))
    for name, fn in steps:
        print(f"{name} ...", flush=True)
        fn(d)
    out = pd.DataFrame(rows)
    if args.skip_tiff and OUT_CSV.exists():  # keep the slow TIFF results from an earlier full run
        old = pd.read_csv(OUT_CSV)
        out = pd.concat([out, old[old.table == "resolution_check"]], ignore_index=True)
    out.to_csv(OUT_CSV, index=False)
    print(f"Wrote {len(rows)} rows to {OUT_CSV} and figures to {FIG}/")


if __name__ == "__main__":
    main()
