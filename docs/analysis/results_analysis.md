# Reading cohesive-failure area ratios with vision LLMs: results of the pilot study

This document explains and analyses the pilot results in `summary/results_summary.xlsx` and the overlay images in `results/`. Every statement ends with a tag naming its source:

| Tag               | Source                                                                                                                             |
| ----------------- | ---------------------------------------------------------------------------------------------------------------------------------- |
| `[xlsx › Sheet]`  | a sheet in `summary/results_summary.xlsx` (written by `summarize_results.py`)                                                      |
| `[extra › table]` | the `table` column of `summary/extra_stats.csv` (written by `docs/analysis/analysis_extra.py`)                                     |
| `[fig: name]`     | a figure in `summary/figures/`                                                                                                     |
| `[grid: image]`   | a comparison grid in `summary/contact_sheets/` (written by `docs/analysis/make_contact_sheets.py`); `aug:` marks an augmented grid |
| `[file: path]`    | any other file in the repository                                                                                                   |
| `[ref N]`         | a paper in the reference list at the end                                                                                           |

pp = percentage points of the cohesive-failure area ratio. MAE = mean absolute error.

---

## 1. Setup

**Specimens and images.** Zirconia blocks (KATANA HT, 3Y-TZP) were air-abraded and primed. A flowable-composite button was then bonded through a 2.38 mm mould at each bonding site and sheared off. A Phenom XL took a BSE image of each fracture surface (Pt-coated, 10 kV, 10 Pa, AIM stitched mapping). Of 50 images, 10 were excluded for quality, which leaves 40. Each image is named `<specimen>_<button>` `[methods text]`.

**Task.** The model receives one PNG and draws three things with the `save_analysis_image` tool:
- the bonded boundary **B**,
- a search area **S** inside B,
- optional conflict regions.

The tool then counts the pixels in S with grey value ≤ **T = 114** (the region **C**) and returns C / B as the ratio. **The threshold is fixed, so the model only decides geometry.** All errors come from where B and S are drawn or from the grey levels of the image, never from arithmetic `[file: analysis_tool.py:21, :210]`.

**Labels.** Label 1 is < 25 %, label 2 is 25–50 %, label 3 is 50–75 % and label 4 is ≥ 75 % `[file: prompts/prompt.md]`.

**Test set.** 37 images. Their labels are very unbalanced: **29 / 5 / 2 / 1** for labels 1 / 2 / 3 / 4 `[xlsx › Notes]`.

**Image preparation.** Each TIFF (about 8159 × 8701 px) has its info bar cropped, is centre-cropped to a square and is downscaled **about 5.3×** to 1536 × 1536 px with LANCZOS. The truth ratios were measured on the TIFFs in QuPath `[file: image_processing/process_sem.py]`.

**Few-shot examples** `[file: examples/examples.json]`:

| Example | Ratio | Label |
|---|---|---|
| 007_01 | 19.9 % | 1 |
| 012_01 | 41.6 % | 2 |
| 014_02 | 55.1 % | 3 |

There is no label-4 example and no uncoated (no-Pt) example. 012_01 and 014_02 are other buttons on the same zirconia blocks as the test images 012_02/012_03 and 014_01/014_03. They are different fracture surfaces, so the test answers are not leaked, but they were prepared and imaged the same way.

**Models.**

| Model | Run where | Runs in this pilot |
|---|---|---|
| Claude Opus 5.5 | API | zero-shot and few-shot |
| GPT-6.2-sol | API | zero-shot and few-shot |
| Qwen4-35B-A3B (4-bit GGUF) | local | zero-shot and few-shot |
| Inkling-2-Mini (4-bit MLX) | local | zero-shot and few-shot |
| Gemini 4 Neon | API | 3 images only, then stopped (section 8) |

**Augmented set.** 10 source images × 5 procedures (rot90, rot180, fliph, bright ×1.2, contrast ×1.2), run with GPT and Qwen only `[xlsx › Notes]`.

---

## 2. Headline results (original set, 37 images)

Each cell shows zero-shot → few-shot. The 95 % bootstrap CIs are for the MAE.

