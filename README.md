# fax&

[日本語](README.ja.md) · [OCR results on 73 Japanese fax forms](benchmark/RESULTS.md)

![A fax machine between a Japanese question page and an A4 reply](docs/social-preview.png)

**What if you could ask an AI a question without giving the fax machine a software update?** The idea is a conversation on paper. What works today is the middle of that conversation: a Linux CLI reads a Japanese page and writes text you can inspect. For the included question, it also prints a sample answer to PDF. There is no fax number to call.

## Try it without a fax machine or an API key

Download and extract the [source archive](https://github.com/willbohn/fax-and/releases), or clone this repository. Open a terminal in the directory containing `faxand.py`. On Ubuntu 24.04:

```sh
sudo apt-get update
sudo apt-get install -y python3 python3-venv curl tesseract-ocr fontconfig fonts-morisawa-bizud-gothic poppler-utils
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
sh setup-ocr.sh
.venv/bin/python faxand.py fixtures/question.png
```

Setup downloads packages and two checksum-verified OCR language files. The last command works offline. Open the printed `output/run-…` directory: `extracted.txt` is the transcription, and `answer-mock.pdf` is a one-page reply labeled **回答例（模擬）** (“sample answer”). Twelve desks, three per row: four rows. This is a fixed answer, not AI inference. Print it on A4 at actual size if you want the paper version.

## Bring a page from your machine

Use a **blank public form or synthetic page**, not a customer document. Menu names vary. The handoff is a file, not a phone connection:

| What your device gives you | What to do |
|---|---|
| Paper only | Scan the printed page on a separate scanner, upright, grayscale, around 200 dpi. Save as PNG. No scanner? Use the included fixture. |
| A multifunction printer with scan-to-file | Use its scan function, not its fax dialer. Save a single PNG to your computer. If it only exports PDF, use the next step. |
| A PDF exported by a device or received in a digital inbox | Save the blank test PDF locally. Render the page you want: `pdftoppm -f 1 -l 1 -singlefile -r 200 -gray -png FORM.pdf FORM`. This produces `FORM.png`. The CLI does not monitor your inbox. |

```sh
.venv/bin/python faxand.py FORM.png --ocr-only
```

Open `extracted.txt` beside the original. **This mode produces no answer PDF.** Check digits, names and which label belongs to which box. Use one page of horizontally written Japanese text, at most 4 MiB and 8 megapixels. Handwriting, vertical text and transmitted or low-resolution copies are not validated. Do not use for emergency communications. No mode dials or sends a fax, selects a fax recipient or prints automatically.

## Where the data goes

```mermaid
flowchart TD
  png[One local PNG] --> ocr[Local Japanese and English OCR]
  ocr --> txt[Private run directory: extracted.txt]
  txt -->|OCR only| inspect[Compare with original and stop]
  txt -->|Answer mode| gate{Matches synthetic question?}
  gate -->|No| stop[Stop for review: exit 2]
  gate -->|Yes: default| sample[Fixed sample text]
  gate -->|Yes: explicit live model| api[Text only to ai& over HTTPS]
  sample --> pdf[Local monochrome A4 PDF]
  api -->|Complete reply| pdf
```

- **Default:** single-block OCR and an exact fixture comparison apart from outer whitespace. Try `fixtures/degraded.png` instead: the desk count is missing. You get text to review, no PDF, and exit code 2.
- **`--ocr-only`:** automatic page layout (Tesseract PSM 3). Of 73 blank fax forms tested, 72 had a text layer for scoring. Automatic layout recovered 666 of 844 selected Japanese strings, versus 633 with single-block layout (PSM 6). These were clean digital renders, **not** transmissions or a test of field accuracy. [Methods, source links and reproduction](benchmark/README.md). Only links, hashes, metadata and measurements are distributed, not the third-party forms.
- **`--live-model ID`:** fixture-gated, opt-in, **not validated live**. Only with an approved account and budget, inject `FAXAND_AIAND_KEY` via a secret manager and select an explicit [ai& model](https://docs.aiand.com/api/models/). The client sends the verified transcript, not the image, to `api.aiand.com`. One request; no redirects, retries or provider fallback; 25-second deadline and 512 completion-token cap. A timeout may still incur a charge. A complete, renderable response yields `answer-aiand.pdf`, labeled `回答（ai&）`. Independent project; ai& is the only product LLM provider.

`--out DIR` changes where run directories are created. Delete them when finished. PDFs embed a Japanese font, keep 15-point body text and stop at two A4 pages instead of shrinking text. Documents and replies never authorize tool use or spending. See [security and privacy](SECURITY.md).

## Development

Run `.venv/bin/python -m unittest -v` for offline CLI, rendering and loopback HTTP tests. Regenerate the synthetic fixtures with `.venv/bin/python fixtures/make_pages.py`. The [optional benchmark](benchmark/README.md) fetches publisher documents only on request. [Project guide](AGENTS.md) · [Contributing](CONTRIBUTING.md) · [Changelog](CHANGELOG.md) · [MIT license](LICENSE) · [BIZ UDGothic font notice](fixtures/FONT-LICENSE.txt).
