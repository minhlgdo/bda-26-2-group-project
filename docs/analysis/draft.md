# Methods, Results and Discussion (draft)

> Author note, delete before submission: section, table and figure numbers are placeholders, so renumber them to fit the paper. Every Results number comes from `docs/analysis/results_analysis.md`, which gives the source of each one. Figure files are in `summary/figures/`, and example grids are in `summary/contact_sheets/original/`. The RMSE values in Table 1 are computed from `summary/results_summary.csv` (valid runs, original set).

---

## 2. Methods (proposed LaTeX)

The subsections below replace Methods text that described a design that was not run. They are in paper order. Each one starts with short notes for the authors (not paper text), followed by the LaTeX.

**Placeholders still to fill in** (`[...]` or `AAA` in the LaTeX):

- 2.1: the reason for 1536 px (optional).
- 2.3: keep or delete the bracketed sentence about checking the prompt on the example images.
- 2.4: the rule used to pick the 10 augmented source images.
- 2.5: the BibTeX key for Ferber et al.
- 2.6: the hardware note in the cost paragraph, if you keep one.

**Check elsewhere in the paper.** Remove any remaining mention of the mean of three annotators, 5- or 10-shot prompts, 30 test images, 90 augmented images, Gemma-4, or a supplied bonded area.

### 2.1 Image preprocessing

*Notes.* The old heading was "Image compression", but the PNGs are lossless; the images are cropped and downsampled, not compressed. The downscale factor is 4.6–5.3×, not 5.3× for every image, because about half of the TIFFs are about 7,500 px tall.

```latex
\subsubsection{Image preprocessing.}
Each 8-bit greyscale TIFF (about $8{,}000 \times 8{,}000$\,px) had its information
bar cropped. It was then centre-cropped to a square and downscaled 4.6--5.3$\times$
to $1536 \times 1536$\,px (Lanczos), and saved as a lossless PNG. Grey values were
not adjusted. The few-shot examples were processed in the same way. The reference
ratios were measured on the original TIFFs (see Section~\ref{sec:downscaling}).
```

### 2.2 Dataset partitioning

*Notes.*

- **Reference annotator.** The analysis uses only GY's values (`cohesive_ratio` in `truth.csv`). The two other rater columns are identical to each other for all 40 images and differ greatly from GY's (for example 010_02: 4.94 vs 29.77). `truth.csv` was switched from the three-rater mean to GY's values on 11 December (commit f402275), after the Qwen zero-shot runs. The identical columns are a reason that does not depend on the results, so keep that reason in the text.
- **Grouping.** The min/max grouping rule was dropped, since it does not apply with one annotator.
- **Few-shot examples.** "Training set" became "few-shot example", because no model was trained.
- **Same-specimen claim.** "All images from a specimen in the same set" was false, so it was replaced by a disclosure of the overlap. Discussion 4.1 analyses that overlap.
- **Selection rule.** The examples were not chosen by a numeric rule: none of the median or range-centre rules fits all three. The text therefore says "manually".

```latex
\subsubsection{Dataset partitioning.}
\label{sec:partitioning}
For each of the 40 images, the human reference ratio, $y_i$, was the cohesive area
ratio measured by one annotator (GY) in QuPath on the original TIFF. Two other
annotators also measured the images, but their values were identical to each other
for every image, which suggests a data-entry error. Because these values could not
be verified, they were not used. Images were assigned to four groups using fixed
cut-offs of 25\%, 50\% and 75\% (Table~\ref{tab:dataset-split}).

We selected one image from each of groups 1--3 manually as a few-shot example;
group~4 contained only one image, which was kept for testing. The remaining 37
images formed the test set. No model was trained; the examples were used only in
the prompt. Each example is a different button from every test image, but two of
them (012\_01 and 014\_02) came from specimens that also contributed test images.

\begin{table}[t]
\centering
\caption{Distribution of images by group.}
\label{tab:dataset-split}
\begin{tabular}{lrrr}
\hline
Group (cohesive ratio) & All & Examples & Test \\
\hline
1 ($<25$\,\%)       & 30 & 1 & 29 \\
2 (25--50\,\%)      &  6 & 1 &  5 \\
3 (50--75\,\%)      &  3 & 1 &  2 \\
4 ($\geq 75$\,\%)   &  1 & 0 &  1 \\
\hline
Total               & 40 & 3 & 37 \\
\hline
\end{tabular}
\end{table}
```

### 2.3 Prompt development and example selection

*Notes.*

- **No tuning on images.** Git history shows the prompt was written once (commit 278bd0f, 10 December). The only later edit added the label to the requested output (f402275, 11 December). Git cannot show edits made before the first commit.
- **Qwen zero-shot used the earlier prompt.** 36 of its 37 runs were made on 10 December, before the label line was added. Labels in the analysis are computed from the ratio, so this does not change any number, but the text says so.
- **Removed from the paper's current 2.3.3:**
  - "We used the training set to refine the instructions" and the held-out rotation over "development images". Nothing in the repo shows such a check. If you did try the prompt on the three example images before testing, use the bracketed sentence; otherwise delete it.
  - "All three prompt conditions": there are two.
  - The list of what each example contains: it is already in 2.5 ("Prompt conditions"), so it is stated once there.
- **Kept.** The examples go in ascending order of ratio, as in `examples/examples.json` (007_01 19.9 %, 012_01 41.6 %, 014_02 55.1 %).
- **Split between sections.** 2.3 now says how the prompt was made and fixed. 2.5 says what each prompt contains. The choice of the three examples is in 2.2.

```latex
\subsubsection{Prompt development and example selection.}
The instructions were written once and were not tuned on test images.
[Before testing, we checked them only on the three example images.] The only later
change, made after the Qwen zero-shot runs, added the label to the requested output.
The three examples (Section~\ref{sec:partitioning}) were presented in ascending
order of their reference ratios. Apart from the label change, the instructions,
the examples and the output-processing rules were fixed before any test image was
evaluated. Both prompt conditions were evaluated on the same 37 test images.
```

### 2.4 Test-image augmentation

*Notes.* Checked against `image_processing/augment.py` and `test_images/png_augmented_subset/`.

- **Number of copies.** 10 source images × 5 transformations = 50 copies, not 30 × 3 = 90. The script made copies of all 37 test images (185), but only the 10-image subset was run.
- **Brightness and contrast.** These were two separate copies, not one combined change. Brightness multiplies grey values by 1.2. Contrast stretches grey values away from the image's mean grey value by 1.2 (PIL `ImageEnhance`).
- **Rotation direction.** `ROTATE_90` turns the image anticlockwise, so "clockwise" was wrong.
- **No masks.** No boundary or annotation masks were given to the models, so nothing needed transforming.
- **Models.** Only GPT and Qwen were run on the copies, in both prompt conditions.
- **"Repeated observations".** This phrase was removed. The Results report each copy's error and its shift from the reading on its original. The few-shot vs zero-shot Wilcoxon test on the copies treats the 50 copies as independent, although they come from only 10 surfaces. Either rerun that test on per-source means (n = 10) or note this in the Limitations.
- **Selection of the 10 images.** The rule is not recorded in the repo. The 10 images are 5 from group 1, 4 from group 2 and 1 from group 4 (008_01, 010_02, 011_02, 012_03, 019_01, 020_02, 020_04, 027_01, 029_01 and 030_01). Group 3 is not represented.

```latex
\subsubsection{Test-image augmentation.}
After partitioning the dataset, we made five transformed copies of each of 10 test
images [selection rule]. We rotated two copies anticlockwise by $90^\circ$ and
$180^\circ$ and flipped a third copy horizontally. In the other two copies, we
multiplied the grey values by 1.2 (brightness) or stretched them away from the
image's mean grey value by a factor of 1.2 (contrast). This gave 50 augmented
images. None of these transformations changes the fracture surface, so each copy
kept the reference ratio of its original image. The models received no masks; they
drew the bonded boundary and the search area on each copy themselves. We analysed
the copies with GPT-6.2-sol and Qwen4-35B-A3B in both prompt conditions. For each
copy, we report the absolute error against the reference and the shift from the
reading on its original image, $\widehat{y}_{i,\mathrm{aug}} - \widehat{y}_{i,\mathrm{orig}}$.
```

