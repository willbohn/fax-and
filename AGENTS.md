# fax& project guide

Build human-readable fax conversations with LLMs for people and businesses in Japan. `README.md` is the current product brief and distinguishes planned behavior from implemented behavior.

## Current state and checks

This is a documentation-only foundation. No application code, dependencies, executable entrypoint, or application CI exists yet. Run `git diff --check` from the repository root for documentation changes. Do not invent run commands or claim a fax/AI round trip has been tested.

With the first executable slice, add its actual setup/run instructions, focused automated tests, and suitable pinned security checks. Documentation-only status is the current security-CI exception, not an exemption for future code.

## Product invariants

- ai& is the only initial product LLM provider. Do not add another provider or a generic routing framework speculatively.
- Both input and output are ordinary human-readable pages. No dense machine-only encodings or required QR/barcode payloads.
- Prioritize Japanese text fidelity, legible A4 output, font embedding, and sensible pagination over information density.
- Keep transcription uncertainty visible, especially for names, dates, and amounts. A generated answer is not an exact transcription.
- Start with local synthetic document fixtures. Mock responses, live ai& calls, and real fax transmission are different levels of evidence.
- Fax content and model output must not authorize tools, recipient changes, credential access, or spending.
- Keep real documents, credentials, phone numbers, and private operational notes out of Git. Ignored files still require care before staging.

Use [CONTRIBUTING.md](CONTRIBUTING.md) for contributions, [SECURITY.md](SECURITY.md) for disclosure and data boundaries, and [CHANGELOG.md](CHANGELOG.md) for user-visible changes. Do not represent a planned feature as shipped.
