"""Summarize, validate and compare zero-shot / few-shot results against truth.csv.

Reads the newest result_*.json in results/<variant>/<image>/<model>/ and writes
  summary/results_summary.xlsx   (one table per sheet, see the Notes sheet)
  summary/results_summary.csv    (the Per-image sheet)

Augmented variants (folder name ends in "-augmented") hold images named
<image>_augmented_<procedure>; each is scored against the truth of <image>.

Run with:
  python3 summarize_results.py [--variants zero-shot few-shot zero-shot-augmented few-shot-augmented]
                               [--exclude gemini] [--aug-models gpt qwen]
"""

import argparse
import json
import math
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).parent
RESULTS = ROOT / "results"
OUT_DIR = ROOT / "summary"
EXAMPLES = {"007_01", "012_01", "014_02"}  # few-shot examples, left out of both versions
MASKS = ("overlay.png", "B.png", "S.png", "C.png")
RATIO_TOL = 0.01  # pp: reported vs tool ratio; larger means the model changed the number
MAX_CALLS, MAX_REQUESTS = 3, 5  # above this: "many retries" (warning only)
AUG_TAG, AUG_SUFFIX = "_augmented_", "-augmented"
PROCEDURES = ("original", "rot90", "rot180", "rot270", "fliph", "flipv", "bright", "contrast")  # display order
DEFAULT_VARIANTS = ["zero-shot", "few-shot", "zero-shot-augmented", "few-shot-augmented"]
DEFAULT_AUG_MODELS = ["gpt", "qwen"]  # augmented versions: only models whose folder name contains one of these

CHECKS = {  # column -> short reason shown when the check fails
    "chk_tool_used": "no tool call",
    "chk_ratio_matches_tool": "ratio differs from tool",
    "chk_pixels_match_tool": "pixel counts differ from tool",
    "chk_label_consistent": "label does not match ratio",
    "chk_name_matches": "sample/cylinder does not match image",
    "chk_files_present": "overlay/mask files missing",
}
WARNINGS = {
    "warn_many_retries": "many tool calls / requests",
}


def ratio_label(ratio):
    """Same as analysis_tool.ratio_label: 1 <25, 2 25-50, 3 50-75, 4 >=75."""
    if ratio is None:
        return None
    return 1 if ratio < 25 else 2 if ratio < 50 else 3 if ratio < 75 else 4


def norm(name: str) -> str:
    # truth.csv writes "035_01_no_pt", the PNGs / result folders "035_01_no pt"
    return name.replace(" ", "_")


def split_aug(image: str) -> tuple[str, str]:
    """'008_01_augmented_rot90' -> ('008_01', 'rot90'); '008_01' -> ('008_01', 'original')."""
    if AUG_TAG in image:
        src, proc = image.split(AUG_TAG, 1)
        return src, proc
    return image, "original"


def proc_order(proc: str) -> int:
    return PROCEDURES.index(proc) if proc in PROCEDURES else len(PROCEDURES)


def base_variant(variant: str) -> str:
    """'zero-shot-augmented' -> 'zero-shot' (the shot setting, shared by original and augmented images)."""
    return variant[: -len(AUG_SUFFIX)] if variant.endswith(AUG_SUFFIX) else variant


def short_model(folder: str) -> str:
    for prefix in ("mlx-community_", "unsloth_"):
        if folder.startswith(prefix):
            return folder[len(prefix):]
    return folder


def load_truth() -> pd.DataFrame:
    t = pd.read_csv(ROOT / "truth.csv", encoding="utf-8-sig")
    t["image"] = t["image_file"].str.rsplit(".", n=1).str[0].map(norm)
    t = t[~t["image"].isin(EXAMPLES)]
    return t[["image", "cohesive_ratio", "label"]].rename(
        columns={"cohesive_ratio": "true_ratio", "label": "true_label"}
    ).reset_index(drop=True)


