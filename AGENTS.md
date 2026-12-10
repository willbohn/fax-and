# fax& project guide

Build human-readable fax conversations with LLMs for people and businesses in Japan. `README.md` is the current product brief and distinguishes planned behavior from implemented behavior.

## Current state and checks

From the repo root, follow the Linux setup in [README.md](README.md#try-it-without-a-fax-machine-or-an-api-key). Run `.venv/bin/python faxand.py fixtures/question.png` for the offline example and `.venv/bin/python -m unittest -v` for OCR, PDF and loopback HTTP checks. Use `git diff --check` for whitespace. The workflow also runs Opengrep with local rules; none of these checks authorize a live call.

`faxand.py` owns OCR and the exact fixture comparison. `aiand.py` owns the only remote request; `paper.py` prints plain text. Do not loosen the comparison to get a degraded scan through. A general-purpose review workflow is not implemented.

## Product invariants

- ai& is the only initial product LLM provider. Do not add another provider or a generic routing framework speculatively.
- Both input and output are ordinary human-readable pages. No dense machine-only encodings or required QR/barcode payloads.
- Prioritize Japanese text fidelity, legible A4 output, font embedding, and sensible pagination over information density.
- Keep transcription uncertainty visible, especially for names, dates, and amounts. A generated answer is not an exact transcription.
- Start with local synthetic document fixtures. Mock responses, live ai& calls, and real fax transmission are different levels of evidence.
- Fax content and model output must not authorize tools, recipient changes, credential access, or spending.
- Keep real documents, credentials, phone numbers, and private operational notes out of Git. Ignored files still require care before staging.

Use [CONTRIBUTING.md](CONTRIBUTING.md) for contributions, [SECURITY.md](SECURITY.md) for disclosure and data boundaries, and [CHANGELOG.md](CHANGELOG.md) for user-visible changes. Do not represent a planned feature as shipped.