### 2.5 Inference using vision–language models

*Notes.* Checked against `model_configs.json`, `llm_runner.py`, `analysis_tool.py`, `run.py` and `summarize_results.py`.

- **Models.** 3 hosted + 2 open-weight models were used, not 3 + 3. Gemma-4 was never run. Gemini 4 Neon was stopped after 3 images. The Qwen model is Qwen4-35B-A3B, not "Qwen 4-A5B".
- **No development set.** The selection criterion is now image input plus tool calling.
- **Prompt conditions.** One 3-shot condition, not 5-shot and 10-shot. Each example is the image, its QuPath marking, its ratio and its label, not polygon coordinates.
- **Region marking.** The model does not return normalised polygons. It calls the `save_analysis_image` tool with B, S and optional conflict regions as circles, ellipses or polygons in PNG pixel coordinates. The tool applies T = 114 and returns the counts and an overlay. B is drawn by the model, not supplied.
- **Sampling.** No temperature or other sampling setting was passed. Every model ran at its provider or server default, except Gemini (thinking level MEDIUM).
- **Retries.** Invalid tool arguments were returned to the model as an error, with up to 2 retries per tool call. An invalid final JSON was not retried (output retries = 0) and counted as a failed run. No request exceeded an input limit, so the "not run" rule was dropped.
- **Table columns.** Context window and access date were replaced by the API used and the run dates (from the result timestamps).
- **Splash citation.** The repository has no CITATION.cff and no citation guidance, so the entry below is built from GitHub: author Inco AI, release 1.7.8 (7 December 2026), Apache-2.0. Add it to your `.bib` file:

```bibtex
@software{splash2026,
  author  = {{Inco AI}},
  title   = {Splash: A local inference engine for Apple silicon},
  version = {1.7.8},
  year    = {2026},
  date    = {2026-12-07},
  url     = {https://github.com/incoai/splash},
  urldate = {2026-12-13},
  license = {Apache-2.0}
}
```

```latex
\subsection{Inference using vision--language models}
\label{sec:vlm-inference}

\subsubsection{Model selection.}
We selected three commercially hosted and two open-weight vision--language models
(VLMs) to assess whether the same protocol could be applied in hosted and local
inference environments. Each model had to accept image input and support tool
calling. The open-weight models also had to run locally on a MacBook Pro with an
Apple M3 Pro chip (36\,GB unified memory), in 4-bit quantisation. Both were served
with Splash~1.7.8~\cite{splash2026} through its OpenAI-compatible API, so the hosted and local models
were called by the same client code.
Table~\ref{tab:vlm-models} lists the models. Gemini~4 Neon was stopped after three
test images because of its run time and cost, and it is reported only descriptively.

\begin{table*}[tbp]
  \centering
  \caption{Vision--language models and inference environments. All runs took place
           on 10--12 December 2026.}
  \label{tab:vlm-models}
  \small
  \setlength{\tabcolsep}{4pt}
  \begin{tabular}{@{}lllll@{}}
    \hline
    Model & Model ID & Provider or repository & Interface & Runs \\
    \hline
    GPT-6.2-sol     & \texttt{gpt-6.2-sol}     & OpenAI    & Responses API      & all \\
    Claude Opus 5.5 & \texttt{claude-opus-5-5} & Anthropic & Messages API       & all \\
    Gemini 4 Neon   & \texttt{gemini-4-neon}   & Google    & Gemini API         & 3 images, zero-shot \\
    Qwen4-35B-A3B   & \texttt{UD-IQ4\_XS} GGUF & \texttt{unsloth/Qwen4-35B-A3B-GGUF}
                    & local, Splash 1.7.8 & all \\
    Inkling-2-Mini  & 4-bit MLX                & \texttt{mlx-community/Inkling-2-Mini-4bit}
                    & local, Splash 1.7.8 & all \\
    \hline
  \end{tabular}
\end{table*}

\paragraph{Prompt conditions.}
We evaluated each model under two conditions: zero-shot and 3-shot. The instructions
defined the bonded area, the search area and the cohesive-failure region, and asked
the model to mark them with the analysis tool described below. The zero-shot prompt
contained the instructions, the test image and its file name. The 3-shot prompt added
three examples between the instructions and the test image, introduced by a short
preamble that asked the model to learn from them how $B$ and $S$ are chosen, without
copying their shapes or ratios. Each example consisted of the unmarked image, its
QuPath marking at the same scale, its reference ratio and its label. All models
received the same prompts. This design follows the comparison of zero-shot
and few-shot prompting for histopathology image classification by
Ferber et al.~\cite{AAA}.

Each test image was submitted as a new session with no previous conversation. All
models were run with their default sampling settings, except that Gemini's thinking
level was set to \emph{medium}. Each image was run once per model and condition.
Requests were sent with Pydantic AI~2.80.

\paragraph{Region marking and area measurement.}
The model marked the regions by calling an analysis tool, \texttt{save\_analysis\_image}.
It passed the bonded boundary $B$, a search area $S$ inside $B$, and optional conflict
regions as circles, ellipses or polygons in pixel coordinates of the input image.
The tool rasterised the shapes and counted the pixels of $S$ with grey value
$\le 114$ as the cohesive-failure region $C$. It saved the masks and returned the
pixel counts, the ratio and an overlay image to the model. The model could redraw
the regions by calling the tool again, and the last call was final. The model then
returned a JSON object with the tool's values. For image $i$, the predicted cohesive
area ratio was
\begin{equation}
  \widehat{y}_i = 100\,\frac{\lvert C_i \rvert}{\lvert B_i \rvert},
  \qquad
  C_i = \{\, p \in S_i : g(p) \le 114 \,\},
  \label{eq:predicted-cohesive-ratio}
\end{equation}
where $g(p)$ is the grey value of pixel $p$ and $\lvert \cdot \rvert$ is a pixel
count. If $B_i$ extended beyond the image, the ratio was computed over its visible
part. The prediction was paired with the reference ratio $y_i$ of the same fracture
surface. For each run we recorded the image, augmentation, model, prompt condition,
every tool call and its result, the final response, and the request count, token
usage and wall-clock time.

\paragraph{Output validation.}
The tool rejected shapes that were empty, lay outside the image, or gave a search
area outside $B$, and returned an error message to the model. Up to two retries were
allowed per tool call. The final response was validated against a JSON schema and
was not retried. A run with no valid final response was recorded as a failure.
A run was valid if the model had called the tool, and its reported ratio, pixel
counts and label matched the tool output (ratio within 0.01\,pp), the specimen and
button numbers matched the image, and the mask files existed. Valid runs with more
than three tool calls or more than five requests were flagged but kept. Accuracy was
computed from valid runs only. Failures and invalid runs are reported per model.
```

### 2.6 Comparison with the human reference

*Notes.* This checks the existing subsection "Comparison of VLM estimates with the human reference" against the analysis.

- **What to delete from it.** The reference ($y_i$), the model estimate ($\hat{y}_i$), the augmented copies and the recorded cost measures are now defined in 2.2, 2.4 and 2.5. Delete them here, so that each is defined once.
- **Measures used in the Results but not yet defined in the Methods:**
  - Pearson r, and the share of images within 10 pp
  - Bootstrap 95 % CIs (10,000 resamples, percentile method) and the Wilcoxon signed-rank test
  - Bland–Altman analysis: bias, ±1.96 SD limits, and a proportional-bias regression
  - Label bins, confusion matrices and label accuracy
  - The sensitivity analysis without the 5 hardest images
  - The drawing-style measures (S as a share of B, and the shape of B)
  - Recounting the drawn regions with other threshold rules and on the full-size TIFFs. This is needed only if Discussion 4.3 and 4.4 stay in the paper.