| Model | MAE pp [95 % CI] | Bias pp | Pearson r | Within 10 pp | Label acc |
|---|---|---|---|---|---|
| Claude | 5.98 [3.4, 9.2] → 5.67 [3.6, 8.1] | +1.10 → −1.63 | 0.88 → 0.88 | 86 → 84 % | 84 → 84 % |
| GPT | 5.96 [3.9, 8.3] → **3.15** [1.9, 5.0] | −3.29 → −0.53 | 0.88 → **0.94** | 81 → **97 %** | 81 → 86 % |
| Qwen (local) | **5.16** [2.9, 8.0] → 4.58 [2.8, 6.8] | +1.46 → −0.37 | **0.92** → 0.92 | 89 → 86 % | **89 %** → 86 % |
| Inkling (local) | 7.44 [4.8, 10.4] → 6.16 [3.7, 9.3] | +1.50 → −1.01 | 0.88 → 0.86 | 78 → 85 % | 75 → 82 % |

Sources: metrics from `[xlsx › Model summary]`, CIs from `[extra › bootstrap]`. Inkling's metrics cover only its valid runs: 36 zero-shot and 33 few-shot.

**How to read this table.**

- **The CIs overlap widely.** With 37 images, only GPT few-shot stands clearly apart from the other runs `[extra › bootstrap]`.
- **A few images dominate the error.** Without 008_02, 014_01, 014_03, 035_01_no_pt and 010_01, the MAE falls to between 1.9 pp (GPT few-shot) and 4.5 pp (Inkling zero-shot). On the other 32 images every model is within about 2–4 pp on average `[extra › sensitivity]`.

| Model   | zero-shot MAE without the 5 | few-shot MAE without the 5 |
| ------- | --------------------------- | -------------------------- |
| Claude  | 2.67                        | 3.58                       |
| GPT     | 3.61                        | 1.92                       |
| Qwen    | 2.48                        | 2.88                       |
| Inkling | 4.50                        | 3.57                       |

- **The 95 % limits of agreement are wide** (Bland–Altman) `[extra › bland_altman]`, `[fig: bland_altman_original.png]`. For most runs they span about ±16–23 pp. GPT few-shot is the narrowest at −11.8 to +10.8 pp.
- **Several runs over-read high ratios and under-read low ones.** Claude zero-shot, Qwen (both settings) and Inkling zero-shot have a significant positive slope of difference against mean (0.18–0.34, p ≤ 0.012). GPT does not (p ≥ 0.39) `[extra › bland_altman]`.
- **Every model slightly under-reads easy images.** On the 29 label-1 images, the median error is −1.2 to −2.5 pp for every model in both settings `[xlsx › Per-image]`. Section 6 traces part of this to the image downscaling.

![Bland–Altman, original set](../../summary/figures/bland_altman_original.png)

---

## 3. Error by class (confusion matrices)

![Confusion matrices, original set](../../summary/figures/confusion_original.png)

`[fig: confusion_original.png]`, `[xlsx › Confusion]`, `[xlsx › Per-image group]`

- **Label 1 (29 images) is easy.** Every model labels 26–28 of 29 correctly; Inkling few-shot gets 24 of its 25 valid runs. The MAE is 2.7–5.1 pp.
- **Label 2 (5 images), zero-shot:**

| Model   | Correct                              |
| ------- | ------------------------------------ |
| Qwen    | **5 of 5**                           |
| Claude  | 3 of 5                               |
| GPT     | 1 of 5 (the other 4 read as label 1) |
| Inkling | 1 of 4                               |
GPT zero-shot under-reads label 2 by −11.3 pp on average, so it falls below the 25 % cut-off.

- **Label 3 (008_02 and 014_01).** In zero-shot, no model labels either one correctly. Most read about 80 %, and GPT read 014_01 as 23 % (label 1), the only miss by two classes. In few-shot, Qwen gets both, the other models one each, and GPT's MAE on this class falls to 3.7 pp against 15.8–24.3 pp for the others. The label-3 example (014_02, 55 %) is another button on the same block as 014_01, which may explain part of the gain.
- **Label 4 (012_03)** is labelled correctly except by Inkling zero-shot (68.8 %) and Claude few-shot (60.8 %).

**Why label accuracy alone can mislead.** A label only tells you which 25-point bin a reading falls in, not how far off it is.

- Qwen few-shot reads 010_02 as **24.6 %** against a truth of 29.8 %. It is only **5.2 pp** off but falls on the wrong side of the 25 % cut-off, so it counts as wrong.
- Qwen zero-shot reads 014_03 as **36.5 %** against 46.4 %. It is **9.9 pp** off but stays in label 2, so it counts as right.
- Four truths sit just above 25 %: 008_01 (30.6), 011_02 (28.2), 010_02 (29.8) and 027_01 (25.2). Small errors flip their labels `[xlsx › Per-image]`.

The pp error should always be reported next to label accuracy.

---

## 4. Effect of few-shot examples

The test compares few-shot with zero-shot on the same images, using a Wilcoxon signed-rank test and a bootstrap CI of the mean change `[extra › paired]`.

