"""Run the prompt on every image in a folder, once per model in model_configs.json.

Models run one after another (all images for model A, then model B), so a local
server only needs one model loaded at a time. Pick models with --model:

    python run.py                                  # every model, every image
    python run.py --model Qwen4                    # one model (substring of model_id)
    python run.py --model 0 --only "00*" --limit 3 # quick check (index 0 in the config)
    python run.py --skip-done                      # resume: skip images that have a result
                                                   # (their rows are filled from the saved result)

An error (connection, HTTP, quota) or Ctrl-C stops the run: the summary CSV is
still written with the rows so far, and later models are not started. Rerun
with --skip-done to continue from where it stopped.

Zero-shot vs few-shot: each variant writes to its own folder, results/<variant>/.

    python run.py                                       # zero-shot -> results/zero-shot/
    python run.py --examples examples/examples.json     # few-shot  -> results/few-shot/
    python run.py --examples examples/examples_1.json --variant few-shot-1   # ablation

Every variant, zero-shot included, leaves out the images named in
examples/examples.json (made by image_processing/process_examples.py), so all
variants are tested on the same images. --exclude none turns this off.

Cloud keys stay out of the JSON: put them in .env (git-ignored). Each entry's
"provider" ("openai", "openai-responses", "anthropic" or "google") picks the client, and "api_key":
null uses that provider's variable: OPENAI_API_KEY, ANTHROPIC_API_KEY or
GOOGLE_API_KEY. To use another variable, write "api_key": "$OPENROUTER_API_KEY".
"""

import argparse
import csv
import json
import os
import re
import sys
import time
from datetime import datetime
from fnmatch import fnmatch
from pathlib import Path

from llm_runner import (
    ModelConfig,
    RunResult,
    build_agent,
    load_examples,
    load_prompt,
    run_dir,
    run_on_image,
    safe_name,
    save_result,
)

DEFAULT_MANIFEST = Path("examples/examples.json")
UNRESOLVED_VAR = re.compile(r"\$\{?[A-Za-z_][A-Za-z0-9_]*\}?")

SUMMARY_FIELDS = [
    "image",
    "variant",
    "status",
    "elapsed_s",
    "requests",
    "input_tokens",
    "output_tokens",
    "cohesive_area_ratio_percent",
    "label",
    "dark_percent",
    "calculation_method",
    "error",
    "result_path",
]


def load_models(path: str | Path) -> list[ModelConfig]:
    """Read the model list, filling $ENV_VAR references in api_key and base_url."""
    entries = json.loads(Path(path).read_text(encoding="utf-8"))
    models = []
    for i, entry in enumerate(entries):
        for key in ("api_key", "base_url"):
            value = entry.get(key)
            if isinstance(value, str):
                value = os.path.expandvars(value)
                if UNRESOLVED_VAR.search(value):
                    sys.exit(
                        f"{path} entry {i} ({entry.get('model_id')}): {key} uses "
                        f"{UNRESOLVED_VAR.search(value).group()}, which is not set in the environment."
                    )
                entry[key] = value
        models.append(ModelConfig.model_validate(entry))
    return models


def select_models(models: list[ModelConfig], wanted: list[str] | None) -> list[ModelConfig]:
    """Keep models matching any --model value: an index, or a substring of model_id."""
    if not wanted:
        return models
    chosen: list[ModelConfig] = []
    for w in wanted:
        if w.isdigit() and int(w) < len(models):
            matches = [models[int(w)]]
        else:
            matches = [m for m in models if w.lower() in m.model_id.lower()]
        if not matches:
            available = "\n".join(f"  [{i}] {m.model_id}" for i, m in enumerate(models))
            sys.exit(f"--model {w!r} matches no model. Available:\n{available}")
        chosen += [m for m in matches if m not in chosen]
    return chosen