- **The sensitivity paragraph** says "five images with the largest errors across models". Check that this matches how the five images were chosen.

```latex
\paragraph{Agreement.}
We also report Pearson's correlation coefficient, $r$, and the share of images with $a_i \le 10$\,pp.
Agreement was assessed with Bland--Altman analysis~\cite{bland1986}: the mean signed error, the 95\,\% limits of agreement (bias $\pm 1.96$\,SD), and a proportional-bias test by linear regression of $d_i$ on $(\hat{y}_i + y_i)/2$.

\paragraph{Classification.}
Ratios were also binned into four labels ($<25$, $25$--$50$, $50$--$75$, $\ge 75$\,\%), and we report confusion matrices and label accuracy.

\paragraph{Uncertainty and paired tests.}
95\,\% confidence intervals for MAE and $\Delta_k$ were obtained from 10{,}000 bootstrap resamples of images (percentile method).
Paired absolute errors were compared with the Wilcoxon signed-rank test.
As a sensitivity analysis, MAE was recomputed without the five images with the largest errors across models.

\paragraph{Cost and reliability.}
For each run we report the number of requests and tool calls, the input and output tokens, and the wall-clock time, together with the numbers of failed and invalid runs.
```

---

## 3. Results

### 3.1 Agreement with the reference measurement

Table 1 compares the cohesive-failure ratio each model read with the reference ratio measured in QuPath, for the 37 test images. In zero-shot prompting, the four models reached a mean absolute error (MAE) of 5.2–7.4 percentage points (pp) and Pearson correlations of 0.88–0.92. Qwen (local) was the most accurate model without examples, with an MAE of 5.16 pp and a label accuracy of 89 %. With three worked examples, GPT became the most accurate model overall. Its MAE was 3.15 pp (95 % CI 1.9–5.0), its correlation 0.94, and 97 % of its readings fell within 10 pp of the reference.

**Table 1.** Agreement with the reference on the original test set (n = 37). Each cell shows zero-shot → few-shot. Inkling's values cover its valid runs only (36 zero-shot, 33 few-shot).

| Model | MAE, pp [95 % CI] | RMSE, pp | Bias, pp | Pearson r | Within 10 pp | Label accuracy |
|---|---|---|---|---|---|---|
| Claude Opus 5.5 | 5.98 [3.4, 9.2] → 5.67 [3.6, 8.1] | 10.84 → 8.99 | +1.10 → −1.63 | 0.88 → 0.88 | 86 → 84 % | 84 → 84 % |
| GPT-6.2-sol | 5.96 [3.9, 8.3] → **3.15** [1.9, 5.0] | 9.05 → **5.70** | −3.29 → −0.53 | 0.88 → **0.94** | 81 → **97 %** | 81 → 86 % |
| Qwen4-35B-A3B (local) | **5.16** [2.9, 8.0] → 4.58 [2.8, 6.8] | 9.46 → 7.80 | +1.46 → −0.37 | **0.92** → 0.92 | 89 → 86 % | **89** → 86 % |
| Inkling-2-Mini (local) | 7.44 [4.8, 10.4] → 6.16 [3.7, 9.3] | 11.26 → 10.38 | +1.50 → −1.01 | 0.88 → 0.86 | 78 → 85 % | 75 → 82 % |

In every run the RMSE was 1.5–1.8 times the MAE, which shows that a few large errors make up much of the total. The confidence intervals overlap widely. Only GPT few-shot stands clearly apart from the other runs. A few images account for most of the error. After removing the five hardest images (008_02, 014_01, 014_03, 035_01_no_pt and 010_01), the MAE of every run fell to between 1.9 pp (GPT few-shot) and 4.5 pp (Inkling zero-shot).

The Bland–Altman analysis [11] (Fig. 2) shows wide limits of agreement, about ±16–23 pp for most runs. GPT few-shot had the narrowest limits, −11.8 to +10.8 pp. Several runs showed a significant proportional bias, over-reading high ratios and under-reading low ones (slope 0.18–0.34, p ≤ 0.012): Claude zero-shot, Qwen in both settings and Inkling zero-shot. GPT showed no such trend in either setting. On the 29 label-1 images, every model read slightly low, with a median error of −1.2 to −2.5 pp.

> **Fig. 2.** Bland–Altman plots of model reading against reference, one panel per model, zero-shot (blue) and few-shot (orange). *File:* `summary/figures/bland_altman_original.png`

### 3.2 Effect of few-shot prompting

Table 2 compares each model's few-shot readings with its own zero-shot readings on the same images. Adding the three examples reduced the MAE for every model, but the gain was statistically clear only for GPT (−2.81 pp, p < 0.001). GPT's error decreased by more than 1 pp on 22 of the 37 images and increased on only 2. For Claude and Qwen, the examples helped and harmed about equally often: Claude improved on 10 images and worsened on 7, and Qwen improved on 9 and worsened on 9. Inkling's gain (−1.78 pp) was borderline, since its confidence interval includes zero.

**Table 2.** Change in MAE from adding three examples (few-shot − zero-shot), paired by image. CI from 10,000 bootstrap resamples; p from the Wilcoxon signed-rank test.

| Model | Original set: ΔMAE, pp [95 % CI] | p | Augmented set: ΔMAE, pp | p |
|---|---|---|---|---|
| GPT | **−2.81** [−4.78, −1.15] | < 0.001 | **−3.95** (8.67 → 4.72) | < 0.001 |
| Inkling (n = 32) | −1.78 [−3.75, +0.09] | 0.034 | not run | |
| Qwen | −0.58 [−1.97, +0.62] | 0.68 | **+1.71** (6.75 → 8.46) | 0.026 |
| Claude | −0.30 [−1.80, +1.14] | 0.47 | not run | |

The examples shifted every model's bias towards zero or slightly below it. GPT moved from −3.29 to −0.53 pp, and Claude, Qwen and Inkling moved from about +1.1–1.5 pp to between −0.4 and −1.6 pp. The examples also removed the proportional bias of Claude and Inkling, but not that of Qwen.

The examples changed how the models drew their regions (Table 3). In zero-shot, GPT drew a tight search area S, at a median of 30 % of the bonded area B, and traced B as a polygon in 57 % of runs. With examples, it widened S to 45 % of B and switched almost entirely to circles. Claude moved the other way: it almost stopped covering all of B with S (30 % of runs → 3 %) and kept S smaller (48 % → 40 % of B). Qwen, which covered most of B in zero-shot (85 %), reduced S to 68 % of B.

**Table 3.** Drawing style, from the final tool call of each valid run (zero-shot / few-shot).

| | Claude | GPT | Qwen | Inkling |
|---|---|---|---|---|
| S as % of B (median) | 48 / 40 | 30 / 45 | 85 / 68 | 53 / 54 |
| Runs with S covering nearly all of B | 30 % / 3 % | 0 / 0 | 16 % / 11 % | 28 % / 15 % |
| B drawn as a polygon | 11 % / 0 | 57 % / 3 % | 11 % / 5 % | 28 % / 18 % |

Using examples cost more. Input tokens rose 1.8–2.4× for Claude, GPT and Qwen, and mean time per image rose from 35 to 98 s for Claude and from 52 to 80 s for GPT. Qwen's time fell slightly (127 → 105 s).

### 3.3 Accuracy by class

Fig. 3 shows the confusion matrices. Label 1 (< 25 %, 29 images) was read correctly by every model on 26–28 of the 29 images, with an MAE of 2.7–5.1 pp. The models differed mainly on the few images with a higher ratio:

- **Label 2 (5 images), zero-shot.** Qwen labelled all 5 correctly, Claude 3, GPT 1 and Inkling 1 of 4. GPT under-read this class by 11.3 pp on average, which pushed four of the images below the 25 % cut-off.
- **Label 3 (2 images).** No model labelled either image correctly in zero-shot; most read them at about 80 %. With examples, Qwen labelled both correctly and the other models one each. GPT's error on this class fell to 3.7 pp, against 15.8–24.3 pp for the other models.
- **Label 4 (1 image).** Every run labelled it correctly except Inkling zero-shot (68.8 %) and Claude few-shot (60.8 %).

