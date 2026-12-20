"""Local PDF extraction, structure-aware chunking, vector embeddings, and grounded RAG."""

from io import BytesIO
import asyncio
import base64
import csv
import json
import os
from pathlib import Path
from statistics import median
import subprocess
import tempfile
from typing import Any
import re
import uuid
import xml.etree.ElementTree as ET
import zipfile

import numpy as np
import pymupdf
from pypdf import PdfReader

from . import database, ollama_client

ALLOWED_TEXT_EXTENSIONS = {".txt", ".md", ".csv", ".json", ".py", ".js", ".ts", ".html", ".css", ".log", ".yaml", ".yml"}
ALLOWED_IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".bmp"}
ALLOWED_DOC_EXTENSIONS = {".pdf", ".docx", ".xlsx", *ALLOWED_TEXT_EXTENSIONS, *ALLOWED_IMAGE_EXTENSIONS}

_BROAD_QUERY_RE = re.compile(
    r"\b(summar(?:y|ize|ise)|overview|entire|whole|all pages|revision|exam notes|study guide|flashcard|important questions|key questions|definitions|glossary)\b",
    re.IGNORECASE,
)
_COMPARE_QUERY_RE = re.compile(
    r"\b(compare|comparison|contrast|differ(?:ence|ences)?|similarit(?:y|ies)|versus|vs\.?|across\s+(?:all|both|multiple|these)?\s*doc(?:ument)?s?)\b",
    re.IGNORECASE,
)
_EXTRACT_QUERY_RE = re.compile(
    r"\b(extract|key\s+(?:facts|points|entities|dates|numbers|metrics|fields)|action\s+items|entities|key\s+information)\b",
    re.IGNORECASE,
)
_VISION_MODEL_HINTS = ("llava", "moondream", "vision", "vl", "bakllava", "minicpm-v")
_PAGE_REF_RE = re.compile(r"\bpages?\s+(\d{1,4})\b", re.IGNORECASE)
_STOPWORDS = {
    "the", "and", "for", "with", "that", "this", "what", "from", "into", "about",
    "your", "please", "explain", "simple", "words", "pdf", "document", "section",
}


class DocumentExtractionError(ValueError):
    """Raised when uploaded file cannot be parsed or is a scanned PDF without OCR."""


def _clean_whitespace(text: str) -> str:
    return re.sub(r"[ \t]+", " ", re.sub(r"\r\n?", "\n", text)).strip()


def _normalize_vector(vec: list[float]) -> bytes:
    arr = np.asarray(vec, dtype=np.float32)
    norm = float(np.linalg.norm(arr))
    if norm > 0.0:
        arr = arr / norm
    return arr.tobytes()


