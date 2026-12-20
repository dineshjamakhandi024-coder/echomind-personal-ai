"""EchoMind AI — Local Offline Knowledge Engine, Wikipedia Importer & Batched SQLite RAG."""

from __future__ import annotations

import asyncio
import hashlib
from html.parser import HTMLParser
from io import BytesIO
import json
from pathlib import Path
import re
import shutil
from typing import Any
import urllib.parse
import urllib.request
import uuid
import xml.etree.ElementTree as ET

import numpy as np

from . import config, database, hardware, ollama_client, rag


KNOWLEDGE_PACKS_DIR = config.DATA_DIR / "knowledge_packs"
KNOWLEDGE_PACKS_DIR.mkdir(parents=True, exist_ok=True)


class KnowledgeError(RuntimeError):
    """Raised when local knowledge ingestion, search, or import fails."""


KNOWLEDGE_CATEGORIES: dict[str, str] = {
    "general": "General Knowledge",
    "computer_science": "Computer Science & Programming",
    "engineering": "Engineering Materials",
    "science": "Science (Physics, Chemistry, Biology)",
    "mathematics": "Mathematics References",
    "education": "Education & Study Resources",
    "history_geography": "History & Geography",
    "wikipedia": "Wikipedia Offline Collections",
    "uploaded": "User Knowledge Documents",
}

# Selectable Wikipedia Starter Collections (NEVER downloaded automatically; user initiates manually online)
WIKIPEDIA_STARTER_PACKS: dict[str, dict[str, Any]] = {
    "cs_ai_core": {
        "id": "cs_ai_core",
        "title": "Computer Science, AI & Programming Essentials",
        "category": "computer_science",
        "estimatedSizeMb": 1.8,
        "description": "Core Wikipedia articles covering AI, ML, Python, Algorithms, Databases, OS, Networks & Cybersecurity.",
        "topics": [
            "Artificial intelligence", "Machine learning", "Deep learning", "Python (programming language)",
            "Algorithm", "Data structure", "Operating system", "Computer network",
            "Database management system", "SQL", "JavaScript", "C++", "Cybersecurity",
            "Neural network (machine learning)", "Natural language processing", "Compiler",
            "Linux", "Cloud computing", "Robotics", "Software engineering",
        ],
    },
    "science_physics_core": {
        "id": "science_physics_core",
        "title": "Science, Physics, Chemistry & Space Foundations",
        "category": "science",
        "estimatedSizeMb": 1.6,
        "description": "Core Wikipedia science concepts in physics, chemistry, biology, electronics & astronomy.",
        "topics": [
            "Physics", "Thermodynamics", "Electromagnetism", "Quantum mechanics", "Semiconductor",
            "Chemistry", "Periodic table", "Electrochemistry", "Polymer", "Biology",
            "DNA", "Photosynthesis", "Cell (biology)", "Astronomy", "Solar System",
            "Black hole", "Spaceflight", "Isaac Newton", "Albert Einstein", "Periodic law",
        ],
    },
    "math_engineering_core": {
        "id": "math_engineering_core",
        "title": "Mathematics & Engineering References",
        "category": "mathematics",
        "estimatedSizeMb": 1.4,
        "description": "Calculus, linear algebra, matrices, probability, statistics & core engineering topics.",
        "topics": [
            "Calculus", "Linear algebra", "Matrix (mathematics)", "Determinant",
            "Differential equation", "Integral", "Derivative", "Probability",
            "Statistics", "Bayes' theorem", "Electrical engineering", "Mechanical engineering",
            "Control theory", "Fourier transform", "Vector space", "Eigenvalues and eigenvectors",
        ],
    },
    "history_geo_core": {
        "id": "history_geo_core",
        "title": "World & Indian History and Geography",
        "category": "history_geography",
        "estimatedSizeMb": 1.5,
        "description": "World history, Indian history, geography, civilizations & scientific milestones.",
        "topics": [
            "India", "History of India", "Geography of India", "World history",
            "Industrial Revolution", "Renaissance", "Earth", "Plate tectonics",
            "Himalayas", "Climate", "Constitution of India", "Ancient history",
            "Bengaluru", "Asia", "Solar energy", "Space exploration",
        ],
    },
    "health_psych_law_edu": {
        "id": "health_psych_law_edu",
        "title": "Health Education, Psychology, Philosophy & Economics",
        "category": "general",
        "estimatedSizeMb": 1.5,
        "description": "Educational overview articles covering human health, psychology, ethics, finance & law fundamentals.",
        "topics": [
            "Psychology", "Cognitive bias", "Philosophy", "Ethics", "Stoicism",
            "Economics", "Inflation", "Compound interest", "Gross domestic product",
            "Rule of law", "Intellectual property", "Nutrition", "Vaccine",
            "Immune system", "Sleep", "First aid",
        ],
    },
    "web_dev_docs": {
        "id": "web_dev_docs",
        "title": "Web, Programming & Systems Engineering Foundations",
        "category": "computer_science",
        "estimatedSizeMb": 1.4,
        "description": "Core programming and web reference topics: Java, C, HTML, CSS, HTTP, REST, Git & SQLite.",
        "topics": [
            "C (programming language)", "Java (programming language)", "HTML", "CSS",
            "HTTP", "Representational state transfer", "Git", "SQLite",
            "JSON", "Recursion (computer science)", "Hash table", "Binary search algorithm",
            "TCP/IP", "Encryption", "Unit testing", "Version control",
        ],
    },
}