def read_one(model_dir: Path, image: str) -> dict:
    """One row for one image/model folder, with checks 1-7."""
    row = {"status": "not run"}
    files = sorted(model_dir.glob("result_*.json"))
    if not files:
        return row
    d = json.loads(files[-1].read_text(encoding="utf-8"))
    res = d.get("result")
    calls = d.get("analysis_calls") or []
    row.update({
        "input_tokens": d.get("input_tokens"),
        "output_tokens": d.get("output_tokens"),
        "requests": d.get("requests"),
        "tool_calls": len(calls),
        "elapsed_s": d.get("elapsed_s"),
        "error": d.get("error"),
        "result_path": str(files[-1].relative_to(ROOT)),
    })
    tot = [row["input_tokens"], row["output_tokens"]]
    row["total_tokens"] = sum(tot) if None not in tot else None
    if d.get("error") or not res or res.get("cohesive_area_ratio_percent") is None:
        row["status"] = "failed"
        return row

    ratio = res["cohesive_area_ratio_percent"]
    row["status"] = "produced"  # set to valid / valid (warning) / invalid in build_rows
    row.update({
        "pred_ratio": ratio,
        "pred_label": res.get("label"),
        "calculation_method": res.get("calculation_method"),
        "circle_pixels": res.get("circle_pixels"),
        "visible_pixels": res.get("visible_pixels"),
        "dark_pixels": res.get("dark_pixels"),
    })
    tool = calls[-1]["result"] if calls else {}
    tool_ratio = tool.get("cohesive_area_ratio_percent")
    row["tool_ratio"] = tool_ratio
    row["chk_tool_used"] = bool(calls)
    row["chk_ratio_matches_tool"] = tool_ratio is not None and abs(ratio - tool_ratio) <= RATIO_TOL
    row["chk_pixels_match_tool"] = bool(calls) and all(
        res.get(k) == tool.get(k) for k in ("circle_pixels", "visible_pixels", "dark_pixels")
    )
    row["chk_label_consistent"] = res.get("label") == ratio_label(ratio)
    sample, cyl = str(res.get("sample", "")), str(res.get("cylinder", ""))
    row["chk_name_matches"] = image.startswith(f"{sample.zfill(3)}_{cyl.zfill(2)}")
    row["chk_files_present"] = all((model_dir / m).exists() for m in MASKS)
    row["warn_many_retries"] = len(calls) > MAX_CALLS or (d.get("requests") or 0) > MAX_REQUESTS
    return row


def build_rows(truth: pd.DataFrame, variants: list[str], exclude: list[str],
               aug_models: list[str] | None = None) -> pd.DataFrame:
    rows = []
    tr = truth.set_index("image")
    for v in variants:
        vdir = RESULTS / v
        folders = {}  # (image, model) -> folder
        for p in vdir.glob("*/*/"):
            if not p.is_dir() or any(x.lower() in p.name.lower() for x in exclude):
                continue
            if v.endswith(AUG_SUFFIX) and aug_models and not any(x.lower() in p.name.lower() for x in aug_models):
                continue
            folders[(norm(p.parent.name), p.name)] = p
        models = sorted({m for _, m in folders})
        if v.endswith(AUG_SUFFIX):
            # expected images = every augmented image any model ran whose source image is in the test set
            images = sorted({img for img, _ in folders if AUG_TAG in img and split_aug(img)[0] in tr.index},
                            key=lambda i: (split_aug(i)[0], proc_order(split_aug(i)[1])))
        else:
            images = list(truth["image"])
        for m in models:
            for img in images:
                src, proc = split_aug(img)
                p = folders.get((img, m))
                r = read_one(p, img) if p else {"status": "not run"}
                rows.append({"variant": v, "shot": base_variant(v), "model": short_model(m), "image": img,
                             "source_image": src, "procedure": proc,
                             "true_ratio": tr.at[src, "true_ratio"], "true_label": tr.at[src, "true_label"], **r})
    df = pd.DataFrame(rows)

    # Overall status and reasons
    produced = ~df["status"].isin(["not run", "failed"])
    reasons = []
    for i, r in df.iterrows():
        if not produced[i]:
            reasons.append(r.get("error") or "" if r["status"] == "failed" else "")
            continue
        bad = [why for c, why in CHECKS.items() if r[c] is False]
        warn = [why for c, why in WARNINGS.items() if r[c] is True]
        df.at[i, "status"] = "invalid" if bad else "valid (warning)" if warn else "valid"
        reasons.append("; ".join(bad + warn))
    df["flags"] = reasons

    # Comparison with truth
    df["ratio_diff"] = df["pred_ratio"] - df["true_ratio"]
    df["abs_ratio_diff"] = df["ratio_diff"].abs()
    df["label_diff"] = df["pred_label"] - df["true_label"]
    df["label_match"] = df["label_diff"].map(lambda x: None if pd.isna(x) else x == 0)

    cols = ["variant", "shot", "model", "image", "source_image", "procedure", "status", "flags",
            "true_ratio", "pred_ratio", "ratio_diff", "abs_ratio_diff",
            "true_label", "pred_label", "label_diff", "label_match",
            "input_tokens", "output_tokens", "total_tokens", "requests", "tool_calls", "elapsed_s",
            "calculation_method", "circle_pixels", "visible_pixels", "dark_pixels", "tool_ratio",
            *CHECKS, *WARNINGS, "error", "result_path"]
    return df.reindex(columns=cols)


