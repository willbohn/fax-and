# OCR comparison results

## Outcome

All 73 pinned PDFs completed PSM 3, 6, and 11 successfully, for 219 OCR executions. Seventy-two pages had at least three automatically derived Japanese anchors. They contribute 844 scored anchors. The remaining page is scan-only and has no usable text layer; its OCR runs are saved but it is excluded from accuracy rates.

PSM 3 has the highest pooled and holdout anchor recall in this run. PSM 11 is close behind overall and leads on cover sheets. PSM 6 has the lowest pooled recall. These are exact-anchor results on clean digital renders, not full-fax transcription accuracy.

## Corpus and run

- 73 distinct source URLs, PDF SHA-256 values, and rendered first pages.
- 31 FAX119 forms, 21 order forms, 9 cover sheets, and 12 other applications.
- 72 anchor-eligible pages. One scan-only page is excluded from rates.
- 58 development documents and 15 predetermined holdout documents.
- Tesseract 5.5.4, Poppler 26.11.0, Python 3.14.10, Linux x86-64.
- 200 DPI grayscale, `jpn+eng`, one OCR thread per process, six concurrent document workers.
- Repository-pinned `jpn.traineddata` SHA-256 `1f5de9236d2e85f5fdf4b3c500f2d4926f8d9449f28f5394472d9e8d83b91b4d`.
- Repository-pinned `eng.traineddata` SHA-256 `7d4322bd2a7749724879683fc3912cb542f19906c83bcc1a52132556427170b2`.

The full environment and manifest fingerprint are in `results.json`. Per-source provenance and SHA-256 values are in `manifest.json`.

## Anchor recall

Micro recall pools all anchors. Macro recall gives each eligible document equal weight. Counts below are matched anchors divided by all eligible anchors.

| Split | Mode | Matched | Micro | Macro mean | Macro median | Per-document range |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| All | PSM 3 | 666 / 844 | 78.91% | 79.03% | 83.33% | 30.00–100.00% |
| All | PSM 6 | 633 / 844 | 75.00% | 74.35% | 75.00% | 0.00–100.00% |
| All | PSM 11 | 656 / 844 | 77.73% | 77.84% | 81.67% | 30.00–100.00% |
| Development | PSM 3 | 532 / 664 | 80.12% | 80.24% | 83.33% | 30.00–100.00% |
| Development | PSM 6 | 505 / 664 | 76.05% | 75.20% | 75.00% | 0.00–100.00% |
| Development | PSM 11 | 525 / 664 | 79.07% | 79.18% | 83.33% | 30.00–100.00% |
| Holdout | PSM 3 | 134 / 180 | 74.44% | 74.44% | 83.33% | 41.67–100.00% |
| Holdout | PSM 6 | 128 / 180 | 71.11% | 71.11% | 75.00% | 41.67–83.33% |
| Holdout | PSM 11 | 131 / 180 | 72.78% | 72.78% | 75.00% | 41.67–91.67% |

Every holdout document has 12 eligible anchors, so holdout micro and macro means are identical. The holdout preserves the same mode ordering as the full corpus, but 15 documents and 180 anchors are too few for a broad ranking claim. No configuration was selected from the holdout.

## By category

This table reports micro recall. The Matsudo scan-only FAX119 page is not included, leaving 30 eligible FAX119 pages.

| Category | Eligible pages | Anchors | PSM 3 | PSM 6 | PSM 11 |
| --- | ---: | ---: | ---: | ---: | ---: |
| FAX119 | 30 | 357 | 75.07% | 71.15% | 71.99% |
| Order | 21 | 244 | 78.28% | 77.05% | 77.87% |
| Cover | 9 | 99 | 83.84% | 74.75% | **86.87%** |
| Application | 12 | 144 | **86.11%** | 81.25% | 85.42% |

PSM 3 is best in this run for FAX119 and applications. PSM 11 is best for cover sheets and narrowly behind PSM 3 on order forms. The cover-sheet macro means are 85.19% for PSM 3, 68.52% for PSM 6, and 87.96% for PSM 11. PSM 6's low macro mean includes one three-anchor page where it found no anchors, so this category result is sensitive to a small sample.

## Paired differences

The modes do not succeed on identical strings. Across all 844 anchors:

| Comparison | Both found | Neither found | First only | Second only | First better / second better / tied documents |
| --- | ---: | ---: | ---: | ---: | ---: |
| PSM 3 vs PSM 6 | 555 | 100 | 111 | 78 | 36 / 19 / 17 |
| PSM 3 vs PSM 11 | 576 | 98 | 90 | 80 | 28 / 23 / 21 |
| PSM 6 vs PSM 11 | 527 | 82 | 106 | 129 | 26 / 32 / 14 |

On the holdout, PSM 3 is better than PSM 6 on 9 documents, worse on 4, and tied on 2. Against PSM 11, it is better on 7, worse on 3, and tied on 5. PSM 3 finds 21 holdout anchors that PSM 6 misses, while PSM 6 finds 15 that PSM 3 misses. For PSM 3 versus PSM 11, those counts are 20 and 17.

No mode wins every page. PSM 3 is the strongest default candidate in this measurement, but the paired misses and the cover-sheet result argue against claiming that it is uniformly superior. An ensemble was not implemented or measured.

## Runtime observations

Runtime is secondary and has one observation per page and mode. Values below are sums and spreads of individual Tesseract elapsed times, not end-to-end wall time for the concurrent run.

| Mode | Total across 73 pages | Median per page | Minimum | Maximum |
| --- | ---: | ---: | ---: | ---: |
| PSM 3 | 77.058 s | 1.010 s | 0.292 s | 2.217 s |
| PSM 6 | 82.934 s | 1.116 s | 0.249 s | 2.298 s |
| PSM 11 | 80.407 s | 1.073 s | 0.294 s | 1.971 s |

Other document workers, PDF rendering, host load, and page complexity limit these timings. They should not be used as a tuned performance ranking.

## Interpretation and remaining gaps

PSM 6 is not the best-performing mode on these clean forms, but no mode approaches complete anchor recovery. The benchmark does not support a claim of reliable full-document transcription, field extraction, handwriting support, or fax-degradation tolerance.

The holdout guards against choosing anchors or modes after seeing all pages. It does not make the corpus representative of every Japanese fax. Municipal emergency forms are heavily represented, and actual faxes may be noisier. A future study should preregister any new configuration and use scanned or degraded copies with independently checked ground truth. That would be new work, not a silent revision of this frozen result.

## Reproduction evidence

The primary result is `benchmark/results.json`. A second offline run wrote `scratch/corpus/rerun-results.json` and used `--verify-against benchmark/results.json` to require equal source, rendered-page, OCR-output, anchor, and metric fingerprints. It passed. Timestamps and elapsed times were excluded from that comparison. The commands are in `README.md`.
