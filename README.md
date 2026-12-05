# ai-image-batch

Batch-process a folder of AI-generated images from the command line. Resize, add a text or image watermark, and convert between PNG, JPEG, and WEBP in a single run.

[English](#english) · [中文](#中文)

## English

`ai-image-batch` walks a folder of pictures (PNG, JPEG, WEBP, and similar files such as BMP, TIFF, and GIF) and writes a processed copy to another folder. Typical outputs from image generators are large PNGs; this tool scales them down for sharing, stamps a credit, and saves a smaller JPEG or WEBP.

Animated files are flattened to the first frame. JPEG has no transparency, so translucent pixels are composited onto a background (white by default) when you convert to JPEG.

### Demo

The first picture is the input. The other two were written by `ai-image-batch`.

![Before: an 800×500 sample](docs/before.jpg)

*Before. 800×500 sample.*

![After resize to 400×250](docs/after-resize.jpg)

*After resize. `--max-width 400 --max-height 400` keeps the aspect ratio and writes 400×250.*

![Sample with a logo and the text © TAO FENG](docs/after-watermark.jpg)

*Watermark. The CLI drew `© TAO FENG` at the bottom right, then a logo at the bottom left.*

### Install

Requires Python 3.9 or newer.

```bash
pip install .
```

From a Git checkout, install with the test tools:

```bash
pip install -e ".[dev]"
```

The dependency is [Pillow](https://python-pillow.org/), declared in `pyproject.toml`. The command added to your environment is `ai-image-batch`.

### Usage

Fit every image inside a 1024×1024 box (aspect ratio kept, smaller images left as they are) and save WEBP:

```bash
ai-image-batch ./raw ./out --max-width 1024 --max-height 1024 --format webp
```

Resize to an exact size, stamp text, and save JPEG:

```bash
ai-image-batch ./raw ./out \
  --width 1024 --height 1024 \
  --watermark-text "© TAO FENG" \
  --watermark-position bottom-right \
  --format jpg --quality 85
```

Scale the long side down, overlay a logo, and keep PNG:

```bash
ai-image-batch ./raw ./out \
  --max-width 1600 \
  --watermark-image ./logo.png \
  --watermark-opacity 0.4 \
  --watermark-scale 0.18 \
  --format png
```

`--width` and `--height` together set the exact pixel size. Passing only one of them scales that side and keeps the aspect ratio. `--max-width` and `--max-height` are a separate mode: they fit the image inside the box and never enlarge it. Do not mix exact size with max size in one run.

Text and image watermarks can be used together. The image is applied first, then the text. Omit `--format` to keep the original format (BMP, TIFF, and GIF are written as PNG).

The tool will not overwrite a source file in place. Write to a different folder, or pass `--suffix -web` to change the output name. If the output folder sits inside the input folder, `--recursive` leaves files already in that output folder alone.

### Options

| Option | Meaning |
| --- | --- |
| `input_dir` | Folder of source images |
| `output_dir` | Folder for processed images |
| `--recursive` | Include subfolders and keep relative paths |
| `--suffix TEXT` | Insert text before the extension, for example `-web` |
| `--width PX` | Exact width, or proportional width when `--height` is omitted |
| `--height PX` | Exact height, or proportional height when `--width` is omitted |
| `--max-width PX` | Maximum width; do not enlarge |
| `--max-height PX` | Maximum height; do not enlarge |
| `--watermark-text TEXT` | Text drawn on each image |
| `--watermark-image FILE` | Logo or other image watermark |
| `--watermark-position` | `top-left`, `top-right`, `bottom-left`, `bottom-right`, `center` |
| `--watermark-opacity` | `0` to `1` (default `0.55`) |
| `--watermark-scale` | Image watermark width as a fraction of the picture (default `0.2`) |
| `--font-size PX` | Text size (default `32`) |
| `--watermark-color #RRGGBB` | Text color (default `#FFFFFF`) |
| `--watermark-margin PX` | Gap from the nearest edge (default `16`) |
| `--format png\|jpg\|webp` | Output format (`jpeg` is accepted as an alias of `jpg`) |
| `--quality 1-100` | JPEG and WEBP quality (default `90`) |
| `--background #RRGGBB` | Background used when saving JPEG (default `#FFFFFF`) |

Run `ai-image-batch --help` for the same list.

### Development

```bash
pip install -e ".[dev]"
pytest
```

### License

MIT. Copyright (c) 2026 TAO FENG. See [LICENSE](LICENSE).

Source: <https://github.com/wutiao5555/ai-image-batch>

## 中文

`ai-image-batch` 用于批量处理 AI 生成的图片。它读取一个文件夹中的图像（PNG、JPEG、WEBP，以及 BMP、TIFF、GIF 等常见格式），在同一次运行中完成缩放、加水印和格式转换，并把结果写到另一个文件夹。

动图只会保留第一帧。JPEG 不支持透明通道，转成 JPEG 时会把半透明像素合成到背景上（默认白色）。

### 示例

第一张是输入图片，后两张由 `ai-image-batch` 写出。

![处理前：800×500 的示例图](docs/before.jpg)

*处理前。800×500 示例图。*

![缩小后：400×250](docs/after-resize.jpg)

*缩小后。`--max-width 400 --max-height 400` 保持比例，输出 400×250。*

![带标志和文字「© TAO FENG」的示例图](docs/after-watermark.jpg)

*水印。命令行在右下角写上 `© TAO FENG`，再在左下角贴上标志。*

### 安装

需要 Python 3.9 或更高版本。

```bash
pip install .
```

在源码目录中连同测试依赖一起安装：

```bash
pip install -e ".[dev]"
```

运行时依赖是 [Pillow](https://python-pillow.org/)，写在 `pyproject.toml` 里。安装后的命令是 `ai-image-batch`。

### 用法

把图片放进 1024×1024 的范围内（保持比例，比这个范围更小的图片不放大），并保存为 WEBP：

```bash
ai-image-batch ./raw ./out --max-width 1024 --max-height 1024 --format webp
```

精确缩放到指定尺寸，加上文字水印，并保存为 JPEG：

```bash
ai-image-batch ./raw ./out \
  --width 1024 --height 1024 \
  --watermark-text "© TAO FENG" \
  --watermark-position bottom-right \
  --format jpg --quality 85
```

按最大宽度缩小，叠一张标志图，仍输出 PNG：

```bash
ai-image-batch ./raw ./out \
  --max-width 1600 \
  --watermark-image ./logo.png \
  --watermark-opacity 0.4 \
  --watermark-scale 0.18 \
  --format png
```

同时给出 `--width` 和 `--height` 时，输出为精确的像素尺寸。只给其中一个时，按该边缩放并保持宽高比。`--max-width` 和 `--max-height` 是另一种模式：把图片装进这个上限框，且不会放大小图。同一次运行里不要把精确尺寸和最大尺寸混用。

文字水印和图片水印可以一起用。先贴图片，再画文字。不写 `--format` 时保留原来的格式（BMP、TIFF、GIF 会写成 PNG）。

程序不会原地覆盖源文件。请写到另一个目录，或用 `--suffix -web` 改变输出文件名。如果输出文件夹位于输入文件夹内部，使用 `--recursive` 时不会再处理输出文件夹里已有的文件。

### 参数

| 参数 | 含义 |
| --- | --- |
| `input_dir` | 源图片文件夹 |
| `output_dir` | 输出文件夹 |
| `--recursive` | 包含子文件夹，并保留相对路径 |
| `--suffix TEXT` | 加在扩展名之前的文字，例如 `-web` |
| `--width PX` | 精确宽度；省略 `--height` 时按比例缩放 |
| `--height PX` | 精确高度；省略 `--width` 时按比例缩放 |
| `--max-width PX` | 最大宽度，不放大 |
| `--max-height PX` | 最大高度，不放大 |
| `--watermark-text TEXT` | 文字水印 |
| `--watermark-image FILE` | 图片水印（例如标志 PNG） |
| `--watermark-position` | `top-left`、`top-right`、`bottom-left`、`bottom-right`、`center` |
| `--watermark-opacity` | `0` 到 `1`（默认 `0.55`） |
| `--watermark-scale` | 图片水印宽度占画面宽度的比例（默认 `0.2`） |
| `--font-size PX` | 文字大小（默认 `32`） |
| `--watermark-color #RRGGBB` | 文字颜色（默认 `#FFFFFF`） |
| `--watermark-margin PX` | 距离最近边缘的像素（默认 `16`） |
| `--format png\|jpg\|webp` | 输出格式（`jpeg` 与 `jpg` 相同） |
| `--quality 1-100` | JPEG 与 WEBP 质量（默认 `90`） |
| `--background #RRGGBB` | 保存 JPEG 时用于铺底的颜色（默认 `#FFFFFF`） |

运行 `ai-image-batch --help` 可以查看同样的说明。

### 开发

```bash
pip install -e ".[dev]"
pytest
```

### 许可证

MIT。Copyright (c) 2026 TAO FENG。详见 [LICENSE](LICENSE)。

源码：<https://github.com/wutiao5555/ai-image-batch>
