"""Rebuild the synthetic question and a copy with a damaged numeric field."""
from pathlib import Path
import os
import subprocess

from PIL import Image, ImageDraw, ImageFont


def main() -> None:
    folder = Path(__file__).parent
    face = subprocess.check_output(['fc-match', '-f', '%{file}', 'BIZ UDGothic'], text=True,
                                   env={'PATH': os.defpath, 'HOME': str(Path.home())}, timeout=5)
    font = ImageFont.truetype(face, 48)
    page = Image.new('L', (1654, 2339), 'white')
    pen = ImageDraw.Draw(page)
    for i, line in enumerate((folder / 'question.txt').read_text(encoding='utf8').splitlines()):
        pen.text((120, 130 + i * 75), line, fill=0, font=font)
    page.save(folder / 'question.png', dpi=(200, 200))
    x = 120 + font.getlength('机が')
    pen.rectangle((x, 205, x + font.getlength('12'), 268), fill=255)
    page.resize((827, 1170)).rotate(1, fillcolor=255).point(lambda v: 130 + v * .45).save(
        folder / 'degraded.png', dpi=(100, 100))


if __name__ == '__main__':
    main()
