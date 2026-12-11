# Instructions for Reading Cohesive-Failure Area Ratio on SEM–BSE Fracture Surfaces

3Y-TZP zirconia was sandblasted, a 10-MDP primer and a universal bonding agent were applied, and flowable composite resin was bonded to it. After shear bond strength testing, the original SEM–BSE TIFFs were acquired. Analyze them by specimen number and resin button number, and calculate, using original pixels, the area ratio (%) that the cohesive-failure region occupies within the total bonded area of the resin button.

## BSE/EDS reading basis of this study

Atomic-number contrast (Z-contrast) in the BSE images was used to distinguish the boundary between residual resin and exposed zirconia. Specimens were coated with platinum (Pt) for 2 minutes using an ion sputter coater (Q150T S, Quorum), and the entire fracture surface was imaged with the AIM function of a tabletop SEM (Phenom XL G3, Thermo Scientific) (low vacuum 10 Pa, accelerating voltage 10 kV). For images whose file name contains "no pt", record this and read them based on the original contrast.

Regions showing contrast differences in the BSE images were analyzed for elemental composition at 10 kV using FE-SEM (Apreo S, Thermo Fisher Scientific) and EDS (XFlash 6160, Bruker Nano GmbH), and the data were processed with ESPRIT.

- **BSE/EDS reading criterion.** Based on the EDS results of this study, interpret relatively dark areas in the BSE image as residual-resin candidates and bright areas as exposed-zirconia candidates, and use this to define the search area S. Within S, count pixels whose uncorrected 8-bit original grey value is 114 or less as the cohesive-failure region.

**Colors in the reference examples and the test input**

The test input is an original 8-bit greyscale SEM–BSE TIFF (grey values 0–255) with no color markings. If reference examples are available, they are used to learn the criteria for identifying the bonding boundary and residual resin. Read the regions of each test image directly from that original.

- **PNG input.** The original TIFFs were converted to PNG, and the image you receive is that PNG, not the TIFF. During conversion, the instrument's info bar at the bottom was cropped off, the image was center-cropped to a square, and the square was resized to 1536 × 1536 pixels. The PNG is still 8-bit greyscale (grey values 0–255), so apply the threshold T = 114 to the PNG's grey values. Wherever these instructions refer to the original TIFF, its pixels or its resolution, use the PNG, its pixels and its resolution. If the center crop cut off part of the bonded area, treat that part as the missing area M.

- **Yellow line — total bonded area (denominator).** The yellow line is the boundary of the small inner resin button. Include all pixels inside the line in the denominator, and exclude the large outer circle.
- **Red — cohesive-failure region (numerator).** The region the researcher marked as cohesive failure. Count the pixels within the total bonded area that belong to this class as the numerator.
- **Light blue — remaining part of the search area.** The part of the search area manually defined in QuPath that was not classified as red. The full search area is the union of red and light blue, and only red pixels are included in the numerator.
- **Pixel counting for test images.** Create new masks from the regions read in that original, and count the numerator and denominator pixels separately at the original resolution.

## Step-by-step reading procedure
**1. Define the total bonded area and the actual observed area.**

- **Total bonded area B (bonded area)** is defined as the inside of the inner bonding boundary of the resin button. Exclude the large outer circle.
- **If the boundary is only partly visible**, fit a circle or ellipse to the multiple observable arcs. Record which arcs were used to estimate the full boundary.
- **Actual observed area V (visible area)** is the part of B in which SEM pixels of the specimen are visible. Mark parts not visible because of image cropping or the instrument's info bar separately as the **missing area M (missing area)**.

**2. Read cohesive-failure candidates region by region.**

- **Defining the search area S (search area).** Within the inner bonding boundary of each test PNG, select small regions (reference patches) representing a residual-resin candidate and an exposed-zirconia candidate. Compare the brightness distribution and surface morphology of that image and directly decide the range S in which to check for residual resin.
- **Reading cohesive-failure candidates.** Record the coordinates and brightness of the reference patches and define the search area S. Within S, apply the same original brightness threshold T (threshold) to all images. Apply the same criterion to linear dark areas, band-shaped dark areas and dark areas adjacent to bright areas.
- **Reading record.** Describe regions with ambiguous boundaries by their observed morphology, e.g. "linear dark area adjacent to a bright line". Record the location and brightness basis of the regions used for include/exclude decisions. Do not conclude the surface height or the cause of shading from the arrangement of bright and dark areas alone.

