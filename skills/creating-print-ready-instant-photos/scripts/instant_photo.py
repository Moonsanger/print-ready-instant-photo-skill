"""Instant photo helpers and the manifest-driven command-line workflow."""

import argparse
import hashlib
import json
import math
import random
import sys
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

PAPER_MM = {"a4": (210.0, 297.0), "6x4": (152.4, 101.6)}
SAFE_MARGIN_MM = 5.0
CUT_MARK_MM = 3.0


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


def make_device_image(photo: Image.Image, profile: dict) -> Image.Image:
    """Create a fixed-raster device copy where the format defines one."""
    device_pixels = profile["device_pixels"]
    if device_pixels is None:
        raise ValueError("no fixed device raster profile")
    return ImageOps.fit(
        photo.convert("RGB"),
        tuple(device_pixels),
        method=Image.Resampling.LANCZOS,
    )


def _draw_cut_marks(
    draw: ImageDraw.ImageDraw, left: int, top: int, width: int, height: int, cut: int
) -> None:
    """Draw four crop-mark corners wholly outside a print rectangle."""
    color = (32, 32, 32)
    inset = max(1, cut // 4)
    right = left + width
    bottom = top + height
    outer_left = left - cut
    outer_top = top - cut
    outer_right = right + cut
    outer_bottom = bottom + cut
    for horizontal, vertical in (
        ((outer_left, outer_top, left - inset, outer_top), (outer_left, outer_top, outer_left, top - inset)),
        ((right + inset, outer_top, outer_right, outer_top), (outer_right, outer_top, outer_right, top - inset)),
        ((outer_left, outer_bottom, left - inset, outer_bottom), (outer_left, bottom + inset, outer_left, outer_bottom)),
        ((right + inset, outer_bottom, outer_right, outer_bottom), (outer_right, bottom + inset, outer_right, outer_bottom)),
    ):
        draw.line(horizontal, fill=color)
        draw.line(vertical, fill=color)


def make_print_sheet(prints: list[Image.Image], paper: str) -> Image.Image:
    """Pack print fronts into predictable rows with a clear cutting allowance."""
    if paper not in PAPER_MM:
        raise ValueError("paper must be 'a4' or '6x4'")
    if not prints:
        raise ValueError("at least one print is required")

    page_size = tuple(mm_to_px(measurement) for measurement in PAPER_MM[paper])
    sheet = Image.new("RGB", page_size, (248, 247, 244))
    safe_margin = mm_to_px(SAFE_MARGIN_MM)
    cut = mm_to_px(CUT_MARK_MM)
    # The print itself stays within the safe margin.  Marks intentionally
    # extend outward from it, so they do not consume printable photo area.
    left_limit = safe_margin
    top_limit = safe_margin
    right_limit = sheet.width - safe_margin
    bottom_limit = sheet.height - safe_margin
    x = left_limit
    y = top_limit
    row_height = 0
    draw = ImageDraw.Draw(sheet)

    for print_front in prints:
        front = print_front.convert("RGB")
        width, height = front.size
        if width > right_limit - left_limit or height > bottom_limit - top_limit:
            raise ValueError("print does not fit on selected paper")
        if x + width > right_limit:
            x = left_limit
            y += row_height + (2 * cut)
            row_height = 0
        if y + height > bottom_limit:
            raise ValueError("prints do not fit on selected paper")
        sheet.paste(front, (x, y))
        _draw_cut_marks(draw, x, y, width, height, cut)
        x += width + (2 * cut)
        row_height = max(row_height, height)

    sheet.info["dpi"] = (300, 300)
    return sheet


def make_generic_back(profile: dict, dpi: int = 300) -> Image.Image:
    """Create a neutral, unbranded reverse side with only quiet paper texture."""
    size = physical_pixels(profile, dpi)
    seed = hashlib.sha256(
        json.dumps(profile["outer_mm"], separators=(",", ":")).encode("utf-8")
    ).digest()
    noise = random.Random(int.from_bytes(seed, "big")).randbytes(size[0] * size[1])
    red = bytes(246 + value % 5 for value in noise)
    green = bytes(value - 1 for value in red)
    blue = bytes(value - 3 for value in red)
    back = Image.merge(
        "RGB",
        (
            Image.frombytes("L", size, red),
            Image.frombytes("L", size, green),
            Image.frombytes("L", size, blue),
        ),
    )
    back.info["dpi"] = (dpi, dpi)
    return back


MANIFEST_VERSION = 1
HASH_CHUNK_SIZE = 1024 * 1024


def sha256_file(path: Path) -> str:
    """Return a source-file digest without loading the whole file into memory."""
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        while chunk := handle.read(HASH_CHUNK_SIZE):
            digest.update(chunk)
    return digest.hexdigest()


def _normalized_source(path: Path) -> Image.Image:
    """Load an EXIF-normalized copy while leaving the source file untouched."""
    with Image.open(path) as opened:
        return ImageOps.exif_transpose(opened).convert("RGB").copy()


def inspect_one(path: Path) -> dict:
    path = Path(path)
    source_sha256: str | None = None
    try:
        source_sha256 = sha256_file(path)
        normalized = _normalized_source(path)
        return {
            "source": str(path),
            "status": "ready",
            "error": None,
            "normalized_size": list(normalized.size),
            "source_sha256": source_sha256,
        }
    except (OSError, ValueError) as exc:
        return {
            "source": str(path),
            "status": "error",
            "error": str(exc),
            "normalized_size": None,
            "source_sha256": source_sha256,
        }


def _write_json(path: Path, value: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _parse_pair(value: str) -> tuple[int, int]:
    try:
        first, second = (int(part) for part in value.split(","))
    except ValueError as exc:
        raise ValueError("expected X,Y") from exc
    return first, second


def _parse_box(value: str) -> Box:
    try:
        left, top, right, bottom = (int(part) for part in value.split(","))
    except ValueError as exc:
        raise ValueError("expected L,T,R,B") from exc
    box = Box(left, top, right, bottom)
    if box.width <= 0 or box.height <= 0:
        raise ValueError("protected box must have positive dimensions")
    return box


def _box_values(box: Box) -> list[int]:
    return [box.left, box.top, box.right, box.bottom]


def _box_from_values(values: list[int]) -> Box:
    if len(values) != 4:
        raise ValueError("box must contain four coordinates")
    return Box(*values)


def _oriented_target_ratio(profile: dict, orientation: str) -> float:
    width_mm, height_mm = _oriented_image_mm(profile, orientation)
    return width_mm / height_mm


def prepare_one(
    source_path: Path,
    profiles_path: Path,
    output_dir: Path,
    focus: tuple[int, int],
    protected_boxes: list[Box],
    subject_count: int,
) -> dict:
    item = inspect_one(source_path)
    if item["status"] == "error":
        return item

    try:
        profiles = load_profiles(profiles_path)
        source = _normalized_source(source_path)
        choice = choose_profile(source.size, profiles, subject_count, min_source_ppi=300)
        profile = profiles[choice.profile_id]
        target_ratio = _oriented_target_ratio(profile, choice.orientation)
        crop = build_crop_candidate(source.size, target_ratio, focus, protected_boxes)
        outpaint = build_outpaint_plan(source.size, target_ratio, focus)

        output_dir.mkdir(parents=True, exist_ok=True)
        crop_path: Path | None = None
        if crop is not None:
            crop_path = output_dir / "crop-candidate.jpg"
            source.crop(tuple(_box_values(crop.box))).save(
                crop_path, format="JPEG", quality=95, subsampling=0
            )

        guide_path = output_dir / "outpaint-guide.png"
        guide = Image.new("RGB", outpaint.canvas_size, "#808080")
        guide.paste(source, (outpaint.source_box.left, outpaint.source_box.top))
        guide.save(guide_path, format="PNG")

        source_for_ppi = crop.box if crop is not None else Box(0, 0, *source.size)
        warnings: list[str] = []
        if not _source_supplies_ppi(
            (source_for_ppi.width, source_for_ppi.height), profile, choice.orientation, 300
        ):
            warnings.append("low_print_resolution")

        item.update(
            {
                "profile_id": choice.profile_id,
                "profile": profile,
                "orientation": choice.orientation,
                "focus": list(focus),
                "protected_boxes": [_box_values(box) for box in protected_boxes],
                "warnings": warnings,
                "crop": None
                if crop is None
                else {
                    "path": str(crop_path),
                    "box": _box_values(crop.box),
                    "removed_fraction": crop.removed_fraction,
                },
                "outpaint": {
                    "guide_path": str(guide_path),
                    "canvas_size": list(outpaint.canvas_size),
                    "source_box": _box_values(outpaint.source_box),
                    "added_fraction": outpaint.added_fraction,
                },
            }
        )
    except (KeyError, OSError, ValueError) as exc:
        item.update({"status": "error", "error": str(exc)})
    return item


def prepare_manifest(
    source_path: Path,
    profiles_path: Path,
    output_dir: Path,
    focus: tuple[int, int],
    protected_boxes: list[Box],
    subject_count: int,
) -> dict:
    source_path = Path(source_path).resolve()
    profiles_path = Path(profiles_path).resolve()
    output_dir = Path(output_dir).resolve()
    item = prepare_one(
        source_path, profiles_path, output_dir, focus, protected_boxes, subject_count
    )
    return {
        "version": MANIFEST_VERSION,
        "profiles_path": str(profiles_path),
        "items": [item],
    }


def load_source(manifest: dict) -> Image.Image:
    return _normalized_source(Path(manifest["source"]))


def source_box(manifest: dict) -> Box:
    return _box_from_values(manifest["outpaint"]["source_box"])


def outpaint_plan(manifest: dict) -> OutpaintPlan:
    return OutpaintPlan(
        canvas_size=tuple(manifest["outpaint"]["canvas_size"]),
        source_box=source_box(manifest),
        added_fraction=float(manifest["outpaint"]["added_fraction"]),
    )


def load_crop_candidate(manifest: dict) -> Image.Image:
    crop = manifest.get("crop")
    if not crop or not crop.get("path"):
        raise ValueError("crop selection is unavailable for this item")
    with Image.open(crop["path"]) as candidate:
        return candidate.convert("RGB").copy()


def conservative_extension(source: Image.Image, plan: OutpaintPlan) -> Image.Image:
    """Blur only synthesized extension pixels, then restore the full source."""
    source = source.convert("RGB")
    box = plan.source_box
    if (box.width, box.height) != source.size:
        raise ValueError("source dimensions must match the prepared source box")

    extension = Image.new("RGB", plan.canvas_size, source.getpixel((0, 0)))

    def paste_resized(image: Image.Image, destination: Box) -> None:
        if destination.width and destination.height:
            extension.paste(
                image.resize(
                    (destination.width, destination.height), Image.Resampling.NEAREST
                ),
                (destination.left, destination.top),
            )

    canvas_width, canvas_height = plan.canvas_size
    left = Box(0, box.top, box.left, box.bottom)
    right = Box(box.right, box.top, canvas_width, box.bottom)
    top = Box(box.left, 0, box.right, box.top)
    bottom = Box(box.left, box.bottom, box.right, canvas_height)
    paste_resized(source.crop((0, 0, 1, source.height)), left)
    paste_resized(source.crop((source.width - 1, 0, source.width, source.height)), right)
    paste_resized(source.crop((0, 0, source.width, 1)), top)
    paste_resized(source.crop((0, source.height - 1, source.width, source.height)), bottom)

    for corner, pixel in (
        (Box(0, 0, box.left, box.top), source.getpixel((0, 0))),
        (Box(box.right, 0, canvas_width, box.top), source.getpixel((source.width - 1, 0))),
        (Box(0, box.bottom, box.left, canvas_height), source.getpixel((0, source.height - 1))),
        (Box(box.right, box.bottom, canvas_width, canvas_height), source.getpixel((source.width - 1, source.height - 1))),
    ):
        if corner.width and corner.height:
            extension.paste(Image.new("RGB", (corner.width, corner.height), pixel), (corner.left, corner.top))

    blurred = extension.copy()
    blur_radius = max(8.0, min(plan.canvas_size) * 0.04)
    for region in (
        Box(0, 0, box.left, canvas_height),
        Box(box.right, 0, canvas_width, canvas_height),
        Box(box.left, 0, box.right, box.top),
        Box(box.left, box.bottom, box.right, canvas_height),
    ):
        if region.width and region.height:
            blurred.paste(
                extension.crop(tuple(_box_values(region))).filter(
                    ImageFilter.GaussianBlur(blur_radius)
                ),
                (region.left, region.top),
            )
    blurred.paste(source, (box.left, box.top))
    return blurred


def render_selection(
    manifest: dict, selection: str, outpaint_image: Path | None
) -> Image.Image:
    if selection == "crop":
        return load_crop_candidate(manifest)
    if selection == "outpaint":
        if outpaint_image is None:
            raise ValueError("outpaint selection requires --outpaint-image")
        with Image.open(outpaint_image) as generated:
            canvas = generated.convert("RGB").copy()
        plan = outpaint_plan(manifest)
        if canvas.size != plan.canvas_size:
            raise ValueError("outpaint image dimensions must match the prepared guide")
        return recomposite_source(canvas, load_source(manifest), plan.source_box)
    if selection == "conservative":
        return conservative_extension(load_source(manifest), outpaint_plan(manifest))
    raise ValueError(f"unsupported selection: {selection}")


def _render_one(
    item: dict, selection: str, outpaint_image: Path | None, output_dir: Path
) -> dict:
    result = {"source": item.get("source"), "status": item.get("status", "error")}
    if item.get("status") != "ready":
        result["error"] = item.get("error")
        return result
    try:
        output_dir.mkdir(parents=True, exist_ok=True)
        candidate = render_selection(item, selection, outpaint_image)
        stem = Path(item["source"]).stem
        basename = f"{stem}-{item['profile_id']}-{item['orientation']}"
        candidate_path = output_dir / f"{basename}-{selection}-candidate.png"
        candidate.save(candidate_path, format="PNG")
        rendered = apply_film_style(candidate, item["profile"])
        print_path = output_dir / f"{basename}-print-300ppi.jpg"
        preview_path = output_dir / f"{basename}-preview.jpg"
        save_print(rendered, item["profile"], print_path)
        with Image.open(print_path) as print_image:
            save_preview(print_image, preview_path)
        result.update(
            {
                "status": "ready",
                "error": None,
                "candidate": str(candidate_path),
                "outputs": {"print": str(print_path), "preview": str(preview_path)},
            }
        )
    except (KeyError, OSError, ValueError) as exc:
        result.update({"status": "error", "error": str(exc)})
    return result


def render_manifest(
    manifest: dict, selection: str, outpaint_image: Path | None, output_dir: Path
) -> dict:
    return {
        "version": MANIFEST_VERSION,
        "items": [
            _render_one(item, selection, outpaint_image, output_dir)
            for item in manifest.get("items", [])
        ],
    }


def _profile_for_output(manifest: dict) -> dict:
    ready_items = [item for item in manifest.get("items", []) if item.get("status") == "ready"]
    if len(ready_items) != 1:
        raise ValueError("manifest must contain exactly one ready item for verify")
    profile = ready_items[0].get("profile")
    if not profile:
        raise ValueError("manifest has no prepared profile")
    return profile


def _inspect_command(arguments: argparse.Namespace) -> int:
    manifest = {
        "version": MANIFEST_VERSION,
        "items": [inspect_one(Path(path)) for path in arguments.inputs],
    }
    _write_json(Path(arguments.output), manifest)
    return 1 if any(item["status"] == "error" for item in manifest["items"]) else 0


def _prepare_command(arguments: argparse.Namespace) -> int:
    try:
        manifest = prepare_manifest(
            Path(arguments.input),
            Path(arguments.profiles),
            Path(arguments.output_dir),
            _parse_pair(arguments.focus),
            [_parse_box(value) for value in arguments.protected_box],
            arguments.subject_count,
        )
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    _write_json(Path(arguments.output_dir) / "manifest.json", manifest)
    return 1 if any(item["status"] == "error" for item in manifest["items"]) else 0


def _render_command(arguments: argparse.Namespace) -> int:
    try:
        manifest = json.loads(Path(arguments.manifest).read_text(encoding="utf-8"))
        result = render_manifest(
            manifest,
            arguments.selection,
            None if arguments.outpaint_image is None else Path(arguments.outpaint_image),
            Path(arguments.output_dir),
        )
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(result, sort_keys=True))
    errors = [item for item in result["items"] if item["status"] == "error"]
    for item in errors:
        print(f"error: {item['source']}: {item['error']}", file=sys.stderr)
    return 1 if errors else 0


def _verify_command(arguments: argparse.Namespace) -> int:
    errors: list[str]
    try:
        manifest = json.loads(Path(arguments.manifest).read_text(encoding="utf-8"))
        kind = "preview" if "preview" in Path(arguments.output).name.lower() else "print"
        errors = verify_export(Path(arguments.output), _profile_for_output(manifest), kind)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        errors = [str(exc)]
    print(json.dumps({"errors": errors}, sort_keys=True))
    return 1 if errors else 0


def _default_profiles() -> dict[str, dict]:
    return load_profiles(
        Path(__file__).resolve().parents[1] / "references" / "format-profiles.json"
    )


def _required_profile(profile_id: str) -> dict:
    try:
        return _default_profiles()[profile_id]
    except KeyError as exc:
        raise ValueError(f"unknown profile: {profile_id}") from exc


def _save_optional_image(image: Image.Image, output: Path) -> None:
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    options: dict[str, object] = {"dpi": (300, 300)}
    if output.suffix.lower() in {".jpg", ".jpeg"}:
        options.update(
            {
                "quality": 95,
                "subsampling": 0,
                "icc_profile": _srgb_profile_bytes(),
            }
        )
    image.convert("RGB").save(output, **options)


def _device_command(arguments: argparse.Namespace) -> int:
    try:
        with Image.open(arguments.photo) as photo:
            rendered = make_device_image(photo, _required_profile(arguments.profile))
        _save_optional_image(rendered, Path(arguments.output))
    except (KeyError, OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print(json.dumps({"output": str(arguments.output)}, sort_keys=True))
    return 0


def _sheet_command(arguments: argparse.Namespace) -> int:
    try:
        prints: list[Image.Image] = []
        for path in arguments.prints:
            with Image.open(path) as print_front:
                prints.append(print_front.convert("RGB").copy())
        _save_optional_image(
            make_print_sheet(prints, arguments.paper), Path(arguments.output)
        )
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print(json.dumps({"output": str(arguments.output)}, sort_keys=True))
    return 0


def _back_command(arguments: argparse.Namespace) -> int:
    try:
        _save_optional_image(
            make_generic_back(_required_profile(arguments.profile)), Path(arguments.output)
        )
    except (KeyError, OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print(json.dumps({"output": str(arguments.output)}, sort_keys=True))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Prepare and render instant photos")
    commands = parser.add_subparsers(dest="command", required=True)

    inspect_parser = commands.add_parser("inspect")
    inspect_parser.add_argument("inputs", nargs="+")
    inspect_parser.add_argument("--output", required=True)
    inspect_parser.set_defaults(handler=_inspect_command)

    prepare_parser = commands.add_parser("prepare")
    prepare_parser.add_argument("input")
    prepare_parser.add_argument("--profiles", required=True)
    prepare_parser.add_argument("--output-dir", required=True)
    prepare_parser.add_argument("--focus", required=True)
    prepare_parser.add_argument("--protected-box", action="append", default=[])
    prepare_parser.add_argument("--subject-count", required=True, type=int)
    prepare_parser.set_defaults(handler=_prepare_command)

    render_parser = commands.add_parser("render")
    render_parser.add_argument("manifest")
    render_parser.add_argument(
        "--selection", required=True, choices=("crop", "outpaint", "conservative")
    )
    render_parser.add_argument("--outpaint-image")
    render_parser.add_argument("--output-dir", required=True)
    render_parser.set_defaults(handler=_render_command)

    verify_parser = commands.add_parser("verify")
    verify_parser.add_argument("output")
    verify_parser.add_argument("--manifest", required=True)
    verify_parser.set_defaults(handler=_verify_command)

    device_parser = commands.add_parser("device")
    device_parser.add_argument("photo")
    device_parser.add_argument("--profile", required=True)
    device_parser.add_argument("--output", required=True)
    device_parser.set_defaults(handler=_device_command)

    sheet_parser = commands.add_parser("sheet")
    sheet_parser.add_argument("prints", nargs="+")
    sheet_parser.add_argument("--paper", required=True, choices=tuple(PAPER_MM))
    sheet_parser.add_argument("--output", required=True)
    sheet_parser.set_defaults(handler=_sheet_command)

    back_parser = commands.add_parser("back")
    back_parser.add_argument("--profile", required=True)
    back_parser.add_argument("--output", required=True)
    back_parser.set_defaults(handler=_back_command)
    return parser


def main(argv: list[str] | None = None) -> int:
    arguments = build_parser().parse_args(argv)
    return arguments.handler(arguments)


if __name__ == "__main__":
    raise SystemExit(main())
