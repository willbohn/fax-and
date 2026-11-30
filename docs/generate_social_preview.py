"""Regenerate docs/social-preview.png using Pillow and system BIZ UDGothic.

Run from the repository root: .venv/bin/python docs/generate_social_preview.py
All illustration shapes are original to this repository. No network or assets needed.
"""
from functools import lru_cache
import os
from pathlib import Path
import subprocess

from PIL import Image, ImageDraw, ImageFont, PngImagePlugin

WIDTH, HEIGHT = 1280, 640
SCALE = 3
PAPER = "#F7F2E7"
WHITE = "#FFFDF8"
INK = "#15323D"
TEAL = "#DDEDE6"
TEAL_DARK = "#2C535B"
CORAL = "#F27B5B"
SHADOW = "#C8C4B7"
MUTED = "#405D64"


def scaled(value: float) -> int:
    return round(value * SCALE)


def box(values: tuple[float, float, float, float]) -> tuple[int, int, int, int]:
    return (scaled(values[0]), scaled(values[1]), scaled(values[2]), scaled(values[3]))


def find_font() -> str:
    return subprocess.check_output(
        ["fc-match", "-f", "%{file}", "BIZ UDGothic"],
        text=True,
        env={"PATH": os.defpath, "HOME": str(Path.home())},
        timeout=5,
    ).strip()


