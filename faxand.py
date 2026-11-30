"""Local, single-question proof of concept. Only a verified synthetic transcript can advance."""
import argparse
import io
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from PIL import Image
from PIL.PngImagePlugin import PngImageFile

import aiand
from paper import render

ROOT = Path(__file__).resolve().parent
MOCK = '机は4列に並べられます。\n12台を3台ずつに分けるので、12 ÷ 3 = 4 です。'


def extract(path: Path) -> str:
    if not path.is_file():
        raise ValueError('Expected a regular PNG file.')
    with path.open('rb') as src:
        data = src.read(4 * 1024**2 + 1)
    if len(data) > 4 * 1024**2:
        raise ValueError('PNG exceeds 4 MiB.')
    try:
        with Image.open(io.BytesIO(data), formats=['PNG']) as img:
            if not isinstance(img, PngImageFile) or img.width * img.height > 8_000_000 or img.n_frames != 1:
                raise ValueError('Expected one PNG page, at most 8 megapixels.')
            pixels = io.BytesIO()
            img.convert('L').save(pixels, 'PPM')
    except (Image.DecompressionBombError, OSError, SyntaxError):
        raise ValueError('Unreadable PNG; request a clear copy.') from None
    proc = subprocess.run(['tesseract', 'stdin', 'stdout', '--tessdata-dir', str(ROOT / '.tessdata'),
                           '-l', 'jpn+eng', '--psm', '6', '--dpi', '200'], input=pixels.getvalue(),
                          stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=20,
                          env={'PATH': os.defpath, 'OMP_THREAD_LIMIT': '1'})
    if proc.returncode:
        raise ValueError('OCR failed; check Tesseract and run sh setup-ocr.sh.')
    return proc.stdout.decode('utf-8')


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('png', type=Path)
    parser.add_argument('--out', type=Path, default=Path('output'))
    parser.add_argument('--live-model', metavar='ID', help='one paid ai& request; approval required')
    args = parser.parse_args()
    try:
        text = extract(args.png)
        args.out.mkdir(mode=0o700, parents=True, exist_ok=True)
        run = Path(tempfile.mkdtemp(dir=args.out, prefix='run-'))
        (run / 'extracted.txt').write_text(text, encoding='utf-8')
        print(run)
        expected = (ROOT / 'fixtures/question.txt').read_text(encoding='utf-8')
        if text.strip() != expected.strip():
            print('Review required: transcription differs from the synthetic original. No answer.', file=sys.stderr)
            return 2
        mock = args.live_model is None
        answer = MOCK if mock else aiand.live(args.live_model, text.strip())
        pdf = render(answer, mock)
        (run / ('answer-mock.pdf' if mock else 'answer-aiand.pdf')).write_bytes(pdf)
        print('Mock answer; no inference.' if mock else 'Live ai& answer.')
        return 0
    except (ValueError, OSError, subprocess.SubprocessError) as exc:
        print(str(exc) if type(exc) is ValueError else 'Local file or subprocess failure.', file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