def extract_pdf_sections(raw_bytes: bytes) -> tuple[list[dict[str, Any]], int, list[int]]:
    """Extract ordered (page_number, heading, content) paragraphs using PyMuPDF + pypdf fallback."""
    if not raw_bytes.lstrip().startswith(b"%PDF-"):
        raise DocumentExtractionError("Invalid PDF file signature. Please upload a valid PDF document.")

    sections: list[dict[str, Any]] = []
    empty_pages: list[int] = []
    page_count = 0

    try:
        with pymupdf.open(stream=raw_bytes, filetype="pdf") as doc:
            page_count = doc.page_count
            if page_count == 0:
                raise DocumentExtractionError("The uploaded PDF contains zero pages.")

            # Measure typical body font size across first few pages to identify headings reliably
            sample_sizes: list[float] = []
            for p_idx in range(min(page_count, 5)):
                info = doc[p_idx].get_text("dict")
                for block in info.get("blocks", []):
                    for line in block.get("lines", []):
                        for span in line.get("spans", []):
                            if span.get("text", "").strip() and span.get("size", 0) > 4:
                                sample_sizes.append(float(span["size"]))
            body_size = median(sample_sizes) if sample_sizes else 10.5

            current_heading = "Document Content"
            for p_idx in range(page_count):
                page_num = p_idx + 1
                page = doc[p_idx]
                page_dict = page.get_text("dict")
                page_paragraphs: list[dict[str, Any]] = []
                page_chars = 0

                for block in page_dict.get("blocks", []):
                    if block.get("type", 0) != 0:
                        continue
                    lines_text: list[str] = []
                    block_sizes: list[float] = []
                    is_bold_block = True
                    has_spans = False

                    for line in block.get("lines", []):
                        line_str = "".join(s.get("text", "") for s in line.get("spans", [])).strip()
                        if not line_str:
                            continue
                        lines_text.append(line_str)
                        for s in line.get("spans", []):
                            if s.get("text", "").strip():
                                has_spans = True
                                block_sizes.append(float(s.get("size", body_size)))
                                # PyMuPDF flags bit 4 (16) indicates bold
                                if not (int(s.get("flags", 0)) & 16):
                                    is_bold_block = False

                    if not lines_text or not has_spans:
                        continue

                    block_text = _clean_whitespace(" ".join(lines_text))
                    if not block_text:
                        continue
                    page_chars += len(block_text)

                    max_size = max(block_sizes) if block_sizes else body_size
                    looks_like_heading = (
                        len(block_text) <= 115
                        and len(block_text.split()) <= 16
                        and not block_text.endswith(".")
                        and (max_size >= body_size * 1.15 or (is_bold_block and len(lines_text) <= 2))
                    )
                    if looks_like_heading:
                        current_heading = block_text
                    else:
                        page_paragraphs.append({
                            "page_number": page_num,
                            "heading": current_heading,
                            "text": block_text,
                        })

                if page_chars < 15:
                    empty_pages.append(page_num)
                elif not page_paragraphs:
                    raw_plain = _clean_whitespace(page.get_text("text"))
                    if raw_plain:
                        sections.append({"page_number": page_num, "heading": current_heading, "text": raw_plain})
                    else:
                        empty_pages.append(page_num)
                else:
                    sections.extend(page_paragraphs)
    except DocumentExtractionError:
        raise
    except Exception:
        # Fallback cleanly to pypdf if PyMuPDF fails on an unusual PDF variant
        reader = PdfReader(BytesIO(raw_bytes))
        page_count = len(reader.pages)
        sections = []
        empty_pages = []
        for idx, pg in enumerate(reader.pages, start=1):
            txt = _clean_whitespace(pg.extract_text() or "")
            if len(txt) < 15:
                empty_pages.append(idx)
            else:
                for para in [p.strip() for p in re.split(r"\n\s*\n", txt) if p.strip()]:
                    sections.append({"page_number": idx, "heading": f"Page {idx}", "text": para})

    total_chars = sum(len(s["text"]) for s in sections)
    if total_chars < 25:
        raise DocumentExtractionError(
            "No selectable text was found in this PDF. It appears to be a scanned or image-only document, "
            "and OCR is not enabled—please upload a text-based PDF."
        )

    return sections, page_count, empty_pages


def extract_text_file_sections(raw_bytes: bytes, filename: str) -> tuple[list[dict[str, Any]], int, list[int]]:
    if b"\x00" in raw_bytes:
        raise DocumentExtractionError(
            f"'{filename}' contains binary null bytes and is not a valid plain text document."
        )
    try:
        decoded = raw_bytes.decode("utf-8")
    except UnicodeDecodeError:
        decoded = raw_bytes.decode("latin-1", errors="replace")

    cleaned = _clean_whitespace(decoded)
    if len(cleaned) < 5:
        raise DocumentExtractionError(f"'{filename}' appears to be empty.")

    sections: list[dict[str, Any]] = []
    current_heading = filename
    for block in re.split(r"\n\s*\n", decoded.replace("\r\n", "\n")):
        bt = _clean_whitespace(block)
        if not bt:
            continue
        if bt.startswith("#") and len(bt) <= 120:
            current_heading = bt.lstrip("#").strip() or filename
        else:
            sections.append({"page_number": 1, "heading": current_heading, "text": bt})

    if not sections:
        sections.append({"page_number": 1, "heading": filename, "text": cleaned})
    return sections, 1, []


