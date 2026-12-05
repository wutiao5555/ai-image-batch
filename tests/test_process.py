"""Resize, convert, and watermark paths for the batch processor."""

from __future__ import annotations

from PIL import Image

from ai_image_batch.cli import main
from ai_image_batch.process import ProcessOptions, process_directory


def _save_rgb(path, size, color):
    Image.new("RGB", size, color).save(path)


def test_max_width_resize_preserves_aspect_ratio(tmp_path):
    source = tmp_path / "in"
    source.mkdir()
    _save_rgb(source / "art.png", (800, 400), (20, 40, 80))

    result = process_directory(
        source,
        tmp_path / "out",
        ProcessOptions(max_width=400, max_height=400),
    )

    assert result.failed == []
    assert len(result.written) == 1
    with Image.open(result.written[0]) as image:
        assert image.size == (400, 200)
        assert image.format == "PNG"


def test_exact_resize_and_single_side_scale(tmp_path):
    source = tmp_path / "in"
    source.mkdir()
    _save_rgb(source / "exact.png", (800, 600), (255, 0, 0))
    _save_rgb(source / "wide.png", (800, 400), (0, 255, 0))

    exact = process_directory(
        source,
        tmp_path / "exact",
        ProcessOptions(width=120, height=80),
    )
    proportional = process_directory(
        source,
        tmp_path / "proportional",
        ProcessOptions(width=100),
    )

    sizes = {}
    for path in exact.written:
        with Image.open(path) as image:
            sizes[path.name] = image.size
    assert sizes == {"exact.png": (120, 80), "wide.png": (120, 80)}

    scaled = {}
    for path in proportional.written:
        with Image.open(path) as image:
            scaled[path.name] = image.size
    assert scaled["exact.png"] == (100, 75)
    assert scaled["wide.png"] == (100, 50)


def test_max_size_does_not_upscale(tmp_path):
    source = tmp_path / "in"
    source.mkdir()
    _save_rgb(source / "small.png", (100, 80), (1, 2, 3))

    result = process_directory(
        source,
        tmp_path / "out",
        ProcessOptions(max_width=800, max_height=800),
    )

    with Image.open(result.written[0]) as image:
        assert image.size == (100, 80)


def test_convert_png_to_jpeg_flattens_alpha(tmp_path):
    source = tmp_path / "in"
    source.mkdir()
    Image.new("RGBA", (32, 32), (255, 0, 0, 128)).save(source / "glass.png")

    result = process_directory(
        source,
        tmp_path / "out",
        ProcessOptions(output_format="jpg", quality=90, background=(255, 255, 255)),
    )

    assert result.written[0].suffix == ".jpg"
    with Image.open(result.written[0]) as image:
        assert image.format == "JPEG"
        assert image.mode == "RGB"
        red, green, blue = image.getpixel((16, 16))
        # JPEG chroma subsampling can nudge the blended channels by a level or two.
        assert red == 255
        assert 100 <= green <= 160
        assert 100 <= blue <= 160


def test_convert_to_webp_with_text_watermark(tmp_path):
    source = tmp_path / "in"
    source.mkdir()
    _save_rgb(source / "piece.png", (200, 100), (255, 255, 255))

    result = process_directory(
        source,
        tmp_path / "out",
        ProcessOptions(
            max_width=100,
            output_format="webp",
            watermark_text="AI",
            watermark_opacity=1.0,
            watermark_color=(0, 0, 0),
            font_size=28,
            watermark_position="center",
        ),
    )

    with Image.open(result.written[0]) as image:
        assert image.size == (100, 50)
        assert image.format == "WEBP"
        colors = image.convert("RGB").getcolors(maxcolors=100_000)
    assert colors is not None
    assert any(color != (255, 255, 255) for _count, color in colors)


