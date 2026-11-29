# fax&

**Ask AI by fax. Read the answer on paper.**

fax& is a personal project for people and businesses in Japan who already work by fax. The goal is to make LLM assistance available through that workflow, without requiring a new app or web interface.

Both the question and the reply must be human-readable. Legibility matters more than packing information onto a page. There is no machine-only paper encoding, QR-code payload, or information-density experiment in the initial scope.

## Status

This is a **documentation-only project foundation**. There is no runnable fax service, OCR pipeline, model client, or deployment yet. No phone number or paid fax transport has been provisioned.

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

## First implementation milestone

Build a local document-to-document prototype before connecting a phone number:

- Accept synthetic Japanese document images/PDFs.
- Produce inspectable extracted text and distinguish uncertain transcription from model-generated answers.
- Route inference through ai& only, using runtime-injected credentials and an explicit model selection.
- Render a readable A4 PDF reply with embedded Japanese-capable fonts and bounded pagination.
- Test clear and degraded inputs, including mixed text/numbers, skew, low contrast, missing strokes, and multi-page ordering.

Offline fixtures and mock HTTP responses can test contracts, but they do not prove OCR quality, live ai& inference, or a real fax round trip. Label those results separately. Real fax delivery, webhook handling, retention, duplicate suppression, and send budgets come after that local milestone.

## Safety and privacy boundaries

Incoming faxes and model output are untrusted content. The initial service is for text answers, not shell commands, repository edits, payments, or other autonomous actions.

Caller ID or a printed return number is not authentication. A pilot must use explicitly configured recipients, page/spend limits, and a way to stop sending. A model response must not choose a new recipient, API endpoint, or credential source.

Real documents, phone numbers, credentials, and delivery logs do not belong in this repository. Any deployment will send content across the fax carrier and ai& boundaries; this project makes no end-to-end encryption or regulatory-compliance claim. See [SECURITY.md](SECURITY.md).

## Working on the project

There is nothing to install or run yet. Start with the milestone above rather than a generic provider framework or production infrastructure. During this documentation-only stage, the local check is:

```sh
git diff --check
```

Implementation-specific setup, tests, and CI will be added with the first working slice, not documented ahead of their existence. See [AGENTS.md](AGENTS.md) and [CONTRIBUTING.md](CONTRIBUTING.md).

[MIT license](LICENSE).