| Model | Change in MAE, few − zero (pp) [95 % CI] | p |
|---|---|---|
| GPT | **−2.81** [−4.78, −1.15] | < 0.001 |
| Inkling (32 images) | −1.78 [−3.75, +0.09] | 0.034 (CI touches 0) |
| Qwen | −0.58 [−1.97, +0.62] | 0.68 |
| Claude | −0.30 [−1.80, +1.14] | 0.47 |

- **Only GPT clearly benefits** from the examples.
- **Few-shot costs more input tokens:** 1.8–2.4× for Claude, GPT and Qwen. Inkling stays at about 1×, because its retries dominate its token use `[xlsx › Model summary]`.

**Why Qwen's label accuracy fell (89 → 86 %) while its MAE improved (5.16 → 4.58).** Few-shot made Qwen read lower overall (bias +1.46 → −0.37) `[xlsx › Per-image]`, `[xlsx › Confusion]`.

- Both label-3 over-reads were fixed: 008_02 went from 83.1 to 67.0 and 014_01 from 76.5 to 68.1, so +2 correct.
- One label-1 image was fixed, so +1 correct.
- Three label-2 images slipped just under 25 %: 008_01 (26.4 → 21.2), 010_02 (31.6 → 24.6) and 027_01 (31.3 → 19.2), so −3 correct.
- 014_03 moved up into label 3 (36.5 → 56.9), so −1 correct.

The net change is −1 image (33 → 32 of 37). This is the cut-off effect from section 3, not a worse measurement.

---

## 5. Visual comparison of the overlays

All 47 grids were reviewed: 37 for the original set and 10 for the augmented set. Each grid shows every model's overlay for one image, in both settings. In the overlays, yellow is B, red is C, light blue is the rest of S, and orange outlines conflict regions.

### 5.1 How each model draws

The style is measured from the last tool call of every valid run `[extra › drawing_style]`.

| | Claude zs / fs | GPT zs / fs | Qwen zs / fs | Inkling zs / fs |
|---|---|---|---|---|
| S as % of B (median) | 48 / 40 | 30 / 45 | **85 / 68** | 53 / 54 |
| Runs with S ≈ all of B | 30 % / 3 % | 0 / 0 | 16 % / 11 % | 28 % / 15 % |
| Runs with conflict regions | 19 % / 35 % | **100 % / 100 %** | 30 % / 14 % | 28 % / 12 % |
| B drawn as a polygon | 11 % / 0 | **57 %** / 3 % | 11 % / 5 % | 28 % / 18 % |

- **GPT** always fences off doubtful areas with conflict regions. In zero-shot it traces the jagged button edge as a polygon and keeps S small (median 30 % of B), which explains its negative bias (−3.3 pp). With the examples it switches to circles and a larger S, and becomes the most accurate model `[grid: 008_01]`, `[grid: 014_01]`.
- **Qwen** makes S almost as large as B. On bright, Pt-coated surfaces with few dark artefacts, this gives the closest readings (026_02, 027_02, 028_01: within 1 pp). On dark surfaces it overcounts badly (008_02, 014_01) `[grid: 027_02]`, `[grid: 008_02]`.
- **Claude** restricts S to the region that looks darker, and in few-shot it does so even more (S = B in 3 % of runs). This gives small under-reads on label 1 and larger ones when it cuts the region too tightly: 011_02 −12.1, 012_03 −18.8, 029_02 −7.0 pp `[grid: 011_02]`, `[grid: 012_03]`.
- **Inkling** draws polygon boundaries more often, which sometimes take in the outer resin flash. Its first drawing covers all of B in 41 % of zero-shot runs, and it then redraws several times (section 8) `[grid: 010_01]`.

### 5.2 Failure modes