def excluded_names(arg: str | None) -> set[str]:
    """Image stems to leave out: those in the example manifest (default examples/examples.json)."""
    if arg == "none":
        return set()
    path = Path(arg) if arg else DEFAULT_MANIFEST
    if not path.exists():
        if arg:
            sys.exit(f"--exclude {arg}: file not found")
        return set()
    return {e["name"] for e in json.loads(path.read_text(encoding="utf-8"))}


def list_images(
    folder: str | Path, pattern: str | None, limit: int | None, exclude: set[str] = frozenset()
) -> list[Path]:
    """Top-level *.png files, sorted, minus excluded stems; subfolders are not included."""
    images = sorted(p for p in Path(folder).glob("*.png") if p.is_file() and p.stem not in exclude)
    if pattern:
        images = [p for p in images if fnmatch(p.name, pattern)]
    return images[:limit] if limit else images


def already_done(image: Path, model_id: str, out_dir: str | Path) -> Path | None:
    """The newest saved result for this image and model, if any."""
    done = sorted((Path(out_dir) / run_dir(image, model_id)).glob("result_*.json"))
    return done[-1] if done else None


def summary_row(
    image: Path, variant: str, status: str, run: RunResult | None, path: Path | None, error: str | None
) -> dict:
    r = run.result if run else None
    return {
        "image": image.name,
        "variant": variant,
        "status": status,
        "elapsed_s": f"{run.elapsed_s:.2f}" if run else "",
        "requests": run.requests if run else "",
        "input_tokens": run.input_tokens if run else "",
        "output_tokens": run.output_tokens if run else "",
        "cohesive_area_ratio_percent": r.cohesive_area_ratio_percent if r else "",
        "label": r.label if r else "",
        "dark_percent": r.dark_percent if r else "",
        "calculation_method": r.calculation_method if r else "",
        "error": (error or "").replace("\n", " ")[:500],
        "result_path": str(path) if path else "",
    }


def run_model(config: ModelConfig, images: list[Path], prompt: str, args, examples, reference_prompt) -> bool:
    """Run every image; stop at the first error. The summary CSV is written either way.

    Returns False if the run stopped early (an error, or Ctrl-C).
    """
    out = args.out_dir
    print(f"\n=== {config.model_id}  ({config.base_url or 'OpenAI'})  {args.variant}  {len(images)} image(s) ===")
    agent = build_agent(config)
    rows = []
    batch_start = time.perf_counter()
    completed = False
    try:
        completed = run_images(agent, config, images, prompt, args, examples, reference_prompt, rows)
    finally:  # also on Ctrl-C, so the rows so far are not lost
        write_summary(config, args, rows, len(images), batch_start, completed)
    return completed


def run_images(agent, config: ModelConfig, images: list[Path], prompt: str, args, examples, reference_prompt, rows: list) -> bool:
    """Append one summary row per image to rows; False at the first error."""
    out = args.out_dir
    for n, image in enumerate(images, 1):
        tag = f"[{n}/{len(images)}] {image.name}"
        if args.skip_done and (prev := already_done(image, config.model_id, out)):
            # Fill the row from the saved result, so the newest summary covers every image.
            try:
                saved = RunResult.model_validate_json(prev.read_text(encoding="utf-8"))
            except ValueError as e:
                print(f"{tag}  skipped (have {prev.name}, but it can't be read: {e})")
                rows.append(summary_row(image, args.variant, "skipped", None, prev, f"unreadable result: {e}"))
                continue
            print(f"{tag}  skipped (have {prev.name})")
            rows.append(summary_row(image, args.variant, "skipped", saved, prev, saved.error))
            continue
        try:
            run = run_on_image(
                agent,
                prompt,
                image,
                out_dir=out,
                overlay_feedback=config.overlay_feedback,
                examples=examples,
                reference_prompt=reference_prompt,
                variant=args.variant,
            )
            path = save_result(run, out)
        except Exception as e:  # connection/HTTP/quota errors: stop here
            print(f"{tag}  error: {type(e).__name__}: {e}")
            rows.append(summary_row(image, args.variant, "error", None, None, f"{type(e).__name__}: {e}"))
            return False
        status = "ok" if run.result is not None else "invalid"
        ratio = run.result.cohesive_area_ratio_percent if run.result else None
        ratio_text = f"ratio={ratio:.1f}%" if ratio is not None else "ratio=-"
        print(f"{tag}  {run.elapsed_s:.1f}s  {ratio_text}  {status}")
        rows.append(summary_row(image, args.variant, status, run, path, run.error))
    return True