_KNOWLEDGE_ALLOWED_EXTS = rag.ALLOWED_DOC_EXTENSIONS | {".html", ".htm"}
_ACTIVE_JOBS: dict[str, asyncio.Task] = {}
_STOPWORDS = {
    "the", "and", "for", "with", "that", "this", "what", "from", "into", "about",
    "your", "please", "explain", "how", "why", "who", "when", "where", "are", "was",
}


class _HtmlTextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self._skip = False
        self._parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: Any) -> None:
        if tag.lower() in ("script", "style", "noscript", "svg"):
            self._skip = True

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t in ("script", "style", "noscript", "svg"):
            self._skip = False
        elif t in ("p", "div", "h1", "h2", "h3", "h4", "li", "tr", "br"):
            self._parts.append("\n")

    def handle_data(self, data: str) -> None:
        if not self._skip and data:
            self._parts.append(data)

    def get_text(self) -> str:
        raw = "".join(self._parts)
        return re.sub(r"\n{3,}", "\n\n", re.sub(r"[ \t]+", " ", raw)).strip()


def _clean_mediawiki_markup(text: str) -> str:
    txt = str(text or "")
    txt = re.sub(r"<ref[^>]*>[\s\S]*?</ref>", "", txt, flags=re.IGNORECASE)
    txt = re.sub(r"<[^>]+>", " ", txt)
    txt = re.sub(r"\{\{[^{}]*\}\}", " ", txt)
    txt = re.sub(r"\[\[(?:File|Image|Category):[^\]]+\]\]", " ", txt, flags=re.IGNORECASE)
    txt = re.sub(r"\[\[[^|\]]*\|([^\]]+)\]\]", r"\1", txt)
    txt = re.sub(r"\[\[([^\]]+)\]\]", r"\1", txt)
    txt = re.sub(r"={2,6}\s*([^=]+?)\s*={2,6}", r"\n\n\1\n", txt)
    txt = re.sub(r"'{2,5}", "", txt)
    return re.sub(r"\n{3,}", "\n\n", re.sub(r"[ \t]+", " ", txt)).strip()


def _normalize_vec(vec: list[float]) -> bytes:
    arr = np.asarray(vec, dtype=np.float32)
    norm = float(np.linalg.norm(arr))
    if norm > 0.0:
        arr = arr / norm
    return arr.tobytes()


def _extract_html_sections(raw_bytes: bytes, filename: str) -> list[dict[str, Any]]:
    try:
        decoded = raw_bytes.decode("utf-8")
    except UnicodeDecodeError:
        decoded = raw_bytes.decode("latin-1", errors="replace")
    parser = _HtmlTextExtractor()
    parser.feed(decoded)
    plain = parser.get_text()
    if len(plain) < 20:
        raise KnowledgeError(f"HTML file '{filename}' contains too little readable text.")
    return [{"page_number": 1, "heading": filename, "text": p.strip()} for p in re.split(r"\n\s*\n", plain) if p.strip()]


async def _extract_kb_chunks(filename: str, raw_bytes: bytes) -> list[dict[str, Any]]:
    ext = Path(filename).suffix.lower()
    if ext not in _KNOWLEDGE_ALLOWED_EXTS:
        raise KnowledgeError(f"Unsupported knowledge file type '{ext}'.")

    if ext in (".html", ".htm"):
        sections = _extract_html_sections(raw_bytes, filename)
    elif ext == ".pdf":
        sections, _, _ = rag.extract_pdf_sections(raw_bytes)
    elif ext == ".docx":
        sections, _, _ = rag.extract_docx_sections(raw_bytes, filename)
    elif ext == ".xlsx":
        sections, _, _ = rag.extract_xlsx_sections(raw_bytes, filename)
    elif ext == ".csv":
        sections, _, _ = rag.extract_csv_sections(raw_bytes, filename)
    elif ext == ".json":
        sections, _, _ = rag.extract_json_sections(raw_bytes, filename)
    elif ext in rag.ALLOWED_IMAGE_EXTENSIONS:
        sections, _, _, _ = await rag.extract_image_sections(raw_bytes, filename, ext)
    else:
        sections, _, _ = rag.extract_text_file_sections(raw_bytes, filename)

    chunks = rag.chunk_sections(sections, target_chars=720, overlap_chars=100)
    if not chunks:
        raise KnowledgeError(f"No readable knowledge text extracted from '{filename}'.")
    return [{"section": str(c.get("heading") or "General"), "content": str(c["content"])} for c in chunks]


