from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class ReadingVariation(BaseModel):
    """Area ratios when a conflicting region is left out or included."""

    conservative_percent: float | None = Field(
        description="Area ratio (%) with conflicting regions excluded; null if there is no conflict."
    )
    expanded_percent: float | None = Field(
        description="Area ratio (%) with conflicting regions included; null if there is no conflict."
    )


class CohesiveResult(BaseModel):
    """Cohesive-failure reading for one fracture surface. Use null for a missing value."""

    # Small models often write "007" as 7; accept that and keep it as a string.
    model_config = ConfigDict(coerce_numbers_to_str=True)

    sample: str = Field(description="Specimen number, e.g. '007'.")
    cylinder: str = Field(description="Resin button number, e.g. '01'.")
    diameter_mm: float | None = Field(description="Button diameter (mm), if provided.")
    maximum_load_N: float | None = Field(description="Maximum load (N), if provided.")
    bonded_area_mm2: float | None = Field(description="Bonded area (mm²), if provided.")
    SBS_MPa: float | None = Field(description="Shear bond strength (MPa), if provided.")
    cohesive_area_mm2: float | None = Field(
        description="bonded_area_mm2 × unrounded whole-surface area ratio / 100; null if no bonded area."
    )
    SEM_image: str = Field(description="File name of the input image.")
    analysis_image: str | None = Field(
        description="Overlay path returned by save_analysis_image (e.g. '007_01/<model>/overlay.png'); null if not saved."
    )
    circle_pixels: int | None = Field(description="N(B): pixels inside the bonding boundary.")
    visible_pixels: int | None = Field(description="N(V): visible pixels inside B.")
    dark_pixels: int | None = Field(description="N(C): measured cohesive-failure pixels.")
    dark_percent: float | None = Field(description="Measured visible-area ratio (%) = 100 × N(C) / N(V).")
    cohesive_area_ratio_percent: float | None = Field(description="Whole-surface area ratio (%).")
    label: Literal[1, 2, 3, 4] | None = Field(
        description="Class of cohesive_area_ratio_percent: 1 <25%, 2 25–50%, 3 50–75%, 4 ≥75%."
    )
    calculation_method: Literal["whole surface measured", "estimated from visible-area ratio"]
    threshold_T: int = Field(description="Always 114.")
    occlusion_ratio_percent: float | None = Field(
        description="100 × [N(B) − N(V)] / N(B); null if nothing is hidden."
    )
    occlusion_location: str | None = Field(description="Where the hidden part is; null if nothing is hidden.")
    reading_variation: ReadingVariation
    roi_rationale: str = Field(description="Why the reference patches and search area S were chosen.")
    review_locations: list[str] = Field(description="Locations a person should check.")