def extract_docx_sections(raw_bytes: bytes, filename: str) -> tuple[list[dict[str, Any]], int, list[int]]:
    try:
        from docx import Document
    except ImportError as exc:
        raise DocumentExtractionError(
            "python-docx is required to read Word (.docx) files."
        ) from exc

    try:
        doc = Document(BytesIO(raw_bytes))
    except Exception as exc:
        raise DocumentExtractionError(f"Could not read Word document '{filename}': {exc}") from exc

    sections: list[dict[str, Any]] = []
    current_heading = filename
    for p in doc.paragraphs:
        txt = _clean_whitespace(p.text or "")
        if not txt:
            continue
        style_name = str(getattr(p.style, "name", "") or "").lower()
        if style_name.startswith("heading") or style_name == "title":
            current_heading = txt[:120]
        else:
            sections.append({"page_number": 1, "heading": current_heading, "text": txt})

    for t_idx, tbl in enumerate(doc.tables, start=1):
        rows_txt: list[str] = []
        for row in tbl.rows[:120]:
            cells = [_clean_whitespace(c.text) for c in row.cells]
            if any(cells):
                rows_txt.append(" | ".join(cells))
        if rows_txt:
            sections.append({
                "page_number": 1,
                "heading": f"{current_heading} (Table {t_idx})",
                "text": "\n".join(rows_txt),
            })

    if not sections:
        raise DocumentExtractionError(f"No readable text found inside Word document '{filename}'.")
    approx_pages = max(1, (sum(len(s["text"]) for s in sections) + 2199) // 2200)
    return sections, approx_pages, []


def _extract_xlsx_stdlib_fallback(raw_bytes: bytes, filename: str) -> list[tuple[str, list[list[str]]]]:
    """Minimal zero-dependency XLSX reader when openpyxl is unavailable."""
    sheets_out: list[tuple[str, list[list[str]]]] = []
    with zipfile.ZipFile(BytesIO(raw_bytes)) as zf:
        shared_strings: list[str] = []
        if "xl/sharedStrings.xml" in zf.namelist():
            root = ET.fromstring(zf.read("xl/sharedStrings.xml"))
            for si in root.iter():
                if si.tag.endswith("}si") or si.tag == "si":
                    txt_parts = [t.text or "" for t in si.iter() if t.tag.endswith("}t") or t.tag == "t"]
                    shared_strings.append("".join(txt_parts))

        sheet_files = sorted(n for n in zf.namelist() if re.match(r"xl/worksheets/sheet\d+\.xml$", n))
        for idx, sfile in enumerate(sheet_files, start=1):
            root = ET.fromstring(zf.read(sfile))
            rows_parsed: list[list[str]] = []
            for row_el in root.iter():
                if not (row_el.tag.endswith("}row") or row_el.tag == "row"):
                    continue
                row_vals: list[str] = []
                for c_el in row_el:
                    if not (c_el.tag.endswith("}c") or c_el.tag == "c"):
                        continue
                    c_type = c_el.attrib.get("t", "")
                    val_txt = ""
                    for child in c_el:
                        if child.tag.endswith("}v") or child.tag == "v":
                            raw_v = child.text or ""
                            if c_type == "s" and raw_v.isdigit() and int(raw_v) < len(shared_strings):
                                val_txt = shared_strings[int(raw_v)]
                            else:
                                val_txt = raw_v
                        elif child.tag.endswith("}is") or child.tag == "is":
                            val_txt = "".join(t.text or "" for t in child.iter() if t.tag.endswith("}t") or t.tag == "t")
                    row_vals.append(_clean_whitespace(val_txt))
                if any(row_vals):
                    rows_parsed.append(row_vals)
                if len(rows_parsed) >= 400:
                    break
            sheets_out.append((f"Sheet {idx}", rows_parsed))
    return sheets_out


def extract_xlsx_sections(raw_bytes: bytes, filename: str) -> tuple[list[dict[str, Any]], int, list[int]]:
    sheets_data: list[tuple[str, list[list[str]]]] = []
    try:
        import openpyxl  # type: ignore

        wb = openpyxl.load_workbook(BytesIO(raw_bytes), read_only=True, data_only=True)
        try:
            for sname in wb.sheetnames:
                ws = wb[sname]
                rows_parsed: list[list[str]] = []
                for r_idx, row in enumerate(ws.iter_rows(values_only=True)):
                    vals = [_clean_whitespace("" if v is None else str(v)) for v in row]
                    if any(vals):
                        rows_parsed.append(vals)
                    if r_idx >= 400:
                        break
                sheets_data.append((str(sname), rows_parsed))
        finally:
            wb.close()
    except ImportError:
        try:
            sheets_data = _extract_xlsx_stdlib_fallback(raw_bytes, filename)
        except Exception as exc:
            raise DocumentExtractionError(f"Could not parse Excel file '{filename}': {exc}") from exc
    except Exception as exc:
        raise DocumentExtractionError(f"Could not read Excel file '{filename}': {exc}") from exc

    sections: list[dict[str, Any]] = []
    for s_idx, (sname, rows) in enumerate(sheets_data, start=1):
        if not rows:
            continue
        headers = rows[0]
        summary_line = f"Worksheet '{sname}' ({len(rows)} row(s) indexed). Columns: {', '.join(h for h in headers if h) or 'Unnamed'}."
        sections.append({"page_number": s_idx, "heading": f"Sheet: {sname}", "text": summary_line})
        for batch_start in range(0, len(rows), 20):
            batch = rows[batch_start : batch_start + 20]
            formatted = [" | ".join(r) for r in batch if any(r)]
            if formatted:
                sections.append({"page_number": s_idx, "heading": f"Sheet: {sname}", "text": "\n".join(formatted)})

    if not sections:
        raise DocumentExtractionError(f"Excel workbook '{filename}' contains no readable data rows.")
    return sections, max(1, len(sheets_data)), []


def extract_csv_sections(raw_bytes: bytes, filename: str) -> tuple[list[dict[str, Any]], int, list[int]]:
    if b"\x00" in raw_bytes:
        raise DocumentExtractionError(f"'{filename}' contains binary null bytes and is not a valid CSV.")
    try:
        text = raw_bytes.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw_bytes.decode("latin-1", errors="replace")

    rows = [r for r in csv.reader(text.splitlines()) if any(c.strip() for c in r)]
    if not rows:
        raise DocumentExtractionError(f"CSV file '{filename}' is empty.")

    headers = [_clean_whitespace(c) for c in rows[0]]
    total_rows = max(0, len(rows) - 1)
    sections: list[dict[str, Any]] = [
        {
            "page_number": 1,
            "heading": f"CSV Schema ({filename})",
            "text": f"CSV dataset '{filename}' has {total_rows} data rows and {len(headers)} columns: {', '.join(headers)}.",
        }
    ]
    for start in range(0, min(len(rows), 450), 20):
        batch = rows[start : start + 20]
        lines = [" | ".join(_clean_whitespace(c) for c in r) for r in batch]
        sections.append({"page_number": 1, "heading": f"CSV Rows {start + 1}-{start + len(batch)}", "text": "\n".join(lines)})
    return sections, 1, []


def extract_json_sections(raw_bytes: bytes, filename: str) -> tuple[list[dict[str, Any]], int, list[int]]:
    try:
        decoded = raw_bytes.decode("utf-8")
        obj = json.loads(decoded)
    except Exception:
        return extract_text_file_sections(raw_bytes, filename)

    if isinstance(obj, dict):
        overview = f"JSON object '{filename}' top-level keys ({len(obj)}): {', '.join(str(k) for k in list(obj.keys())[:30])}."
    elif isinstance(obj, list):
        overview = f"JSON array '{filename}' containing {len(obj)} item(s)."
    else:
        overview = f"JSON value '{filename}'."
    pretty = json.dumps(obj, indent=2, ensure_ascii=False)[:18000]
    sections = [
        {"page_number": 1, "heading": f"JSON Structure ({filename})", "text": overview},
        {"page_number": 1, "heading": f"JSON Content ({filename})", "text": pretty},
    ]
    return sections, 1, []


def _run_windows_ocr_sync(raw_bytes: bytes, ext: str) -> str:
    """Run Windows 11 built-in offline WinRT OCR on an image file (zero external downloads)."""
    if os.name != "nt":
        return ""
    suffix = ext if ext in ALLOWED_IMAGE_EXTENSIONS else ".png"
    tmp_path: str | None = None
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
            tmp.write(raw_bytes)
            tmp_path = tmp.name

        ps_script = (
            "$ErrorActionPreference = 'Stop'; "
            "Add-Type -AssemblyName System.Runtime.WindowsRuntime; "
            "$null = [Windows.Storage.StorageFile, Windows.Storage, ContentType=WindowsRuntime]; "
            "$null = [Windows.Graphics.Imaging.BitmapDecoder, Windows.Graphics, ContentType=WindowsRuntime]; "
            "$null = [Windows.Media.Ocr.OcrEngine, Windows.Foundation, ContentType=WindowsRuntime]; "
            "$asTaskGeneric = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object { $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.IsGenericMethod })[0]; "
            "function Await($WinRtTask, $ResultType) { "
            "  $netTask = $asTaskGeneric.MakeGenericMethod($ResultType).Invoke($null, @($WinRtTask)); "
            "  $netTask.Wait(10000) | Out-Null; "
            "  return $netTask.Result "
            "} "
            f"$file = Await ([Windows.Storage.StorageFile]::GetFileFromPathAsync('{tmp_path.replace(chr(39), chr(39)*2)}')) ([Windows.Storage.StorageFile]); "
            "$stream = Await ($file.OpenAsync([Windows.Storage.FileAccessMode]::Read)) ([Windows.Storage.Streams.IRandomAccessStream]); "
            "$decoder = Await ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($stream)) ([Windows.Graphics.Imaging.BitmapDecoder]); "
            "$bitmap = Await ($decoder.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap]); "
            "$engine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages(); "
            "if ($null -eq $engine) { exit 0 }; "
            "$ocrRes = Await ($engine.RecognizeAsync($bitmap)) ([Windows.Media.Ocr.OcrResult]); "
            "Write-Output $ocrRes.Text"
        )
        res = subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command", ps_script],
            capture_output=True,
            text=True,
            timeout=14,
            check=False,
        )
        if res.returncode == 0:
            return _clean_whitespace(res.stdout or "")
        return ""
    except Exception:
        return ""
    finally:
        if tmp_path:
            try:
                Path(tmp_path).unlink(missing_ok=True)
            except Exception:
                pass