async def _embed_and_store_document(
    user_id: str,
    *,
    title: str,
    category: str,
    source_name: str,
    byte_size: int,
    raw_chunks: list[dict[str, Any]],
    batch_size: int = 8,
    job_id: str | None = None,
    allow_keyword_only: bool = False,
) -> dict[str, Any]:
    joined_sig = "\n".join(c["content"] for c in raw_chunks[:40])
    content_hash = hashlib.sha256(f"{title}::{joined_sig}".encode("utf-8", errors="ignore")).hexdigest()
    with database.get_db() as conn:
        dup = database.find_knowledge_doc_by_hash(conn, user_id, content_hash)
        if dup:
            return {"duplicate": True, "existing": dup}

    safe_batch = max(2, min(24, int(batch_size or 8)))
    embedded_chunks: list[dict[str, Any]] = []
    embeddings_used = True
    for start in range(0, len(raw_chunks), safe_batch):
        if job_id:
            with database.get_db() as conn:
                j = database.get_knowledge_job(conn, job_id, user_id)
                if j and j["status"] == "paused":
                    raise KnowledgeError("Job paused by user.")
        batch = raw_chunks[start : start + safe_batch]
        texts = [f"{title} — {c['section']}\n{c['content']}" for c in batch]
        try:
            vecs, _ = await ollama_client.generate_embeddings(texts)
            for c, vec in zip(batch, vecs):
                embedded_chunks.append({**c, "embedding_blob": _normalize_vec(vec)})
        except Exception:
            if not allow_keyword_only:
                raise
            embeddings_used = False
            for c in batch:
                embedded_chunks.append({**c, "embedding_blob": b""})
        await asyncio.sleep(0)  # Yield cleanly for responsive UI on 8 GB CPU

    kb_doc_id = f"kb_{uuid.uuid4().hex[:14]}"
    with database.get_db() as conn:
        created = database.create_knowledge_document_with_chunks(
            conn=conn,
            kb_doc_id=kb_doc_id,
            user_id=user_id,
            title=title,
            category=category if category in KNOWLEDGE_CATEGORIES else "uploaded",
            source_name=source_name,
            content_hash=content_hash,
            byte_size=byte_size,
            chunks=embedded_chunks,
        )
    return {"duplicate": False, "document": created, "embeddingsUsed": embeddings_used}


async def ingest_knowledge_files(
    user_id: str,
    files_payload: list[tuple[str, bytes]],
    category: str = "uploaded",
    batch_size: int = 8,
) -> dict[str, Any]:
    results: list[dict[str, Any]] = []
    duplicates: list[str] = []
    errors: list[str] = []

    health = await ollama_client.check_ollama_health()
    if not health.get("connected"):
        raise ollama_client.OllamaUnavailableError(health.get("error") or "Local AI model is not running.")

    for fname, raw_bytes in files_payload:
        try:
            chunks = await _extract_kb_chunks(fname, raw_bytes)
            title = Path(fname).stem.replace("_", " ").replace("-", " ").strip() or fname
            res = await _embed_and_store_document(
                user_id,
                title=title,
                category=category,
                source_name=fname,
                byte_size=len(raw_bytes),
                raw_chunks=chunks,
                batch_size=batch_size,
            )
            if res.get("duplicate"):
                duplicates.append(fname)
            else:
                results.append(res["document"])
        except Exception as exc:
            errors.append(f"{fname}: {exc}")

    return {"indexed": results, "duplicates": duplicates, "errors": errors}


# -------------------------------------------------------------------------
# Wikipedia Offline Dump Parser & Pausable Batch Importer
# -------------------------------------------------------------------------
def _parse_wikipedia_dump_articles(raw_bytes: bytes, filename: str, max_articles: int = 250) -> list[dict[str, str]]:
    """Stream-parse Wikipedia XML dump, JSONL, or TXT/MD articles without loading huge XML DOMs."""
    low = filename.lower()
    articles: list[dict[str, str]] = []

    if low.endswith(".jsonl") or low.endswith(".ndjson"):
        for line in raw_bytes.decode("utf-8", errors="replace").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
                t = str(obj.get("title") or "").strip()
                body = _clean_mediawiki_markup(str(obj.get("text") or obj.get("extract") or obj.get("content") or ""))
                if t and len(body) >= 80:
                    articles.append({"title": t, "text": body[:16000]})
            except Exception:
                continue
            if len(articles) >= max_articles:
                break
        return articles

    if low.endswith(".xml"):
        for _event, elem in ET.iterparse(BytesIO(raw_bytes), events=("end",)):
            tag_name = elem.tag.split("}")[-1]
            if tag_name == "page":
                title_el = next((c for c in elem if c.tag.split("}")[-1] == "title"), None)
                text_el = elem.find(".//{*}text")
                if text_el is None:
                    text_el = elem.find(".//text")
                title_txt = (title_el.text or "").strip() if title_el is not None else ""
                raw_wiki = (text_el.text or "") if text_el is not None else ""
                elem.clear()
                if title_txt and raw_wiki and not raw_wiki.lstrip().upper().startswith("#REDIRECT"):
                    clean_body = _clean_mediawiki_markup(raw_wiki)
                    if len(clean_body) >= 100:
                        articles.append({"title": title_txt, "text": clean_body[:16000]})
            if len(articles) >= max_articles:
                break
        return articles

    # Plain text/Markdown multi-section articles separated by "# Title"
    text_all = raw_bytes.decode("utf-8", errors="replace").replace("\r\n", "\n")
    parts = re.split(r"(?:^|\n)#\s+", text_all)
    for part in parts:
        lines = [ln.strip() for ln in part.splitlines() if ln.strip()]
        if len(lines) < 2:
            continue
        t = lines[0][:140]
        body = _clean_mediawiki_markup("\n".join(lines[1:]))
        if len(body) >= 60:
            articles.append({"title": t, "text": body[:16000]})
        if len(articles) >= max_articles:
            break
    if not articles and len(text_all.strip()) >= 60:
        articles.append({"title": Path(filename).stem, "text": text_all.strip()[:16000]})
    return articles