@lru_cache(maxsize=None)
def font(face: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(face, scaled(size))


def text(
    image: Image.Image,
    xy: tuple[float, float],
    value: str,
    face: str,
    size: int,
    fill: str = INK,
    *,
    stroke: int = 0,
) -> None:
    ImageDraw.Draw(image).text(
        (scaled(xy[0]), scaled(xy[1])),
        value,
        font=font(face, size),
        fill=fill,
        stroke_width=scaled(stroke),
        stroke_fill=fill,
    )


def rounded(
    image: Image.Image,
    bounds: tuple[float, float, float, float],
    radius: float,
    fill: str,
) -> None:
    ImageDraw.Draw(image).rounded_rectangle(
        box(bounds), radius=scaled(radius), fill=fill
    )


def line(
    image: Image.Image,
    points: tuple[tuple[float, float], ...],
    fill: str,
    width: int,
) -> None:
    ImageDraw.Draw(image).line(
        [(scaled(x), scaled(y)) for x, y in points], fill=fill, width=scaled(width)
    )


def new_sheet(width: int, height: int, band: str) -> Image.Image:
    sheet = Image.new("RGBA", (scaled(width + 18), scaled(height + 18)), (0, 0, 0, 0))
    rounded(sheet, (12, 12, width + 12, height + 12), 5, SHADOW)
    rounded(sheet, (0, 0, width, height), 5, WHITE)
    rounded(sheet, (0, 0, width, 46), 5, band)
    ImageDraw.Draw(sheet).rectangle(box((0, 34, width, 46)), fill=band)
    return sheet


def question_sheet(face: str) -> Image.Image:
    sheet = new_sheet(230, 285, INK)
    text(sheet, (16, 11), "日本語", face, 20, WHITE)
    text(sheet, (93, 15), "/  QUESTION", face, 14, WHITE)
    text(sheet, (18, 63), "質問", face, 34)
    text(sheet, (18, 116), "この書類を", face, 23)
    text(sheet, (18, 151), "説明してください", face, 23)
    for y, width in ((207, 174), (231, 150), (255, 181)):
        line(sheet, ((18, y), (18 + width, y)), TEAL_DARK, 3)
    return sheet.rotate(6, resample=Image.Resampling.BICUBIC, expand=True)


def answer_sheet(face: str) -> Image.Image:
    sheet = new_sheet(214, 285, CORAL)
    text(sheet, (16, 7), "A4", face, 25)
    text(sheet, (76, 14), "/  REPLY", face, 16)
    text(sheet, (18, 62), "回答", face, 34)
    text(sheet, (18, 116), "やさしく", face, 25)
    text(sheet, (18, 154), "お答えします", face, 25)
    for y, width in ((207, 164), (231, 137)):
        line(sheet, ((18, y), (18 + width, y)), TEAL_DARK, 3)
    text(sheet, (177, 254), "1 / 1", face, 14, MUTED)
    return sheet.rotate(-4, resample=Image.Resampling.BICUBIC, expand=True)


def paste(image: Image.Image, overlay: Image.Image, xy: tuple[int, int]) -> None:
    image.alpha_composite(overlay, (scaled(xy[0]), scaled(xy[1])))


def draw_scene(face: str) -> Image.Image:
    image = Image.new("RGBA", (scaled(WIDTH), scaled(HEIGHT)), PAPER)
    pen = ImageDraw.Draw(image)

    # Flat office-paper backdrop and registration marks.
    pen.ellipse(box((657, 28, 1250, 621)), fill=TEAL)
    for x, y in ((1201, 93), (689, 154), (1190, 564)):
        line(image, ((x - 10, y), (x + 10, y)), CORAL, 5)
        line(image, ((x, y - 10), (x, y + 10)), CORAL, 5)
    for x, y in ((620, 92), (1230, 198), (703, 562)):
        pen.ellipse(box((x - 4, y - 4, x + 4, y + 4)), fill=INK)

    # Repository identity and bilingual promise.
    rounded(image, (62, 45, 292, 87), 21, INK)
    text(image, (83, 55), "OPEN SOURCE  •  日本語", face, 18, WHITE)
    text(image, (55, 102), "fax", face, 196, INK, stroke=1)
    brand_width = font(face, 196).getlength("fax") / SCALE
    text(image, (55 + brand_width - 5, 102), "&", face, 196, CORAL, stroke=1)
    text(image, (64, 310), "FAXで、AIに相談。", face, 48)
    text(image, (64, 382), "Ask AI by fax.", face, 38, MUTED)
    text(image, (64, 431), "Read the answer on paper.", face, 38, MUTED)
    line(image, ((64, 518), (112, 518)), CORAL, 6)
    text(image, (128, 502), "質問を印刷。回答も紙で。", face, 25)

    # Japanese input page sits behind the fax machine's feeder.
    paste(image, question_sheet(face), (756, 39))

    # Original geometric fax machine, including handset, display and keypad.
    rounded(image, (634, 296, 1065, 491), 34, SHADOW)
    rounded(image, (620, 282, 1051, 477), 34, INK)
    rounded(image, (646, 303, 1027, 379), 20, TEAL_DARK)
    rounded(image, (674, 321, 862, 355), 8, TEAL)
    text(image, (693, 327), "FAX  READY", face, 16)
    for row in range(3):
        for column in range(3):
            x, y = 907 + column * 32, 316 + row * 21
            pen.ellipse(box((x, y, x + 13, y + 13)), fill=WHITE)
    rounded(image, (596, 321, 652, 438), 23, TEAL_DARK)
    rounded(image, (588, 315, 655, 351), 18, INK)
    rounded(image, (588, 405, 655, 441), 18, INK)
    rounded(image, (667, 401, 911, 448), 12, TEAL_DARK)
    rounded(image, (690, 413, 870, 426), 5, PAPER)
    pen.ellipse(box((879, 404, 919, 444)), fill=CORAL)
    line(image, ((940, 423), (977, 423)), WHITE, 4)
    line(image, ((965, 412), (978, 423), (965, 434)), WHITE, 4)
    line(
        image,
        ((620, 439), (620, 454), (650, 454), (650, 465), (680, 465)),
        TEAL_DARK,
        5,
    )

    # A complete A4-proportioned answer page exits on the right.
    paste(image, answer_sheet(face), (968, 306))
    return image


def main() -> None:
    output = Path(__file__).with_name("social-preview.png")
    image = draw_scene(find_font()).convert("RGB").resize(
        (WIDTH, HEIGHT), Image.Resampling.LANCZOS
    )
    metadata = PngImagePlugin.PngInfo()
    metadata.add_text("Title", "fax& — Ask AI by fax. Read the answer on paper.")
    metadata.add_text("Source", "docs/generate_social_preview.py; original geometric artwork")
    metadata.add_text(
        "License",
        "Artwork and generator: repository MIT license. Rendered with BIZ UDGothic, "
        "SIL Open Font License 1.1; no font file embedded. No external logos or illustrations.",
    )
    image.save(output, format="PNG", optimize=True, pnginfo=metadata)
    size = output.stat().st_size
    if image.size != (WIDTH, HEIGHT) or size >= 1_000_000:
        raise RuntimeError(f"Invalid social preview: {image.size}, {size} bytes")
    print(f"{output}: {WIDTH}x{HEIGHT}, {size:,} bytes")


if __name__ == "__main__":
    main()