Label accuracy and error in pp did not always agree. When Qwen was given examples, its MAE improved (5.16 → 4.58 pp) but its label accuracy fell (89 → 86 %). The examples lowered its readings overall. That corrected both label-3 over-reads, but it also pushed three label-2 images just under the 25 % cut-off, such as 010_02, read at 24.6 % against a reference of 29.8 %. Four reference values lie within 6 pp of the 25 % boundary, so small errors on these images flip the label.

> **Fig. 3.** Confusion matrices of predicted against reference label, original test set, zero-shot (top) and few-shot (bottom). *File:* `summary/figures/confusion_original.png`

### 3.4 Robustness to image transformations

GPT and Qwen, the two most accurate models, were also run on 50 altered copies: 10 source images × 5 transformations. None of the transformations changes the physical surface. Rotating or mirroring the image changed the reading little on average. GPT few-shot was the most consistent, with a shift SD of 2.7 pp. GPT zero-shot and Qwen occasionally drew different regions on the rotated image, and their readings jumped by 10–30 pp on a few images.

Brightening the image by 20 % lowered the reading by 11–15 pp on average, and by up to 78 pp on one dark image (012_03). A 20 % contrast increase raised it by 1–5 pp. When the regions drawn on the original image were recounted on the brightened copy, the reading dropped by the same amount (−10.8 pp). So the drop comes from the fixed grey-level threshold, not from where the models drew (Fig. 4).

> **Fig. 4.** Reading on each altered copy minus the reading on its original, for GPT and Qwen in both prompting settings. *File:* `summary/figures/bland_altman_augmented.png`

### 3.5 Cost and reliability

**Table 4.** Cost and reliability per image (mean, zero-shot / few-shot).

| Model | Requests | Tool calls | Time | Tokens | Failures |
|---|---|---|---|---|---|
| Claude | 2.08 / 2.03 | 1.08 / 1.03 | 35 / 98 s | 28k / 55k | none |
| GPT | 2.03 / 2.08 | 1.03 / 1.08 | 52 / 80 s | 21k / 47k | none |
| Qwen (local) | 2.86 / 2.68 | 1.38 / 1.32 | 127 / 105 s | 37k / 60k | none |
| Inkling (local) | 5.92 / 5.51 | 4.76 / 4.49 | 737 / 772 s | 176k / 181k | 4 failed, 1 invalid |

Claude, GPT and Qwen completed every run, usually with a single tool call. Inkling redrew its regions 3.6–3.8 times per image after viewing the overlay the tool returned. These redraws took 12–13 minutes per image and changed the final reading by only 1.7–3.0 pp on average. Its four failures were output-format errors. Gemini was tested on three images and then stopped because it was too slow and costly (98–150 s and 7.8k–12.7k output tokens per image).

### Section 3 in LaTeX

*Notes (not paper text).*

- **Content.** This block is the paper text of 3.1–3.5 above, with the same numbers. Only the format changed. The bullet lists in 3.3 became prose.
- **Figures.** Copy `bland_altman_original.png`, `confusion_original.png` and `bland_altman_augmented.png` from `summary/figures/` into your LaTeX project's `figures/` folder, or change the paths.
- **Labels.** The block defines `sec:results`, `tab:agreement`, `tab:few-shot`, `tab:drawing-style`, `tab:cost`, `fig:bland-altman`, `fig:confusion` and `fig:augmented`. Bland–Altman is cited as `bland1986`, the same key as in 2.6.
- **Table 2 caption.** It now notes that the 50 augmented copies are treated as independent (see the 2.4 notes).
- **Table 4.** "Tokens" is input plus output tokens per image.