| # | Failure mode | Where it occurs | Effect |
|---|---|---|---|
| F1 | **Uniformly dark surface or dark mosaic tile.** The stitched BSE map has tiles with different brightness (sharp, axis-aligned light and dark rectangles running across the specimen). If the button sits on a dark tile, almost every pixel in B is ≤ 114, so C is about S. | 008_02, 014_01, 012_03, 014_03, partly 027_01 `[grid: 014_01]` | Any S near B reads about 80 %. In zero-shot, all four models over-read 008_02 by 25–31 pp, and three over-read 014_01 by 26–32 pp (GPT cut S down and under-read it instead). The truth for 008_02 (52.6) and 012_03 (79.6) differs although both surfaces look similarly dark. |
| F2 | **Dark annulus on the uncoated sample.** On 035_01_no_pt a smooth dark ring lies between the outer rim and the bright inner disc. Every model puts B on the outer edge and counts the ring. | 035_01_no_pt `[grid: 035_01_no_pt]` | All 8 runs read 26.7–45.2 % against a truth of 5.6 %. 035_02_no_pt is also uncoated but is read well (Claude 23.2 vs 23.2), so the problem is how the ring is interpreted, not the missing coating as such `[grid: 035_02_no_pt]`. |
| F3 | **S extent on ambiguous mid-grey surfaces.** The surface is a diffuse texture close to T, so the ratio depends almost entirely on how much of it S covers. | 010_01, 010_02, 014_03, 027_01 | Readings spread by more than 30 pp across models. For 014_03 they range from 22.9 to 69.5 % `[grid: 014_03]`. |
| F4 | **S too tight, or on the wrong region.** | GPT zero-shot: 008_01 −11.6, 010_02 −15.8, 014_01 −27.5. Claude few-shot: as above. Qwen few-shot on 020_04 put S on the bright zone and marked the dark resin zone as a conflict region. | Large under-reads. The Qwen 020_04 case reads 2.3 against 12.6 % and is not repeated on any augmented copy `[grid: 020_04]`, `[grid: aug:020_04]`. |
| F5 | **Edge shadows and debris inside S.** When B or S reaches the specimen edge, the dark rim shadow or debris counts as C. | 009_01, 009_02, 013_01, 029_02 (Qwen, Inkling); Inkling zero-shot on 010_01 | +2 to +18 pp `[grid: 029_02]`. |
| F6 | **B misplaced.** B is put on the outer ring (Qwen zero-shot on 009_01 and 009_02), drawn too small (Qwen zero-shot on 008_03; Claude and GPT zero-shot on 020_02), or drawn as a polygon that includes the flash (Inkling, Qwen on 029_01). | as listed | Usually a few pp, because the ratio's numerator and denominator move together. |
| F7 | **Small systematic under-read when S is right.** On easy images C is only the darkest specks inside the darker zone. | all label-1 images, all models | Median −1.2 to −2.5 pp. Partly explained by the downscaling (section 6). |

---

## 6. Image quality: does shrinking the images matter?

**Background.** The original SEM images are large TIFFs, about 8000 × 8000 pixels. Before the models see them, they are shrunk about 5× to 1536 × 1536 PNGs. Two things follow:

- The tool counts dark pixels (≤ 114) on the **small PNG**, but the human truth values were measured on the **big TIFF**.
- The model draws its regions on the PNG, and some providers may shrink the image again before the model sees it.

So we asked two questions.

### 6.1 Does shrinking change the count?

**How we tested it.** For every run, we took the exact regions the model drew (B and S), enlarged them to the TIFF's size, and counted the dark pixels again on the TIFF. The regions are identical, so any difference comes only from the image size `[extra › resolution_check]`.

**What we found.**

| Kind of surface | Count on the big TIFF compared with the small PNG |
|---|---|
| Bright surface with small dark resin spots (most images, all label 1) | **about 2 pp higher** (82 % of runs count higher) |
| Very dark surface (008_02, 012_03, 014_01, 014_03) | **10–12 pp lower** |

**Why.** Shrinking an image averages neighbouring pixels together.

- A thin dark speck on a bright surface becomes mid-grey, which is above 114, so it **drops out** of the count.
- A few bright dots on a dark surface become dark, so they **get counted**.

![TIFF vs PNG count](../../summary/figures/resolution_check.png)

**What it means.**

1. **It explains the small, consistent under-read on easy images.** Section 2 showed that every model reads easy (label-1) images about 2 pp too low. The models drew the right regions; the shrunk PNG simply hides about 2 pp of dark pixels.
2. **Differences between models smaller than about 2 pp are not meaningful.** Shrinking moves a reading by about that much on its own.
3. **Counting on the big TIFF is not a free fix.** It would bring the big over-reads on 008_02 and 014_01 down. But it would push 012_03 further from its truth, and the overall error improves for only 4 of the 8 runs.
4. **Recommendation:** let the model draw on the small PNG, but have the tool count pixels on the original TIFF, as the prompt already asks ("using original pixels") `[file: prompts/prompt.md]`. The regions can be enlarged to the TIFF exactly, as done in this test.

### 6.2 Does each model see the whole 1536 px image?

The PNG is sent to every model unchanged `[file: llm_runner.py:214]`. What happens next depends on the provider. This part is taken from the providers' documentation, not measured.

