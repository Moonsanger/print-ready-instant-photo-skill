"""Instant photo helpers."""

import hashlib
import json
import math
import random
from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP
from io import BytesIO
from pathlib import Path

from PIL import (
    Image,
    ImageChops,
    ImageCms,
    ImageDraw,
    ImageEnhance,
    ImageFilter,
    ImageOps,
)


FRESH_FILM = {
    "instax": {
        "color": 1.04,
        "contrast": 0.98,
        "sharpness": 0.96,
        "grain_opacity": 0.025,
    },
    "polaroid": {
        "color": 0.97,
        "contrast": 0.94,
        "sharpness": 0.90,
        "grain_opacity": 0.035,
    },
}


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


@dataclass(frozen=True)
class SubjectLimits:
    max_subject_ev: float = 0.3
    max_local_contrast: float = 0.08
    max_background_desaturation: float = 0.05
    max_edge_ev: float = 0.2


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


def recomposite_source(
    canvas: Image.Image, source: Image.Image, box: Box
) -> Image.Image:
    result = canvas.convert("RGB").copy()
    result.paste(source.convert("RGB"), (box.left, box.top))
    return result


def _bounded_adjustment(value: float, maximum: float) -> float:
    return max(0.0, min(float(value), maximum))


def _focal_mask(size: tuple[int, int], focal_point: tuple[int, int]) -> Image.Image:
    width, height = size
    focal_x = _clamp(round(focal_point[0]), 0, width - 1)
    focal_y = _clamp(round(focal_point[1]), 0, height - 1)
    radius_x = max(1, round(width * 0.22))
    radius_y = max(1, round(height * 0.22))
    mask = Image.new("L", size, 0)
    ImageDraw.Draw(mask).ellipse(
        (
            focal_x - radius_x,
            focal_y - radius_y,
            focal_x + radius_x,
            focal_y + radius_y,
        ),
        fill=255,
    )
    return mask.filter(ImageFilter.GaussianBlur(max(1.0, min(size) * 0.18)))


def apply_subject_emphasis(
    image: Image.Image,
    focal_point: tuple[int, int],
    subject_ev: float = 0.0,
    local_contrast: float = 0.0,
    background_desaturation: float = 0.0,
    edge_ev: float = 0.0,
    limits: SubjectLimits | None = None,
) -> Image.Image:
    hard_limits = SubjectLimits()
    limits = limits or hard_limits
    subject_ev = _bounded_adjustment(
        subject_ev, min(limits.max_subject_ev, hard_limits.max_subject_ev)
    )
    local_contrast = _bounded_adjustment(
        local_contrast,
        min(limits.max_local_contrast, hard_limits.max_local_contrast),
    )
    background_desaturation = _bounded_adjustment(
        background_desaturation,
        min(
            limits.max_background_desaturation,
            hard_limits.max_background_desaturation,
        ),
    )
    edge_ev = _bounded_adjustment(
        edge_ev, min(limits.max_edge_ev, hard_limits.max_edge_ev)
    )

    result = image.convert("RGB")
    if not any((subject_ev, local_contrast, background_desaturation, edge_ev)):
        return result.copy()

    focal_mask = _focal_mask(result.size, focal_point)
    emphasized = ImageEnhance.Brightness(result).enhance(2**subject_ev)
    emphasized = ImageEnhance.Contrast(emphasized).enhance(1 + local_contrast)
    result = Image.composite(emphasized, result, focal_mask)

    outer_mask = ImageChops.invert(focal_mask)
    if background_desaturation:
        desaturated = ImageEnhance.Color(result).enhance(
            1 - background_desaturation
        )
        result = Image.composite(desaturated, result, outer_mask)
    if edge_ev:
        darkened = ImageEnhance.Brightness(result).enhance(2 ** (-edge_ev))
        result = Image.composite(darkened, result, outer_mask)
    return result


def apply_film_style(image: Image.Image, style: str | dict) -> Image.Image:
    style_name = style["style"] if isinstance(style, dict) else style
    settings = FRESH_FILM[style_name]
    source = image.convert("RGB")
    rendered = ImageEnhance.Color(source).enhance(settings["color"])
    rendered = ImageEnhance.Contrast(rendered).enhance(settings["contrast"])
    rendered = ImageEnhance.Sharpness(rendered).enhance(settings["sharpness"])

    digest = hashlib.sha256(source.tobytes()).digest()
    grain_bytes = random.Random(int.from_bytes(digest, "big")).randbytes(
        source.width * source.height
    )
    grain = Image.frombytes("L", source.size, grain_bytes).convert("RGB")
    return Image.blend(rendered, grain, settings["grain_opacity"])


def _paper_texture(size: tuple[int, int], profile: dict) -> Image.Image:
    seed_material = json.dumps(profile, sort_keys=True).encode("utf-8")
    seed = int.from_bytes(hashlib.sha256(seed_material).digest(), "big")
    noise = random.Random(seed).randbytes(size[0] * size[1])
    levels = bytes(245 + value % 5 for value in range(256))
    luminance = Image.frombytes("L", size, noise.translate(levels))
    return luminance.convert("RGB")