async def extract_image_sections(raw_bytes: bytes, filename: str, ext: str) -> tuple[list[dict[str, Any]], int, list[int], str | None]:
    width, height = 0, 0
    try:
        pix = pymupdf.Pixmap(raw_bytes)
        width, height = int(pix.width), int(pix.height)
    except Exception:
        pass

    ocr_text = await asyncio.to_thread(_run_windows_ocr_sync, raw_bytes, ext)

    # Optionally check if a local Ollama vision model is ALREADY installed (never auto-pull)
    vision_desc = ""
    try:
        health = await ollama_client.check_ollama_health()
        installed = health.get("models") or []
        vision_model = next((m for m in installed if any(h in m.lower() for h in _VISION_MODEL_HINTS)), "")
        if vision_model:
            b64 = base64.b64encode(raw_bytes).decode("ascii")
            res = await ollama_client.generate_chat_reply(
                [{"role": "user", "content": "Describe all visible text, diagrams, tables, and key information in this image concisely.", "images": [b64]}],
                vision_model,
                num_predict=350,
                temperature=0.2,
            )
            vision_desc = _clean_whitespace(res.get("reply") or "")
    except Exception:
        vision_desc = ""

    meta_line = f"Image File: {filename} ({ext.lstrip('.').upper()}, {width}x{height} px)." if width and height else f"Image File: {filename} ({ext.lstrip('.').upper()})."
    sections: list[dict[str, Any]] = [{"page_number": 1, "heading": "Image Metadata", "text": meta_line}]
    if ocr_text:
        sections.append({"page_number": 1, "heading": "Extracted Text (Local Windows OCR)", "text": ocr_text})
    if vision_desc:
        sections.append({"page_number": 1, "heading": "Visual Analysis (Local Vision Model)", "text": vision_desc})

    warning = None
    if not ocr_text and not vision_desc:
        warning = (
            "No readable text was detected via local Windows OCR (and no local vision model such as llava/moondream is installed). "
            "Upload text-heavy screenshots/documents or install a local vision model if needed."
        )
    return sections, 1, [], warning


