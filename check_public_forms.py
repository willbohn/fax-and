"""Opt-in OCR spot check on two fingerprinted, public blank fax templates."""
import argparse
from hashlib import sha256
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from faxand import extract


FORMS = (
    ('cover.pdf', '8f7aed8112b0dc4924e97a7224f274a318e2ebf2d4b93adda8750c6f673e461b',
     ('FAX', '送付', '枚数', '返信')),
    ('yao.pdf', '4d9d724a972d964156077313b5755a41b71e1d3bdb6a117654c105221a2fb1bb',
     ('粗大', '長さ', '400', '800')),
)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path)
    directory = parser.parse_args().directory
    with TemporaryDirectory() as temp:
        for name, digest, anchors in FORMS:
            with (directory / name).open('rb') as src:
                data = src.read(2 * 1024**2)
            if sha256(data).hexdigest() != digest:
                raise SystemExit(f'{name}: unknown PDF revision; inspect the source before updating.')
            prefix = Path(temp) / 'page'
            subprocess.run(['pdftoppm', '-f', '1', '-l', '1', '-singlefile', '-r', '200',
                            '-gray', '-png', '-', str(prefix)], input=data, check=True, timeout=20)
            text = ''.join(extract(prefix.with_suffix('.png')).split())
            missing = [anchor for anchor in anchors if anchor not in text]
            if missing:
                raise SystemExit(f'{name}: missing OCR anchors: {missing}')
            print(f'{name}: found {", ".join(anchors)}')


if __name__ == '__main__':
    main()