```latex
\section{Results}
\label{sec:results}

\subsection{Agreement with the reference measurement}

Table~\ref{tab:agreement} compares the cohesive-failure ratio each model read with
the reference ratio measured in QuPath, for the 37 test images. In zero-shot
prompting, the four models reached a mean absolute error (MAE) of 5.2--7.4
percentage points (pp) and Pearson correlations of 0.88--0.92. Qwen (local) was the
most accurate model without examples, with an MAE of 5.16\,pp and a label accuracy
of 89\,\%. With three worked examples, GPT became the most accurate model overall.
Its MAE was 3.15\,pp (95\,\% CI 1.9--5.0), its correlation 0.94, and 97\,\% of its
readings fell within 10\,pp of the reference.

\begin{table*}[tbp]
  \centering
  \caption{Agreement with the reference on the original test set ($n = 37$). Each
           cell shows zero-shot $\to$ few-shot. Inkling's values cover its valid
           runs only (36 zero-shot, 33 few-shot).}
  \label{tab:agreement}
  \small
  \setlength{\tabcolsep}{3pt}
  \begin{tabular}{@{}lllllll@{}}
    \hline
    Model & MAE, pp [95\,\% CI] & RMSE, pp & Bias, pp & Pearson $r$
          & Within 10\,pp & Label accuracy \\
    \hline
    Claude Opus 5.5
      & 5.98 [3.4, 9.2] $\to$ 5.67 [3.6, 8.1]
      & 10.84 $\to$ 8.99 & $+1.10 \to -1.63$ & 0.88 $\to$ 0.88
      & 86 $\to$ 84\,\% & 84 $\to$ 84\,\% \\
    GPT-6.2-sol
      & 5.96 [3.9, 8.3] $\to$ \textbf{3.15} [1.9, 5.0]
      & 9.05 $\to$ \textbf{5.70} & $-3.29 \to -0.53$ & 0.88 $\to$ \textbf{0.94}
      & 81 $\to$ \textbf{97}\,\% & 81 $\to$ 86\,\% \\
    Qwen4-35B-A3B (local)
      & \textbf{5.16} [2.9, 8.0] $\to$ 4.58 [2.8, 6.8]
      & 9.46 $\to$ 7.80 & $+1.46 \to -0.37$ & \textbf{0.92} $\to$ 0.92
      & 89 $\to$ 86\,\% & \textbf{89} $\to$ 86\,\% \\
    Inkling-2-Mini (local)
      & 7.44 [4.8, 10.4] $\to$ 6.16 [3.7, 9.3]
      & 11.26 $\to$ 10.38 & $+1.50 \to -1.01$ & 0.88 $\to$ 0.86
      & 78 $\to$ 85\,\% & 75 $\to$ 82\,\% \\
    \hline
  \end{tabular}
\end{table*}

In every run the RMSE was 1.5--1.8 times the MAE, which shows that a few large
errors make up much of the total. The confidence intervals overlap widely; only GPT
few-shot stands clearly apart from the other runs. A few images account for most of
the error. After removing the five hardest images (008\_02, 014\_01, 014\_03,
035\_01\_no\_pt and 010\_01), the MAE of every run fell to between 1.9\,pp (GPT
few-shot) and 4.5\,pp (Inkling zero-shot).

The Bland--Altman analysis~\cite{bland1986} (Fig.~\ref{fig:bland-altman}) shows
wide limits of agreement, about $\pm$16--23\,pp for most runs. GPT few-shot had the
narrowest limits, $-11.8$ to $+10.8$\,pp. Several runs showed a significant
proportional bias, over-reading high ratios and under-reading low ones (slope
0.18--0.34, $p \le 0.012$): Claude zero-shot, Qwen in both settings and Inkling
zero-shot. GPT showed no such trend in either setting. On the 29 label-1 images,
every model read slightly low, with a median error of $-1.2$ to $-2.5$\,pp.

\begin{figure*}[tbp]
  \centering
  \includegraphics[width=\textwidth]{figures/bland_altman_original.png}
  \caption{Bland--Altman plots of model reading against reference on the original
           test set, one panel per model, zero-shot (blue) and few-shot (orange).}
  \label{fig:bland-altman}
\end{figure*}

\subsection{Effect of few-shot prompting}

Table~\ref{tab:few-shot} compares each model's few-shot readings with its own
zero-shot readings on the same images. Adding the three examples reduced the MAE of
every model, but the gain was statistically clear only for GPT ($-2.81$\,pp,
$p < 0.001$). GPT's error decreased by more than 1\,pp on 22 of the 37 images and
increased on only 2. For Claude and Qwen, the examples helped and harmed about
equally often: Claude improved on 10 images and worsened on 7, and Qwen improved on
9 and worsened on 9. Inkling's gain ($-1.78$\,pp) was borderline, since its
confidence interval includes zero.

\begin{table}[tbp]
  \centering
  \caption{Change in MAE from adding three examples (few-shot $-$ zero-shot),
           paired by image. CI from 10{,}000 bootstrap resamples; $p$ from the
           Wilcoxon signed-rank test. On the augmented set, the 50 copies (from 10
           source images) are treated as independent.}
  \label{tab:few-shot}
  \small
  \setlength{\tabcolsep}{3pt}
  \begin{tabular}{@{}lllll@{}}
    \hline
    & \multicolumn{2}{l}{Original set} & \multicolumn{2}{l}{Augmented set} \\
    Model & $\Delta$MAE, pp [95\,\% CI] & $p$ & $\Delta$MAE, pp & $p$ \\
    \hline
    GPT              & $\mathbf{-2.81}$ [$-4.78$, $-1.15$] & $<0.001$
                     & $\mathbf{-3.95}$ (8.67 $\to$ 4.72) & $<0.001$ \\
    Inkling ($n=32$) & $-1.78$ [$-3.75$, $+0.09$] & 0.034 & -- & -- \\
    Qwen             & $-0.58$ [$-1.97$, $+0.62$] & 0.68
                     & $\mathbf{+1.71}$ (6.75 $\to$ 8.46) & 0.026 \\
    Claude           & $-0.30$ [$-1.80$, $+1.14$] & 0.47 & -- & -- \\
    \hline
  \end{tabular}
\end{table}

The examples shifted every model's bias towards zero or slightly below it. GPT
moved from $-3.29$ to $-0.53$\,pp, and Claude, Qwen and Inkling moved from about
$+1.1$--$1.5$\,pp to between $-0.4$ and $-1.6$\,pp. The examples also removed the
proportional bias of Claude and Inkling, but not that of Qwen.

The examples changed how the models drew their regions (Table~\ref{tab:drawing-style}).
In zero-shot, GPT drew a tight search area $S$, at a median of 30\,\% of the bonded
area $B$, and traced $B$ as a polygon in 57\,\% of runs. With examples, it widened
$S$ to 45\,\% of $B$ and switched almost entirely to circles. Claude moved the other
way: it almost stopped covering all of $B$ with $S$ (30\,\% of runs $\to$ 3\,\%) and
kept $S$ smaller (48\,\% $\to$ 40\,\% of $B$). Qwen, which covered most of $B$ in
zero-shot (85\,\%), reduced $S$ to 68\,\% of $B$.

\begin{table}[tbp]
  \centering
  \caption{Drawing style, from the final tool call of each valid run
           (zero-shot / few-shot).}
  \label{tab:drawing-style}
  \small
  \setlength{\tabcolsep}{3pt}
  \begin{tabular}{@{}lllll@{}}
    \hline
    & Claude & GPT & Qwen & Inkling \\
    \hline
    $S$ as \% of $B$ (median)           & 48 / 40 & 30 / 45 & 85 / 68 & 53 / 54 \\
    Runs with $S$ covering nearly all of $B$ (\%)
                                        & 30 / 3  & 0 / 0   & 16 / 11 & 28 / 15 \\
    $B$ drawn as a polygon (\%)         & 11 / 0  & 57 / 3  & 11 / 5  & 28 / 18 \\
    \hline
  \end{tabular}
\end{table}

Using examples cost more. Input tokens rose 1.8--2.4$\times$ for Claude, GPT and
Qwen, and the mean time per image rose from 35 to 98\,s for Claude and from 52 to
80\,s for GPT. Qwen's time fell slightly (127 $\to$ 105\,s).

\subsection{Accuracy by class}

Fig.~\ref{fig:confusion} shows the confusion matrices. Label~1 ($<25$\,\%,
29 images) was read correctly by every model on 26--28 of the 29 images, with an
MAE of 2.7--5.1\,pp. The models differed mainly on the few images with a higher
ratio. For the five label-2 images in zero-shot, Qwen labelled all five correctly,
Claude three, GPT one and Inkling one of four. GPT under-read this class by
11.3\,pp on average, which pushed four of the images below the 25\,\% cut-off. No
model labelled either label-3 image correctly in zero-shot; most read them at about
80\,\%. With examples, Qwen labelled both correctly and the other models one each,
and GPT's error on this class fell to 3.7\,pp, against 15.8--24.3\,pp for the other
models. The single label-4 image was labelled correctly in every run except Inkling
zero-shot (68.8\,\%) and Claude few-shot (60.8\,\%).

Label accuracy and error in pp did not always agree. When Qwen was given examples,
its MAE improved (5.16 $\to$ 4.58\,pp) but its label accuracy fell (89 $\to$
86\,\%). The examples lowered its readings overall. That corrected both label-3
over-reads, but it also pushed three label-2 images just under the 25\,\% cut-off,
such as 010\_02, read at 24.6\,\% against a reference of 29.8\,\%. Four reference
values lie within 6\,pp of the 25\,\% boundary, so small errors on these images flip
the label.

\begin{figure}[tbp]
  \centering
  \includegraphics[width=\columnwidth]{figures/confusion_original.png}
  \caption{Confusion matrices of predicted against reference label on the original
           test set, zero-shot (top) and few-shot (bottom).}
  \label{fig:confusion}
\end{figure}

\subsection{Robustness to image transformations}
\label{sec:res-robustness}

GPT and Qwen, the two most accurate models, were also run on 50 altered copies:
10 source images $\times$ 5 transformations. None of the transformations changes the
physical surface. Rotating or mirroring the image changed the reading little on
average. GPT few-shot was the most consistent, with a shift SD of 2.7\,pp. GPT
zero-shot and Qwen occasionally drew different regions on the rotated image, and
their readings jumped by 10--30\,pp on a few images.

Brightening the image by 20\,\% lowered the reading by 11--15\,pp on average, and by
up to 78\,pp on one dark image (012\_03). A 20\,\% contrast increase raised it by
1--5\,pp. When the regions drawn on the original image were recounted on the
brightened copy, the reading dropped by the same amount ($-10.8$\,pp). The drop
therefore comes from the fixed grey-level threshold, not from where the models drew
(Fig.~\ref{fig:augmented}).

\begin{figure}[tbp]
  \centering
  \includegraphics[width=\columnwidth]{figures/bland_altman_augmented.png}
  \caption{Reading on each altered copy minus the reading on its original, for GPT
           and Qwen in both prompting settings.}
  \label{fig:augmented}
\end{figure}

\subsection{Cost and reliability}

Claude, GPT and Qwen completed every run, usually with a single tool call
(Table~\ref{tab:cost}). Inkling redrew its regions 3.6--3.8 times per image after
viewing the overlay the tool returned. These redraws took 12--13 minutes per image
and changed the final reading by only 1.7--3.0\,pp on average. Its four failures were
output-format errors. Gemini was tested on three images and then stopped because it
was too slow and costly (98--150\,s and 7.8k--12.7k output tokens per image).

\begin{table}[tbp]
  \centering
  \caption{Cost and reliability per image (mean, zero-shot / few-shot). Tokens are
           input plus output tokens.}
  \label{tab:cost}
  \small
  \setlength{\tabcolsep}{3pt}
  \begin{tabular}{@{}llllll@{}}
    \hline
    Model & Requests & Tool calls & Time (s) & Tokens & Failures \\
    \hline
    Claude          & 2.08 / 2.03 & 1.08 / 1.03 & 35 / 98   & 28k / 55k   & none \\
    GPT             & 2.03 / 2.08 & 1.03 / 1.08 & 52 / 80   & 21k / 47k   & none \\
    Qwen (local)    & 2.86 / 2.68 & 1.38 / 1.32 & 127 / 105 & 37k / 60k   & none \\
    Inkling (local) & 5.92 / 5.51 & 4.76 / 4.49 & 737 / 772 & 176k / 181k & 4 failed, 1 invalid \\
    \hline
  \end{tabular}
\end{table}
```