async def _run_article_batch_job(job_id: str, user_id: str) -> None:
    try:
        with database.get_db() as conn:
            job = database.get_knowledge_job(conn, job_id, user_id)
        if not job:
            return
        pack_file = Path(str(job["payload"].get("packFile") or ""))
        if not pack_file.is_file():
            with database.get_db() as conn:
                database.upsert_knowledge_job(
                    conn,
                    job_id=job_id,
                    user_id=user_id,
                    job_type=job["jobType"],
                    label=job["label"],
                    category=job["category"],
                    status="error",
                    total_items=job["totalItems"],
                    processed_items=job["processedItems"],
                    cursor_offset=job["cursorOffset"],
                    batch_size=job["batchSize"],
                    payload=job["payload"],
                    error_text="Local article dataset file was not found.",
                )
            return

        articles = json.loads(pack_file.read_text(encoding="utf-8"))
        cursor = int(job["cursorOffset"] or 0)
        total = len(articles)
        batch_size = int(job["batchSize"] or 8)

        while cursor < total:
            with database.get_db() as conn:
                cur_job = database.get_knowledge_job(conn, job_id, user_id)
                if not cur_job or cur_job["status"] == "paused":
                    return

            art = articles[cursor]
            art_title = str(art.get("title") or f"Article {cursor + 1}")
            art_text = str(art.get("text") or "").strip()
            if len(art_text) >= 40:
                chunks = [
                    {"section": f"Wikipedia: {art_title}", "content": c["content"]}
                    for c in rag.chunk_sections([{"page_number": 1, "heading": art_title, "text": art_text}], target_chars=700, overlap_chars=80)
                ]
                if chunks:
                    await _embed_and_store_document(
                        user_id,
                        title=art_title,
                        category=job["category"],
                        source_name=str(art.get("source") or "Wikipedia Offline"),
                        byte_size=len(art_text.encode("utf-8")),
                        raw_chunks=chunks,
                        batch_size=batch_size,
                        job_id=job_id,
                    )

            cursor += 1
            with database.get_db() as conn:
                database.upsert_knowledge_job(
                    conn,
                    job_id=job_id,
                    user_id=user_id,
                    job_type=job["jobType"],
                    label=job["label"],
                    category=job["category"],
                    status="running" if cursor < total else "completed",
                    total_items=total,
                    processed_items=cursor,
                    cursor_offset=cursor,
                    batch_size=batch_size,
                    payload=job["payload"],
                )
            await asyncio.sleep(0.05)
    except Exception as exc:
        with database.get_db() as conn:
            cur_job = database.get_knowledge_job(conn, job_id, user_id)
            if cur_job and cur_job["status"] != "paused":
                database.upsert_knowledge_job(
                    conn,
                    job_id=job_id,
                    user_id=user_id,
                    job_type=cur_job["jobType"],
                    label=cur_job["label"],
                    category=cur_job["category"],
                    status="error",
                    total_items=cur_job["totalItems"],
                    processed_items=cur_job["processedItems"],
                    cursor_offset=cur_job["cursorOffset"],
                    batch_size=cur_job["batchSize"],
                    payload=cur_job["payload"],
                    error_text=str(exc),
                )


def _schedule_job(job_id: str, user_id: str, job_type: str) -> None:
    existing = _ACTIVE_JOBS.get(job_id)
    if existing and not existing.done():
        return
    if job_type == "rebuild":
        _ACTIVE_JOBS[job_id] = asyncio.create_task(_run_rebuild_job(job_id, user_id))
    else:
        _ACTIVE_JOBS[job_id] = asyncio.create_task(_run_article_batch_job(job_id, user_id))