def is_valid(df):
    return df["status"].isin(["valid", "valid (warning)"])


def model_summary(df: pd.DataFrame, by=("variant", "model")) -> pd.DataFrame:
    """One row per group (default: model x version). Each df row is one image, so len(g) = images in the group."""
    out = []
    for key, g in df.groupby(list(by), sort=False):
        ok = g[is_valid(g)]
        d, k = ok["ratio_diff"], ok["label_diff"]
        ran = g[g["status"] != "not run"]
        n = len(ok)
        n_test = len(g)
        out.append({
            **dict(zip(by, key)), "test_images": n_test, "run": len(ran),
            "valid": int((g["status"] == "valid").sum()),
            "valid_warning": int((g["status"] == "valid (warning)").sum()),
            "invalid": int((g["status"] == "invalid").sum()),
            "failed": int((g["status"] == "failed").sum()),
            "not_run": int((g["status"] == "not run").sum()),
            "coverage_%": 100 * n / n_test,
            "MAE_pp": d.abs().mean(),
            "median_AE_pp": d.abs().median(),
            "RMSE_pp": math.sqrt((d ** 2).mean()) if n else None,
            "bias_pp": d.mean(),
            "pearson_r": round(ok["pred_ratio"].corr(ok["true_ratio"]), 3)
                         if n > 2 and ok["true_ratio"].nunique() > 1 and ok["pred_ratio"].nunique() > 1 else None,
            "within_5pp_%": 100 * (d.abs() <= 5).mean() if n else None,
            "within_10pp_%": 100 * (d.abs() <= 10).mean() if n else None,
            "label_acc_%": 100 * (k == 0).mean() if n else None,
            "label_over_%": 100 * (k > 0).mean() if n else None,
            "label_under_%": 100 * (k < 0).mean() if n else None,
            "mean_input_tokens": ran["input_tokens"].mean(),
            "mean_output_tokens": ran["output_tokens"].mean(),
            "mean_total_tokens": ran["total_tokens"].mean(),
            "total_input_tokens": ran["input_tokens"].sum(),
            "total_output_tokens": ran["output_tokens"].sum(),
            "total_tokens": ran["total_tokens"].sum(),
            "mean_requests": ran["requests"].mean(),
            "mean_tool_calls": ran["tool_calls"].mean(),
            "mean_time_s": ran["elapsed_s"].mean(),
        })
    return pd.DataFrame(out)


def zero_vs_few(df: pd.DataFrame, a: str, b: str) -> pd.DataFrame:
    ok = df[is_valid(df)]
    out = []
    # column labels use the shot name, so the original and augmented comparisons stack in one table
    la, lb = (base_variant(a), base_variant(b)) if base_variant(a) != base_variant(b) else (a, b)
    image_set = "augmented" if a.endswith(AUG_SUFFIX) and b.endswith(AUG_SUFFIX) else "original"
    for m, g in ok.groupby("model"):
        ga, gb = g[g["variant"] == a], g[g["variant"] == b]
        common = set(ga["image"]) & set(gb["image"])
        if not common:
            continue
        ga, gb = ga[ga["image"].isin(common)], gb[gb["image"].isin(common)]
        row = {"image_set": image_set, "model": m, "common_valid_images": len(common)}
        for name, x in ((la, ga), (lb, gb)):
            row[f"MAE_pp ({name})"] = x["abs_ratio_diff"].mean()
            row[f"bias_pp ({name})"] = x["ratio_diff"].mean()
            row[f"label_acc_% ({name})"] = 100 * (x["label_diff"] == 0).mean()
        row[f"MAE change ({lb} - {la})"] = row[f"MAE_pp ({lb})"] - row[f"MAE_pp ({la})"]
        row[f"label_acc change ({lb} - {la})"] = row[f"label_acc_% ({lb})"] - row[f"label_acc_% ({la})"]
        out.append(row)
    return pd.DataFrame(out)