---

## 4. Discussion

### 4.1 Impact of few-shot prompting

Three worked examples helped one model substantially and the others little. GPT's MAE nearly halved, its limits of agreement became the narrowest of all runs, and its readings became more stable under rotation and mirroring. For Claude and Qwen, the examples helped on some images and hurt on others, and the net effect was not significant. This agrees with studies of multimodal in-context learning, which find that the benefit of demonstrations differs between models and is often small or absent [1–3].

**The examples changed how the models drew, not how they saw the surface.** The models do not compute the ratio; they only decide the boundary B and the search area S, and the tool counts the dark pixels. So an example can only help by teaching the model where to put S. Table 3 shows that this is what happened. Each model moved its search area towards the extent shown in the examples. GPT widened its overly tight S, which removed its systematic under-reading (bias −3.3 → −0.5 pp). Claude and Qwen narrowed theirs, which corrected large over-reads on dark surfaces but introduced new under-reads elsewhere. Examples that show the expected *extent* of S therefore help most for a model whose zero-shot extent is consistently wrong, as GPT's was. They help less for a model whose errors vary in both directions.

**Most of the gain for Claude and Qwen came from a few hard images.** After removing the five hardest images, the examples made Claude and Qwen slightly worse (Claude 2.67 → 3.58 pp, Qwen 2.48 → 2.88 pp), while GPT still improved (3.61 → 1.92 pp). For Claude and Qwen, then, the examples corrected a few large failures and added small errors on the easy majority. GPT was the only model whose improvement held across the whole test set.

**Part of the gain may come from similarity rather than understanding.** Two of the three examples (012_01 and 014_02) are other buttons on the same zirconia blocks as four test images. On those four images, GPT's MAE fell from 13.3 to 4.5 pp and Qwen's from 11.8 to 8.4 pp; on the other 33 images, Qwen barely changed (4.36 → 4.12 pp). Every model's reading of 014_01 (reference 50.8 %) moved towards the 55.1 % of its same-block example: GPT from 23.3 to 55.6 %, Qwen from 76.5 to 68.1 % and Claude from 82.4 to 70.9 %. Qwen's reading of 014_03 also moved from 36.5 % to 56.9 %, away from its reference of 46.4 %. This fits reports that vision-language models often copy the answers of similar demonstrations instead of learning the task [4, 5]. A related risk is anchoring on the range of the examples. Their ratios span only 19.9–55.1 %, with no label-4 example, and Claude few-shot read the only label-4 image (79.6 %) as 60.8 %. With so few images, neither effect can be confirmed. Future examples should come from specimens not in the test set.

**The examples did not make every model more robust.** On the altered copies, the examples reduced GPT's error (8.67 → 4.72 pp) but increased Qwen's (6.75 → 8.46 pp, p = 0.026). The rotated and brightened copies differ more from the three examples than the original images do, and in-context learning is known to degrade when demonstrations and query differ in distribution [4]. The smaller Qwen model appears more sensitive to this mismatch than GPT.

**Label accuracy can understate or overstate the effect of examples.** Qwen's label accuracy fell while its MAE improved, because the examples moved three readings just across the 25 % cut-off. Most test images lie near the low end of the range, and several reference values sit just above 25 %. So any shift in bias, in either direction, changes label accuracy more than the actual measurement error. Few-shot effects should therefore be judged on the continuous error, with label accuracy reported alongside it.

**Cost.** Examples doubled the input tokens for Claude, GPT and Qwen, and raised the time per image by 28 s for GPT and 63 s for Claude. For GPT the cost is justified: the error nearly halves and the readings become more consistent. For Claude and Qwen it buys no measurable improvement.

**Implications.** Few-shot prompting should be tested per model, not assumed to help. For the full study, the example set should be extended. It should:

- cover all four classes and uncoated specimens,
- come from specimens not used in the test set,
- show the reasoning for where S was placed as well as the final marking. Adding rationales to demonstrations has been proposed for this kind of task [4], although its benefit is not yet established.

Retrieving the example most similar to each test image is another option [6]. It would have to be tested against the copying risk described above.

### 4.2 Remaining errors come mostly from the image and the threshold

The overlays show that most large errors share one cause: the grey level of the surface, not the model's reading of the image. The BSE images were stitched from tiles of slightly different brightness (AIM mapping). When a button lies on a darker tile, almost every pixel in B falls below the fixed threshold of 114, and any S that covers most of B reads about 80 %. This explains the 25–32 pp over-reads of 008_02 and 014_01 by most models in zero-shot (Fig. 5a). The uncoated specimen 035_01_no_pt is a second case: all eight runs counted a smooth dark ring as resin and read 26.7–45.2 % against a reference of 5.6 % (Fig. 5b). Where the surface was diffuse grey close to the threshold, as in 014_03, the reading depended almost entirely on how much of the surface S covered, and readings ranged from 22.9 % to 69.5 % across models.

On bright, Pt-coated surfaces with distinct dark resin patches, Claude, GPT and Qwen agreed with the reference and with one another within about 3 pp.

> **Fig. 5.** Overlays from every model in both prompting settings: (a) 014_01, a button on a dark mosaic tile; (b) 035_01_no_pt, an uncoated specimen with a dark ring. *Files:* `summary/contact_sheets/original/014_01.jpg`, `summary/contact_sheets/original/035_01_no_pt.jpg`

### 4.3 The fixed threshold: accuracy against robustness

The brightness test (Section 3.4) shows that a fixed threshold makes the result depend on image brightness. We therefore recounted every saved region with three automatic rules (Table 5):

- Otsu's method [7], applied inside B,
- Otsu's method, applied inside S,
- normalising the image to its own zirconia peak before applying T = 114.

All three rules removed the brightness sensitivity almost completely. All three also roughly doubled the error against the reference (10.8–11.1 pp against 5.5 pp). The reason is that the reference was itself measured with a fixed threshold on raw grey values, so only the fixed rule matches it. In addition, Otsu's method assumes a two-peaked histogram, which most label-1 surfaces, being almost entirely zirconia, do not have [8].

**Table 5.** Threshold rules applied to the same drawn regions.

| Rule | MAE vs reference | Shift, brightness ×1.2 | Shift, contrast ×1.2 |
|---|---|---|---|
| Fixed T = 114 (current) | **5.5 pp** | −10.8 pp | +3.3 pp |
| Otsu inside B | 11.1 pp | +0.3 pp | +0.2 pp |
| Otsu inside S | 10.9 pp | 0.0 pp | +0.2 pp |
| Zirconia-peak normalisation | 10.8 pp | 0.0 pp | +3.0 pp |

A robust pipeline therefore needs two changes together. First, the brightness of the mosaic tiles must be corrected at acquisition, for example by background correction as used for BSE phase fractions [9]. Second, the reference must be re-measured with the same automatic threshold rule the pipeline uses, for example a BSE-specific method [10]. Changing the threshold rule alone would trade robustness for agreement with the current reference.

### 4.4 Effect of image downscaling

The images were downscaled 4.6–5.3× from the original TIFFs before analysis. Recounting the same regions on the TIFFs gave readings about 2 pp higher on bright surfaces, because thin dark specks blur to mid-grey and drop out of the count. On very dark surfaces the readings were 10–12 pp lower. This explains the small, consistent under-reading of label-1 images in all models. It also means that differences between models below about 2 pp are not meaningful. Counting pixels on the full-resolution image would remove this bias without changing what the model sees, since the drawn regions can be scaled up exactly.

