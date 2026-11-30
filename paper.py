"""Lay out plain text only; refuse missing glyphs or more than two A4 pages."""
import io
import os
from pathlib import Path
import subprocess
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas


def render(answer: str, mock: bool) -> bytes:
    face = subprocess.check_output(['fc-match', '-f', '%{file}', 'BIZ UDGothic'], text=True,
                                   env={'PATH': os.defpath, 'HOME': str(Path.home())}, timeout=5).strip()
    font = TTFont('FaxJP', face)
    if font.face.name != b'BIZUDGothic-Regular':
        raise ValueError('Install BIZ UDGothic Regular before rendering.')
    pdfmetrics.registerFont(font)
    title = '回答例（模擬）' if mock else '回答（ai&）'
    lines: list[str] = []
    width, height = A4
    for paragraph in answer.split('\n'):
        line = ''
        for c in paragraph:
            if not c.isprintable() and c != '　' or not font.face.charToGlyph.get(ord(c)):
                raise ValueError('Unsupported answer character; review required.')
            if pdfmetrics.stringWidth(line + c, 'FaxJP', 15) > width - 112:
                lines.append(line)
                line = ''
            line += c
        lines.append(line)
    pages = [lines[i:i+24] for i in range(0, len(lines), 24)]
    if len(pages) > 2:
        raise ValueError('Answer exceeds two pages; review required.')
    buf = io.BytesIO()
    # ReportLab accepts a font name here; its bundled stub incorrectly specifies float.
    pdf = Canvas(buf, pagesize=A4, initialFontName='FaxJP', invariant=1)  # pyright: ignore[reportArgumentType]
    pdf.setTitle(title)
    for n, page in enumerate(pages, 1):
        pdf.setFont('FaxJP', 12)
        pdf.drawString(56, height-65, 'fax&   /   合成資料   /   TEST-01')
        pdf.setFont('FaxJP', 24)
        pdf.drawString(56, height-112, title)
        pdf.line(56, height-132, width-56, height-132)
        pdf.setFont('FaxJP', 15)
        for i, line in enumerate(page):
            pdf.drawString(56, height-174-i*24, line)
        pdf.setFont('FaxJP', 12)
        pdf.drawRightString(width-56, 48, f'{n} / {len(pages)}')
        pdf.showPage()
    pdf.save()
    return buf.getvalue()