**3. Calculate the representative area ratio and the variation due to reading.**

- **Common threshold T = 114.** This value is the median of the thresholds estimated from the red and light-blue markings of the 7 reference examples and their corresponding originals. Use the uncorrected 8-bit original grey value for all images, and do not change T based on reference-patch brightness or on area ratios from previous readers.
- **Creating the representative mask C (cohesive failure area) of the cohesive-failure region.** Include in C only pixels whose original grey value is 114 or less (0–114) within the search area S best supported by the observational evidence. In the formulas below, N(X) is the number of pixels in region X.
- **When the entire bonded surface is visible:** whole-surface representative area ratio (%) = 100 × N(C) / N(B).
- **When readings of some regions conflict:** keep B and T fixed, and create a conservative mask that excludes the region and an expanded mask that includes it. Add to the expanded mask only pixels that meet the brightness criterion. Report both area ratios together with the representative value. If there is no basis for preferring either interpretation, present both values and the locations to check, and do not use an arbitrary average as the representative value.
- **When part of the bonded surface is hidden:** calculate the measured visible-area ratio (%) = 100 × N(C) / N(V). Assuming residual resin is distributed in the hidden part at the same ratio as in the visible part, record this value as an estimate of the whole-surface area ratio. Keep the missing area M marked as is in the masks, and include in C only pixels actually observed.
- **Occlusion record.** Record the location of the hidden part. If the full bonding boundary can be estimated, also record occlusion ratio (%) = 100 × [N(B) − N(V)] / N(B). If part of the boundary line is blurred but the specimen surface inside it is fully visible, use the whole-surface formula.
- **Label.** Classify the whole-surface area ratio: 1 = under 25%, 2 = 25–50%, 3 = 50–75%, 4 = 75% or more.

**4. Verify and save the results.**

Use the original SEM–BSE PNGs only as analysis input. The final outputs are the following two items.

1. **Analysis image (PNG).** Call the `save_analysis_image` tool with the boundary of B (`bonded_boundary`), the shapes whose union is S (`search_area`) and any regions with conflicting readings (`conflict_regions`), all in pixel coordinates of the input PNG (origin at the top-left, x to the right, y downwards). Parts of B that were cropped off may lie outside the image. The tool overlays the regions in color at the same resolution and coordinates as the original and saves it as `overlay.png`: the yellow line is the boundary of B, red is C, light blue is the part of S excluding C, orange outlines the regions with conflicting readings, and a magenta band marks the image edge where B continues into the missing area. Check the overlay the tool returns, and call it again with corrected shapes if a region is in the wrong place; the last call is final.

2. **JSON data.** Return the result for this fracture surface (specimen number · resin button number) as a single JSON object. Record the input PNG file name in `SEM_image` and the `analysis_image` path returned by the tool in `analysis_image`.

- **Pixel verification.** The tool saves the B, S and C masks at the original resolution together with the analysis image, re-opens the saved masks, confirms C ⊆ S ⊆ V ⊆ B and recounts the pixels of each mask. Copy its counts, ratios, `calculation_method`, `label` and `reading_variation` into the JSON values.
- **JSON fields.** Use exactly the keys of the JSON schema given with this request.

- **Results and reading record.** Record N(B) in `circle_pixels`, N(V) in `visible_pixels`, the measured N(C) in `dark_pixels`, and the measured visible-area ratio in `dark_percent`. Enter the whole-surface area ratio in `cohesive_area_ratio_percent`, its class in `label`, and set `calculation_method` to "whole surface measured" or "estimated from visible-area ratio". Record the occlusion ratio and location in `occlusion_ratio_percent` and `occlusion_location`, the conservative and expanded area ratios in `reading_variation`, the ROI selection rationale in `roi_rationale`, and the locations to check in `review_locations`. Enter 114 in `threshold_T`. Use `null` for a missing value and `0` only for a measured value of 0.
- **Area conversion.** `cohesive_area_mm2` = provided `bonded_area_mm2` × unrounded whole-surface area ratio (%) / 100. If the whole-surface area ratio is an estimate, the same `calculation_method` applies to the converted area. If no bonded area is provided, leave both as `null`.
<!-- - **Output format.** Reply with the JSON object only: no text before or after it. -->