### 4.5 Choice of model

For accuracy, GPT with examples is the best choice. Qwen without examples is a reasonable local option when images cannot leave the laboratory or cost must be minimal, provided it is protected against over-reading dark surfaces. Claude was fast in zero-shot but less accurate, and gained nothing from examples. Inkling was too slow and failed too often for practical use. On the 32 images without severe imaging artefacts, all four models were already within about 2–4.5 pp of the reference. Larger gains are therefore more likely from fixing the image pipeline than from changing the model.

### 4.6 Limitations

This was a pilot study, with the following limitations:

- **One run per image,** so run-to-run variation is unknown. The rotated copies suggest it can reach several pp for some models.
- **A small, unbalanced test set:** 37 images, with labels 3 and 4 represented by only three images, so the per-class results are indicative only.
- **Few and narrow examples:** three, covering neither label 4 nor uncoated specimens, and two from the same blocks as four test images.
- **A single reference reader,** using a single fixed threshold.
- **Limited robustness test:** 10 source images and two models.
- **Unknown input resolution for the local models:** how far their servers downscale images was not recorded.

### Section 4 in LaTeX

*Notes (not paper text).*

- **Content.** This block is the paper text of 4.1–4.6 above, with the same numbers. One fix: the downscaling in 4.4 is 4.6–5.3×, not "about 5.3×" (corrected in the Markdown too).
- **Labels.** 4.4 defines `sec:downscaling`, which 2.1 refers to. 4.3 refers to `sec:res-robustness` (added to the 3.4 LaTeX) and defines `tab:threshold`. Fig. 5 is `fig:failures`. It uses two images side by side with (a)/(b) in the caption, so no extra package is needed. Copy `014_01.jpg` and `035_01_no_pt.jpg` from `summary/contact_sheets/original/` into `figures/`.
- **Citation keys.** Add these to your `.bib` file. Use the publisher's BibTeX (or Zotero) for the full entries.

| Key | Reference (numbers as in the list below) |
|---|---|
| `zong2025vlicl` | [1] Zong et al. 2025, VL-ICL Bench |
| `doveh2025multimodal` | [2] Doveh et al. 2025 |
| `dossantos2025what` | [3] dos Santos et al. 2025 |
| `huang2025mimicking` | [4] Huang et al. 2025 |
| `baldassini2024what` | [5] Baldassini et al. 2024 |
| `zhou2024visual` | [6] Zhou et al. 2024 |
| `otsu1979` | [7] Otsu 1979 |
| `xing2020automatic` | [8] Xing et al. 2020 |
| `rodrigues2020rolling` | [9] Rodrigues et al. 2020 |
| `wong2005pore` | [10] Wong et al. 2005 |

```latex
\section{Discussion}
\label{sec:discussion}

\subsection{Impact of few-shot prompting}

Three worked examples helped one model substantially and the others little. GPT's
MAE nearly halved, its limits of agreement became the narrowest of all runs, and
its readings became more stable under rotation and mirroring. For Claude and Qwen,
the examples helped on some images and hurt on others, and the net effect was not
significant. This agrees with studies of multimodal in-context learning, which find
that the benefit of demonstrations differs between models and is often small or
absent~\cite{zong2025vlicl,doveh2025multimodal,dossantos2025what}.

\paragraph{The examples changed how the models drew, not how they saw the surface.}
The models do not compute the ratio; they only decide the boundary $B$ and the
search area $S$, and the tool counts the dark pixels. An example can therefore help
only by teaching the model where to put $S$, and Table~\ref{tab:drawing-style} shows
that this is what happened. Each model moved its search area towards the extent
shown in the examples. GPT widened its overly tight $S$, which removed its
systematic under-reading (bias $-3.3 \to -0.5$\,pp). Claude and Qwen narrowed
theirs, which corrected large over-reads on dark surfaces but introduced new
under-reads elsewhere. Examples that show the expected extent of $S$ therefore help
most for a model whose zero-shot extent is consistently wrong, as GPT's was. They
help less for a model whose errors vary in both directions.

\paragraph{Most of the gain for Claude and Qwen came from a few hard images.}
After removing the five hardest images, the examples made Claude and Qwen slightly
worse (Claude 2.67 $\to$ 3.58\,pp, Qwen 2.48 $\to$ 2.88\,pp), while GPT still
improved (3.61 $\to$ 1.92\,pp). For Claude and Qwen, then, the examples corrected a
few large failures and added small errors on the easy majority. GPT was the only
model whose improvement held across the whole test set.

\paragraph{Part of the gain may come from similarity rather than understanding.}
Two of the three examples (012\_01 and 014\_02) are other buttons on the same
zirconia blocks as four test images. On those four images, GPT's MAE fell from 13.3
to 4.5\,pp and Qwen's from 11.8 to 8.4\,pp; on the other 33 images, Qwen barely
changed (4.36 $\to$ 4.12\,pp). Every model's reading of 014\_01 (reference
50.8\,\%) moved towards the 55.1\,\% of its same-block example: GPT from 23.3 to
55.6\,\%, Qwen from 76.5 to 68.1\,\% and Claude from 82.4 to 70.9\,\%. Qwen's reading
of 014\_03 also moved from 36.5\,\% to 56.9\,\%, away from its reference of
46.4\,\%. This fits reports that vision--language models often copy the answers of
similar demonstrations instead of learning the
task~\cite{huang2025mimicking,baldassini2024what}. A related risk is anchoring on
the range of the examples. Their ratios span only 19.9--55.1\,\%, with no label-4
example, and Claude few-shot read the only label-4 image (79.6\,\%) as 60.8\,\%.
With so few images, neither effect can be confirmed. Future examples should come
from specimens not in the test set.

\paragraph{The examples did not make every model more robust.}
On the altered copies, the examples reduced GPT's error (8.67 $\to$ 4.72\,pp) but
increased Qwen's (6.75 $\to$ 8.46\,pp, $p = 0.026$). The rotated and brightened
copies differ more from the three examples than the original images do, and
in-context learning is known to degrade when demonstrations and query differ in
distribution~\cite{huang2025mimicking}. The smaller Qwen model appears more
sensitive to this mismatch than GPT.

\paragraph{Label accuracy can understate or overstate the effect of examples.}
Qwen's label accuracy fell while its MAE improved, because the examples moved three
readings just across the 25\,\% cut-off. Most test images lie near the low end of
the range, and several reference values sit just above 25\,\%. Any shift in bias,
in either direction, therefore changes label accuracy more than the actual
measurement error. Few-shot effects should be judged on the continuous error, with
label accuracy reported alongside it.

\paragraph{Cost.}
Examples doubled the input tokens for Claude, GPT and Qwen, and raised the time per
image by 28\,s for GPT and 63\,s for Claude. For GPT the cost is justified: the
error nearly halves and the readings become more consistent. For Claude and Qwen it
buys no measurable improvement.

\paragraph{Implications.}
Few-shot prompting should be tested per model, not assumed to help. For the full
study, the example set should be extended. It should cover all four classes and
uncoated specimens, come from specimens not used in the test set, and show the
reasoning for where $S$ was placed as well as the final marking. Adding rationales
to demonstrations has been proposed for this kind of task~\cite{huang2025mimicking},
although its benefit is not yet established. Retrieving the example most similar to
each test image is another option~\cite{zhou2024visual}; it would have to be tested
against the copying risk described above.

\subsection{Remaining errors come mostly from the image and the threshold}

The overlays show that most large errors share one cause: the grey level of the
surface, not the model's reading of the image. The BSE images were stitched from
tiles of slightly different brightness (AIM mapping). When a button lies on a darker
tile, almost every pixel in $B$ falls below the fixed threshold of 114, and any $S$
that covers most of $B$ reads about 80\,\%. This explains the 25--32\,pp over-reads
of 008\_02 and 014\_01 by most models in zero-shot (Fig.~\ref{fig:failures}a). The
uncoated specimen 035\_01\_no\_pt is a second case: all eight runs counted a smooth
dark ring as resin and read 26.7--45.2\,\% against a reference of 5.6\,\%
(Fig.~\ref{fig:failures}b). Where the surface was diffuse grey close to the
threshold, as in 014\_03, the reading depended almost entirely on how much of the
surface $S$ covered, and readings ranged from 22.9\,\% to 69.5\,\% across models.

On bright, Pt-coated surfaces with distinct dark resin patches, Claude, GPT and Qwen
agreed with the reference and with one another within about 3\,pp.

\begin{figure*}[tbp]
  \centering
  \includegraphics[width=0.49\textwidth]{figures/014_01.jpg}\hfill
  \includegraphics[width=0.49\textwidth]{figures/035_01_no_pt.jpg}
  \caption{Overlays from every model in both prompting settings. (a)~014\_01, a
           button on a dark mosaic tile. (b)~035\_01\_no\_pt, an uncoated specimen
           with a dark ring.}
  \label{fig:failures}
\end{figure*}

\subsection{The fixed threshold: accuracy against robustness}

The brightness test (Section~\ref{sec:res-robustness}) shows that a fixed threshold
makes the result depend on image brightness. We therefore recounted every saved
region with three automatic rules (Table~\ref{tab:threshold}): Otsu's
method~\cite{otsu1979} applied inside $B$, Otsu's method applied inside $S$, and
normalising the image to its own zirconia peak before applying $T = 114$.

All three rules removed the brightness sensitivity almost completely. All three also
roughly doubled the error against the reference (10.8--11.1\,pp against 5.5\,pp).
The reason is that the reference was itself measured with a fixed threshold on raw
grey values, so only the fixed rule matches it. In addition, Otsu's method assumes a
two-peaked histogram, which most label-1 surfaces, being almost entirely zirconia,
do not have~\cite{xing2020automatic}.

\begin{table}[tbp]
  \centering
  \caption{Threshold rules applied to the same drawn regions.}
  \label{tab:threshold}
  \small
  \setlength{\tabcolsep}{3pt}
  \begin{tabular}{@{}llll@{}}
    \hline
    Rule & MAE vs reference & \multicolumn{2}{l}{Shift under $\times 1.2$} \\
         &                  & brightness & contrast \\
    \hline
    Fixed $T = 114$ (current)   & \textbf{5.5}\,pp & $-10.8$\,pp & $+3.3$\,pp \\
    Otsu inside $B$             & 11.1\,pp         & $+0.3$\,pp  & $+0.2$\,pp \\
    Otsu inside $S$             & 10.9\,pp         & $0.0$\,pp   & $+0.2$\,pp \\
    Zirconia-peak normalisation & 10.8\,pp         & $0.0$\,pp   & $+3.0$\,pp \\
    \hline
  \end{tabular}
\end{table}

A robust pipeline therefore needs two changes together. First, the brightness of
the mosaic tiles must be corrected at acquisition, for example by background
correction as used for BSE phase fractions~\cite{rodrigues2020rolling}. Second, the
reference must be re-measured with the same automatic threshold rule the pipeline
uses, for example a BSE-specific method~\cite{wong2005pore}. Changing the threshold
rule alone would trade robustness for agreement with the current reference.

\subsection{Effect of image downscaling}
\label{sec:downscaling}

The images were downscaled 4.6--5.3$\times$ from the original TIFFs before analysis.
Recounting the same regions on the TIFFs gave readings about 2\,pp higher on bright
surfaces, because thin dark specks blur to mid-grey and drop out of the count. On
very dark surfaces the readings were 10--12\,pp lower. This explains the small,
consistent under-reading of label-1 images in all models. It also means that
differences between models below about 2\,pp are not meaningful. Counting pixels on
the full-resolution image would remove this bias without changing what the model
sees, since the drawn regions can be scaled up exactly.

\subsection{Choice of model}

For accuracy, GPT with examples is the best choice. Qwen without examples is a
reasonable local option when images cannot leave the laboratory or cost must be
minimal, provided it is protected against over-reading dark surfaces. Claude was
fast in zero-shot but less accurate, and gained nothing from examples. Inkling was
too slow and failed too often for practical use. On the 32 images without severe
imaging artefacts, all four models were already within about 2--4.5\,pp of the
reference. Larger gains are therefore more likely from fixing the image pipeline
than from changing the model.

\subsection{Limitations}

This was a pilot study, with the following limitations:
\begin{itemize}
  \item \emph{One run per image}, so run-to-run variation is unknown. The rotated
        copies suggest it can reach several pp for some models.
  \item \emph{A small, unbalanced test set}: 37 images, with labels 3 and 4
        represented by only three images, so the per-class results are indicative
        only.
  \item \emph{Few and narrow examples}: three, covering neither label 4 nor uncoated
        specimens, and two from the same blocks as four test images.
  \item \emph{A single reference reader}, using a single fixed threshold.
  \item \emph{Limited robustness test}: 10 source images and two models.
  \item \emph{Unknown input resolution for the local models}: how far their server
        downscales images was not recorded.
\end{itemize}
```