def test_image_watermark_is_placed_at_bottom_right(tmp_path):
    source = tmp_path / "in"
    source.mkdir()
    _save_rgb(source / "canvas.png", (100, 100), (0, 0, 255))
    logo = tmp_path / "logo.png"
    Image.new("RGB", (10, 10), (255, 0, 0)).save(logo)

    result = process_directory(
        source,
        tmp_path / "out",
        ProcessOptions(
            watermark_image=logo,
            watermark_scale=0.2,
            watermark_opacity=1.0,
            watermark_margin=0,
            watermark_position="bottom-right",
        ),
    )

    with Image.open(result.written[0]) as image:
        assert image.getpixel((0, 0))[:3] == (0, 0, 255)
        assert image.getpixel((99, 99))[:3] == (255, 0, 0)


def test_cli_resize_and_convert(tmp_path, capsys):
    source = tmp_path / "in"
    source.mkdir()
    _save_rgb(source / "piece.png", (80, 40), (0, 180, 0))

    code = main(
        [
            str(source),
            str(tmp_path / "out"),
            "--max-width",
            "40",
            "--format",
            "webp",
            "--watermark-text",
            "ok",
        ]
    )

    assert code == 0
    output = tmp_path / "out" / "piece.webp"
    assert output.is_file()
    with Image.open(output) as image:
        assert image.size == (40, 20)
        assert image.format == "WEBP"
    captured = capsys.readouterr()
    assert "1 written, 0 failed" in captured.out


def test_cli_reports_empty_folder(tmp_path, capsys):
    source = tmp_path / "empty"
    source.mkdir()

    code = main([str(source), str(tmp_path / "out")])

    assert code == 1
    assert "no supported images" in capsys.readouterr().err


def test_refuses_to_overwrite_source_without_suffix(tmp_path):
    _save_rgb(tmp_path / "a.png", (10, 10), (0, 0, 0))

    result = process_directory(tmp_path, tmp_path, ProcessOptions())

    assert result.written == []
    assert len(result.failed) == 1
    assert "refusing to overwrite" in result.failed[0][1]


def test_suffix_allows_writing_next_to_sources(tmp_path):
    _save_rgb(tmp_path / "a.png", (40, 20), (9, 9, 9))

    result = process_directory(
        tmp_path,
        tmp_path,
        ProcessOptions(suffix="-small", max_width=20),
    )

    assert result.failed == []
    assert [path.name for path in result.written] == ["a-small.png"]
    with Image.open(result.written[0]) as image:
        assert image.size == (20, 10)


def test_bad_file_does_not_stop_the_batch(tmp_path):
    source = tmp_path / "in"
    source.mkdir()
    (source / "bad.png").write_bytes(b"this is not a png")
    _save_rgb(source / "good.png", (16, 16), (4, 5, 6))

    result = process_directory(source, tmp_path / "out", ProcessOptions(output_format="png"))

    assert [path.name for path in result.written] == ["good.png"]
    assert [path.name for path, _message in result.failed] == ["bad.png"]


def test_jpeg_alias_writes_jpg(tmp_path):
    source = tmp_path / "in"
    source.mkdir()
    _save_rgb(source / "a.png", (8, 8), (10, 20, 30))

    result = process_directory(
        source,
        tmp_path / "out",
        ProcessOptions(output_format="jpeg"),
    )

    assert result.failed == []
    assert result.written[0].suffix == ".jpg"
    with Image.open(result.written[0]) as image:
        assert image.format == "JPEG"


def test_recursive_skips_files_already_in_output(tmp_path):
    _save_rgb(tmp_path / "a.png", (10, 10), (1, 1, 1))
    nested = tmp_path / "out"
    nested.mkdir()
    _save_rgb(nested / "already.png", (10, 10), (2, 2, 2))

    result = process_directory(
        tmp_path,
        nested,
        ProcessOptions(recursive=True, suffix="-x"),
    )

    assert result.failed == []
    assert [path.name for path in result.written] == ["a-x.png"]


def test_rejects_mixing_exact_and_max_resize(tmp_path):
    source = tmp_path / "in"
    source.mkdir()
    code = main(
        [
            str(source),
            str(tmp_path / "out"),
            "--width",
            "10",
            "--max-width",
            "10",
        ]
    )
    assert code == 1