def write_summary(config: ModelConfig, args, rows: list, n_images: int, batch_start: float, completed: bool) -> None:
    out = args.out_dir
    stamp = datetime.now().strftime("%Y%m%dT%H%M%S")
    summary = out / f"summary__{safe_name(config.model_id)}__{stamp}.csv"
    summary.parent.mkdir(parents=True, exist_ok=True)
    with summary.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=SUMMARY_FIELDS)
        writer.writeheader()
        writer.writerows(rows)

    counts = {s: sum(r["status"] == s for r in rows) for s in ("ok", "invalid", "error", "skipped")}
    times = [float(r["elapsed_s"]) for r in rows if r["elapsed_s"]]
    mean = f"{sum(times) / len(times):.1f}s" if times else "-"
    print(
        f"--- {config.model_id}: ok={counts['ok']} invalid={counts['invalid']} "
        f"error={counts['error']} skipped={counts['skipped']}  "
        f"wall={time.perf_counter() - batch_start:.1f}s  mean/image={mean}"
    )
    print(f"--- summary: {summary}")
    if not completed:
        print(
            f"--- STOPPED after {len(rows)} of {n_images} image(s). "
            "Fix the problem, then rerun with --skip-done to continue."
        )


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--configs", default="model_configs.json", help="JSON list of model configs")
    p.add_argument("--images", default="test_images/png", help="folder of input images")
    p.add_argument("--prompt", default="prompts/prompt.md")
    p.add_argument("--out", default="results", help="results root; each variant writes to <out>/<variant>/")
    p.add_argument("--examples", help="few-shot manifest, e.g. examples/examples.json; omit for zero-shot")
    p.add_argument("--reference-prompt", default="prompts/reference_prompt.md", help="sent before the examples (few-shot only)")
    p.add_argument("--variant", help='results subfolder name; default "few-shot" with --examples, else "zero-shot"')
    p.add_argument(
        "--exclude",
        help=f'manifest whose images are left out of the test set (default {DEFAULT_MANIFEST}); "none" to keep all',
    )
    p.add_argument("--model", action="append", help="index or model_id substring; repeat for several")
    p.add_argument("--only", help='glob on the image file name, e.g. "007_*"')
    p.add_argument("--limit", type=int, help="run at most this many images per model")
    p.add_argument("--skip-done", action="store_true", help="skip images that already have a result for the model")
    args = p.parse_args()

    models = select_models(load_models(args.configs), args.model)
    examples = load_examples(args.examples) if args.examples else []
    reference_prompt = load_prompt(args.reference_prompt) if examples else None
    args.variant = args.variant or ("few-shot" if examples else "zero-shot")
    args.out_dir = Path(args.out) / args.variant

    exclude = excluded_names(args.exclude) | {ex.name for ex in examples}
    left_out = sorted(p.name for p in Path(args.images).glob("*.png") if p.stem in exclude)
    if left_out:
        print(f"Left out (few-shot examples): {', '.join(left_out)}")
    images = list_images(args.images, args.only, args.limit, exclude)
    if not images:
        sys.exit(f"No images found in {args.images}" + (f" matching {args.only!r}" if args.only else ""))
    prompt = load_prompt(args.prompt)

    for config in models:
        if not run_model(config, images, prompt, args, examples, reference_prompt):
            rest = models[models.index(config) + 1 :]
            if rest:
                print(f"--- not started: {', '.join(c.model_id for c in rest)}")
            sys.exit(1)


if __name__ == "__main__":
    main()