async def start_wikipedia_file_import(
    user_id: str,
    filename: str,
    raw_bytes: bytes,
    category: str = "wikipedia",
    batch_size: int = 8,
) -> dict[str, Any]:
    articles = await asyncio.to_thread(_parse_wikipedia_dump_articles, raw_bytes, filename)
    if not articles:
        raise KnowledgeError(f"No readable articles found inside '{filename}'.")

    job_id = f"kbjob_{uuid.uuid4().hex[:12]}"
    user_pack_dir = KNOWLEDGE_PACKS_DIR / re.sub(r"[^A-Za-z0-9_-]", "", user_id)
    user_pack_dir.mkdir(parents=True, exist_ok=True)
    pack_path = user_pack_dir / f"{job_id}.json"
    pack_path.write_text(json.dumps(articles, ensure_ascii=False), encoding="utf-8")

    with database.get_db() as conn:
        job = database.upsert_knowledge_job(
            conn,
            job_id=job_id,
            user_id=user_id,
            job_type="wikipedia_import",
            label=f"Import {filename} ({len(articles)} articles)",
            category=category if category in KNOWLEDGE_CATEGORIES else "wikipedia",
            status="running",
            total_items=len(articles),
            processed_items=0,
            cursor_offset=0,
            batch_size=max(2, min(24, int(batch_size or 8))),
            payload={"packFile": str(pack_path), "filename": filename},
        )
    _schedule_job(job_id, user_id, "wikipedia_import")
    return job


def _fetch_single_wikipedia_article_sync(topic: str) -> dict[str, str] | None:
    params = urllib.parse.urlencode(
        {
            "action": "query",
            "prop": "extracts",
            "explaintext": "1",
            "redirects": "1",
            "titles": topic,
            "format": "json",
        }
    )
    url = f"https://en.wikipedia.org/w/api.php?{params}"
    req = urllib.request.Request(url, headers={"User-Agent": "EchoMindAI-OfflinePackDownloader/1.0"})
    with urllib.request.urlopen(req, timeout=12) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    pages = (data.get("query") or {}).get("pages") or {}
    for _pid, page in pages.items():
        extract = str(page.get("extract") or "").strip()
        title = str(page.get("title") or topic).strip()
        if len(extract) >= 120:
            return {"title": title, "text": extract[:14000], "source": f"Wikipedia Collection ({title})"}
    return None


async def download_and_import_wikipedia_pack(
    user_id: str,
    pack_id: str,
    batch_size: int = 8,
) -> dict[str, Any]:
    """Explicit user-initiated download of a small subject starter pack while online."""
    pack = WIKIPEDIA_STARTER_PACKS.get(pack_id)
    if not pack:
        raise KnowledgeError("Unknown Wikipedia starter pack.")

    articles: list[dict[str, str]] = []
    for topic in pack["topics"]:
        try:
            art = await asyncio.to_thread(_fetch_single_wikipedia_article_sync, topic)
            if art:
                articles.append(art)
        except Exception:
            continue

    if not articles:
        raise KnowledgeError(
            "Unable to download the selected Wikipedia collection. Check internet connectivity or import a local Wikipedia XML/JSONL file offline."
        )

    job_id = f"kbjob_{uuid.uuid4().hex[:12]}"
    user_pack_dir = KNOWLEDGE_PACKS_DIR / re.sub(r"[^A-Za-z0-9_-]", "", user_id)
    user_pack_dir.mkdir(parents=True, exist_ok=True)
    pack_path = user_pack_dir / f"{job_id}_{pack_id}.json"
    pack_path.write_text(json.dumps(articles, ensure_ascii=False), encoding="utf-8")

    with database.get_db() as conn:
        job = database.upsert_knowledge_job(
            conn,
            job_id=job_id,
            user_id=user_id,
            job_type="wikipedia_import",
            label=f"{pack['title']} ({len(articles)} articles)",
            category=pack["category"],
            status="running",
            total_items=len(articles),
            processed_items=0,
            cursor_offset=0,
            batch_size=max(2, min(24, int(batch_size or 8))),
            payload={"packFile": str(pack_path), "packId": pack_id},
        )
    _schedule_job(job_id, user_id, "wikipedia_import")
    return job


