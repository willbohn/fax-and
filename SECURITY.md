# Security and privacy

## Reporting

Use [GitHub private vulnerability reporting](https://github.com/willbohn/fax-and/security/advisories/new) for suspected security or privacy problems. Do not put real fax documents, credentials, personal information, or exploitable details in a public issue. Prefer a minimal reproduction with synthetic data.

This repository currently contains project documentation, not a deployed service. There is no supported runtime release or service-level response guarantee yet.

## Boundaries for future implementation

- Treat fax documents, OCR text, filenames, URLs, and model responses as untrusted input.
- Authenticate transport webhooks before processing them. A genuine carrier event does not make the document's claimed sender or return destination trustworthy.
- Do not treat caller ID, a fax header, or a printed phone number as sufficient authorization to spend money or send a reply.
- Do not expose shell, filesystem mutation, payments, or other autonomous tools to incoming documents or model output.
- Keep inference on the explicitly configured ai& endpoint. Document content must not select endpoints, authentication sources, recipients, or provider fallbacks.
- Bound document size, pages, model output, retries, retention, and outbound spend. Duplicate delivery events must not cause duplicate billing or sends.
- Use isolated document processing and synthetic fixtures. Test malformed PDFs/images before exposing a public upload or webhook endpoint.
- Never commit real faxes, delivery logs, phone numbers, API keys, or credential files. Minimize retained content and verify deletion behavior when storage is introduced.

Fax delivery and hosted inference cross organizational boundaries. End-to-end encryption, sender identity, correct OCR, model accuracy, and regulatory compliance must not be assumed or advertised without evidence. Consequential text such as names, dates, and amounts needs explicit uncertainty handling; model output is not authorization for business action.
