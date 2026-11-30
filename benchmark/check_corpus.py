#!/usr/bin/env python3
"""Fetch and benchmark public blank fax PDFs without redistributing them.

Fetching is explicit. The check command is offline and reads only the pinned local
corpus. Raw PDFs, page images, text layers, and OCR output stay below --corpus.
"""
from __future__ import annotations

import argparse
import concurrent.futures
from collections import Counter
from datetime import datetime, timezone
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import platform
import re
import shutil
import socket
import statistics
import subprocess
import sys
import threading
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
SCHEMA_VERSION = 1
PSMS = (3, 6, 11)
DPI = 200
MIN_ANCHORS = 3
MAX_ANCHORS = 12
MAX_PDF_BYTES = 15 * 1024**2
ID_RE = re.compile(r"[a-z0-9][a-z0-9-]{1,63}\Z")
HEX_RE = re.compile(r"[0-9a-f]{64}\Z")
JAPANESE_RE = re.compile(r"[\u3040-\u30ff\u3400-\u9fff々〆ヵヶー]{4,24}")
SPACE_RUN_RE = re.compile(r"[\t \u3000]{2,}")
WHITESPACE_RE = re.compile(r"\s+")


class BenchmarkError(Exception):
    """A safe, concise validation or execution failure."""


def digest(data: bytes) -> str:
    return sha256(data).hexdigest()


def file_digest(path: Path) -> str:
    hasher = sha256()
    with path.open("rb") as src:
        for block in iter(lambda: src.read(1024**2), b""):
            hasher.update(block)
    return hasher.hexdigest()


def atomic_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)


def run_process(args: list[str], *, timeout: int = 30, input_data: bytes | None = None) -> subprocess.CompletedProcess:
    env = {"PATH": os.environ.get("PATH", os.defpath), "OMP_THREAD_LIMIT": "1", "LC_ALL": "C.UTF-8"}
    return subprocess.run(args, input=input_data, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          timeout=timeout, env=env, check=False)


def load_manifest(path: Path, *, require_hashes: bool) -> list[dict]:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise BenchmarkError(f"Cannot read manifest: {exc}") from None
    if not isinstance(payload, dict) or payload.get("schema_version") != SCHEMA_VERSION:
        raise BenchmarkError(f"Manifest schema_version must be {SCHEMA_VERSION}.")
    documents = payload.get("documents")
    if not isinstance(documents, list) or not documents:
        raise BenchmarkError("Manifest documents must be a nonempty list.")
    seen: dict[str, set[str]] = {"id": set(), "pdf_url": set(), "sha256": set()}
    for index, doc in enumerate(documents, 1):
        if not isinstance(doc, dict):
            raise BenchmarkError(f"Document {index} is not an object.")
        for field in ("id", "title", "publisher", "category", "pdf_url"):
            if not isinstance(doc.get(field), str) or not doc[field].strip():
                raise BenchmarkError(f"Document {index} lacks {field}.")
            if any(ord(char) < 32 for char in doc[field]):
                raise BenchmarkError(f"Document {index} has control characters in {field}.")
        if not ID_RE.fullmatch(doc["id"]):
            raise BenchmarkError(f"Unsafe document id: {doc['id']!r}")
        if len(doc["title"]) > 200 or len(doc["publisher"]) > 200:
            raise BenchmarkError(f"Metadata too long for {doc['id']}.")
        parsed = urllib.parse.urlsplit(doc["pdf_url"])
        if parsed.scheme not in ("http", "https") or not parsed.hostname or parsed.username or parsed.password:
            raise BenchmarkError(f"PDF URL must be public HTTP(S): {doc['id']}")
        landing = doc.get("landing_url", doc["pdf_url"])
        landing_parsed = urllib.parse.urlsplit(landing)
        if landing_parsed.scheme not in ("http", "https") or not landing_parsed.hostname:
            raise BenchmarkError(f"Landing URL must be HTTP(S): {doc['id']}")
        for field in ("id", "pdf_url"):
            if doc[field] in seen[field]:
                raise BenchmarkError(f"Duplicate {field}: {doc[field]}")
            seen[field].add(doc[field])
        page = doc.get("page", 1)
        if type(page) is not int or page < 1:
            raise BenchmarkError(f"Invalid selected page for {doc['id']}.")
        expected = doc.get("sha256")
        if require_hashes and (not isinstance(expected, str) or not HEX_RE.fullmatch(expected)):
            raise BenchmarkError(f"Missing pinned SHA-256 for {doc['id']}.")
        if expected is not None:
            if not isinstance(expected, str) or not HEX_RE.fullmatch(expected):
                raise BenchmarkError(f"Malformed SHA-256 for {doc['id']}.")
            if expected in seen["sha256"]:
                raise BenchmarkError(f"Duplicate pinned PDF content: {doc['id']}")
            seen["sha256"].add(expected)
    return documents


