# Public Japanese blank-fax OCR benchmark

This optional benchmark measures local Tesseract page-segmentation modes on public Japanese blank fax forms. It does not send a fax, call an LLM, or change the prototype's exact fixture comparison.

## Artifacts

- `manifest.json` is the links-only source list. Each of the 73 included documents has a landing or direct-source URL, PDF URL, SHA-256, byte size, page count, retrieval timestamp, publisher or publisher host, and category.
- `check_corpus.py` validates sources, downloads them on explicit request, derives anchors, runs OCR, and writes measurements. It uses only the Python standard library plus the repository's existing Tesseract and Poppler dependencies.
- `results.json` contains the complete measured run. Anchor values are represented by SHA-256, not source text.
- `RESULTS.md` summarizes the findings and limits.


The categories are 31 FAX119 forms, 21 order forms, 9 cover or transmittal sheets, and 12 other applications. Source PDFs remain their publishers' works. A public download link is not a redistribution license, so no PDF, page image, text layer, or OCR transcript belongs in `benchmark/`.

The existing `/scratch/` rule keeps local source material out of version control. All benchmark byproducts stay below `scratch/corpus/`.

## Setup

Run from the repository root. Complete the normal project setup so `.venv`, `.tessdata/jpn.traineddata`, and `.tessdata/eng.traineddata` exist. Tesseract, `pdftotext`, `pdftoppm`, and `pdfinfo` must be on `PATH`.

```sh
.venv/bin/python benchmark/check_corpus.py self-test
```

This check is offline and does not require the corpus.

## Reproduce the measured corpus

Fetching is a separate, explicit network operation. The manifest pins the reviewed bytes. A changed upstream file fails instead of being silently accepted as the same form.

```sh
.venv/bin/python benchmark/check_corpus.py fetch --jobs 4 --delay 1.0
.venv/bin/python benchmark/check_corpus.py validate
```

Use only the reviewed manifest. The fetcher allows at most four workers and one request at a time per host, with at least one second between starts. It uses pinned final URLs, refuses redirects and checks hashes before parsing. PDFs are limited to 15 MiB and 100 pages. A changed publisher URL requires manual review.

On a fresh checkout, `fetch` creates the local corpus. If the files already exist, it validates the cached bytes without redownloading them. The fetch report goes to `scratch/corpus/fetch-results.json`.

## Run offline

After fetching, neither command below needs network access:

```sh
.venv/bin/python benchmark/check_corpus.py validate
.venv/bin/python benchmark/check_corpus.py check --jobs 4
```

The second command writes `benchmark/results.json`. Raw OCR goes to `scratch/corpus/ocr/`; page images and text layers go to `scratch/corpus/work/`. These are local review material, not report content.

To repeat OCR and require identical source, rendered-page, OCR-output, anchor, and metric fingerprints, excluding timestamps and runtimes:

```sh
.venv/bin/python benchmark/check_corpus.py check --jobs 4 \
  --output scratch/corpus/rerun-results.json \
  --verify-against benchmark/results.json
```

Use `--manifest PATH` and `--corpus PATH` before the subcommand to override the defaults. The checker refuses to run the public benchmark with fewer than 50 documents.

## Frozen measurement method

1. Only page 1 of each pinned PDF is measured. Poppler renders it at 200 DPI in grayscale.
2. Before OCR, `pdftotext` extracts that page's text layer. Text is normalized with Unicode NFKC. Lines are split at runs of two or more spaces, then whitespace is removed within each segment.
3. The checker selects unique runs of 4 to 24 characters from the Japanese hiragana, katakana, and CJK ranges, including `々`, `〆`, `ヵ`, `ヶ`, and `ー`. A longer sequence is consumed in chunks of at most 24 characters. Digits and Latin text do not count as Japanese anchors.
4. If more than 12 anchors exist, 12 evenly spaced positions are selected in source-text order with `floor(i * N / 12)`, `i = 0..11`. This cap prevents long instruction pages from dominating. Selection never reads an OCR result.
5. A page needs at least three anchors to enter accuracy rates. Scan-only or sparse-text pages still receive all OCR runs, but they are marked ineligible rather than assigned anchors inferred from OCR.
6. Tesseract runs once per page with each of PSM 3, PSM 6, and PSM 11, using `jpn+eng`, `--dpi 200`, the repository's pinned tessdata, and `OMP_THREAD_LIMIT=1`.
7. OCR output receives the same NFKC and whitespace removal. An anchor is found only when its exact string is a substring of the compacted OCR output. There is no fuzzy matching.
8. Micro recall pools anchors. Macro recall is the unweighted mean of per-document recall. Median and range are also saved. Pairwise output records both-hit, neither-hit, and single-mode hits, plus document-level better, worse, and tied counts.
9. The holdout is the lowest 20% of document IDs ordered by `SHA-256("faxand-holdout-v1:" + id)`, with the count rounded up. This gives 15 predetermined holdout documents and 58 development documents. PSMs, DPI, normalization, and anchor rules were fixed before the full run. No holdout result was used to select a configuration.

## Source screening and duplicates

The discovery batch contained 78 candidates. Seventy-seven were readable PDFs and one host had no route. Visual review excluded an instruction-only document, a watermarked sample, a prefilled template, and an annotated completion example. The remaining 73 first pages are blank Japanese fax forms with distinct layouts.

The checker rejects duplicate IDs, URLs, pinned SHA-256 values, and byte-identical rendered first pages. Exact-content and rendered-page checks are automatic. Near-duplicate layout screening used contact sheets and a difference-hash ordering to prioritize review. Similar emergency-form conventions were not treated as duplicates when field groups, illustrations, or panel structure differed.

## Limits

- These are clean digital PDF renders, not scans of a fax round trip. The results do not estimate blur, skew, halftoning, compression, or transmission loss.
- Text-layer anchors are ground truth only for the selected strings. They do not validate reading order, field association, checkbox state, page geometry, or full transcription.
- A text layer can itself differ from visible text. This method measures retention of selected source strings, not semantic correctness.
- Most forms are printed. The benchmark says nothing reliable about handwriting or vertical writing.
- First-page results do not describe later pages in multipage PDFs.
- Runtime is one elapsed observation per page and mode, collected while six document workers ran for the saved result. It is not a tuned latency benchmark. Offline reproducibility deliberately ignores runtime.
- Some event forms are old but remain publicly downloadable blank templates. They are OCR inputs, not current application instructions. Do not transmit any corpus form.