def compose_paper(
    photo: Image.Image, profile: dict, dpi: int = 300
) -> Image.Image:
    canvas = _paper_texture(physical_pixels(profile, dpi), profile)
    x_mm, y_mm, width_mm, height_mm = profile["image_rect_mm"]
    image_box = (
        mm_to_px(x_mm, dpi),
        mm_to_px(y_mm, dpi),
        mm_to_px(width_mm, dpi),
        mm_to_px(height_mm, dpi),
    )
    fitted = ImageOps.fit(
        photo.convert("RGB"),
        image_box[2:],
        method=Image.Resampling.LANCZOS,
        centering=(0.5, 0.5),
    )
    canvas.paste(fitted, image_box[:2])
    return canvas


def compose_preview_scene(
    print_image: Image.Image, long_edge: int = 1600
) -> Image.Image:
    if long_edge <= 0:
        raise ValueError("long_edge must be positive")

    source = print_image.convert("RGB")
    if source.width >= source.height:
        canvas_size = (long_edge, round(long_edge * 0.8))
    else:
        canvas_size = (round(long_edge * 0.8), long_edge)
    canvas = Image.new("RGB", canvas_size, (222, 222, 220))

    scale = min(
        canvas.width * 0.72 / source.width,
        canvas.height * 0.72 / source.height,
    )
    paper_size = (
        max(1, round(source.width * scale)),
        max(1, round(source.height * scale)),
    )
    paper = source.resize(paper_size, Image.Resampling.LANCZOS)
    left = (canvas.width - paper.width) // 2
    top = (canvas.height - paper.height) // 2

    shadow_mask = Image.new("L", canvas_size, 0)
    shadow_offset = max(3, round(long_edge * 0.012))
    ImageDraw.Draw(shadow_mask).rounded_rectangle(
        (
            left + shadow_offset,
            top + shadow_offset,
            left + paper.width + shadow_offset,
            top + paper.height + shadow_offset,
        ),
        radius=max(2, round(long_edge * 0.006)),
        fill=75,
    )
    shadow_mask = shadow_mask.filter(
        ImageFilter.GaussianBlur(max(2.0, long_edge * 0.012))
    )
    shadow = Image.new("RGB", canvas_size, (90, 90, 90))
    canvas = Image.composite(shadow, canvas, shadow_mask)
    canvas.paste(paper, (left, top))
    return canvas


def _srgb_profile_bytes() -> bytes:
    return ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()


def save_print(photo: Image.Image, profile: dict, output: Path) -> None:
    canvas = compose_paper(photo, profile, dpi=300).convert("RGB")
    canvas.save(
        output,
        format="JPEG",
        quality=95,
        subsampling=0,
        dpi=(300, 300),
        icc_profile=_srgb_profile_bytes(),
    )


def save_preview(print_image: Image.Image, output: Path) -> None:
    preview = compose_preview_scene(print_image, long_edge=1600)
    preview.convert("RGB").save(
        output,
        format="JPEG",
        quality=92,
        subsampling=0,
        icc_profile=_srgb_profile_bytes(),
    )


def _is_srgb_profile(profile_bytes: bytes) -> bool:
    try:
        profile = ImageCms.ImageCmsProfile(BytesIO(profile_bytes))
        color_space = profile.profile.xcolor_space.strip().casefold()
        identifiers = " ".join(
            (
                ImageCms.getProfileName(profile),
                ImageCms.getProfileDescription(profile),
            )
        ).casefold()
    except (OSError, TypeError, ValueError):
        return False
    return color_space == "rgb" and "srgb" in identifiers


def verify_export(path: Path, profile: dict, kind: str) -> list[str]:
    if kind not in {"print", "preview"}:
        raise ValueError("kind must be 'print' or 'preview'")

    errors: list[str] = []
    path = Path(path)
    with Image.open(path) as image:
        if kind == "print" and image.size != physical_pixels(profile):
            errors.append("wrong print dimensions")
        if image.mode != "RGB":
            errors.append("output must be RGB")
        if "A" in image.getbands():
            errors.append("output must not contain alpha")
        if kind == "print":
            icc_profile = image.info.get("icc_profile")
            if not icc_profile:
                errors.append("missing sRGB profile")
            elif not _is_srgb_profile(icc_profile):
                errors.append("output profile must be sRGB")
        if kind == "print" and any(
            abs(value - 300) >= 1 for value in image.info.get("dpi", (0, 0))
        ):
            errors.append("wrong print DPI")

    filename = path.name.lower()
    if kind == "print" and "print-300ppi" not in filename:
        errors.append("print filename missing print-300ppi marker")
    if kind == "preview" and "preview" not in filename:
        errors.append("preview filename missing preview marker")
    return errors