| Model | Sees the full 1536 px image? | Source |
|---|---|---|
| Claude Opus 5.5 | **Yes.** It accepts images up to 2576 px without shrinking them. | Claude API vision docs |
| GPT-6.2-sol | **Very likely yes.** The default image setting keeps the full size for an image this large. This model is not named in the docs, so it is inferred from its newest siblings. | [OpenAI images & vision guide](https://developers.openai.com/api/docs/guides/images-vision) |
| Gemini 4 Neon | **Probably not.** Each image is compressed into a fixed budget of 1,120 tokens; the pixel size it sees is not documented. | [Gemini media resolution](https://ai.google.dev/gemini-api/docs/media-resolution) |
| Qwen, Inkling (local) | **Unknown.** It depends on the local server's settings, which this pilot did not record. | to be checked |

**Takeaway.** Claude and GPT saw the full image, so their drawing mistakes are not caused by a low-resolution view.

---

## 7. Robustness: does the answer stay the same when the image changes?

**What we did.** We took 10 test images and made 5 altered copies of each:

- rotated 90°,
- rotated 180°,
- mirrored,
- 20 % brighter,
- 20 % more contrast.

None of these changes the real surface, so a reliable reader should give **the same answer for every copy**. We tested the two best models from the main results: GPT, the best with examples, and Qwen, the best without examples and the best local model `[xlsx › Model summary]`.

**Summary.**

| Change | What happened to the reading | Why |
|---|---|---|
| **Rotated or mirrored** | Small on average. **GPT with examples** was the most consistent, usually within ±2 pp. GPT without examples and Qwen sometimes drew different regions and jumped 10–30 pp on a few images. | The model drew a different B or S on the turned image. |
| **20 % brighter** | Dropped **11–15 pp** on average, and up to 78 pp on one image. | The fixed threshold (114), not the models. See below. |
| **20 % more contrast** | Rose 1–5 pp. | The same threshold effect, in the opposite direction. |

Sources: `[xlsx › Original vs augmented]`, `[extra › bland_altman]`.

**Why brightness causes such a big drop.** Only pixels with a grey value of 114 or less count as resin. Making the image 20 % brighter turns a pixel of 100 into 120, so it no longer counts, even though nothing on the surface changed. How much this matters depends on how many pixels sit just below 114:

- **Bright, coated surfaces with very dark resin** lose only 1–5 pp, because their resin pixels are far below 114 `[grid: aug:019_01]`.
- **Grey or dark surfaces** lose a lot. On 012_03 the readings fall from about 80 % to between 4.5 and 33 % `[grid: aug:012_03]`.

To prove that the models are not at fault, we counted the **same drawn regions** on the original and on the brightened image. The drop was the same, −10.8 pp on average `[extra › threshold_check]`. The models drew almost the same regions; only the counting rule failed.

**Examples (few-shot) on these copies.** They made GPT clearly better (error 8.7 → 4.7 pp) but Qwen slightly worse (6.8 → 8.5 pp) `[extra › paired]`.

**A caution when comparing numbers.** This test set is harder than the full set: 20 of its 50 copies are label 2, one of the hardest classes to get right. So compare each copy with **its own original**, as the figure below does, and not the overall error of this set with section 2.

![Augmented vs original readings](../../summary/figures/bland_altman_augmented.png)

*How to read this figure:* each dot is one altered copy. Its height shows how far the reading moved from the reading of the unaltered image. Dots near the zero line mean a consistent answer. The orange "brighter" dots sit well below zero.

**Takeaway.** The models are fairly consistent when the image is turned, and GPT with examples is the most consistent. The large failures come from brightness, which is a weakness of the fixed counting threshold. A brightness-independent threshold would fix it (section 11).

---

## 8. Cost, tool use and reliability

All values are means per image `[xlsx › Model summary]`, `[xlsx › Validity]`, `[extra › retries]`.

| Model | Requests zs / fs | Tool calls zs / fs | Time zs / fs | Tokens zs / fs | Problems |
|---|---|---|---|---|---|
| Claude | 2.08 / 2.03 | 1.08 / 1.03 | 35 / 98 s | 28k / 55k | none |
| GPT | 2.03 / 2.08 | 1.03 / 1.08 | 52 / 80 s | 21k / 47k | none |
| Qwen | 2.86 / 2.68 | 1.38 / 1.32 | 127 / 105 s | 37k / 60k | none |
| Inkling | 5.92 / 5.51 | 4.76 / 4.49 | 737 / 772 s | 176k / 181k | 21 and 23 runs flagged "many retries"; 4 failed runs (few-shot); 1 invalid run (zero-shot); up to 29 tool calls (027_01) |

**Gemini 4 Neon** was run on 3 zero-shot images and then stopped because it was too slow and costly. It is left out of the xlsx. Only the newest result file per image is used here `[file: results/zero-shot/summary__gemini-4-neon__20261212T113132.csv]`, `[extra › retries]`.

| Image | Time | Requests | Input tokens | Output tokens | Prediction | Truth |
|---|---|---|---|---|---|---|
| 008_01 | 150 s | 4 | 55k | 12.7k | 20.0 % | 30.6 % |
| 008_02 | 98 s | 3 | 30k | 7.8k | 82.3 % | 52.6 % |
| 008_03 | 99 s | 3 | 32k | 8.5k | 3.5 % | 5.4 % |

Its first drawing always set S equal to B, and it made 2.3 tool calls per image on average. Its output was about 9.7k tokens per image, 4–7× GPT's, which fits its thinking setting (`MEDIUM`) `[file: model_configs.json]`.

**Why Inkling and Gemini are expensive.** The retry analysis counts every tool call that was accepted and logged `[extra › retries]`, `[file: summary/retries_detail.csv]`.

- **The extra calls are voluntary redraws, not rejected calls.** Inkling redraws 3.6–3.8 times per image after seeing the overlay the tool returns. Its other requests (rejected tool calls or output retries) average only 0.03–0.16 per image.
- **Each redraw is an expensive round trip,** because the tool sends the overlay image back. Inkling averages 154–159k input tokens per image.
- **The redraws change little.** The final ratio differs from the first drawing by only 3.0 pp (zero-shot) and 1.7 pp (few-shot) on average. On 027_01 the zero-shot run made 29 drawings in 42 minutes, moving from 36.3 % (S = B) to 9.5 % against a truth of 25.2 %.
- **Inkling's 4 failures are output-format failures.** All are "Exceeded maximum output retries (0)", meaning no valid JSON came back. A small 4-bit local model is the likely cause of both the weak localisation and the format errors; this pilot cannot separate the two.

---

## 9. When the LLMs do well and when they don't

**They do well when:**
- **the surface is bright, Pt-coated zirconia with distinct dark resin patches.** Claude, GPT and Qwen mostly agree within about 3 pp of each other and of the truth (019_x, 020_x, 025_x, 026_x, 028_x, 030_x) `[grid: 019_02]`. The exceptions come from S drawn too tight or on the wrong region: Qwen few-shot on 020_02 (−6.0) and 020_04 (−10.3), and Claude on 026_02 (−4.4).
- **the ratio is low (label 1).** MAE is 2.7–5.1 pp `[xlsx › Per-image group]`.
- **only the orientation changes**, especially for GPT few-shot (shift SD 2.7 pp) `[extra › bland_altman]`.
- **there are clear examples.** GPT few-shot reaches MAE 3.15 pp and 97 % within 10 pp `[xlsx › Model summary]`.

**They do badly when:**
- **the surface is dark overall, often from a dark mosaic tile** (F1). The fixed T cannot separate resin from zirconia, and the ratio depends on how much of the surface S covers.
- **the reading depends on interpretation rather than grey level:** the uncoated ring on 035_01 (F2), or diffuse mid-grey zones (F3).
- **resin covers a large share of B** (labels 2–4). Here the errors are 5–30 pp, and labels 3–4 rest on 3 images.
- **the image brightness shifts** (section 7). This is a property of the pipeline, and it hits dark surfaces hardest.
- **the model is small.** Inkling has the most redraws, polygon boundaries that take in flash, and failed runs.

---

## 10. Per-model profiles

These profiles turn the tables and grids into one description per model: strengths, weaknesses and typical mistakes.

**GPT-6.2-sol (cloud).**
- **Accuracy.** It is the best model with examples: MAE 3.15 pp, r 0.94, limits of agreement ±11 pp, and 97 % of images within 10 pp. Few-shot improves it significantly (−2.8 pp).
- **Weaknesses.** In zero-shot it under-reads (bias −3.3 pp, label-2 bias −11.3 pp): it keeps S small and fences off area with conflict regions. That produced its worst readings: 014_01 at 23.3 against 50.8 %, and 010_02 at 14.0 against 29.8 %.
- **Strengths.** It is the only model accurate on label 3 in few-shot, and the most stable under rotation and flipping in few-shot.
- **Cost.** 52–80 s per image.
- **Worst images (few-shot):** 035_01_no_pt, 014_03, 010_01 and 027_01.

**Qwen4-35B-A3B (local).**
- **Accuracy.** It is the best model without examples: MAE 5.16 pp, r 0.92, label accuracy 89 %, and the only model with all 5 label-2 images correct.
- **Style.** It covers nearly all of B with S. This wins on bright, low-ratio surfaces and fails on dark ones: 008_02, 014_01 and 035_01 are over-read by 25–35 pp.
- **Few-shot.** It changes little (n.s.) and is worse on augmented copies (p = 0.026).
- **Stability.** It redraws B and S differently when the image is rotated.
- **Cost.** About 105–127 s per image, with no API cost.

**Claude Opus 5.5 (cloud).**
- **Accuracy.** It ranks third of four on MAE in both settings (5.98 → 5.67 pp), and few-shot gives almost no gain (n.s.).
- **Style.** It confines S to the zone that looks darker. With examples it becomes more conservative (S = B in 3 % of runs), which leads to under-reads: label-2 bias −9.35 pp in few-shot, and 012_03 at 60.8 against 79.6 %. It also has the largest zero-shot proportional bias among the cloud models (slope 0.31).
- **Strengths.** It read the uncoated 035_02 exactly (23.2 vs 23.2 %).
- **Cost.** It is the fastest zero-shot model (35 s per image on average). Few-shot doubles its input tokens and time (98 s).

**Inkling-2-Mini (local, 4-bit).**
- **Accuracy.** It is the least accurate (MAE 7.44 → 6.16 pp) and has the widest limits of agreement (about ±21 pp).
- **Reliability.** It is the least reliable model: 4 failed runs, 1 invalid run, and 44 runs flagged for many retries.
- **Speed.** About 12–13 minutes per image, because it redraws several times.
- **Style.** It draws polygon boundaries that sometimes include flash, and it over-reads dark surfaces like the others.

**Ranking and recommendation for the next stage.**
1. **GPT few-shot** is the most accurate and most stable reader, and the recommended default.
2. **Qwen zero-shot** is the best choice if images must stay on local hardware or cost must be near zero. It is accurate on bright surfaces, but its broad S needs a guard against dark surfaces.
3. **Claude** is mid-pack in accuracy, but fast in zero-shot.
4. **Inkling** is not usable at this stage: it is too slow and fails too often.

Whichever model is used, the largest gains will come from fixing the pipeline (section 11), not from changing the model. On the 32 non-hard images, all four models are already within about 2–4.5 pp.

---

## 11. Pilot-study limitations and next steps

**Limitations.**
- **One run per image,** so run-to-run variance is unknown. The augmented copies suggest it is several pp for some models (section 7).
- **The set is small and unbalanced.** It has 37 test images, and labels 3–4 rest on 3 images, so per-class results are anecdotal.
- **The examples are few and narrow.** There are only 3 few-shot examples, none of label 4 or uncoated. Two are other buttons on the same blocks as 4 test images.
- **The truth comes from a single reader's QuPath markings.** The other rater columns in `truth.csv` were not used because they may contain an entry error.
- **The augmented set is small.** 10 sources × 5 procedures, run with 2 models only.
- **The images are downscaled about 5.3×** from the TIFFs (section 6).
- **The local models' input resolution was not verified** (section 6).

**Setting the threshold automatically.** The threshold check recounted every saved mask with three automatic rules `[extra › threshold_check]`, `[fig: threshold_check.png]`.

| Rule | MAE against truth, original set | Mean shift under brightness ×1.2 | Mean shift under contrast ×1.2 |
|---|---|---|---|
| fixed T = 114 (current) | **5.5 pp** | −10.8 pp | +3.3 pp |
| Otsu inside B [1] | 11.1 pp | +0.3 pp | +0.2 pp |
| Otsu inside S | 10.9 pp | −0.0 pp | +0.2 pp |
| zirconia-peak normalisation, then T = 114 | 10.8 pp | +0.0 pp | +3.0 pp |

![Threshold check](../../summary/figures/threshold_check.png)

- **Automatic rules remove the brightness sensitivity** almost completely.
- **But they double the error against the current truth,** because the truth was made with one fixed threshold on raw grey values. Otsu also chooses higher thresholds than 114 (median 134 inside B), and it is known to fail on near-unimodal histograms [6, 9]: most label-1 surfaces are almost all zirconia.

So the fixed T is right for matching the current reference, and wrong for robustness. For the full study:

1. **Fix the acquisition first.** Flat-field or background-correct the AIM mosaic so that tiles share one brightness, for example with rolling-ball correction as used for BSE phase fractions [2]. This addresses F1 at the source and keeps T meaningful.
2. **Then choose T per image from the image itself.** Options are BSE-specific automatic thresholds such as the overflow / inflection-point method [3] and its regression variants [4, 5], a generalised Otsu [7], or the midpoint of the resin and zirconia reference patches the prompt already asks the model to pick, computed by the tool. Normalising every image's histogram to one reference image is not recommended: it fails when the object fraction differs between images [8, 10], and here the resin fraction ranges from 2 % to 80 %.
3. **Re-derive the truth with the same rule,** so that the reference and the pipeline agree.

**Other next steps.**
- Run the tool's pixel count at full TIFF resolution (section 6).
- Treat uncoated samples and the ring on 035_01 with an explicit rule in the prompt.
- Add a guard against S ≈ B on dark surfaces.
- Repeat each run 3–5 times to measure variance.
- Add high-ratio images and a label-4 example.

---

## 12. Reproducing the analysis

```
python3 summarize_results.py                 # summary/results_summary.xlsx and .csv
python3 docs/analysis/make_contact_sheets.py      # summary/contact_sheets/{original,augmented}/*.jpg
python3 docs/analysis/analysis_extra.py           # summary/extra_stats.csv, summary/figures/*.png (TIFF check takes a few minutes)
python3 docs/analysis/analysis_extra.py --skip-tiff   # same, but keeps the earlier TIFF results
```

The detail tables are `summary/retries_detail.csv`, `summary/threshold_check_detail.csv` and `summary/resolution_check_detail.csv`.

## References

1. Otsu, N. (1979). [A Threshold Selection Method from Gray-Level Histograms](https://consensus.app/papers/details/w:e20bfb12-4fc7-4971-ad00-632ba776b827/?utm_source=claude_desktop). *IEEE Trans. Systems, Man, and Cybernetics*.
2. Rodrigues, M. C. M. et al. (2020). [Application of the rolling ball algorithm to measure phase volume fraction from backscattered electron images](https://consensus.app/papers/details/w:5eeb96ca-6e69-47ec-bebd-3079fe800460/?utm_source=claude_desktop). *Materials Characterization*.
3. Wong, H. S. et al. (2005). [Pore segmentation of cement-based materials from backscattered electron images](https://consensus.app/papers/details/w:13a42cfd-885e-4c14-9549-5a0397d9aaab/?utm_source=claude_desktop). *Cement and Concrete Research*.
4. Li, L. et al. (2022). [Comparative Study on Backscattered Electron Image of Cement Paste Quantified by Frequency Histogram, Overflow and Gaussian Distribution Fitting Method](https://consensus.app/papers/details/w:a3f36654-bff6-4cf7-897d-86986a606e52/?utm_source=claude_desktop). *J. Materials in Civil Engineering*.
5. Żak, A. M. et al. (2023). [Segmentation of pores in cementitious materials based on backscattered electron measurements: a regression-based approach for threshold estimation](https://consensus.app/papers/details/w:40bfd70f-2757-4811-b002-2ffcb99bd1e2/?utm_source=claude_desktop). *Construction and Building Materials*.
6. Xing, J. et al. (2020). [Automatic thresholding using a modified valley emphasis](https://consensus.app/papers/details/w:966fd17b-8d00-4ab4-b7ca-51a6262942df/?utm_source=claude_desktop). *IET Image Processing*.
7. Barron, J. T. (2020). [A Generalization of Otsu's Method and Minimum Error Thresholding](https://consensus.app/papers/details/w:3ba58748-a5e3-4fdd-965c-0708ec7a9572/?utm_source=claude_desktop). *Lecture Notes in Computer Science*.
8. Sintorn, I.-M. et al. (2010). [Gradient based intensity normalization](https://consensus.app/papers/details/w:2647cf54-663c-4166-a206-3ef7d8f760c1/?utm_source=claude_desktop). *Journal of Microscopy*.
9. Bangare, S. L. et al. (2015). [Reviewing Otsu's Method for Image Thresholding](https://consensus.app/papers/details/w:d5b7f4dc-2b64-410b-b34b-4dbc8a5755fa/?utm_source=claude_desktop). *Int. J. Applied Engineering Research*.
10. Dzyubachyk, O. et al. (2021). [Intensity Correction and Standardization for Electron Microscopy Data](https://consensus.app/papers/details/w:4df146cc-3484-4de8-b559-c4b352c48dc3/?utm_source=claude_desktop). *Medical Imaging with Deep Learning*.
11. Bland, J. M. & Altman, D. G. (1986). Statistical methods for assessing agreement between two methods of clinical measurement. *The Lancet*. (Method used for the agreement plots.)
