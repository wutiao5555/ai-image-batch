"""Command-line interface for ai-image-batch."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from ai_image_batch import __version__
from ai_image_batch.process import (
    BatchResult,
    ProcessingError,
    ProcessOptions,
    process_directory,
)

_POSITIONS = ("top-left", "top-right", "bottom-left", "bottom-right", "center")


class _DefaultsHelpFormatter(argparse.ArgumentDefaultsHelpFormatter):
    """Show color defaults as ``#RRGGBB`` instead of a channel tuple."""

    def _expand_help(self, action):
        if action.help is None:
            return action.help
        params = dict(vars(action), prog=self._prog)
        for name in list(params):
            if params[name] is argparse.SUPPRESS:
                del params[name]
        for name in list(params):
            if hasattr(params[name], "__name__"):
                params[name] = params[name].__name__
        if params.get("choices") is not None:
            params["choices"] = ", ".join(str(choice) for choice in params["choices"])
        default = params.get("default")
        if (
            isinstance(default, tuple)
            and len(default) == 3
            and all(isinstance(channel, int) for channel in default)
        ):
            params["default"] = "#" + "".join(f"{channel:02X}" for channel in default)
        return self._get_help_string(action) % params


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    options = ProcessOptions(
        width=args.width,
        height=args.height,
        max_width=args.max_width,
        max_height=args.max_height,
        watermark_text=args.watermark_text,
        watermark_image=args.watermark_image,
        watermark_position=args.watermark_position,
        watermark_opacity=args.watermark_opacity,
        watermark_scale=args.watermark_scale,
        font_size=args.font_size,
        watermark_color=args.watermark_color,
        watermark_margin=args.watermark_margin,
        output_format=args.format,
        quality=args.quality,
        background=args.background,
        suffix=args.suffix,
        recursive=args.recursive,
    )
    try:
        result = process_directory(args.input_dir, args.output_dir, options)
    except ProcessingError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    _report(result)
    if not result.written and not result.failed:
        print(
            "error: no supported images found (png, jpg, jpeg, webp, bmp, tif, tiff, gif)",
            file=sys.stderr,
        )
        return 1
    return 1 if result.failed else 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ai-image-batch",
        description=(
            "Resize, watermark, and convert a folder of AI-generated images. "
            "Any combination of these steps runs in one pass."
        ),
        formatter_class=_DefaultsHelpFormatter,
    )
    parser.add_argument(
        "input_dir",
        type=Path,
        help="folder of source images",
    )
    parser.add_argument(
        "output_dir",
        type=Path,
        help="folder to write processed images into",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    parser.add_argument(
        "--recursive",
        action="store_true",
        help="include images in subfolders, preserving relative paths",
    )
    parser.add_argument(
        "--suffix",
        default="",
        help="text inserted before the extension, such as -web",
    )

    resize = parser.add_argument_group("resize")
    resize.add_argument("--width", type=_positive_int, help="exact width in pixels")
    resize.add_argument("--height", type=_positive_int, help="exact height in pixels")
    resize.add_argument(
        "--max-width",
        type=_positive_int,
        help="fit inside this width without enlarging",
    )
    resize.add_argument(
        "--max-height",
        type=_positive_int,
        help="fit inside this height without enlarging",
    )

    mark = parser.add_argument_group("watermark")
    mark.add_argument("--watermark-text", help="text watermark drawn on each image")
    mark.add_argument(
        "--watermark-image",
        type=Path,
        help="image watermark (for example a logo PNG)",
    )
    mark.add_argument(
        "--watermark-position",
        choices=_POSITIONS,
        default="bottom-right",
        help="where to place the watermark",
    )
    mark.add_argument(
        "--watermark-opacity",
        type=_unit_interval,
        default=0.55,
        help="opacity from 0 (invisible) to 1 (opaque)",
    )
    mark.add_argument(
        "--watermark-scale",
        type=_scale,
        default=0.2,
        help="image-watermark width as a fraction of the picture width",
    )
    mark.add_argument("--font-size", type=_positive_int, default=32, help="text watermark size")
    mark.add_argument(
        "--watermark-color",
        type=_hex_color,
        default=(255, 255, 255),
        help="text color as #RRGGBB",
    )
    mark.add_argument(
        "--watermark-margin",
        type=_non_negative_int,
        default=16,
        help="pixels between the watermark and the nearest edge",
    )

    output = parser.add_argument_group("output")
    output.add_argument(
        "--format",
        choices=("png", "jpg", "jpeg", "webp"),
        help="convert every image to this format; jpeg is saved as jpg",
    )
    output.add_argument(
        "--quality",
        type=_quality,
        default=90,
        help="JPEG and WEBP quality from 1 to 100",
    )
    output.add_argument(
        "--background",
        type=_hex_color,
        default=(255, 255, 255),
        help="background used when flattening transparency for JPEG, as #RRGGBB",
    )
    return parser


def _report(result: BatchResult) -> None:
    for path in result.written:
        print(f"wrote {path}")
    for path, message in result.failed:
        print(f"failed {path}: {message}", file=sys.stderr)
    if result.written or result.failed:
        print(f"{len(result.written)} written, {len(result.failed)} failed")


def _positive_int(value: str) -> int:
    number = _parse_int(value, "expected a positive integer")
    if number <= 0:
        raise argparse.ArgumentTypeError("expected a positive integer")
    return number


def _non_negative_int(value: str) -> int:
    number = _parse_int(value, "expected an integer of 0 or more")
    if number < 0:
        raise argparse.ArgumentTypeError("expected an integer of 0 or more")
    return number


def _quality(value: str) -> int:
    number = _parse_int(value, "quality must be from 1 to 100")
    if not 1 <= number <= 100:
        raise argparse.ArgumentTypeError("quality must be from 1 to 100")
    return number


def _parse_int(value: str, message: str) -> int:
    try:
        return int(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(message) from exc


def _unit_interval(value: str) -> float:
    number = _parse_float(value)
    if not 0.0 <= number <= 1.0:
        raise argparse.ArgumentTypeError("expected a number between 0 and 1")
    return number


def _scale(value: str) -> float:
    number = _parse_float(value)
    if not 0.0 < number <= 1.0:
        raise argparse.ArgumentTypeError("expected a number greater than 0 and at most 1")
    return number


def _parse_float(value: str) -> float:
    try:
        return float(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("expected a number") from exc


def _hex_color(value: str) -> tuple[int, int, int]:
    text = value[1:] if value.startswith("#") else value
    if len(text) != 6 or any(char not in "0123456789abcdefABCDEF" for char in text):
        raise argparse.ArgumentTypeError("expected a color like #RRGGBB")
    return (
        int(text[0:2], 16),
        int(text[2:4], 16),
        int(text[4:6], 16),
    )