def chunk_sections(sections: list[dict[str, Any]], target_chars: int = 680, overlap_chars: int = 110) -> list[dict[str, Any]]:
    chunks: list[dict[str, Any]] = []
    buf = ""
    buf_page = 1
    buf_heading = "Document Content"

    def flush() -> None:
        nonlocal buf
        text = buf.strip()
        if text:
            chunks.append({
                "page_number": buf_page,
                "heading": buf_heading,
                "content": text,
            })
        buf = ""

    for sec in sections:
        sec_text = sec["text"].strip()
        sec_page = int(sec["page_number"])
        sec_heading = str(sec["heading"])

        # Split oversized paragraphs smoothly into bounded windows
        if len(sec_text) > target_chars:
            flush()
            start = 0
            step = max(200, target_chars - overlap_chars)
            while start < len(sec_text):
                piece = sec_text[start : start + target_chars].strip()
                if piece:
                    chunks.append({"page_number": sec_page, "heading": sec_heading, "content": piece})
                if start + target_chars >= len(sec_text):
                    break
                start += step
            continue

        if buf and (buf_page != sec_page or buf_heading != sec_heading or len(buf) + len(sec_text) + 2 > target_chars):
            prev_tail = buf[-overlap_chars:].strip() if (buf_page == sec_page and len(buf) > overlap_chars) else ""
            flush()
            if prev_tail:
                buf = prev_tail

        if not buf:
            buf_page = sec_page
            buf_heading = sec_heading
            buf = sec_text
        else:
            buf = f"{buf}\n\n{sec_text}"

    flush()
    return chunks