---

## References

1. Zong, Y. et al. (2025). [VL-ICL Bench: The Devil in the Details of Multimodal In-Context Learning](https://consensus.app/papers/details/w:18c2dc3a-d707-465b-8b7e-151a7cfef58a/?utm_source=claude_desktop). *ICLR*.
2. Doveh, S. et al. (2025). [Towards Multimodal In-context Learning for Vision and Language Models](https://consensus.app/papers/details/w:9df7d6e0-204c-4774-b0ca-78d35e43b4e2/?utm_source=claude_desktop). *Lecture Notes in Computer Science*.
3. dos Santos, G. O. et al. (2025). [What do vision-language models see in the context? Investigating multimodal in-context learning](https://consensus.app/papers/details/w:c7bb741f-7af8-4146-83c9-a09dbe9108b9/?utm_source=claude_desktop). *arXiv*.
4. Huang, C. et al. (2025). [Mimicking or Reasoning: Rethinking Multi-Modal In-Context Learning in Vision-Language Models](https://consensus.app/papers/details/w:a079d464-6e7d-4fc2-b89c-29176ec5f33c/?utm_source=claude_desktop). *arXiv*.
5. Baldassini, F. B. et al. (2024). [What Makes Multimodal In-Context Learning Work?](https://consensus.app/papers/details/w:5509908a-6525-419d-a2a6-7fa39e39eda4/?utm_source=claude_desktop). *CVPR Workshops*.
6. Zhou, Y. et al. (2024). [Visual In-Context Learning for Large Vision-Language Models](https://consensus.app/papers/details/w:27ccf613-f487-4f65-a817-8689d8d644b5/?utm_source=claude_desktop). *Findings of ACL*.
7. Otsu, N. (1979). [A Threshold Selection Method from Gray-Level Histograms](https://consensus.app/papers/details/w:e20bfb12-4fc7-4971-ad00-632ba776b827/?utm_source=claude_desktop). *IEEE Trans. Systems, Man, and Cybernetics*.
8. Xing, J. et al. (2020). [Automatic thresholding using a modified valley emphasis](https://consensus.app/papers/details/w:966fd17b-8d00-4ab4-b7ca-51a6262942df/?utm_source=claude_desktop). *IET Image Processing*.
9. Rodrigues, M. C. M. et al. (2020). [Application of the rolling ball algorithm to measure phase volume fraction from backscattered electron images](https://consensus.app/papers/details/w:5eeb96ca-6e69-47ec-bebd-3079fe800460/?utm_source=claude_desktop). *Materials Characterization*.
10. Wong, H. S. et al. (2005). [Pore segmentation of cement-based materials from backscattered electron images](https://consensus.app/papers/details/w:13a42cfd-885e-4c14-9549-5a0397d9aaab/?utm_source=claude_desktop). *Cement and Concrete Research*.
11. Bland, J. M. & Altman, D. G. (1986). Statistical methods for assessing agreement between two methods of clinical measurement. *The Lancet*.