async def _run_rebuild_job(job_id: str, user_id: str) -> None:
    try:
        with database.get_db() as conn:
            job = database.get_knowledge_job(conn, job_id, user_id)
            counts = database.get_knowledge_counts(conn, user_id)
        if not job:
            return
        total = counts["totalChunks"]
        cursor = int(job["cursorOffset"] or 0)
        batch_sz = max(2, min(24, int(job["batchSize"] or 8)))
        processed = cursor

        with database.get_db() as conn:
            rows_all = conn.execute(
                "SELECT id, title, section, content FROM knowledge_chunks WHERE user_id = ? ORDER BY id ASC",
                (user_id,),
            ).fetchall()

        total = len(rows_all)
        for start in range(cursor, total, batch_sz):
            with database.get_db() as conn:
                cur = database.get_knowledge_job(conn, job_id, user_id)
                if not cur or cur["status"] == "paused":
                    return
            batch = rows_all[start : start + batch_sz]
            vecs, _ = await ollama_client.generate_embeddings([f"{r['title']} — {r['section']}\n{r['content']}" for r in batch])
            with database.get_db() as conn:
                for r, v in zip(batch, vecs):
                    database.update_knowledge_chunk_embedding(conn, int(r["id"]), _normalize_vec(v))
                processed = min(total, start + len(batch))
                database.upsert_knowledge_job(
                    conn,
                    job_id=job_id,
                    user_id=user_id,
                    job_type="rebuild",
                    label=job["label"],
                    category="all",
                    status="running" if processed < total else "completed",
                    total_items=total,
                    processed_items=processed,
                    cursor_offset=processed,
                    batch_size=batch_sz,
                    payload={},
                )
            await asyncio.sleep(0.05)

        if total == 0:
            with database.get_db() as conn:
                database.upsert_knowledge_job(
                    conn,
                    job_id=job_id,
                    user_id=user_id,
                    job_type="rebuild",
                    label=job["label"],
                    category="all",
                    status="completed",
                    total_items=0,
                    processed_items=0,
                    cursor_offset=0,
                    batch_size=batch_sz,
                    payload={},
                )
    except Exception as exc:
        with database.get_db() as conn:
            cur = database.get_knowledge_job(conn, job_id, user_id)
            if cur and cur["status"] != "paused":
                database.upsert_knowledge_job(
                    conn,
                    job_id=job_id,
                    user_id=user_id,
                    job_type="rebuild",
                    label=cur["label"],
                    category="all",
                    status="error",
                    total_items=cur["totalItems"],
                    processed_items=cur["processedItems"],
                    cursor_offset=cur["cursorOffset"],
                    batch_size=cur["batchSize"],
                    payload={},
                    error_text=str(exc),
                )


async def start_rebuild_job(user_id: str, batch_size: int = 8) -> dict[str, Any]:
    health = await ollama_client.check_ollama_health()
    if not health.get("connected"):
        raise ollama_client.OllamaUnavailableError(health.get("error") or "Local AI model is not running.")
    job_id = f"kbrebuild_{uuid.uuid4().hex[:10]}"
    with database.get_db() as conn:
        counts = database.get_knowledge_counts(conn, user_id)
        job = database.upsert_knowledge_job(
            conn,
            job_id=job_id,
            user_id=user_id,
            job_type="rebuild",
            label="Rebuild Local Knowledge Vector Index",
            category="all",
            status="running",
            total_items=counts["totalChunks"],
            processed_items=0,
            cursor_offset=0,
            batch_size=max(2, min(24, int(batch_size or 8))),
            payload={},
        )
    _schedule_job(job_id, user_id, "rebuild")
    return job


def pause_job(user_id: str, job_id: str) -> dict[str, Any] | None:
    with database.get_db() as conn:
        job = database.get_knowledge_job(conn, job_id, user_id)
        if not job:
            return None
        if job["status"] == "running":
            return database.upsert_knowledge_job(
                conn,
                job_id=job_id,
                user_id=user_id,
                job_type=job["jobType"],
                label=job["label"],
                category=job["category"],
                status="paused",
                total_items=job["totalItems"],
                processed_items=job["processedItems"],
                cursor_offset=job["cursorOffset"],
                batch_size=job["batchSize"],
                payload=job["payload"],
            )
        return job


def resume_job(user_id: str, job_id: str) -> dict[str, Any] | None:
    with database.get_db() as conn:
        job = database.get_knowledge_job(conn, job_id, user_id)
        if not job:
            return None
        if job["status"] in ("paused", "error"):
            updated = database.upsert_knowledge_job(
                conn,
                job_id=job_id,
                user_id=user_id,
                job_type=job["jobType"],
                label=job["label"],
                category=job["category"],
                status="running",
                total_items=job["totalItems"],
                processed_items=job["processedItems"],
                cursor_offset=job["cursorOffset"],
                batch_size=job["batchSize"],
                payload=job["payload"],
                error_text="",
            )
            _schedule_job(job_id, user_id, job["jobType"])
            return updated
        return job


# -------------------------------------------------------------------------
# Hybrid Semantic + BM25-Style Keyword Local Search & Expandable Folder Import
# -------------------------------------------------------------------------
def _keyword_coverage_score(q_terms: set[str], title: str, section: str, body: str) -> float:
    """Lightweight BM25-inspired coverage score working reliably even without embeddings."""
    if not q_terms:
        return 0.0
    title_low = (title or "").lower()
    sec_low = (section or "").lower()
    body_low = (body or "").lower()
    n_q = max(1, len(q_terms))
    matched_terms = 0
    tf_score = 0.0
    title_hits = 0
    for t in q_terms:
        in_title = t in title_low or t in sec_low
        if in_title:
            title_hits += 1
        cnt = body_low.count(t)
        if cnt > 0 or in_title:
            matched_terms += 1
        if cnt > 0:
            # Saturating term frequency (k1 ≈ 1.4)
            tf_score += (cnt * 2.4) / (cnt + 1.4)
    coverage = matched_terms / n_q
    norm_tf = tf_score / n_q
    title_bonus = min(0.28, (title_hits / n_q) * 0.28)
    return min(0.74, coverage * 0.30 + norm_tf * 0.20 + title_bonus)


