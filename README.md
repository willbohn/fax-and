# fax&

**Ask AI by fax. Read the answer on paper.**

fax& is a personal project for people and businesses in Japan who already work by fax. The goal is to make LLM assistance available through that workflow, without requiring a new app or web interface.

Both the question and the reply must be human-readable. Legibility matters more than packing information onto a page. There is no machine-only paper encoding, QR-code payload, or information-density experiment in the initial scope.

## Status

The local CLI reads one synthetic Japanese question page and writes its transcription and an A4 reply. By default the reply is a labeled, fixed example, not model inference. There is no fax service or deployment.

The initial product will use **[ai&](https://aiand.com) as its only LLM provider**. This is an independent project, not an official ai& product. The fax transport service is a separate decision and has not been selected.

## The experience we want

1. A person faxes a printed question or document.
2. fax& interprets it, asking for a clearer copy when important text is uncertain.
3. ai& produces an answer.
4. The person receives a short, legible fax reply.

Early uses could include explaining a document, drafting a response, translation, or answering a general question. The first pilot should handle ordinary printed Japanese text. Handwriting, complex forms, and vertical text need separate evaluation before they are advertised as supported.

### Japanese-first, readable by people

- Japanese input and output are first-class, including mixed kanji, kana, Latin text, and numbers.
- Start with A4 layouts, monochrome output, embedded Japanese-capable fonts, generous margins, and readable body text.
- Prefer shorter answers or another clearly numbered page over smaller type.
- Use visible page numbers and a human-readable conversation reference, not a required barcode.
- Flag uncertainty in names, dates, amounts, and other consequential fields. Do not silently invent missing text.
- Print the final answer, not hidden reasoning or transport/debug information.

## Intended flow

The diagram describes the proposed system, not implemented components.

```mermaid
flowchart LR
    person["Person using a fax machine"] --> carrier["Fax transport: not selected"]
    carrier --> service["fax&: validate and interpret"]
    service --> aiand["ai& API"]
    aiand --> service
    service --> document["Readable Japanese PDF"]
    document --> carrier
    carrier --> person
```

Document interpretation may use local OCR and/or a suitable ai& vision model. Model capability and Japanese reading quality must be tested before choosing that route. No other LLM provider or automatic provider fallback is in scope.

ai& documents [Chat Completions](https://docs.aiand.com/api/chat-completions) at `https://api.aiand.com/v1/chat/completions` and a [model catalog](https://docs.aiand.com/api/models/). Model selection must use the capabilities of the chosen ai& model rather than assuming every model can read scanned pages.

## Run the local prototype

From the repository root on Linux, use Python 3.11+, `uv`, curl, Fontconfig, BIZ UDGothic Regular, Tesseract 5 and Poppler utilities. The Ubuntu font package is `fonts-morisawa-bizud-gothic`. Setup downloads Python packages and checksum-verified public OCR data; the default run needs no network or key.

```sh
uv venv .venv
uv pip install --python .venv/bin/python -r requirements.txt
sh setup-ocr.sh
.venv/bin/python faxand.py fixtures/question.png
.venv/bin/python -m unittest -v
```

Open `extracted.txt` and `answer-mock.pdf` in the run directory printed under `output/`. Each run gets a new private directory. Remove it when no longer needed. Try `.venv/bin/python faxand.py fixtures/degraded.png`: the missing desk count triggers exit 2, with text to inspect but no PDF or inference. Other errors return 1.

```mermaid
flowchart LR
    PNG --> OCR[Local Tesseract] --> transcript[extracted.txt]
    transcript --> gate{Matches fixture text?}
    gate -->|no| review[Stop for review]
    gate -->|yes, default| mock[Fixed sample answer]
    gate -->|yes, explicit live model| api[ai& HTTPS: text only]
    mock --> pdf[Local A4 PDF]
    api --> pdf
```

Pillow decodes one bounded PNG; Tesseract reads horizontal Japanese and English. The CLI compares OCR to `fixtures/question.txt` after stripping outer whitespace. This is a known-answer test, **not** a confidence score or support for arbitrary faxes. Even if another scan is readable, it stops if the text differs. Pinned OCR data matters: other language packs can produce different numeric characters. No vision model or input PDF parser is involved.

ReportLab embeds a subset of the system BIZ UDGothic font ([SIL OFL notice](fixtures/FONT-LICENSE.txt)). Fixtures are synthetic; regenerate them with `.venv/bin/python fixtures/make_pages.py`. Body text stays at 15 points and replies over two pages or with unsupported characters are rejected, not shrunk. Tesseract and its data use Apache 2.0; ReportLab uses BSD and Pillow uses MIT-CMU. No full fonts or language models are vendored.

**Live mode has not been validated.** Only after account and budget approval, inject `FAXAND_AIAND_KEY` through a secret manager and select `--live-model ID`. Never put a key in a command argument or chat. This makes one text-only chat completion request to ai&, with no redirects or retries, a 25-second deadline and 512 completion-token cap. A timeout does not prove the request was not billed. The test server runs on loopback with a dummy credential; it cannot validate live model availability, cost or quality.

### Check OCR on public Japanese fax forms

Two blank, one-page A4 forms give different layout references. [Urizo’s business fax cover sheet](https://urizo.jp/knowhow/96) puts sender and recipient side by side, followed by an attachment list and reply options. [Yao City’s bulky-waste fax application](https://www.city.yao.osaka.jp/kurashi_tetsuzuki/gomi_recycle/1003102/1003135/1003137.html) mixes checkboxes, a table, measurements and printed fees. These are publisher templates, not copies of anyone’s fax. The repository links to them rather than redistributing them.

After the setup above, download the two blank originals and run the optional local check:

```sh
mkdir -p scratch/forms
curl -fLsS https://urizo.jp/sample/fax_cover_sheet_basic.pdf -o scratch/forms/cover.pdf
curl -fLsS https://www.city.yao.osaka.jp/_res/projects/default_project/_page_/001/003/137/faxmousikomisyo.pdf -o scratch/forms/yao.pdf
.venv/bin/python check_public_forms.py scratch/forms
```

The check verifies each PDF’s SHA-256, rasterizes it at 200 dpi and runs the same OCR as the CLI. It looks for four expected strings per form, including `枚数` (page count) on the cover and the printed digits `400` and `800` on the application. It does not send text to ai&, generate a reply, validate field associations, or claim full transcription accuracy. The default suite stays synthetic and does not fetch these forms.

## Safety and privacy boundaries

Incoming faxes and model output are untrusted content. The initial service is for text answers, not shell commands, repository edits, payments, or other autonomous actions.

Caller ID or a printed return number is not authentication. A pilot must use explicitly configured recipients, page/spend limits, and a way to stop sending. A model response must not choose a new recipient, API endpoint, or credential source.

Real documents, phone numbers, credentials, and delivery logs do not belong in this repository. Any deployment will send content across the fax carrier and ai& boundaries; this project makes no end-to-end encryption or regulatory-compliance claim. See [SECURITY.md](SECURITY.md).

## Working on the project

See [AGENTS.md](AGENTS.md) and [CONTRIBUTING.md](CONTRIBUTING.md) for checks and contribution rules.

[MIT license](LICENSE).
