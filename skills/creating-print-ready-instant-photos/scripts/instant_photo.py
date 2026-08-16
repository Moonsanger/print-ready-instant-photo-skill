"""Instant photo helpers."""

import json
import math
from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path


@dataclass(frozen=True)
class Box:
    left: int
    top: int
    right: int
    bottom: int

    @property
    def width(self) -> int:
        return self.right - self.left

    @property
    def height(self) -> int:
        return self.bottom - self.top

    def contains(self, other: "Box") -> bool:
        return (
            self.left <= other.left
            and self.top <= other.top
            and self.right >= other.right
            and self.bottom >= other.bottom
        )


@dataclass(frozen=True)
class CropCandidate:
    box: Box
    removed_fraction: float


@dataclass(frozen=True)
class OutpaintPlan:
    canvas_size: tuple[int, int]
    source_box: Box
    added_fraction: float


@dataclass(frozen=True)
class LayoutChoice:
    profile_id: str
    orientation: str
    crop: CropCandidate | None
    outpaint: OutpaintPlan
    score: float


def mm_to_px(mm: float, dpi: int = 300) -> int:
    pixels = Decimal(str(mm)) * Decimal(dpi) / Decimal("25.4")
    return int(pixels.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def load_profiles(path: Path) -> dict[str, dict]:
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def physical_pixels(profile: dict, dpi: int = 300) -> tuple[int, int]:
    width_mm, height_mm = profile["outer_mm"]
    return mm_to_px(width_mm, dpi), mm_to_px(height_mm, dpi)


def _clamp(value: int, lower: int, upper: int) -> int:
    return max(lower, min(value, upper))


def build_crop_candidate(
    source_size: tuple[int, int],
    target_ratio: float,
    focal_point: tuple[int, int],
    protected_boxes: list[Box],
) -> CropCandidate | None:
    source_width, source_height = source_size
    decimal_width = Decimal(source_width)
    decimal_height = Decimal(source_height)
    decimal_ratio = Decimal(str(target_ratio))
    source_ratio = decimal_width / decimal_height

    if source_ratio > decimal_ratio:
        crop_width_exact = decimal_height * decimal_ratio
        crop_height_exact = decimal_height
    else:
        crop_width_exact = decimal_width
        crop_height_exact = decimal_width / decimal_ratio

    removed_fraction_exact = Decimal(1) - (
        crop_width_exact * crop_height_exact / (decimal_width * decimal_height)
    )
    if removed_fraction_exact > Decimal("0.10"):
        return None

    crop_width = round(crop_width_exact)
    crop_height = round(crop_height_exact)
    focal_x, focal_y = focal_point
    left = _clamp(round(focal_x - crop_width / 2), 0, source_width - crop_width)
    top = _clamp(round(focal_y - crop_height / 2), 0, source_height - crop_height)
    box = Box(left, top, left + crop_width, top + crop_height)

    if not all(box.contains(protected) for protected in protected_boxes):
        return None
    return CropCandidate(box=box, removed_fraction=float(removed_fraction_exact))


def build_outpaint_plan(
    source_size: tuple[int, int],
    target_ratio: float,
    focal_point: tuple[int, int],
) -> OutpaintPlan:
    source_width, source_height = source_size
    source_ratio = source_width / source_height

    if source_ratio > target_ratio:
        canvas_width = source_width
        canvas_height = math.ceil(source_width / target_ratio)
    else:
        canvas_width = math.ceil(source_height * target_ratio)
        canvas_height = source_height

    focal_x, focal_y = focal_point
    left = _clamp(
        round(canvas_width / 2 - focal_x), 0, canvas_width - source_width
    )
    top = _clamp(
        round(canvas_height / 2 - focal_y), 0, canvas_height - source_height
    )
    source_box = Box(
        left, top, left + source_width, top + source_height
    )
    source_area = source_width * source_height
    added_fraction = (canvas_width * canvas_height - source_area) / source_area
    return OutpaintPlan(
        canvas_size=(canvas_width, canvas_height),
        source_box=source_box,
        added_fraction=added_fraction,
    )


def _oriented_image_mm(
    profile: dict, orientation: str
) -> tuple[float, float]:
    _, _, width_mm, height_mm = profile["image_rect_mm"]
    short_side, long_side = sorted((width_mm, height_mm))
    if orientation == "portrait":
        return short_side, long_side
    return long_side, short_side


def _source_supplies_ppi(
    source_size: tuple[int, int],
    profile: dict,
    orientation: str,
    minimum_ppi: int,
) -> bool:
    width_mm, height_mm = _oriented_image_mm(profile, orientation)
    required_size = mm_to_px(width_mm, minimum_ppi), mm_to_px(
        height_mm, minimum_ppi
    )
    return all(actual >= required for actual, required in zip(source_size, required_size))


def choose_profile(
    source_size: tuple[int, int],
    profiles: dict[str, dict],
    subject_count: int,
    min_source_ppi: int,
) -> LayoutChoice:
    focal_point = source_size[0] // 2, source_size[1] // 2
    choices: dict[str, LayoutChoice] = {}

    for profile_id, profile in profiles.items():
        orientation_choices = []
        for orientation in ("portrait", "landscape"):
            image_width_mm, image_height_mm = _oriented_image_mm(
                profile, orientation
            )
            target_ratio = image_width_mm / image_height_mm
            crop = build_crop_candidate(
                source_size, target_ratio, focal_point, []
            )
            outpaint = build_outpaint_plan(
                source_size, target_ratio, focal_point
            )
            score = min(
                crop.removed_fraction if crop is not None else math.inf,
                outpaint.added_fraction,
            )
            if (
                profile_id == "instax-wide"
                and source_size[0] > source_size[1]
                and subject_count >= 3
            ):
                score -= 0.08
            orientation_choices.append(
                LayoutChoice(
                    profile_id=profile_id,
                    orientation=orientation,
                    crop=crop,
                    outpaint=outpaint,
                    score=score,
                )
            )
        choices[profile_id] = min(
            orientation_choices,
            key=lambda choice: (choice.score, choice.orientation != "portrait"),
        )

    classic = choices.get("polaroid-classic")
    go = choices.get("polaroid-go")
    if classic is not None and go is not None:
        classic_has_ppi = _source_supplies_ppi(
            source_size,
            profiles[classic.profile_id],
            classic.orientation,
            min_source_ppi,
        )
        go_has_ppi = _source_supplies_ppi(
            source_size,
            profiles[go.profile_id],
            go.orientation,
            min_source_ppi,
        )
        if not classic_has_ppi and go_has_ppi:
            del choices["polaroid-classic"]
        else:
            del choices["polaroid-go"]

    tie_order = {
        "instax-mini": 0,
        "instax-square": 1,
        "instax-wide": 2,
        "polaroid-classic": 3,
        "polaroid-go": 4,
    }
    return min(
        choices.values(),
        key=lambda choice: (choice.score, tie_order[choice.profile_id]),
    )