async def import_local_folder_packs(
    user_id: str,
    category: str = "general",
    batch_size: int = 8,
) -> dict[str, Any]:
    """Scan local data/knowledge_packs/ folder and index compatible files with zero internet required."""
    supported = _KNOWLEDGE_ALLOWED_EXTS | {".jsonl", ".ndjson", ".xml"}
    base = KNOWLEDGE_PACKS_DIR.resolve()
    files = sorted(
        p for p in base.rglob("*") if p.is_file() and p.suffix.lower() in supported
    )[:60]
    indexed: list[dict[str, Any]] = []
    duplicates: list[str] = []
    errors: list[str] = []
    keyword_only_count = 0

    for fpath in files:
        try:
            raw_bytes = fpath.read_bytes()
            if not raw_bytes or len(raw_bytes) > 25 * 1024 * 1024:
                continue
            low = fpath.name.lower()
            if low.endswith((".jsonl", ".ndjson", ".xml")):
                articles = _parse_wikipedia_dump_articles(raw_bytes, fpath.name, max_articles=120)
                for art in articles:
                    chunks = rag.chunk_sections(
                        [{"page_number": 1, "heading": art["title"], "text": art["text"]}],
                        target_chars=720,
                        overlap_chars=100,
                    )
                    res = await _embed_and_store_document(
                        user_id,
                        title=art["title"],
                        category="wikipedia",
                        source_name=fpath.name,
                        byte_size=len(art["text"].encode("utf-8", errors="ignore")),
                        raw_chunks=[{"section": c.get("heading") or art["title"], "content": c["content"]} for c in chunks],
                        batch_size=batch_size,
                        allow_keyword_only=True,
                    )
                    if res.get("duplicate"):
                        duplicates.append(art["title"])
                    else:
                        indexed.append(res["document"])
                        if not res.get("embeddingsUsed", True):
                            keyword_only_count += 1
            else:
                chunks = await _extract_kb_chunks(fpath.name, raw_bytes)
                title = fpath.stem.replace("_", " ").replace("-", " ").strip() or fpath.name
                res = await _embed_and_store_document(
                    user_id,
                    title=title,
                    category=category,
                    source_name=str(fpath.relative_to(base)),
                    byte_size=len(raw_bytes),
                    raw_chunks=chunks,
                    batch_size=batch_size,
                    allow_keyword_only=True,
                )
                if res.get("duplicate"):
                    duplicates.append(fpath.name)
                else:
                    indexed.append(res["document"])
                    if not res.get("embeddingsUsed", True):
                        keyword_only_count += 1
        except Exception as exc:
            errors.append(f"{fpath.name}: {exc}")

    return {
        "folder": str(base),
        "scannedFiles": len(files),
        "indexed": indexed,
        "duplicates": duplicates,
        "keywordOnlyCount": keyword_only_count,
        "errors": errors,
    }


async def search_knowledge(
    user_id: str,
    query: str,
    category: str = "all",
    top_k: int = 6,
    min_score: float = 0.28,
) -> list[dict[str, Any]]:
    clean_q = (query or "").strip()
    if not clean_q:
        return []

    q_terms = {w for w in re.findall(r"[a-z0-9]{3,}", clean_q.lower()) if w not in _STOPWORDS}

    q_arr: np.ndarray | None = None
    try:
        vecs, _ = await ollama_client.generate_embeddings([clean_q])
        arr = np.asarray(vecs[0], dtype=np.float32)
        norm = float(np.linalg.norm(arr))
        if norm > 0.0:
            q_arr = arr / norm
    except Exception:
        q_arr = None

    candidates: list[tuple[float, dict[str, Any]]] = []
    with database.get_db() as conn:
        for batch_rows in database.iter_knowledge_chunks_batched(conn, user_id, category=category, batch_size=500):
            for r in batch_rows:
                sim = 0.0
                has_emb = False
                if q_arr is not None and r["embedding_blob"]:
                    emb = np.frombuffer(r["embedding_blob"], dtype=np.float32)
                    if emb.shape == q_arr.shape:
                        sim = float(np.dot(emb, q_arr))
                        has_emb = True
                kw_score = _keyword_coverage_score(q_terms, str(r["title"]), str(r["section"]), str(r["content"]))
                # Hybrid blend when vectors exist; pure BM25-style score when embeddings unavailable
                score = (sim * 0.72 + kw_score * 0.65) if has_emb else kw_score
                if score >= min_score:
                    candidates.append(
                        (
                            score,
                            {
                                "kbDocId": str(r["kb_doc_id"]),
                                "title": str(r["title"]),
                                "category": str(r["category"]),
                                "categoryLabel": KNOWLEDGE_CATEGORIES.get(str(r["category"]), str(r["category"])),
                                "section": str(r["section"]),
                                "chunkIndex": int(r["chunk_index"]),
                                "content": str(r["content"]),
                                "retrievalMode": "hybrid" if has_emb else "keyword",
                                "score": round(score, 3),
                            },
                        )
                    )

    candidates.sort(key=lambda item: item[0], reverse=True)
    return [c[1] for c in candidates[:top_k]]