def public_host(host: str) -> None:
    import ipaddress
    try:
        addresses = socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
    except socket.gaierror as exc:
        raise BenchmarkError(f"DNS failed for {host}: {exc}") from None
    for address in addresses:
        ip = ipaddress.ip_address(address[4][0])
        if not ip.is_global:
            raise BenchmarkError(f"Refusing non-public address for {host}.")


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None  # Use the reviewed final URL, never follow a new destination.


class PoliteFetcher:
    def __init__(self, delay: float) -> None:
        self.delay = delay
        self._guard = threading.Lock()
        self._host_locks: dict[str, threading.Lock] = {}
        self._next_allowed: dict[str, float] = {}

    def _host_lock(self, host: str) -> threading.Lock:
        with self._guard:
            return self._host_locks.setdefault(host, threading.Lock())

    def get(self, url: str) -> tuple[bytes, str]:
        parsed = urllib.parse.urlsplit(url)
        host = (parsed.hostname or "").lower()
        public_host(host)
        request = urllib.request.Request(url, headers={
            "User-Agent": "faxand-corpus-benchmark/1.0 (public blank-form OCR research)",
            "Accept": "application/pdf,application/octet-stream;q=0.9,*/*;q=0.1",
        })
        with self._host_lock(host):
            now = time.monotonic()
            time.sleep(max(0.0, self._next_allowed.get(host, now) - now))
            self._next_allowed[host] = time.monotonic() + self.delay
            try:
                opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
                with opener.open(request, timeout=35) as response:
                    final_url = response.geturl()
                    final = urllib.parse.urlsplit(final_url)
                    if final.scheme not in ("http", "https") or not final.hostname:
                        raise BenchmarkError("Redirect did not remain on public HTTP(S).")
                    public_host(final.hostname)
                    if response.status != 200:
                        raise BenchmarkError(f"HTTP {response.status}")
                    data = response.read(MAX_PDF_BYTES + 1)
            except (urllib.error.URLError, TimeoutError, socket.timeout) as exc:
                reason = getattr(exc, "reason", exc)
                raise BenchmarkError(f"Download failed: {reason}") from None
        if len(data) > MAX_PDF_BYTES:
            raise BenchmarkError("PDF exceeds 15 MiB limit.")
        if not data.startswith(b"%PDF-"):
            raise BenchmarkError("Response is not a PDF.")
        return data, final_url


def pdf_info(path: Path) -> dict:
    proc = run_process(["pdfinfo", str(path)], timeout=25)
    if proc.returncode:
        raise BenchmarkError("pdfinfo rejected the file.")
    info: dict[str, object] = {}
    for line in proc.stdout.decode("utf-8", "replace").splitlines():
        if line.startswith("Pages:"):
            info["pages"] = int(line.split(":", 1)[1].strip())
        elif line.startswith("Encrypted:"):
            info["encrypted"] = line.split(":", 1)[1].strip().lower().startswith("yes")
        elif line.startswith("Page size:"):
            info["page_size"] = line.split(":", 1)[1].strip()
    pages_value = info.get("pages")
    if type(pages_value) is not int or not 1 <= pages_value <= 100:
        raise BenchmarkError("PDF page count is missing or exceeds 100.")
    if info.get("encrypted"):
        raise BenchmarkError("Encrypted PDFs are not supported.")
    return info