async def ingest_user_document(user_id: str, filename: str, raw_bytes: bytes) -> dict[str, Any]:
    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_DOC_EXTENSIONS:
        raise DocumentExtractionError(
            f"Unsupported file type '{ext}'. Upload a PDF or plain text/code document."
        )

    warning = None
    if ext == ".pdf":
        sections, page_count, empty_pages = extract_pdf_sections(raw_bytes)
    elif ext == ".docx":
        sections, page_count, empty_pages = extract_docx_sections(raw_bytes, filename)
    elif ext == ".xlsx":
        sections, page_count, empty_pages = extract_xlsx_sections(raw_bytes, filename)
    elif ext == ".csv":
        sections, page_count, empty_pages = extract_csv_sections(raw_bytes, filename)
    elif ext == ".json":
        sections, page_count, empty_pages = extract_json_sections(raw_bytes, filename)
    elif ext in ALLOWED_IMAGE_EXTENSIONS:
        sections, page_count, empty_pages, warning = await extract_image_sections(raw_bytes, filename, ext)
    else:
        sections, page_count, empty_pages = extract_text_file_sections(raw_bytes, filename)

    chunks = chunk_sections(sections)
    if not chunks:
        raise DocumentExtractionError("Could not extract any readable text chunks from this file.")

    # Generate real dense semantic embeddings via local Ollama embedding model
    embed_inputs = [f"{c['heading']}\n{c['content']}" for c in chunks]
    vectors, _embed_model = await ollama_client.generate_embeddings(embed_inputs)

    for chunk, vec in zip(chunks, vectors):
        chunk["embedding_blob"] = _normalize_vector(vec)

    status = "ready"
    if empty_pages:
        status = "partial_scanned"
        preview = ", ".join(str(p) for p in empty_pages[:6])
        suffix = "..." if len(empty_pages) > 6 else ""
        warning = (
            f"Skipped {len(empty_pages)} page(s) ({preview}{suffix}) with no selectable text "
            "(scanned/image-only pages require OCR)."
        )
    elif warning:
        status = "partial_ocr"

    doc_id = f"doc_{uuid.uuid4().hex[:14]}"
    with database.get_db() as conn:
        return database.create_document_with_chunks(
            conn=conn,
            doc_id=doc_id,
            user_id=user_id,
            filename=filename,
            file_size=len(raw_bytes),
            page_count=page_count,
            status=status,
            warning=warning,
            chunks=chunks,
        )