async def retrieve_knowledge_for_chat(
    user_id: str,
    query: str,
    top_k: int = 4,
) -> tuple[str, list[dict[str, Any]]]:
    """Retrieve high-confidence local KB excerpts for chat grounding (hybrid or keyword-only)."""
    with database.get_db() as conn:
        counts = database.get_knowledge_counts(conn, user_id)
    if counts["totalChunks"] == 0:
        return "", []

    hits = await search_knowledge(user_id, query, category="all", top_k=top_k, min_score=0.38)
    if not hits:
        return "", []

    ctx_blocks: list[str] = []
    sources: list[dict[str, Any]] = []
    used_chars = 0
    for h in hits:
        if used_chars + len(h["content"]) > 3600 and ctx_blocks:
            break
        ctx_blocks.append(f"[Knowledge Source: {h['title']} | Category: {h['categoryLabel']} | Section: {h['section']}]\n{h['content']}")
        used_chars += len(h["content"])
        snippet = h["content"][:160].replace("\n", " ").strip()
        if len(h["content"]) > 160:
            snippet += "..."
        sources.append(
            {
                "documentId": h["kbDocId"],
                "filename": f"{h['title']} ({h['categoryLabel']})",
                "pageNumber": h["chunkIndex"] + 1,
                "heading": h["section"],
                "snippet": snippet,
            }
        )
    return "\n\n---\n\n".join(ctx_blocks), sources


async def summarize_knowledge_search(
    user_id: str,
    query: str,
    category: str,
    target_model: str,
    lang_label: str = "English",
    summarize: bool = True,
) -> dict[str, Any]:
    hits = await search_knowledge(user_id, query, category=category, top_k=6, min_score=0.28)
    if not hits:
        return {
            "query": query,
            "found": False,
            "hits": [],
            "summary": "No matching information was found in your local offline Knowledge Database for this query.",
            "model": None,
        }

    summary_txt = ""
    used_model = None
    if summarize and target_model:
        excerpts = "\n\n---\n\n".join(f"[{h['title']} | {h['section']}]\n{h['content']}" for h in hits[:4])
        sys_msg = (
            f"You are EchoMind Offline Knowledge Summarizer. Respond in {lang_label}.\n"
            "Synthesize an accurate answer strictly from the LOCAL KNOWLEDGE EXCERPTS below and cite article/document titles. "
            "Never claim to have searched the live internet."
        )
        res = await ollama_client.generate_chat_reply(
            [{"role": "system", "content": sys_msg}, {"role": "user", "content": f"EXCERPTS:\n{excerpts}\n\nQUERY: {query}"}],
            target_model,
            num_predict=650,
            temperature=0.18,
        )
        summary_txt = res["reply"]
        used_model = res["model"]

    return {
        "query": query,
        "found": True,
        "hits": hits,
        "summary": summary_txt,
        "model": used_model,
    }


async def get_knowledge_stats(
    user_id: str,
    category: str = "all",
    search_query: str = "",
) -> dict[str, Any]:
    with database.get_db() as conn:
        counts = database.get_knowledge_counts(conn, user_id)
        docs = database.list_knowledge_documents(conn, user_id, category=category, search_query=search_query)
        jobs = database.list_knowledge_jobs(conn, user_id)

    db_size_bytes = config.DB_PATH.stat().st_size if config.DB_PATH.is_file() else 0
    packs_bytes = sum(p.stat().st_size for p in KNOWLEDGE_PACKS_DIR.rglob("*") if p.is_file())
    disk_total, disk_used, disk_free = shutil.disk_usage(str(config.DATA_DIR))
    hw = await hardware.get_system_recommendation()
    health = await ollama_client.check_ollama_health()

    return {
        "counts": counts,
        "categories": [{"id": k, "label": v} for k, v in KNOWLEDGE_CATEGORIES.items()],
        "starterPacks": list(WIKIPEDIA_STARTER_PACKS.values()),
        "documents": docs,
        "jobs": jobs,
        "storage": {
            "databaseMb": round(db_size_bytes / (1024 * 1024), 2),
            "packsMb": round(packs_bytes / (1024 * 1024), 2),
            "diskFreeGb": round(disk_free / (1024 ** 3), 2),
            "diskTotalGb": round(disk_total / (1024 ** 3), 2),
        },
        "runtime": {
            "aiConnected": bool(health.get("connected")),
            "activeModel": health.get("activeModel"),
            "embedModel": health.get("embedModel"),
            "embedReady": bool(health.get("embedReady")),
            "totalRamGb": hw.get("totalRamGb"),
            "freeRamGb": hw.get("freeRamGb"),
        },
    }