def fetch_one(doc: dict, corpus: Path, fetcher: PoliteFetcher) -> dict:
    result = {"id": doc["id"], "pdf_url": doc["pdf_url"], "status": "error"}
    target = corpus / "pdfs" / f"{doc['id']}.pdf"
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_suffix(".pdf.part")
    try:
        if target.is_file():
            data = target.read_bytes()
            final_url = doc.get("final_url", doc["pdf_url"])
            result["status"] = "cached"
        else:
            url = doc.get("final_url", doc["pdf_url"])
            parsed = urllib.parse.urlsplit(url)
            if parsed.scheme not in ("http", "https") or not parsed.hostname or parsed.username or parsed.password:
                raise BenchmarkError("Invalid final URL in trusted manifest.")
            data, final_url = fetcher.get(url)
            if digest(data) != doc['sha256']:
                raise BenchmarkError('Downloaded bytes differ from pinned form.')
            temporary.write_bytes(data)
            temporary.replace(target)
            result["status"] = "fetched"
        actual = digest(data)
        if doc.get("sha256") and actual != doc["sha256"]:
            raise BenchmarkError(f"SHA-256 mismatch, expected {doc['sha256']}, got {actual}.")
        if len(data) > MAX_PDF_BYTES or not data.startswith(b"%PDF-"):
            raise BenchmarkError("Local file is not a bounded PDF.")
        info = pdf_info(target)
        selected_page = doc.get("page", 1)
        if selected_page > info["pages"]:
            raise BenchmarkError("Selected page exceeds PDF page count.")
        result.update({
            "status": result["status"], "retrieved_at": datetime.now(timezone.utc).isoformat(),
            "final_url": final_url, "sha256": actual, "bytes": len(data),
            "pages": info["pages"], "page_size": info.get("page_size"),
        })
    except (BenchmarkError, OSError, subprocess.SubprocessError, ValueError) as exc:
        result['status'] = 'error'
        temporary.unlink(missing_ok=True)
        result["error"] = str(exc)[:300]
    return result


def command_fetch(args: argparse.Namespace) -> int:
    documents = load_manifest(args.manifest, require_hashes=True)
    if args.jobs < 1 or args.jobs > 4 or not 1 <= args.delay <= 10:
        raise BenchmarkError("Fetch jobs must be 1..4 and delay must be 1..10 seconds.")
    corpus = args.corpus.resolve()
    fetcher = PoliteFetcher(args.delay)
    results: list[dict] = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.jobs) as pool:
        futures = {pool.submit(fetch_one, doc, corpus, fetcher): doc["id"] for doc in documents}
        for future in concurrent.futures.as_completed(futures):
            result = future.result()
            results.append(result)
            print(f"{result['id']}: {result['status']}" + (f" ({result.get('error')})" if result.get("error") else ""),
                  flush=True)
    results.sort(key=lambda item: item["id"])
    by_hash: dict[str, list[str]] = {}
    for result in results:
        if result.get("sha256"):
            by_hash.setdefault(result["sha256"], []).append(result["id"])
    duplicates = {key: ids for key, ids in by_hash.items() if len(ids) > 1}
    payload = {"schema_version": SCHEMA_VERSION, "documents": results, "duplicate_content": duplicates}
    atomic_json(args.output, payload)
    errors = sum(result["status"] == "error" for result in results)
    print(f"Fetch report: {len(results) - errors}/{len(results)} readable PDFs; "
          f"{len(duplicates)} duplicate-content groups; report {args.output}")
    return 1 if errors or duplicates else 0


def compact_text(value: str) -> str:
    return WHITESPACE_RE.sub("", unicodedata.normalize("NFKC", value))