def wide(df: pd.DataFrame, truth: pd.DataFrame, value: str, truth_col: str, variants) -> pd.DataFrame:
    """Rows = source image x procedure (original first); truth, then one column per shot | model
    (valid or not, see Per-image). An image's augmented copies sit right under it in the same column."""
    w = df.groupby(["source_image", "procedure", "shot", "model"], sort=False)[value].first()
    w = w.unstack(["shot", "model"])
    shots = list(dict.fromkeys(base_variant(v) for v in variants))
    w = w[sorted(w.columns, key=lambda c: (shots.index(c[0]), c[1]))]
    w.columns = [f"{s} | {m}" for s, m in w.columns]
    w = w.reset_index()
    w = w.sort_values(["source_image", "procedure"], key=lambda c: c.map(proc_order) if c.name == "procedure" else c)
    t = truth[["image", truth_col]].rename(columns={"image": "source_image", truth_col: "truth"})
    w = w.merge(t, on="source_image", how="left")
    return w[["source_image", "procedure", "truth", *[c for c in w.columns if " | " in c]]]


def orig_vs_aug(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Each augmented result paired with the same model's result on the original image, same shot setting.
    Only pairs where both are valid. Returns (summary per shot x model x procedure, per-pair detail)."""
    ok = df[is_valid(df)]
    keys = ["shot", "model", "source_image"]
    orig = ok[ok["procedure"] == "original"][keys + ["pred_ratio", "pred_label", "ratio_diff", "label_diff"]]
    aug = ok[ok["procedure"] != "original"]
    m = aug.merge(orig, on=keys, suffixes=("", "_orig"))
    if m.empty:
        return pd.DataFrame(), pd.DataFrame()
    m["shift_pp"] = m["pred_ratio"] - m["pred_ratio_orig"]
    m["_o"] = m["procedure"].map(proc_order)
    shot_rank = {s: i for i, s in enumerate(dict.fromkeys(df["shot"]))}
    m["_s"] = m["shot"].map(shot_rank)
    m = m.sort_values(["_s", "model", "_o", "source_image"], kind="stable")

    def stats(x):
        d_o, d_a = x["ratio_diff_orig"], x["ratio_diff"]
        acc_o, acc_a = 100 * (x["label_diff_orig"] == 0).mean(), 100 * (x["label_diff"] == 0).mean()
        return {
            "n_pairs": len(x), "source_images": x["source_image"].nunique(),
            "MAE_pp (original)": d_o.abs().mean(), "MAE_pp (augmented)": d_a.abs().mean(),
            "MAE change (aug - orig)": d_a.abs().mean() - d_o.abs().mean(),
            "bias_pp (original)": d_o.mean(), "bias_pp (augmented)": d_a.mean(),
            "label_acc_% (original)": acc_o, "label_acc_% (augmented)": acc_a,
            "label_acc change (aug - orig)": acc_a - acc_o,
            "mean_shift_pp": x["shift_pp"].mean(),
            "mean_abs_shift_pp": x["shift_pp"].abs().mean(),
            "max_abs_shift_pp": x["shift_pp"].abs().max(),
            "same_label_%": 100 * (x["pred_label"] == x["pred_label_orig"]).mean(),
        }

    out = []
    for (s, mdl), g in m.groupby(["shot", "model"], sort=False):
        for proc, x in g.groupby("procedure", sort=False):
            out.append({"shot": s, "model": mdl, "procedure": proc, **stats(x)})
        out.append({"shot": s, "model": mdl, "procedure": "all", **stats(g)})

    detail = m.rename(columns={"pred_ratio_orig": "pred_ratio (original)", "pred_ratio": "pred_ratio (augmented)",
                               "pred_label_orig": "pred_label (original)", "pred_label": "pred_label (augmented)"})
    detail = detail.sort_values(["_s", "model", "source_image", "_o"], kind="stable")[
        ["shot", "model", "source_image", "procedure", "true_ratio",
         "pred_ratio (original)", "pred_ratio (augmented)", "shift_pp",
         "true_label", "pred_label (original)", "pred_label (augmented)"]]
    return pd.DataFrame(out), detail


def confusion(df: pd.DataFrame) -> pd.DataFrame:
    ok = df[is_valid(df)]
    out = []
    for (v, m), g in ok.groupby(["variant", "model"], sort=False):
        for tl in (1, 2, 3, 4):
            gt = g[g["true_label"] == tl]
            out.append({"variant": v, "model": m, "true_label": tl,
                        **{f"pred_{pl}": int((gt["pred_label"] == pl).sum()) for pl in (1, 2, 3, 4)},
                        "n": len(gt)})
    return pd.DataFrame(out)


def validity_counts(df: pd.DataFrame) -> pd.DataFrame:
    out = []
    for (v, m), g in df.groupby(["variant", "model"], sort=False):
        row = {"variant": v, "model": m}
        for s in ("valid", "valid (warning)", "invalid", "failed", "not run"):
            row[s] = int((g["status"] == s).sum())
        for c, why in {**CHECKS, **WARNINGS}.items():
            fail = (g[c] == False) if c.startswith("chk") else (g[c] == True)  # noqa: E712
            row[why] = int(fail.sum())
        out.append(row)
    return pd.DataFrame(out)


NOTES = [
    ("Test set", "37 images from truth.csv. The few-shot examples 007_01, 012_01, 014_02 are left out. Truth = cohesive_ratio and label."),
    ("Augmented set", "Versions ending in -augmented use copies of some test images, named <image>_augmented_<procedure>. "
                      "Each copy has the truth of its source image. The images listed for an augmented version are every "
                      "copy any model ran, so a model that ran only some of them shows the rest as not run. "
                      "Only GPT and Qwen are included for augmented versions (--aug-models)."),
    ("procedure", "original = the unchanged image; rot90 / rot180 / rot270 = rotation, fliph / flipv = horizontal / vertical "
                  "flip, bright = brightness x1.2, contrast = contrast x1.2."),
    ("shot / source_image", "shot = the version without -augmented (zero-shot or few-shot). source_image = the image a copy was made from."),
    ("Result used", "Newest result_*.json in results/<version>/<image>/<model>/. Gemini is excluded."),
    ("pp", "Percentage points of the cohesive-failure area ratio (%)."),
    ("ratio_diff (d)", "pred_ratio - true_ratio. + = model reads too high."),
    ("label_diff (k)", "pred_label - true_label. Label: 1 = <25%, 2 = 25-50%, 3 = 50-75%, 4 = >=75%."),
    ("MAE", "Mean absolute error = mean |d|: average miss, either direction."),
    ("median AE", "Median |d|: typical miss, not pulled up by a few very wrong images."),
    ("RMSE", "Root mean square error = sqrt(mean d^2): like MAE but large misses count more."),
    ("bias", "Mean d: + = too high on average, - = too low."),
    ("pearson_r", "Correlation of pred_ratio with true_ratio (1 = rises and falls exactly with the truth)."),
    ("within_5pp / 10pp", "Share of images with |d| <= 5 (10) pp."),
    ("label_acc / over / under", "Share of images with k = 0 / k > 0 / k < 0."),
    ("Metrics", "Ratio and label metrics use valid and valid (warning) rows only. Tokens, requests and time use every row that ran."),
    ("status: not run", "No result file for this image and model yet."),
    ("status: failed", "The run ended without a ratio (error or no valid JSON)."),
    ("status: invalid", "A result exists but a check failed: no tool call, reported ratio differs from the tool's by > 0.01 pp, "
                        "pixel counts differ from the tool's, label does not match the reported ratio, sample/cylinder does not match "
                        "the image, or overlay/mask files missing."),
    ("status: valid (warning)", f"All checks pass, but the model needed > {MAX_CALLS} tool calls or > {MAX_REQUESTS} requests."),
    ("Zero vs few-shot", "Per model, only images valid in both versions, so the two versions are compared on the same images. "
                         "image_set = original compares zero-shot with few-shot; augmented compares the two -augmented versions."),
    ("Original vs augmented", "Each augmented result is paired with the same model's result on the source image, in the same "
                              "shot setting (zero-shot-augmented with zero-shot, few-shot-augmented with few-shot). Only pairs "
                              "where both are valid are used, so the original columns cover only the source images that "
                              "have an augmented copy. procedure = all pools every procedure (an original counts once per pair)."),
    ("shift_pp", "pred_ratio on the augmented copy - pred_ratio on the original. The true ratio is the same, so a robust "
                 "model has a shift near 0. mean_abs / max_abs = size of the shift; same_label = augmented label equals "
                 "the original label."),
    ("Confusion", "Rows = true label, columns = predicted label, counts of valid images."),
    ("Per-image group", "Model summary repeated for each true label (1-4), so each row covers only the images with that true label. "
                        "Groups are uneven (original set: label 1: 29 images, 2: 5, 3: 2, 4: 1), so labels 3 and 4 rest on very few images. "
                        "pearson_r needs at least 3 valid images. label_under is always 0 for label 1 and label_over always 0 for label 4."),
    ("Ratio / Ratio diff / Label", "Rows = source image x procedure, columns = shot | model, so an image's augmented copies sit "
                                   "right under it. Values are shown for every row with a result, including invalid ones; "
                                   "check the status in Per-image."),
]


def write_sheet(xw, name, df, startrow=0, title=None):
    if title:
        pd.DataFrame([[title]]).to_excel(xw, sheet_name=name, startrow=startrow, index=False, header=False)
        startrow += 1
    df.to_excel(xw, sheet_name=name, startrow=startrow, index=False)
    ws = xw.sheets[name]
    if startrow == 0:
        ws.freeze_panes = "A2"
    for col in ws.columns:
        width = max((len(str(c.value)) for c in col[:80] if c.value is not None), default=8)
        letter = col[0].column_letter
        ws.column_dimensions[letter].width = max(ws.column_dimensions[letter].width or 0, min(max(9, width + 2), 50))
    return startrow + len(df) + 3


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--variants", nargs="+", default=DEFAULT_VARIANTS)
    ap.add_argument("--exclude", nargs="*", default=["gemini"],
                    help="leave out models whose folder name contains any of these (default: gemini)")
    ap.add_argument("--aug-models", nargs="*", default=DEFAULT_AUG_MODELS,
                    help="augmented versions: keep only models whose folder name contains one of these "
                         "(default: gpt qwen; give the flag with no values to keep every model)")
    args = ap.parse_args()

    truth = load_truth()
    df = build_rows(truth, args.variants, args.exclude, args.aug_models)
    summ = model_summary(df)
    by_label = model_summary(df, by=("true_label", "variant", "model"))
    by_label = by_label.sort_values("true_label", kind="stable").reset_index(drop=True)
    sheets = [
        ("Per-image", df),
        ("Ratio", wide(df, truth, "pred_ratio", "true_ratio", args.variants)),
        ("Ratio diff", wide(df, truth, "ratio_diff", "true_ratio", args.variants)),
        ("Label", wide(df, truth, "pred_label", "true_label", args.variants)),
        ("Model summary", summ),
        ("Per-image group", by_label),
    ]
    pairs = [(a, b) for a, b in (("zero-shot", "few-shot"), ("zero-shot-augmented", "few-shot-augmented"))
             if a in args.variants and b in args.variants]
    if not pairs and len(args.variants) == 2:
        pairs = [tuple(args.variants)]
    if pairs:
        sheets.append(("Zero vs few-shot", pd.concat([zero_vs_few(df, a, b) for a, b in pairs], ignore_index=True)))
    sheets.append(("Confusion", confusion(df)))
    ova, ova_detail = orig_vs_aug(df)

    flagged = df[df["status"].isin(["invalid", "failed", "valid (warning)"])][
        ["variant", "model", "image", "status", "flags", "pred_ratio", "tool_ratio", "true_ratio",
         "tool_calls", "requests"]
    ]

    OUT_DIR.mkdir(exist_ok=True)
    df.round(2).to_csv(OUT_DIR / "results_summary.csv", index=False, encoding="utf-8-sig")
    with pd.ExcelWriter(OUT_DIR / "results_summary.xlsx", engine="openpyxl") as xw:
        for name, s in sheets:
            write_sheet(xw, name, s.round(2))
        nxt = write_sheet(xw, "Validity", validity_counts(df), title="Counts per model and version")
        write_sheet(xw, "Validity", flagged.round(2), startrow=nxt, title="Flagged rows (invalid, failed, warning)")
        if not ova.empty:
            nxt = write_sheet(xw, "Original vs augmented", ova.round(2),
                              title="Per shot x model x procedure: augmented copy vs its original image (pairs valid in both)")
            write_sheet(xw, "Original vs augmented", ova_detail.round(2), startrow=nxt, title="Every pair")
        write_sheet(xw, "Notes", pd.DataFrame(NOTES, columns=["term", "meaning"]))

    with pd.option_context("display.width", 250, "display.max_columns", 40):
        print(summ.round(2).to_string(index=False))
        if not ova.empty:
            print("\nOriginal vs augmented:")
            print(ova[["shot", "model", "procedure", "n_pairs", "MAE_pp (original)", "MAE_pp (augmented)",
                       "mean_abs_shift_pp", "same_label_%"]].round(2).to_string(index=False))
        print("\nFlagged (invalid / failed):")
        print(flagged[flagged["status"] != "valid (warning)"].round(2).to_string(index=False))
        print("\nWarnings:", flagged["status"].eq("valid (warning)").sum())
    print(f"\nwrote {OUT_DIR / 'results_summary.xlsx'} and {OUT_DIR / 'results_summary.csv'}")


if __name__ == "__main__":
    main()
