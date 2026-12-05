"""Image resize, watermark, and format conversion."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps, UnidentifiedImageError

SUPPORTED_EXTENSIONS = {
    ".png",
    ".jpg",
    ".jpeg",
    ".webp",
    ".bmp",
    ".tif",
    ".tiff",
    ".gif",
}

# Formats this tool writes. JPEG sources may use either suffix; both encode as JPEG.
_EXT_TO_FORMAT = {
    ".png": "png",
    ".jpg": "jpg",
    ".jpeg": "jpg",
    ".webp": "webp",
}

_FORMAT_TO_EXT = {
    "png": ".png",
    "jpg": ".jpg",
    "webp": ".webp",
}

_POSITIONS = (
    "top-left",
    "top-right",
    "bottom-left",
    "bottom-right",
    "center",
)

_FONT_CANDIDATES = (
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    "/usr/share/fonts/truetype/freefont/FreeSans.ttf",
    "C:/Windows/Fonts/arial.ttf",
    "/System/Library/Fonts/Supplemental/Arial.ttf",
)


class ProcessingError(Exception):
    """Invalid options or a batch that cannot be started."""


@dataclass
class ProcessOptions:
    """Settings for one batch run. Resize, watermark, and format can be combined."""

    width: int | None = None
    height: int | None = None
    max_width: int | None = None
    max_height: int | None = None
    watermark_text: str | None = None
    watermark_image: Path | None = None
    watermark_position: str = "bottom-right"
    watermark_opacity: float = 0.55
    watermark_scale: float = 0.2
    font_size: int = 32
    watermark_color: tuple[int, int, int] = (255, 255, 255)
    watermark_margin: int = 16
    output_format: str | None = None
    quality: int = 90
    background: tuple[int, int, int] = (255, 255, 255)
    suffix: str = ""
    recursive: bool = False


@dataclass
class BatchResult:
    written: list[Path] = field(default_factory=list)
    failed: list[tuple[Path, str]] = field(default_factory=list)


def process_directory(
    input_dir: Path,
    output_dir: Path,
    options: ProcessOptions,
) -> BatchResult:
    """Process every supported image under ``input_dir`` into ``output_dir``."""

    validate_options(options)
    input_dir = input_dir.expanduser().resolve()
    output_dir = output_dir.expanduser().resolve()
    if not input_dir.is_dir():
        raise ProcessingError(f"input directory not found: {input_dir}")
    if output_dir.exists() and not output_dir.is_dir():
        raise ProcessingError(f"output path is not a directory: {output_dir}")

    sources = _collect_images(input_dir, output_dir, options.recursive)
    result = BatchResult()
    if not sources:
        return result

    output_dir.mkdir(parents=True, exist_ok=True)
    for src in sources:
        try:
            result.written.append(_process_file(src, input_dir, output_dir, options))
        except (UnidentifiedImageError, OSError, ProcessingError, ValueError) as exc:
            result.failed.append((src, str(exc)))
    return result


def validate_options(options: ProcessOptions) -> None:
    exact = options.width is not None or options.height is not None
    bounded = options.max_width is not None or options.max_height is not None
    if exact and bounded:
        raise ProcessingError(
            "choose exact --width/--height or --max-width/--max-height, not both"
        )
    for name, value in (
        ("width", options.width),
        ("height", options.height),
        ("max-width", options.max_width),
        ("max-height", options.max_height),
    ):
        if value is not None and value <= 0:
            raise ProcessingError(f"{name} must be a positive integer")
    if options.watermark_position not in _POSITIONS:
        raise ProcessingError(
            "watermark position must be one of: " + ", ".join(_POSITIONS)
        )
    if not 0.0 <= options.watermark_opacity <= 1.0:
        raise ProcessingError("watermark opacity must be between 0 and 1")
    if not 0.0 < options.watermark_scale <= 1.0:
        raise ProcessingError("watermark scale must be greater than 0 and at most 1")
    if options.font_size <= 0:
        raise ProcessingError("font size must be a positive integer")
    if options.watermark_margin < 0:
        raise ProcessingError("watermark margin cannot be negative")
    if not 1 <= options.quality <= 100:
        raise ProcessingError("quality must be from 1 to 100")
    if options.output_format == "jpeg":
        options.output_format = "jpg"
    if options.output_format is not None and options.output_format not in _FORMAT_TO_EXT:
        raise ProcessingError("format must be png, jpg, or webp")
    if options.watermark_text is not None and not options.watermark_text.strip():
        raise ProcessingError("watermark text is empty")
    if options.watermark_image is not None:
        path = options.watermark_image.expanduser()
        if not path.is_file():
            raise ProcessingError(f"watermark image not found: {path}")
        options.watermark_image = path


def resize_image(image: Image.Image, options: ProcessOptions) -> Image.Image:
    """Resize to an exact size, or fit inside a max width and height.

    ``--width`` and ``--height`` together set the exact pixel size. Passing only
    one of them scales that side and keeps the aspect ratio. ``--max-width`` and
    ``--max-height`` fit the image inside the box without enlarging it.
    """

    if options.width is not None or options.height is not None:
        return _resize_to(image, options.width, options.height)
    if options.max_width is not None or options.max_height is not None:
        return _fit_inside(image, options.max_width, options.max_height)
    return image


def _collect_images(input_dir: Path, output_dir: Path, recursive: bool) -> list[Path]:
    # When the output folder lives inside the input folder, leave its existing
    # files alone so a recursive run does not process previous results.
    skip_nested_output = output_dir != input_dir and _is_inside(output_dir, input_dir)
    iterator = input_dir.rglob("*") if recursive else input_dir.iterdir()
    files: list[Path] = []
    for path in iterator:
        if not path.is_file():
            continue
        if path.suffix.lower() not in SUPPORTED_EXTENSIONS:
            continue
        if skip_nested_output and _is_inside(path, output_dir):
            continue
        files.append(path)
    return sorted(files)


def _is_inside(path: Path, parent: Path) -> bool:
    try:
        path.resolve().relative_to(parent)
    except ValueError:
        return False
    return True


def _process_file(
    src: Path,
    input_dir: Path,
    output_dir: Path,
    options: ProcessOptions,
) -> Path:
    dest, fmt = _destination(src, input_dir, output_dir, options)
    if dest.resolve() == src.resolve():
        raise ProcessingError(
            f"refusing to overwrite source {src}; choose another output directory or --suffix"
        )
    with Image.open(src) as opened:
        transposed = ImageOps.exif_transpose(opened)
        image = transposed.copy()
    image = resize_image(image, options)
    if options.watermark_image is not None:
        image = _apply_image_watermark(image, options)
    if options.watermark_text is not None:
        image = _apply_text_watermark(image, options)
    dest.parent.mkdir(parents=True, exist_ok=True)
    _save_image(image, dest, fmt, options)
    return dest


def _destination(
    src: Path,
    input_dir: Path,
    output_dir: Path,
    options: ProcessOptions,
) -> tuple[Path, str]:
    relative = src.relative_to(input_dir)
    if options.output_format:
        fmt = options.output_format
        ext = _FORMAT_TO_EXT[fmt]
    else:
        ext = src.suffix.lower()
        fmt = _EXT_TO_FORMAT.get(ext, "png")
        if ext not in _EXT_TO_FORMAT:
            ext = ".png"
    return output_dir / relative.parent / f"{src.stem}{options.suffix}{ext}", fmt


def _resize_to(image: Image.Image, width: int | None, height: int | None) -> Image.Image:
    current_w, current_h = image.size
    if width is not None and height is not None:
        size = (width, height)
    elif width is not None:
        size = (width, max(1, round(current_h * (width / current_w))))
    else:
        assert height is not None
        size = (max(1, round(current_w * (height / current_h))), height)
    if size == image.size:
        return image
    return image.resize(size, Image.Resampling.LANCZOS)


def _fit_inside(
    image: Image.Image,
    max_width: int | None,
    max_height: int | None,
) -> Image.Image:
    current_w, current_h = image.size
    limit_w = max_width if max_width is not None else current_w
    limit_h = max_height if max_height is not None else current_h
    scale = min(limit_w / current_w, limit_h / current_h, 1.0)
    if scale == 1.0:
        return image
    size = (max(1, round(current_w * scale)), max(1, round(current_h * scale)))
    return image.resize(size, Image.Resampling.LANCZOS)


def _apply_text_watermark(image: Image.Image, options: ProcessOptions) -> Image.Image:
    assert options.watermark_text is not None
    base = image.convert("RGBA")
    overlay = Image.new("RGBA", base.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    font = _load_font(options.font_size)
    text = options.watermark_text
    bbox = draw.textbbox((0, 0), text, font=font)
    text_w = bbox[2] - bbox[0]
    text_h = bbox[3] - bbox[1]
    x, y = _anchor(base.size, (text_w, text_h), options.watermark_position, options.watermark_margin)
    alpha = round(options.watermark_opacity * 255)
    # A one-pixel shadow keeps light text readable on light artwork.
    draw.text((x - bbox[0] + 1, y - bbox[1] + 1), text, font=font, fill=(0, 0, 0, alpha))
    color = (*options.watermark_color, alpha)
    draw.text((x - bbox[0], y - bbox[1]), text, font=font, fill=color)
    return Image.alpha_composite(base, overlay)


def _apply_image_watermark(image: Image.Image, options: ProcessOptions) -> Image.Image:
    assert options.watermark_image is not None
    base = image.convert("RGBA")
    with Image.open(options.watermark_image) as opened:
        transposed = ImageOps.exif_transpose(opened)
        mark = transposed.convert("RGBA")
    target_w = max(1, round(base.width * options.watermark_scale))
    target_h = max(1, round(mark.height * (target_w / mark.width)))
    max_w = max(1, base.width - 2 * options.watermark_margin)
    max_h = max(1, base.height - 2 * options.watermark_margin)
    fit = min(max_w / target_w, max_h / target_h, 1.0)
    if fit < 1.0:
        target_w = max(1, round(target_w * fit))
        target_h = max(1, round(target_h * fit))
    mark = mark.resize((target_w, target_h), Image.Resampling.LANCZOS)
    if options.watermark_opacity < 1.0:
        red, green, blue, alpha = mark.split()
        alpha = alpha.point(lambda value: round(value * options.watermark_opacity))
        mark = Image.merge("RGBA", (red, green, blue, alpha))
    x, y = _anchor(base.size, mark.size, options.watermark_position, options.watermark_margin)
    overlay = Image.new("RGBA", base.size, (0, 0, 0, 0))
    overlay.paste(mark, (x, y), mark)
    return Image.alpha_composite(base, overlay)


def _anchor(
    base_size: tuple[int, int],
    overlay_size: tuple[int, int],
    position: str,
    margin: int,
) -> tuple[int, int]:
    base_w, base_h = base_size
    overlay_w, overlay_h = overlay_size
    if position == "top-left":
        point = (margin, margin)
    elif position == "top-right":
        point = (base_w - overlay_w - margin, margin)
    elif position == "bottom-left":
        point = (margin, base_h - overlay_h - margin)
    elif position == "bottom-right":
        point = (base_w - overlay_w - margin, base_h - overlay_h - margin)
    elif position == "center":
        point = ((base_w - overlay_w) // 2, (base_h - overlay_h) // 2)
    else:
        raise ProcessingError(f"unknown watermark position: {position}")
    return max(0, point[0]), max(0, point[1])


def _load_font(size: int) -> ImageFont.ImageFont:
    for candidate in _FONT_CANDIDATES:
        if Path(candidate).is_file():
            return ImageFont.truetype(candidate, size=size)
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


def _save_image(image: Image.Image, dest: Path, fmt: str, options: ProcessOptions) -> None:
    if fmt == "jpg":
        image = _flatten_alpha(image, options.background)
        image.save(dest, format="JPEG", quality=options.quality, optimize=True)
        return
    if fmt == "png":
        if image.mode not in {"RGB", "RGBA", "L", "LA", "P"}:
            image = image.convert("RGBA")
        image.save(dest, format="PNG", optimize=True)
        return
    if fmt == "webp":
        if image.mode not in {"RGB", "RGBA"}:
            image = image.convert("RGBA")
        image.save(dest, format="WEBP", quality=options.quality, method=4)
        return
    raise ProcessingError(f"unsupported output format: {fmt}")


def _flatten_alpha(image: Image.Image, background: tuple[int, int, int]) -> Image.Image:
    """JPEG has no alpha channel, so composite translucent pixels onto a background."""

    rgba = image.convert("RGBA")
    canvas = Image.new("RGB", rgba.size, background)
    canvas.paste(rgba, mask=rgba.getchannel("A"))
    return canvas