def derive_anchors(text_layer: str) -> list[str]:
    """Select at most 12 Japanese runs using text order only, never OCR output."""
    candidates: list[str] = []
    seen: set[str] = set()
    for original_line in unicodedata.normalize("NFKC", text_layer).splitlines():
        for segment in SPACE_RUN_RE.split(original_line):
            compact = compact_text(segment)
            for match in JAPANESE_RE.finditer(compact):
                anchor = match.group(0)
                if anchor not in seen:
                    seen.add(anchor)
                    candidates.append(anchor)
    if len(candidates) <= MAX_ANCHORS:
        return candidates
    indices = sorted({index * len(candidates) // MAX_ANCHORS for index in range(MAX_ANCHORS)})
    return [candidates[index] for index in indices]


def assign_splits(documents: list[dict]) -> dict[str, str]:
    ranked = sorted((doc["id"] for doc in documents),
                    key=lambda doc_id: digest(("faxand-holdout-v1:" + doc_id).encode("utf-8")))
    holdout_count = max(1, math.ceil(len(ranked) * 0.2))
    holdouts = set(ranked[:holdout_count])
    return {doc_id: "holdout" if doc_id in holdouts else "development" for doc_id in ranked}


def text_layer(path: Path, page: int) -> str:
    proc = run_process(["pdftotext", "-f", str(page), "-l", str(page), "-enc", "UTF-8",
                        str(path), "-"], timeout=25)
    if proc.returncode:
        raise BenchmarkError("pdftotext failed.")
    return proc.stdout.decode("utf-8", "strict")


def rasterize(path: Path, page: int, output: Path) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    proc = run_process(["pdftoppm", "-f", str(page), "-l", str(page), "-singlefile",
                        "-r", str(DPI), "-gray", "-png", str(path), str(output.with_suffix(""))], timeout=45)
    if proc.returncode or not output.is_file():
        raise BenchmarkError("pdftoppm failed.")


def ocr(image: Path, psm: int, output: Path) -> tuple[str, float, str]:
    started = time.perf_counter()
    proc = run_process(["tesseract", str(image), "stdout", "--tessdata-dir", str(ROOT / ".tessdata"),
                        "-l", "jpn+eng", "--psm", str(psm), "--dpi", str(DPI)], timeout=75)
    elapsed = time.perf_counter() - started
    if proc.returncode:
        raise BenchmarkError(f"Tesseract PSM {psm} failed: {proc.stderr.decode('utf-8', 'replace')[:160]}")
    raw = proc.stdout
    text = raw.decode("utf-8", "strict")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(raw)
    return text, elapsed, digest(raw)


def measure_one(doc: dict, corpus: Path, split: str) -> dict:
    path = corpus / "pdfs" / f"{doc['id']}.pdf"
    result = {
        "id": doc["id"], "title": doc["title"], "publisher": doc["publisher"],
        "category": doc["category"], "page": doc.get("page", 1), "split": split,
        "sha256": file_digest(path), "bytes": path.stat().st_size,
        "text_layer": {}, "anchors": [], "psm": {},
    }
    if result["sha256"] != doc["sha256"]:
        raise BenchmarkError(f"Local SHA-256 changed for {doc['id']}.")
    layer = text_layer(path, result["page"])
    layer_raw = layer.encode("utf-8")
    work = corpus / "work"
    work.mkdir(parents=True, exist_ok=True)
    (work / f"{doc['id']}.text-layer.txt").write_bytes(layer_raw)
    anchors = derive_anchors(layer)
    result["text_layer"] = {
        "sha256": digest(layer_raw), "characters": len(layer),
        "eligible": len(anchors) >= MIN_ANCHORS,
        "anchor_count": len(anchors),
    }
    image = work / f"{doc['id']}.page-{result['page']}.png"
    rasterize(path, result["page"], image)
    result["rendered_sha256"] = file_digest(image)
    anchor_results = [{"sha256": digest(anchor.encode("utf-8")), "matched": {}} for anchor in anchors]
    for psm in PSMS:
        text, elapsed, ocr_digest = ocr(image, psm, corpus / "ocr" / f"{doc['id']}.psm-{psm}.txt")
        compact_ocr = compact_text(text)
        matched = 0
        for anchor, anchor_result in zip(anchors, anchor_results):
            hit = anchor in compact_ocr
            anchor_result["matched"][str(psm)] = hit
            matched += int(hit)
        result["psm"][str(psm)] = {
            "matched": matched, "seconds": round(elapsed, 6), "ocr_sha256": ocr_digest,
        }
    result["anchors"] = anchor_results
    return result


def rate_summary(documents: list[dict], psm: int) -> dict:
    eligible = [doc for doc in documents if doc["text_layer"]["eligible"]]
    rates = [doc["psm"][str(psm)]["matched"] / doc["text_layer"]["anchor_count"] for doc in eligible]
    runtimes = [doc["psm"][str(psm)]["seconds"] for doc in documents]
    anchors = sum(doc["text_layer"]["anchor_count"] for doc in eligible)
    matched = sum(doc["psm"][str(psm)]["matched"] for doc in eligible)
    return {
        "documents": len(documents), "eligible_documents": len(eligible),
        "anchors": anchors, "matched": matched,
        "micro_recall": matched / anchors if anchors else None,
        "macro_recall_mean": statistics.fmean(rates) if rates else None,
        "macro_recall_median": statistics.median(rates) if rates else None,
        "macro_recall_min": min(rates) if rates else None,
        "macro_recall_max": max(rates) if rates else None,
        "ocr_seconds_total": sum(runtimes),
        "ocr_seconds_median": statistics.median(runtimes) if runtimes else None,
        "ocr_seconds_min": min(runtimes) if runtimes else None,
        "ocr_seconds_max": max(runtimes) if runtimes else None,
    }


def pairwise_summary(documents: list[dict], left: int, right: int) -> dict:
    eligible_ids = {doc["id"] for doc in documents if doc["text_layer"]["eligible"]}
    counts = Counter()
    for doc in documents:
        if doc["id"] not in eligible_ids:
            continue
        left_rate = doc["psm"][str(left)]["matched"] / doc["text_layer"]["anchor_count"]
        right_rate = doc["psm"][str(right)]["matched"] / doc["text_layer"]["anchor_count"]
        counts["document_ties"] += int(left_rate == right_rate)
        counts["document_left_better"] += int(left_rate > right_rate)
        counts["document_right_better"] += int(left_rate < right_rate)
        for anchor in doc["anchors"]:
            left_hit = anchor["matched"][str(left)]
            right_hit = anchor["matched"][str(right)]
            counts["both"] += int(left_hit and right_hit)
            counts["neither"] += int(not left_hit and not right_hit)
            counts["left_only"] += int(left_hit and not right_hit)
            counts["right_only"] += int(right_hit and not left_hit)
    return dict(counts)


def environment() -> dict:
    tesseract = run_process(["tesseract", "--version"], timeout=10)
    poppler = run_process(["pdftoppm", "-v"], timeout=10)
    tessdata = {}
    for language in ("jpn", "eng"):
        path = ROOT / ".tessdata" / f"{language}.traineddata"
        if not path.is_file():
            raise BenchmarkError(f"Missing pinned OCR data: {path}")
        tessdata[language] = file_digest(path)
    return {
        "python": platform.python_version(), "platform": platform.platform(),
        "tesseract": tesseract.stdout.decode("utf-8", "replace").splitlines()[0],
        "pdftoppm": (poppler.stderr + poppler.stdout).decode("utf-8", "replace").splitlines()[0],
        "tessdata_sha256": tessdata, "languages": "jpn+eng", "dpi": DPI,
        "psms": list(PSMS), "omp_thread_limit": 1,
        "anchor_method": "NFKC; 4..24 Japanese characters; at most 12 evenly spaced unique runs in text-layer order",
        "holdout_method": "lowest SHA-256('faxand-holdout-v1:'+id), ceil(20%) of document IDs",
    }


def build_results(documents: list[dict], measured: list[dict], manifest_path: Path) -> dict:
    summaries = {}
    pairwise = {}
    groups = {
        "all": measured,
        "development": [doc for doc in measured if doc["split"] == "development"],
        "holdout": [doc for doc in measured if doc["split"] == "holdout"],
    }
    for group, docs in groups.items():
        summaries[group] = {str(psm): rate_summary(docs, psm) for psm in PSMS}
        pairwise[group] = {f"{left}_vs_{right}": pairwise_summary(docs, left, right)
                           for left, right in ((3, 6), (3, 11), (6, 11))}
    return {
        "schema_version": SCHEMA_VERSION,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "manifest_sha256": file_digest(manifest_path),
        "environment": environment(),
        "document_count": len(documents),
        "category_counts": dict(sorted(Counter(doc["category"] for doc in documents).items())),
        "eligible_document_count": sum(doc["text_layer"]["eligible"] for doc in measured),
        "documents": measured,
        "summary": summaries,
        "pairwise": pairwise,
    }


def stable_measurements(results: dict) -> dict:
    """Exclude timestamps and runtimes from offline reproducibility comparison."""
    return {
        "manifest_sha256": results["manifest_sha256"],
        "environment": results["environment"],
        "documents": [{
            "id": doc["id"], "sha256": doc["sha256"], "rendered_sha256": doc["rendered_sha256"],
            "text_layer": doc["text_layer"], "anchors": doc["anchors"],
            "psm": {psm: {"matched": values["matched"], "ocr_sha256": values["ocr_sha256"]}
                    for psm, values in doc["psm"].items()},
        } for doc in results["documents"]],
        "summary": {
            group: {
                psm: {key: value for key, value in metrics.items() if not key.startswith("ocr_seconds")}
                for psm, metrics in summaries.items()
            } for group, summaries in results["summary"].items()
        },
        "pairwise": results["pairwise"],
    }


def command_check(args: argparse.Namespace) -> int:
    if args.verify_against and args.verify_against.resolve() == args.output.resolve():
        raise BenchmarkError("Use a separate output file to preserve the verification baseline.")
    documents = load_manifest(args.manifest, require_hashes=True)
    if len(documents) < 50:
        raise BenchmarkError("The public benchmark requires at least 50 pinned documents.")
    if args.jobs < 1 or args.jobs > 8:
        raise BenchmarkError("OCR jobs must be 1..8.")
    for executable in ("pdftotext", "pdftoppm", "pdfinfo", "tesseract"):
        if not shutil.which(executable):
            raise BenchmarkError(f"Missing executable: {executable}")
    splits = assign_splits(documents)
    measured: list[dict] = []
    failures: list[str] = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.jobs) as pool:
        futures = {pool.submit(measure_one, doc, args.corpus, splits[doc["id"]]): doc["id"] for doc in documents}
        for future in concurrent.futures.as_completed(futures):
            doc_id = futures[future]
            try:
                result = future.result()
                measured.append(result)
                print(f"{doc_id}: {result['text_layer']['anchor_count']} anchors; "
                      + ", ".join(f"PSM {psm} {result['psm'][str(psm)]['matched']}" for psm in PSMS), flush=True)
            except (BenchmarkError, OSError, subprocess.SubprocessError, UnicodeError, ValueError) as exc:
                failures.append(doc_id)
                print(f"{doc_id}: ERROR {exc}", file=sys.stderr, flush=True)
    measured.sort(key=lambda doc: doc["id"])
    if failures:
        raise BenchmarkError(f"Measurement failed for {len(failures)} documents: {', '.join(sorted(failures))}")
    rendered: dict[str, list[str]] = {}
    for doc in measured:
        rendered.setdefault(doc["rendered_sha256"], []).append(doc["id"])
    duplicate_renders = {key: ids for key, ids in rendered.items() if len(ids) > 1}
    if duplicate_renders:
        raise BenchmarkError(f"Byte-identical rendered pages remain: {duplicate_renders}")
    results = build_results(documents, measured, args.manifest)
    if args.verify_against:
        baseline = json.loads(args.verify_against.read_text(encoding="utf-8"))
        if stable_measurements(baseline) != stable_measurements(results):
            raise BenchmarkError("Offline measurements differ from the baseline beyond timestamps/runtimes.")
        print(f"Offline reproducibility matches {args.verify_against} (timings excluded).")
    atomic_json(args.output, results)
    eligible = results["eligible_document_count"]
    print(f"Measured {len(measured)} PDFs, {eligible} anchor-eligible. Results: {args.output}")
    for psm in PSMS:
        summary = results["summary"]["all"][str(psm)]
        print(f"PSM {psm}: {summary['matched']}/{summary['anchors']} anchors ({summary['micro_recall']:.4%})")
    return 0


def command_validate(args: argparse.Namespace) -> int:
    documents = load_manifest(args.manifest, require_hashes=True)
    if len(documents) < 50:
        raise BenchmarkError("The public benchmark requires at least 50 pinned documents.")
    by_hash = {doc["sha256"]: doc["id"] for doc in documents}
    if len(by_hash) != len(documents):
        raise BenchmarkError("Duplicate content hashes.")
    for doc in documents:
        path = args.corpus / "pdfs" / f"{doc['id']}.pdf"
        if not path.is_file() or file_digest(path) != doc["sha256"]:
            raise BenchmarkError(f"Missing or changed local PDF: {doc['id']}")
        info = pdf_info(path)
        if doc.get("pages") not in (None, info["pages"]):
            raise BenchmarkError(f"Page count changed: {doc['id']}")
        if doc.get("bytes") not in (None, path.stat().st_size):
            raise BenchmarkError(f"Byte count changed: {doc['id']}")
    print(f"Validated {len(documents)} distinct pinned PDFs. Offline path: {args.corpus / 'pdfs'}")
    return 0


def self_test() -> int:
    sample = "ＦＡＸ　通報用紙\n住 所　　お 名 前\n火災・救急の連絡用紙です\n123456\n"
    anchors = derive_anchors(sample)
    assert "通報用紙" in anchors, anchors
    assert "火災・救急の連絡用紙です" in anchors
    assert not any("1234" in anchor for anchor in anchors)
    assert compact_text("Ｆ Ａ\nＸ") == "FAX"
    long_layer = "\n".join(f"項目{chr(0x4e00 + index)}日本語表示" for index in range(30))
    limited = derive_anchors(long_layer)
    assert len(limited) == MAX_ANCHORS
    assert limited == derive_anchors(long_layer)
    docs = [{"id": f"form-{index:02}"} for index in range(50)]
    first = assign_splits(docs)
    assert first == assign_splits(list(reversed(docs)))
    assert sum(value == "holdout" for value in first.values()) == 10
    assert len({doc["id"] for doc in docs}) == 50
    stable = {
        "manifest_sha256": "a" * 64, "environment": {}, "documents": [],
        "summary": {"all": {"3": {"matched": 1, "ocr_seconds_total": 1.0}}},
        "pairwise": {},
    }
    retimed = {
        "manifest_sha256": "a" * 64, "environment": {}, "documents": [],
        "summary": {"all": {"3": {"matched": 1, "ocr_seconds_total": 9.0}}},
        "pairwise": {},
    }
    assert stable_measurements(stable) == stable_measurements(retimed)
    print("Self-test passed: anchors, normalization, deterministic cap, holdout, and stable comparison.")
    return 0


def parser() -> argparse.ArgumentParser:
    root = argparse.ArgumentParser(description=__doc__)
    root.add_argument("--manifest", type=Path, default=ROOT / "benchmark/manifest.json")
    root.add_argument("--corpus", type=Path, default=ROOT / "scratch/corpus")
    sub = root.add_subparsers(dest="command", required=True)
    fetch = sub.add_parser("fetch", help="explicit bounded network fetch; PDFs stay in scratch")
    fetch.add_argument("--jobs", type=int, default=4)
    fetch.add_argument("--delay", type=float, default=1.0, help="minimum seconds between requests per host")
    fetch.add_argument("--output", type=Path, default=ROOT / "scratch/corpus/fetch-results.json")
    fetch.set_defaults(func=command_fetch)
    check = sub.add_parser("check", help="offline PSM comparison on pinned local PDFs")
    check.add_argument("--jobs", type=int, default=4)
    check.add_argument("--output", type=Path, default=ROOT / "benchmark/results.json")
    check.add_argument("--verify-against", type=Path, help="require stable OCR/metric equality with an earlier result")
    check.set_defaults(func=command_check)
    validate = sub.add_parser("validate", help="offline manifest, hash, and PDF metadata validation")
    validate.set_defaults(func=command_validate)
    test = sub.add_parser("self-test", help="test deterministic pure functions without network or corpus")
    test.set_defaults(func=lambda args: self_test())
    return root


def main() -> int:
    args = parser().parse_args()
    try:
        return args.func(args)
    except BenchmarkError as exc:
        print(f"benchmark: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