async def retrieve_context_for_query(
    user_id: str,
    query: str,
    document_ids: list[str],
    top_k: int = 6,
) -> tuple[str, list[dict[str, Any]]]:
    with database.get_db() as conn:
        rows = database.get_user_chunks(conn, user_id, document_ids)

    if not rows:
        return "", []

    q_arr: np.ndarray | None = None
    try:
        vectors, _ = await ollama_client.generate_embeddings([query])
        arr = np.asarray(vectors[0], dtype=np.float32)
        q_norm = float(np.linalg.norm(arr))
        if q_norm > 0.0:
            q_arr = arr / q_norm
    except Exception:
        # Graceful offline lexical fallback if embedding model is busy/unavailable
        q_arr = None

    page_mentions = {int(m) for m in _PAGE_REF_RE.findall(query)}
    query_terms = {w for w in re.findall(r"[a-z0-9]{3,}", query.lower()) if w not in _STOPWORDS}

    scored: list[tuple[float, int, Any]] = []
    for idx, row in enumerate(rows):
        sim = 0.0
        if q_arr is not None and row["embedding_blob"]:
            emb = np.frombuffer(row["embedding_blob"], dtype=np.float32)
            if emb.shape == q_arr.shape:
                sim = float(np.dot(emb, q_arr))

        # Boost exact page citations & section headings / keyword hits (higher weight when lexical-only)
        boost = 0.0
        if int(row["page_number"]) in page_mentions:
            boost += 0.38
        heading_low = str(row["heading"]).lower()
        content_low = str(row["content"]).lower()
        if query_terms:
            heading_hits = sum(1 for t in query_terms if t in heading_low)
            body_hits = sum(1 for t in query_terms if t in content_low)
            if q_arr is not None:
                boost += min(0.28, heading_hits * 0.14 + body_hits * 0.05)
            else:
                n_q = max(1, len(query_terms))
                boost += min(0.68, (heading_hits / n_q) * 0.34 + (body_hits / n_q) * 0.34)

        scored.append((sim + boost, idx, row))

    scored.sort(key=lambda item: item[0], reverse=True)

    selected_indices: set[int] = set()
    chosen_rows: list[Any] = []
    unique_doc_ids = list(dict.fromkeys(str(r["document_id"]) for r in rows))
    effective_top_k = max(top_k, min(10, len(unique_doc_ids) * 3))
    char_budget = min(7200, 4200 + 900 * len(unique_doc_ids))
    used_chars = 0

    def add_row(row_idx: int, row: Any) -> bool:
        nonlocal used_chars
        if row_idx in selected_indices:
            return True
        text_len = len(row["content"])
        if chosen_rows and used_chars + text_len > char_budget:
            return False
        selected_indices.add(row_idx)
        chosen_rows.append((row_idx, row))
        used_chars += text_len
        return True

    # Balanced multi-document guarantee: ensure EVERY selected document gets top matching excerpts
    if len(unique_doc_ids) >= 2:
        per_doc_quota = max(2, effective_top_k // len(unique_doc_ids))
        per_doc_counts: dict[str, int] = {did: 0 for did in unique_doc_ids}
        for _score, row_idx, row in scored:
            did = str(row["document_id"])
            if per_doc_counts.get(did, 0) >= per_doc_quota:
                continue
            if add_row(row_idx, row):
                per_doc_counts[did] = per_doc_counts.get(did, 0) + 1

    # For broad document queries (summarize / revision notes / definitions), sample evenly across pages first
    if _BROAD_QUERY_RE.search(query) or len(rows) <= effective_top_k:
        step = max(1, len(rows) // max(1, effective_top_k))
        for i in range(0, len(rows), step):
            if len(chosen_rows) >= effective_top_k:
                break
            add_row(i, rows[i])

    for _score, row_idx, row in scored:
        if len(chosen_rows) >= effective_top_k:
            break
        if not add_row(row_idx, row):
            break

    # Sort final selected excerpts back into document / page reading order
    chosen_rows.sort(key=lambda item: (item[1]["document_id"], item[1]["page_number"], item[1]["chunk_index"]))

    context_blocks: list[str] = []
    sources: list[dict[str, Any]] = []
    seen_sources: set[tuple[str, int, str]] = set()

    for _idx, r in chosen_rows:
        context_blocks.append(
            f"[Source: {r['filename']} | Page {r['page_number']} | Section: {r['heading']}]\n{r['content']}"
        )
        sig = (str(r["document_id"]), int(r["page_number"]), str(r["heading"]))
        if sig not in seen_sources:
            seen_sources.add(sig)
            snippet = str(r["content"])[:160].replace("\n", " ").strip()
            if len(str(r["content"])) > 160:
                snippet += "..."
            sources.append({
                "documentId": str(r["document_id"]),
                "filename": str(r["filename"]),
                "pageNumber": int(r["page_number"]),
                "heading": str(r["heading"]),
                "snippet": snippet,
            })

    return "\n\n---\n\n".join(context_blocks), sources


async def analyze_selected_documents(
    user_id: str,
    document_ids: list[str],
    task: str,
    focus_prompt: str,
    target_model: str,
    lang_label: str = "English",
) -> dict[str, Any]:
    """Perform dedicated local Summarize / Information Extraction / Multi-Doc Comparison."""
    clean_task = (task or "summarize").strip().lower()
    if clean_task not in ("summarize", "extract", "compare"):
        clean_task = "summarize"

    if clean_task == "compare" and len(document_ids) < 2:
        raise DocumentExtractionError("Select at least 2 uploaded documents to compare.")

    query = focus_prompt.strip() or (
        "Compare key topics, facts, figures, and differences across all documents."
        if clean_task == "compare"
        else ("Extract key facts, entities, dates, metrics, and action items." if clean_task == "extract" else "Summarize the complete document clearly.")
    )
    ctx, sources = await retrieve_context_for_query(user_id, query, document_ids, top_k=8)
    if not ctx:
        raise DocumentExtractionError("No indexed content found for the selected documents.")

    task_instruction = {
        "summarize": "Provide a clear, structured summary covering main themes, key findings, and takeaways, citing filenames and pages/sheets.",
        "extract": "Extract key entities, dates, statistics/metrics, definitions, and action items neatly in bullet lists or a table, strictly citing sources.",
        "compare": "Compare all referenced documents side by side: list Similarities, Key Differences, and a Markdown comparison table citing each filename and page/sheet.",
    }[clean_task]

    sys_msg = (
        f"You are EchoMind AI Document Intelligence Engine.\n"
        f"RESPONSE LANGUAGE: {lang_label}.\n"
        f"TASK: {task_instruction}\n"
        "Rely strictly on the provided DOCUMENT EXCERPTS. Never invent unsupported facts."
    )
    res = await ollama_client.generate_chat_reply(
        [{"role": "system", "content": sys_msg}, {"role": "user", "content": f"DOCUMENT EXCERPTS:\n{ctx}\n\nREQUEST: {query}"}],
        target_model,
        num_predict=1100,
        temperature=0.2,
    )
    return {"analysis": res["reply"], "task": clean_task, "sources": sources, "model": res["model"]}
