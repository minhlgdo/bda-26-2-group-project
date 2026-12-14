# Cohesive-failure area ratio with VLMs

We give a vision LLM an SEM–BSE image of a fracture surface and ask it for the cohesive-failure area ratio (%). The model marks the bonded area and the search area with a tool, and the tool counts the pixels.

We test two versions:
- **zero-shot**: prompt + test image
- **few-shot**: prompt + 3 reference examples + test image

## Setup

```
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

The models are listed in `model_configs.json`. The local ones run on a server at `http://localhost:8000/v1`, so start the server first.

### Cloud models (OpenAI, Claude, Gemini)

Put the API keys in `.env` (git-ignored, read automatically):

```
OPENAI_API_KEY=...
ANTHROPIC_API_KEY=...
GOOGLE_API_KEY=...
```

Where to get them (each key is shown only once):
- **OpenAI**: platform.openai.com → API keys → Create new secret key. Add credit under Billing (separate from ChatGPT plans).
- **Claude**: platform.claude.com → API Keys → Create Key. Buy credits under Billing (separate from Claude.ai plans).
- **Gemini**: aistudio.google.com → Get API key → Create API key. The free tier has low rate limits, and Google may use free-tier prompts to improve its products.

Then add an entry per model to `model_configs.json`. `provider` picks the client, and with no `api_key` each one uses its own variable from `.env`:

```json
{"provider": "openai",    "model_id": "<OpenAI model id>", "settings": {}},
{"provider": "anthropic", "model_id": "<Claude model id>", "settings": {"max_tokens": 8000}},
{"provider": "google",    "model_id": "<Gemini model id>", "settings": {}}
```

Entries without `provider` are `"openai"`, which also covers the local server (with `base_url`). OpenAI reasoning models (e.g. `gpt-6.2-sol`) refuse tools over Chat Completions: use `"provider": "openai-responses"` for them. Check one image first: `python run.py --model <part of the id> --limit 1`.

## Folders

```
test_images/
  png/                    test images (1536x1536, made from the TIFFs)
  png_augmented/          rotated / flipped / brighter / higher-contrast copies (made by augment.py)
  png_augmented_subset/   subset of png_augmented
truth.csv                 true ratio (cohesive_ratio) and label for each image
prompts/
  prompt.md               main prompt, used in both versions
  reference_prompt.md     explains the examples, few-shot only
examples/                 few-shot examples (made by process_examples.py)
image_processing/
  sem/                    original TIFFs
  examples/               QuPath overlays for the examples
  process_sem.py          TIFF -> test_images/png/
  process_examples.py     QuPath overlays -> examples/
results/
  zero-shot/              zero-shot results
  few-shot/               few-shot results
docs/
  analysis/               results analysis (results_analysis.md) and the scripts behind it
    make_contact_sheets.py  overlay comparison grids -> summary/contact_sheets/
    analysis_extra.py       extra statistics and figures -> summary/extra_stats.csv, summary/figures/
  figures/                framework diagram: framework_diagram_paper_lr .mmd source + .png/.pdf/.svg, render_diagram.py
```

## 1. Prepare images

Only needed if the TIFFs or the examples change.

**Test images** (TIFF → PNG):
```
python image_processing/process_sem.py
```

**Few-shot examples**: put the QuPath overlays in `image_processing/examples/`, then:
```
python image_processing/process_examples.py
```
This resizes each overlay to the same scale as the PNGs, copies the original PNG, and writes `examples/examples.json` with the ratio and label from `truth.csv`.

**Augmented images** (to test whether the answer holds when the image changes):
```
python image_processing/augment.py                                               # test_images/png/ -> test_images/png_augmented/
python run.py --images test_images/png_augmented --variant zero-shot-augmented   # results/zero-shot-augmented/
```
Each test image gets 5 copies, named `<image>_augmented_<procedure>.png`: `rot90`, `rot180` (rotation), `fliph` (horizontal flip), `bright` (brightness ×1.2) and `contrast` (contrast ×1.2). That makes 37 × 5 = 185 images. `rot270` and `flipv` are also available through `--procedures`, and `--brightness` / `--contrast` change the factors. The few-shot example images are skipped. An augmented image has the same true ratio as its source image, so look it up in `truth.csv` under the name before `_augmented_`.

## 2. Run all images

```
python run.py                                      # zero-shot
python run.py --examples examples/examples.json    # few-shot
```

The example images (007_01, 012_01, 014_02) are left out in both versions, so both are tested on the same 37 images.

Useful options:

| option | what it does |
|---|---|
| `--model 0` | run one model only (index or part of the name in `model_configs.json`) |
| `--only "008_*"` | run only images matching the name |
| `--limit 3` | run at most 3 images |
| `--skip-done` | skip images that already have a result (to resume) |
| `--variant NAME` | save to `results/NAME/` instead (e.g. `few-shot-1`) |

## 3. Test one image

```
python test.py --image test_images/png/010_02.png                                      # zero-shot
python test.py --image test_images/png/010_02.png --examples examples/examples.json    # few-shot
```

`test.py` uses the model in its `MODEL` block, not `model_configs.json`. It prints the time, tokens and the full result.

Don't test an example image in few-shot: the model has already seen its answer. Put quotes around names with spaces: `--image "test_images/png/035_01_no pt.png"`.

## Results

Each run saves to `results/<version>/<image>/<model>/`:
- `result_<time>.json`: the model's answer, time and tokens
- `overlay.png`: yellow = bonded area, red = cohesive failure, light blue = rest of the search area
- `B.png`, `S.png`, `C.png`: the masks

Each run of `run.py` also writes `results/<version>/summary__<model>__<time>.csv` with one row per image.

**Label**: 1 = under 25%, 2 = 25–50%, 3 = 50–75%, 4 = 75% or more.

## Notes

- If you change anything in `prompts/` or `schema.py`, rerun both versions. Otherwise the results are not comparable.
- The few-shot version uses about 58k input tokens per image, vs about 34k for zero-shot.
- `results_old_prompt/` has the zero-shot results from before the label was added.
