"""EchoMind AI — Offline Local File Generator (Editable PPTX, ReportLab PDF & DOCX)."""

from __future__ import annotations

from pathlib import Path
import asyncio
import json
import re
import time
from typing import Any
import uuid

from . import config, database, multilingual, notes_generator, ollama_client


GENERATED_DIR = config.DATA_DIR / "generated_files"
GENERATED_DIR.mkdir(parents=True, exist_ok=True)


def cleanup_stale_generated_files(max_age_days: int | None = None) -> int:
    """Remove stale generated artifacts older than max_age_days to keep disk bounded."""
    days = config.GENERATED_MAX_AGE_DAYS if max_age_days is None else max_age_days
    if days <= 0 or not GENERATED_DIR.is_dir():
        return 0
    cutoff = time.time() - (days * 86400)
    removed = 0
    try:
        for entry in GENERATED_DIR.iterdir():
            if not entry.is_file():
                continue
            try:
                if entry.stat().st_mtime < cutoff:
                    entry.unlink()
                    removed += 1
            except OSError:
                continue
    except OSError:
        return removed
    return removed


class FileValidationError(ValueError):
    """Raised when file generation inputs are invalid or unsafe."""


class FileDependencyError(RuntimeError):
    """Raised when required Python file-generation packages are missing."""


class FileGenerationError(RuntimeError):
    """Raised when local AI generation or document rendering fails."""


# Intent patterns distinguish explicit file creation from informational questions
_FILE_ACTION_RE = re.compile(
    r"\b(?:create|make|generate|build|prepare|export|convert|turn|draft|write|produce|give\s+me)\b",
    re.IGNORECASE,
)
_PPTX_RE = re.compile(
    r"\b(?:power\s*point|pptx|ppt|slide\s*deck|presentation|slides?)\b",
    re.IGNORECASE,
)
_PDF_RE = re.compile(r"\b(?:pdf)\b", re.IGNORECASE)
_NOTES_RE = re.compile(
    r"\b(?:notes|study\s+notes|engineering\s+notes|lecture\s+notes|revision\s+notes|exam\s+notes|unit\s+notes|study\s+guide|study\s+material)\b",
    re.IGNORECASE,
)
_DOCX_RE = re.compile(
    r"\b(?:word\s*(?:doc(?:ument)?|file|report)?|docx|\.doc)\b",
    re.IGNORECASE,
)
_XLSX_RE = re.compile(
    r"\b(?:excel|xlsx|xls|spread\s*sheet|workbook|work\s*sheet)\b",
    re.IGNORECASE,
)
_QUESTION_ABOUT_FORMAT_RE = re.compile(
    r"^\s*(?:what\s+(?:is|are)|who|when|why|how\s+(?:does|do|to\s+open)|explain|difference\s+between)\b",
    re.IGNORECASE,
)
_SLIDE_COUNT_RE = re.compile(r"\b(\d{1,2})\s*-?\s*slides?\b", re.IGNORECASE)
_CONVERT_PRIOR_RE = re.compile(
    r"\b(?:convert\s+this|turn\s+this|from\s+(?:this|above|previous)|this\s+(?:content|chat|answer|conversation))\b",
    re.IGNORECASE,
)
_DIAGRAM_HINT_RE = re.compile(r"\b(?:diagram|diagrams|flowchart|flowcharts|architecture|workflow|process)\b", re.IGNORECASE)

PPT_THEMES: dict[str, dict[str, tuple[int, int, int]]] = {
    "midnight": {
        "bg": (6, 13, 36),
        "card": (14, 24, 58),
        "accent": (34, 211, 238),
        "accent2": (139, 92, 246),
        "title": (248, 250, 252),
        "body": (214, 224, 240),
        "muted": (148, 163, 184),
        "row_alt": (18, 31, 72),
    },
    "cosmic": {
        "bg": (9, 8, 32),
        "card": (22, 18, 56),
        "accent": (168, 85, 247),
        "accent2": (56, 189, 248),
        "title": (248, 250, 252),
        "body": (222, 226, 246),
        "muted": (165, 180, 210),
        "row_alt": (28, 24, 72),
    },
    "corporate": {
        "bg": (15, 23, 42),
        "card": (30, 41, 59),
        "accent": (59, 130, 246),
        "accent2": (14, 165, 233),
        "title": (248, 250, 252),
        "body": (226, 232, 240),
        "muted": (148, 163, 184),
        "row_alt": (39, 52, 74),
    },
    "emerald": {
        "bg": (4, 24, 28),
        "card": (11, 42, 48),
        "accent": (16, 185, 129),
        "accent2": (34, 211, 238),
        "title": (240, 253, 250),
        "body": (209, 250, 229),
        "muted": (148, 196, 186),
        "row_alt": (15, 56, 62),
    },
    "minimal": {
        "bg": (248, 250, 252),
        "card": (255, 255, 255),
        "accent": (37, 99, 235),
        "accent2": (124, 58, 237),
        "title": (15, 23, 42),
        "body": (51, 65, 85),
        "muted": (100, 116, 139),
        "row_alt": (241, 245, 249),
    },
}


def detect_file_request(user_message: str) -> dict[str, Any] | None:
    """Detect whether the user explicitly requests generating a PPTX, PDF, DOCX, or XLSX file."""
    text = re.sub(r"\s+", " ", (user_message or "")).strip()
    if not text:
        return None

    has_pptx = bool(_PPTX_RE.search(text))
    has_pdf = bool(_PDF_RE.search(text))
    has_docx = bool(_DOCX_RE.search(text))
    has_xlsx = bool(_XLSX_RE.search(text))
    has_notes = bool(_NOTES_RE.search(text))
    if not (has_pptx or has_pdf or has_docx or has_xlsx or has_notes):
        return None

    # Ignore pure explanatory questions ("What is a PDF?", "What are engineering notes?")
    if _QUESTION_ABOUT_FORMAT_RE.search(text) and not _FILE_ACTION_RE.search(text):
        return None

    has_action = bool(_FILE_ACTION_RE.search(text)) or bool(_SLIDE_COUNT_RE.search(text)) or bool(_CONVERT_PRIOR_RE.search(text))
    if not has_action and "download" not in text.lower():
        return None

    if has_pptx:
        file_type = "pptx"
    elif has_xlsx:
        file_type = "xlsx"
    elif has_docx:
        file_type = "docx"
    else:
        file_type = "pdf"

    slide_match = _SLIDE_COUNT_RE.search(text)
    slide_count = int(slide_match.group(1)) if slide_match else 8
    slide_count = max(3, min(25, slide_count))

    low = text.lower()
    theme = "midnight"
    if any(k in low for k in ("cosmic", "purple", "violet", "neon")):
        theme = "cosmic"
    elif any(k in low for k in ("corporate", "business", "professional", "executive")):
        theme = "corporate"
    elif any(k in low for k in ("green", "emerald", "nature", "bio")):
        theme = "emerald"
    elif any(k in low for k in ("light", "white", "minimal", "clean light")):
        theme = "minimal"

    is_notes_mode = file_type == "pdf" and (
        has_notes
        or any(
            k in low
            for k in (
                "semester", "unit-wise", "unit wise", "subject-wise", "subject wise",
                "exam prep", "solved problem", "solved numerical", "1st year", "ist year", "lst year", "first year", "first-year",
                "engineering mathematics", "study material",
            )
        )
    )

    doc_style = "report"
    if is_notes_mode or "note" in low or "study" in low or "revision" in low:
        doc_style = "study_notes"
    elif "summary" in low or "summarize" in low:
        doc_style = "summary"
    elif "question" in low or "q&a" in low or "quiz" in low:
        doc_style = "qa"
    elif "assignment" in low:
        doc_style = "assignment"
    elif "letter" in low:
        doc_style = "letter"
    elif "documentation" in low or "manual" in low or "docs" in low:
        doc_style = "documentation"

    topic, focus_note = _extract_topic_and_focus(text)
    needs_topic = not bool(topic)
    academic_meta = _extract_academic_notes_metadata(text, topic or "General Study Notes", focus_note) if is_notes_mode else {}
    detail_level = (
        "detailed"
        if is_notes_mode or any(w in low for w in ("detailed", "comprehensive", "in-depth", "complete", "full", "detail"))
        else "standard"
    )
    return {
        "fileType": file_type,
        "topic": academic_meta.get("documentTitle") or topic,
        "needsTopicFallback": needs_topic,
        "rawRequest": text,
        "focusNote": focus_note,
        "detailLevel": detail_level,
        "isNotesMode": is_notes_mode,
        "academicMeta": academic_meta,
        "slideCount": slide_count,
        "theme": theme,
        "docStyle": doc_style,
        "convertPrior": bool(_CONVERT_PRIOR_RE.search(text)),
        "includeDiagrams": bool(_DIAGRAM_HINT_RE.search(text)) or slide_count >= 5,
    }


def _strip_generic_modifier_phrases(text: str) -> str:
    """Remove command boilerplate and quality modifiers so they never become the PDF title."""
    out = re.sub(
        r"\b(?:of\s+|in\s+|with\s+)?(?:fully\s+detail(?:ed)?|full\s+detail(?:ed)?|detail(?:ed)?)\s+explanations?\b",
        "",
        text,
        flags=re.IGNORECASE,
    )
    out = re.sub(
        r"\b(?:detailed|comprehensive|complete|in-depth|step-by-step|educational|study\s+material)\b",
        "",
        out,
        flags=re.IGNORECASE,
    )
    return re.sub(r"\s+", " ", out).strip(" .!?:;\"'-")


def _extract_academic_notes_metadata(raw_text: str, topic: str, focus_note: str) -> dict[str, Any]:
    low = raw_text.lower()

    # Academic level extraction (also handles common 'Ist year' / 'lst year' typos)
    level_label = "General Engineering"
    if re.search(r"\b(?:1st|ist|lst|first)[\s-]*year\b|\b(?:semester|sem)\s*[12]\b", low):
        level_label = "First Year"
    elif re.search(r"\b(?:2nd|second)[\s-]*year\b|\b(?:semester|sem)\s*[34]\b", low):
        level_label = "Second Year"
    elif re.search(r"\b(?:3rd|third)[\s-]*year\b|\b(?:semester|sem)\s*[56]\b", low):
        level_label = "Third Year"
    elif re.search(r"\b(?:4th|final|fourth)[\s-]*year\b|\b(?:semester|sem)\s*[78]\b", low):
        level_label = "Final Year"

    # Subject / Course normalization preserving exact requested engineering domain (incl. AI&ML / AI&MI)
    has_ai_ml = bool(
        re.search(r"\bai\s*(?:&|and|/|n)\s*m[li]\b|\baiml\b|\baimi\b", low)
        or ("artificial intelligence" in low and "machine learning" in low)
    )
    has_eng = "engineering" in low or "b.e" in low or "btech" in low or "b.tech" in low

    notes_domain = "general_notes"
    course_name = topic
    doc_title = topic

    if has_ai_ml and (level_label == "First Year" or has_eng):
        notes_domain = "first_year_aiml"
        course_name = "Artificial Intelligence and Machine Learning Engineering"
        doc_title = "First Year AI & ML Engineering Notes" if level_label == "First Year" else "AI & ML Engineering Notes"
    elif re.search(r"\bengineering\s+math(?:ematics)?\b", low) or re.search(r"\bmath(?:ematics)?\b", low):
        notes_domain = "engineering_math"
        course_name = "Engineering Mathematics"
        doc_title = f"{level_label} Engineering Mathematics Notes" if level_label != "General Engineering" else "Engineering Mathematics Notes"
    elif re.search(r"\bpython\b", low):
        notes_domain = "python_programming"
        course_name = "Python Programming"
        doc_title = "Python Programming Notes"
    elif re.search(r"\bmachine\s+learning\b|\bml\b", low) and "ai" not in re.findall(r"\b[a-z]+\b", low):
        notes_domain = "machine_learning"
        course_name = "Machine Learning"
        doc_title = "Machine Learning Notes"
    elif re.search(r"\bartificial\s+intelligence\b", low):
        notes_domain = "artificial_intelligence"
        course_name = "Artificial Intelligence"
        doc_title = "Artificial Intelligence Notes"
    else:
        clean_subj = re.sub(r"\b(?:notes|study\s+guide|study\s+material)\b", "", topic, flags=re.IGNORECASE).strip(" .!?,:-")
        course_name = clean_subj or topic
        if not re.search(r"\bnotes\b", topic, flags=re.IGNORECASE):
            doc_title = f"{course_name} Notes"
        else:
            doc_title = topic

    return {
        "documentType": "Study Notes",
        "documentTitle": doc_title,
        "course": course_name,
        "academicLevel": level_label,
        "contentType": "Educational material",
        "detailLevel": "Detailed explanations",
        "notesDomain": notes_domain,
        "focusNote": focus_note,
    }


def _extract_topic_and_focus(prompt_text: str) -> tuple[str, str]:
    cleaned = prompt_text
    cleaned = re.sub(
        r"\b(?:and\s+)?(?:give\s+me\s+a\s+download(?:\s+option|\s+link|\s+button)?|with\s+download(?:\s+option)?|for\s+download)\b",
        "",
        cleaned,
        flags=re.IGNORECASE,
    )

    focus_parts: list[str] = []
    # Capture secondary instructions ("and explain its architecture", "covering supervised...", "with examples", etc.)
    and_explain_m = re.search(r"\b(?:and\s+(?:explain|describe|cover|include|show)\s+.+)$", cleaned, flags=re.IGNORECASE)
    if and_explain_m:
        focus_parts.append(and_explain_m.group(0).strip(" .!?,"))
        cleaned = cleaned[: and_explain_m.start()].strip()

    covering_m = re.search(r"\b(?:covering|focused\s+on|focusing\s+on|including)\s+.+$", cleaned, flags=re.IGNORECASE)
    if covering_m and len(cleaned[: covering_m.start()].strip()) >= 8:
        focus_parts.append(covering_m.group(0).strip(" .!?,"))
        cleaned = cleaned[: covering_m.start()].strip()

    with_m = re.search(
        r"\bwith\s+(?:a|an|the)?\s*(?:examples?(?:\s+and\s+outputs?)?|outputs?|diagrams?|flowcharts?|tables?|code(?:\s+examples?)?|architecture|solved\s+(?:problems?|numericals?|examples?))\b.*$",
        cleaned,
        flags=re.IGNORECASE,
    )
    if with_m and len(cleaned[: with_m.start()].strip()) >= 6:
        focus_parts.append(with_m.group(0).strip(" .!?,"))
        cleaned = cleaned[: with_m.start()].strip()

    m = re.search(
        r"\b(?:about|on|regarding|titled|containing|comparing)\s+(.+)$",
        cleaned,
        flags=re.IGNORECASE,
    )
    if not m:
        for_m = re.search(
            r"\b(?:presentation|slides?|ppt|pptx|pdf|excel|xlsx|workbook|spreadsheet|word|docx|report|document|notes?)\s+for\s+(.+)$",
            cleaned,
            flags=re.IGNORECASE,
        )
        m = for_m
    if m:
        candidate = _strip_generic_modifier_phrases(m.group(1))
        candidate = re.sub(r"\b(?:notes?|report|document|presentation|slides?)\s*$", "", candidate, flags=re.IGNORECASE).strip(" .!?,")
        if len(candidate) >= 2:
            return candidate[:140], "; ".join(focus_parts)

    stripped = re.sub(
        r"^(?:(?:now|ok|okay|hey|hi|echomind|please|can\s+you|could\s+you|would\s+you|so|then|just|also|and|let'?s)\b[\s,]*)+",
        "",
        cleaned,
        flags=re.IGNORECASE,
    )
    stripped = re.sub(
        r"^(?:(?:create|make|generate|build|prepare|export|convert|turn|draft|write|produce|give\s+me)\s+(?:a|an|the|me)?\s*)+",
        "",
        stripped,
        flags=re.IGNORECASE,
    )
    stripped = re.sub(_SLIDE_COUNT_RE, "", stripped)
    stripped = _strip_generic_modifier_phrases(stripped)
    stripped = re.sub(
        r"\b(?:power\s*point|pptx|ppt|presentation|slide\s*deck|pdf|excel|xlsx|xls|spread\s*sheet|workbook|word\s*document|word|docx|project\s*report|report|file|document)\b",
        "",
        stripped,
        flags=re.IGNORECASE,
    )
    stripped = re.sub(r"^(?:of|on|about|for|into|to|from)\s+", "", stripped, flags=re.IGNORECASE)
    stripped = re.sub(r"\s+", " ", stripped).strip(" .!?:;\"'-")
    if stripped.lower() in {"", "this", "that", "it", "above", "previous", "create", "now", "now create"}:
        return "", "; ".join(focus_parts)
    return stripped[:140].strip(), "; ".join(focus_parts)


def _safe_slug(name: str, fallback: str = "EchoMind_File") -> str:
    slug = re.sub(r"[^A-Za-z0-9]+", "_", (name or "").strip()).strip("_")
    slug = re.sub(r"_+", "_", slug)
    return (slug[:52] or fallback).strip("_") or fallback


def _safe_user_folder(user_id: str) -> str:
    return re.sub(r"[^A-Za-z0-9_-]", "", str(user_id or "user"))[:40] or "user"


def _strip_json_fences(raw: str) -> str:
    txt = (raw or "").strip()
    txt = re.sub(r"^```(?:json)?\s*", "", txt, flags=re.IGNORECASE)
    txt = re.sub(r"\s*```$", "", txt)
    return txt.strip()


def _parse_json_object(raw_text: str) -> dict[str, Any] | None:
    cleaned = _strip_json_fences(raw_text)
    m = re.search(r"\{[\s\S]*\}", cleaned)
    if not m:
        return None
    candidate = re.sub(r",\s*([}\]])", r"\1", m.group(0))
    try:
        obj = json.loads(candidate)
        return obj if isinstance(obj, dict) else None
    except Exception:
        return None


def _cleanup_old_files_sync() -> None:
    try:
        with database.get_db() as conn:
            expired = database.list_expired_generated_files(conn, max_age_sec=86400)
            base_resolved = GENERATED_DIR.resolve()
            for item in expired:
                p = Path(item["storagePath"])
                try:
                    if p.exists() and p.resolve().is_relative_to(base_resolved):
                        p.unlink(missing_ok=True)
                except Exception:
                    pass
                database.delete_generated_file(conn, item["id"])
    except Exception:
        pass


# -------------------------------------------------------------------------
# Local Ollama Content Planning (Slides & Structured Document Sections)
# -------------------------------------------------------------------------
async def _plan_slides_with_ollama(
    topic: str,
    slide_count: int,
    target_model: str,
    lang_label: str,
    source_context: str = "",
    include_diagrams: bool = True,
) -> dict[str, Any]:
    context_block = f"\nREFERENCE CONTENT TO CONVERT/INCLUDE:\n{source_context[:3200]}\n" if source_context else ""
    diag_rule = (
        'Include at least one "diagram" slide (with "steps": ["Step 1", "Step 2", "Step 3", "Step 4"]) '
        'and one "table" slide (with "headers": [...] and "rows": [[...], [...]]).'
        if include_diagrams and slide_count >= 5
        else "Include clear structured bullets and comparisons."
    )
    sys_msg = (
        "You are EchoMind AI Presentation Architect. Return ONLY valid JSON (no prose outside JSON).\n"
        f"LANGUAGE: Write all text in {lang_label}.\n"
        f"Generate EXACTLY {slide_count} slides for a presentation about '{topic}'.\n"
        "Cover: Slide 1 Title, Slide 2 Introduction, Slide 3 Objectives, core topic slides, "
        f"{diag_rule} Second-to-last Conclusion, References, and Final Thank You slide.\n"
        "JSON schema:\n"
        '{"title":"...","subtitle":"...","slides":['
        '{"layout":"title|bullets|diagram|table|thank_you","title":"...","subtitle":"...",'
        '"bullets":["point 1","point 2","point 3","point 4"],'
        '"steps":["Step A","Step B","Step C","Step D"],'
        '"headers":["Col 1","Col 2","Col 3"],"rows":[["a","b","c"],["d","e","f"]],'
        '"note":"brief takeaway"}]}'
    )
    user_turn = (
        f"{context_block}Create a {slide_count}-slide presentation on: {topic}. "
        f"Make sure the JSON 'slides' array contains {slide_count} detailed slides."
    )

    ai_res = await ollama_client.generate_chat_reply(
        [{"role": "system", "content": sys_msg}, {"role": "user", "content": user_turn}],
        target_model,
        num_predict=min(1600, 360 + slide_count * 130),
        temperature=0.25,
        json_mode=True,
    )
    parsed = _parse_json_object(ai_res["reply"])
    slides: list[dict[str, Any]] = []
    pres_title = topic
    pres_subtitle = f"Generated Offline by EchoMind AI ({ai_res['model']})"

    if parsed:
        pres_title = str(parsed.get("title") or topic).strip() or topic
        pres_subtitle = str(parsed.get("subtitle") or pres_subtitle).strip() or pres_subtitle
        raw_slides = parsed.get("slides") if isinstance(parsed.get("slides"), list) else []
        for s in raw_slides:
            if isinstance(s, dict) and str(s.get("title") or "").strip():
                slides.append(s)

    if not slides:
        # Fallback parser if a tiny local model emitted Markdown sections instead of JSON
        slides = _parse_markdown_slides(ai_res["reply"], topic)

    if not slides:
        # Final fallback: retry once in plain Markdown outline mode (more reliable on 0.5B–1B models)
        try:
            md_res = await ollama_client.generate_chat_reply(
                [
                    {"role": "system", "content": f"Create a {slide_count}-slide outline using ## Slide headings and 3-4 bullet points each in {lang_label}."},
                    {"role": "user", "content": f"Topic: {topic}\n{context_block}"},
                ],
                target_model,
                num_predict=min(1200, 260 + slide_count * 110),
                temperature=0.35,
                json_mode=False,
            )
            slides = _parse_markdown_slides(md_res["reply"], topic)
        except Exception:
            pass

    # If the small local model produced fewer content slides than requested, ask Ollama for additional subtopics
    if len(slides) < slide_count:
        needed = slide_count - len(slides)
        existing_titles = ", ".join(str(s.get("title") or "") for s in slides[:12])
        exp_prompt = (
            f"We are building a {slide_count}-slide presentation strictly on '{pres_title}' ({lang_label}). "
            f"Already covered: {existing_titles}.\n"
            f"Do NOT repeat any existing slide title or 'Table of Contents'.\n"
            f"Return ONLY valid JSON with {needed} MORE distinct, informative slides (core concepts, real examples, architecture, applications, or conclusion):\n"
            '{"slides":[{"layout":"bullets","title":"...","bullets":["...","...","..."],"note":"..."}]}'
        )
        try:
            more_res = await ollama_client.generate_chat_reply(
                [{"role": "system", "content": "Return ONLY valid JSON."}, {"role": "user", "content": exp_prompt}],
                target_model,
                num_predict=min(1000, 180 + needed * 100),
                temperature=0.3,
                json_mode=True,
            )
            more_obj = _parse_json_object(more_res["reply"])
            if more_obj and isinstance(more_obj.get("slides"), list):
                for extra in more_obj["slides"]:
                    if len(slides) >= slide_count:
                        break
                    if isinstance(extra, dict) and str(extra.get("title") or "").strip():
                        slides.append(extra)
        except Exception:
            pass

    slides = _normalize_slide_deck(slides, pres_title, pres_subtitle, slide_count, include_diagrams)
    return {
        "title": pres_title,
        "subtitle": pres_subtitle,
        "slides": slides,
        "model": ai_res["model"],
    }


def _parse_markdown_slides(raw_text: str, topic: str) -> list[dict[str, Any]]:
    slides: list[dict[str, Any]] = []
    blocks = re.split(r"(?:^|\n)#{1,3}\s*(?:Slide\s*\d+\s*[:.-]?\s*)?", raw_text)
    for blk in blocks:
        lines = [ln.strip() for ln in blk.splitlines() if ln.strip()]
        if not lines:
            continue
        title = re.sub(r"^\*\*|\*\*$", "", lines[0]).strip()
        bullets = [re.sub(r"^[-*•\d.)]+\s*", "", ln).strip() for ln in lines[1:] if len(ln) > 3]
        if title:
            slides.append({"layout": "bullets", "title": title[:90], "bullets": bullets[:5]})
    if not slides:
        lines = [ln.strip() for ln in raw_text.splitlines() if ln.strip()]
        slides.append({"layout": "title", "title": topic, "subtitle": "Generated by EchoMind AI"})
        if lines:
            slides.append({"layout": "bullets", "title": f"Overview of {topic}", "bullets": lines[:5]})
    return slides


def _flatten_slide_text(val: Any) -> str:
    """Safely unwrap nested list/dict values emitted by small local models so slides never show `['...']`."""
    while isinstance(val, (list, tuple)):
        if not val:
            return ""
        if len(val) == 1:
            val = val[0]
        else:
            return ", ".join(_flatten_slide_text(x) for x in val if _flatten_slide_text(x))
    if isinstance(val, dict):
        return _flatten_slide_text(val.get("text") or val.get("title") or val.get("label") or next(iter(val.values()), ""))
    s = str(val or "").strip()
    m = re.match(r"^\[\s*['\"](.+)['\"]\s*\]$", s)
    if m:
        s = m.group(1).strip()
    return re.sub(r"\s+", " ", s).strip()


def _normalize_slide_deck(
    slides: list[dict[str, Any]],
    title: str,
    subtitle: str,
    target_count: int,
    include_diagrams: bool,
) -> list[dict[str, Any]]:
    cleaned: list[dict[str, Any]] = []
    seen_titles: set[str] = set()
    for item in slides:
        layout = str(item.get("layout") or "bullets").strip().lower()
        if layout not in ("title", "bullets", "diagram", "table", "thank_you"):
            layout = "bullets"
        s_title = _flatten_slide_text(item.get("title"))[:100]
        if not s_title:
            continue
        title_key = re.sub(r"[^a-z0-9]+", " ", s_title.lower()).strip()
        if layout not in ("title", "thank_you") and title_key in seen_titles:
            continue
        seen_titles.add(title_key)

        bullets = [b for b in (_flatten_slide_text(x) for x in (item.get("bullets") or [])) if b][:6]
        raw_steps = [_flatten_slide_text(x) for x in (item.get("steps") or [])]
        steps = [re.sub(r"^step\s*\d+\s*[:.-]\s*", "", st, flags=re.IGNORECASE).strip() for st in raw_steps if st][:5]
        headers = [h for h in (_flatten_slide_text(x) for x in (item.get("headers") or [])) if h][:4]
        rows_raw = item.get("rows") if isinstance(item.get("rows"), list) else []
        rows = [[_flatten_slide_text(c) for c in r[:4]] for r in rows_raw if isinstance(r, list) and r][:5]
        if layout == "diagram" and len(steps) < 3:
            steps = bullets[:4] if len(bullets) >= 3 else []
            if len(steps) < 3:
                layout = "bullets"
        if layout == "table" and (len(headers) < 2 or len(rows) < 2):
            layout = "bullets"
        cleaned.append(
            {
                "layout": layout,
                "title": s_title,
                "subtitle": _flatten_slide_text(item.get("subtitle"))[:140],
                "bullets": bullets,
                "steps": steps,
                "headers": headers,
                "rows": rows,
                "note": _flatten_slide_text(item.get("note"))[:180],
            }
        )

    if not cleaned or cleaned[0]["layout"] != "title":
        cleaned.insert(0, {"layout": "title", "title": title, "subtitle": subtitle, "bullets": [], "steps": [], "headers": [], "rows": [], "note": ""})

    if include_diagrams and len(cleaned) >= 4 and not any(s["layout"] == "diagram" for s in cleaned):
        # Promote a process-friendly middle slide into a visual flowchart diagram using its bullets
        for s in cleaned[1:-1]:
            if len(s["bullets"]) >= 3:
                s["layout"] = "diagram"
                s["steps"] = [b[:54] for b in s["bullets"][:4]]
                break

    if len(cleaned) > target_count:
        head = cleaned[: target_count - 1]
        tail = cleaned[-1] if cleaned[-1]["layout"] == "thank_you" else {
            "layout": "thank_you",
            "title": "Thank You",
            "subtitle": f"Questions & Discussion • {title}",
            "bullets": ["Generated locally by EchoMind AI"],
            "steps": [],
            "headers": [],
            "rows": [],
            "note": "",
        }
        cleaned = head + [tail]
    elif len(cleaned) < target_count:
        # Ensure clean Thank You closing slide without exceeding or inventing fake technical claims
        if cleaned[-1]["layout"] != "thank_you":
            cleaned.append(
                {
                    "layout": "thank_you",
                    "title": "Thank You",
                    "subtitle": f"{title} — Summary & Questions",
                    "bullets": ["Thank you for reviewing this presentation."],
                    "steps": [],
                    "headers": [],
                    "rows": [],
                    "note": "",
                }
            )
    return cleaned


_REFUSAL_OR_PLACEHOLDER_RE = re.compile(
    r"\b(?:lorem\s+ipsum|insert\s+(?:text|content)\s+here|placeholder\s+content|"
    r"i(?:'m|\s+am)\s+sorry,?\s+i\s+(?:can(?:'t|not)|am\s+unable)|"
    r"cannot\s+(?:create|generate|provide)\s+(?:a\s+)?(?:pdf|file|document)|"
    r"as\s+an\s+ai(?:\s+language)?\s+model,?\s+i\s+(?:can(?:'t|not)|do\s+not))\b",
    re.IGNORECASE,
)

_SUBJECT_STOPWORDS = {
    "the", "and", "for", "with", "about", "into", "from", "its", "this", "that",
    "explain", "explanation", "detailed", "overview", "introduction", "basics",
}


def _subject_keywords(subject: str) -> list[str]:
    words = re.findall(r"[a-z0-9]{2,}", (subject or "").lower())
    kws = [w for w in words if w not in _SUBJECT_STOPWORDS]
    return kws or words


def _validate_generated_text(content: str, subject: str, min_chars: int = 350) -> tuple[bool, str]:
    clean = (content or "").strip()
    if len(clean) < min_chars:
        return False, f"Generated content was too short ({len(clean)} characters)."
    if _REFUSAL_OR_PLACEHOLDER_RE.search(clean):
        return False, "Local model returned a refusal or placeholder instead of real subject content."
    low = clean.lower()
    kws = _subject_keywords(subject)
    if kws:
        matched = sum(1 for kw in kws if kw in low)
        required = 1 if len(kws) <= 2 else max(1, len(kws) // 2)
        if matched < required:
            return False, f"Generated content did not stay on the requested subject '{subject}'."
    return True, ""


def _gather_echomind_architecture_context(installed_models: list[str] | None = None) -> str:
    """Read real workspace metadata when documenting EchoMind AI itself offline."""
    req_path = config.BASE_DIR / "requirements.txt"
    deps = ""
    if req_path.is_file():
        deps = ", ".join(
            ln.strip().split(">=")[0].split("==")[0]
            for ln in req_path.read_text(encoding="utf-8", errors="ignore").splitlines()
            if ln.strip() and not ln.strip().startswith("#")
        )
    models_str = ", ".join(installed_models or []) or "qwen2.5:0.5b, gemma3:1b, all-minilm:latest"
    return (
        "ECHOMIND AI ACTUAL SYSTEM ARCHITECTURE (Verified Workspace Facts):\n"
        "- Application Name: EchoMind AI — an offline-first personal AI assistant web application.\n"
        "- Backend Framework: Python + FastAPI (server.py) serving REST/NDJSON streaming APIs and static frontend files.\n"
        "- Local AI Runtime: Ollama (backend/ollama_client.py) running locally on http://localhost:11434 with installed models: "
        f"{models_str}; auto-starts silently on Windows when EchoMind launches.\n"
        "- Database & Authentication: Local SQLite (data/echomind.db via backend/database.py) storing users, Argon2id password hashes, "
        "HttpOnly sessions (backend/security.py), persistent per-user conversation history, long-term semantic memories, study notes/quizzes, and generated files.\n"
        "- Document RAG & Embeddings: PyMuPDF + pypdf text extraction and chunking (backend/rag.py) using local all-minilm embeddings.\n"
        "- Offline File Generation Engine: backend/file_generator.py creating editable PowerPoint (.pptx via python-pptx), ReportLab PDF (.pdf), and Word (.docx via python-docx).\n"
        "- Multilingual & Voice Modules: Script/lexicon detection for English, Hindi, and Kannada (backend/multilingual.py), plus local Windows SAPI offline TTS/STT (backend/voice.py & voice.js).\n"
        "- Frontend Interface: Vanilla HTML/CSS/JavaScript (chat.html, chat.css, chat.js) featuring a collapsible history sidebar, markdown & syntax-highlighted code renderer, "
        "and an interactive Three.js + GLSL 3D electrical circuit motherboard background (chat-scene.js).\n"
        f"- Key Python Dependencies: {deps or 'fastapi, uvicorn, pydantic, argon2-cffi, pymupdf, pypdf, numpy, python-pptx, reportlab, python-docx'}.\n"
        "- Offline Guarantee: Zero cloud AI APIs, zero external font/JS CDNs, and Service Worker (sw.js) static caching."
    )


async def _plan_document_with_ollama(
    topic: str,
    file_type: str,
    doc_style: str,
    target_model: str,
    lang_label: str,
    source_context: str = "",
    focus_note: str = "",
    detail_level: str = "detailed",
    installed_models: list[str] | None = None,
    progress_cb: Any = None,
) -> dict[str, Any]:
    style_map = {
        "study_notes": "structured Study Notes with clear explanations, key terms, examples, and revision summary",
        "summary": "an Executive Summary with core overview, key points, and takeaways",
        "qa": "a structured Question & Answer document with accurate questions and clear explanations",
        "assignment": "an Academic Assignment with introduction, concepts, practical examples, and conclusion",
        "letter": "a formal structured Letter with subject, salutation, body paragraphs, and sign-off",
        "documentation": "Technical Documentation with overview, architecture, components, workflows, and usage",
        "report": "a detailed Educational & Technical Report",
    }
    style_desc = style_map.get(doc_style, style_map["report"])

    effective_context = source_context.strip()
    if "echomind" in topic.lower() and not effective_context:
        effective_context = _gather_echomind_architecture_context(installed_models)

    context_block = f"\nVERIFIED REFERENCE CONTEXT (base facts strictly on this):\n{effective_context[:4200]}\n" if effective_context else ""
    focus_line = f"\nSPECIAL USER FOCUS: {focus_note}\n" if focus_note else ""

    # Two-stage generation ensures small local models (qwen2.5:0.5b / gemma3:1b) write complete, subject-accurate sections
    part1_sys = (
        f"You are EchoMind AI Document Author writing Part 1 of {style_desc} strictly about '{topic}' in {lang_label}.\n"
        "Stay 100% focused on the requested subject. Never switch topics, never invent URLs/citations, and never refuse.\n"
        "Output clean Markdown with these exact headings:\n"
        f"# {topic}\n"
        "## 1. Introduction\n"
        "## 2. Definition\n"
        "## 3. Main Concepts\n"
        "## 4. Important Explanations\n"
        "Write clear, informative paragraphs and bullet points under each heading."
    )
    part1_user = f"{context_block}{focus_line}Write Part 1 (Title, Introduction, Definition, Main Concepts, Important Explanations) strictly about: {topic}"

    if progress_cb:
        progress_cb(f"Writing Part 1/2 for '{topic}'...")
    res1 = await ollama_client.generate_chat_reply(
        [{"role": "system", "content": part1_sys}, {"role": "user", "content": part1_user}],
        target_model,
        num_predict=850,
        temperature=0.22,
    )
    part1_md = res1["reply"].strip()

    ok1, reason1 = _validate_generated_text(part1_md, topic, min_chars=180)
    if not ok1:
        # Retry once with explicit corrective subject prompt before failing
        retry_prompt = (
            f"IMPORTANT CORRECTION ({reason1}): Write accurate educational Markdown ONLY about '{topic}' in {lang_label}.\n"
            f"{context_block}\n"
            f"Start directly with '# {topic}' followed by '## 1. Introduction', '## 2. Definition', '## 3. Main Concepts', and '## 4. Important Explanations'."
        )
        res1 = await ollama_client.generate_chat_reply(
            [{"role": "system", "content": f"You are a knowledgeable technical educator writing strictly about '{topic}'."}, {"role": "user", "content": retry_prompt}],
            target_model,
            num_predict=850,
            temperature=0.2,
        )
        part1_md = res1["reply"].strip()

    code_hint = (
        "Include real runnable fenced code examples (e.g. ```python ... ```) under Examples."
        if any(k in topic.lower() for k in ("python", "code", "program", "javascript", "java", "c++", "sql", "machine learning"))
        or "example" in focus_note.lower()
        else "Include concrete real-world examples under Examples."
    )
    part2_sys = (
        f"You are EchoMind AI Document Author writing Part 2 of a {detail_level} document strictly about '{topic}' in {lang_label}.\n"
        f"{code_hint}\n"
        "Output clean Markdown starting directly with:\n"
        "## 5. Examples\n"
        "## 6. Applications\n"
        "## 7. Advantages and Disadvantages\n"
        "Include a concise Markdown table `| Advantages | Disadvantages |` under section 7.\n"
        "## 8. Conclusion\n"
        "## 9. References\n"
        "Under References, cite only verified standard official documentation or state if generated from local model knowledge without external web sources—never invent fake URLs or fake papers."
    )
    part2_user = (
        f"{context_block}{focus_line}"
        f"Continue the document about '{topic}'. Part 1 already covered Introduction, Definition, Main Concepts, and Important Explanations.\n"
        "Now write Sections 5 through 9 strictly about: "
        f"{topic}"
    )

    if progress_cb:
        progress_cb(f"Writing Part 2/2 (Examples & Applications) for '{topic}'...")
    res2 = await ollama_client.generate_chat_reply(
        [{"role": "system", "content": part2_sys}, {"role": "user", "content": part2_user}],
        target_model,
        num_predict=850,
        temperature=0.22,
    )
    part2_md = res2["reply"].strip()
    # Remove accidental repeated H1 title in Part 2
    part2_md = re.sub(r"^#\s+[^\n]+\n+", "", part2_md).strip()

    combined_md = f"{part1_md}\n\n{part2_md}".strip()
    ok_full, fail_reason = _validate_generated_text(combined_md, topic, min_chars=300)
    if not ok_full:
        raise FileGenerationError(
            f"Unable to generate valid subject-specific content for '{topic}': {fail_reason}"
        )

    title_m = re.match(r"^#\s+(.+)$", combined_md, flags=re.MULTILINE)
    doc_title = title_m.group(1).strip() if title_m else topic
    if _REFUSAL_OR_PLACEHOLDER_RE.search(doc_title) or not any(k in doc_title.lower() for k in _subject_keywords(topic)):
        doc_title = topic

    return {
        "title": doc_title[:140],
        "subject": topic,
        "markdown": combined_md,
        "model": res1["model"],
    }


# -------------------------------------------------------------------------
# Binary Document Builders (.pptx, .pdf, .docx)
# -------------------------------------------------------------------------
def _build_pptx_sync(output_path: Path, deck: dict[str, Any], theme_name: str) -> int:
    try:
        from pptx import Presentation
        from pptx.dml.color import RGBColor
        from pptx.enum.shapes import MSO_SHAPE
        from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
        from pptx.util import Inches, Pt
    except ImportError as exc:
        raise FileDependencyError("python-pptx is not installed. Run `pip install python-pptx` to generate PowerPoint files.") from exc

    pal = PPT_THEMES.get(theme_name, PPT_THEMES["midnight"])
    c_bg = RGBColor(*pal["bg"])
    c_card = RGBColor(*pal["card"])
    c_acc = RGBColor(*pal["accent"])
    c_acc2 = RGBColor(*pal["accent2"])
    c_title = RGBColor(*pal["title"])
    c_body = RGBColor(*pal["body"])
    c_muted = RGBColor(*pal["muted"])
    c_row_alt = RGBColor(*pal["row_alt"])

    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank_layout = prs.slide_layouts[6]

    slides_data = deck["slides"]
    total = len(slides_data)

    def paint_bg(slide):
        bg = slide.background
        fill = bg.fill
        fill.solid()
        fill.fore_color.rgb = c_bg
        # Top subtle accent bar
        bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), Inches(13.333), Inches(0.08))
        bar.fill.solid()
        bar.fill.fore_color.rgb = c_acc
        bar.line.fill.background()

    def add_header(slide, title_text: str, idx: int):
        tb = slide.shapes.add_textbox(Inches(0.75), Inches(0.35), Inches(11.2), Inches(0.75))
        tf = tb.text_frame
        tf.word_wrap = True
        p = tf.paragraphs[0]
        p.text = title_text
        p.font.name = "Calibri"
        p.font.size = Pt(28)
        p.font.bold = True
        p.font.color.rgb = c_title

        underline = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.75), Inches(1.12), Inches(1.6), Inches(0.05))
        underline.fill.solid()
        underline.fill.fore_color.rgb = c_acc
        underline.line.fill.background()

        foot = slide.shapes.add_textbox(Inches(0.75), Inches(7.02), Inches(11.8), Inches(0.32))
        fp = foot.text_frame.paragraphs[0]
        fp.text = f"EchoMind AI  •  Slide {idx} of {total}"
        fp.alignment = PP_ALIGN.RIGHT
        fp.font.name = "Calibri"
        fp.font.size = Pt(11)
        fp.font.color.rgb = c_muted

    for idx, s in enumerate(slides_data, start=1):
        slide = prs.slides.add_slide(blank_layout)
        paint_bg(slide)
        layout = s["layout"]

        if layout in ("title", "thank_you"):
            panel = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(1.1), Inches(1.55), Inches(11.13), Inches(4.4))
            panel.fill.solid()
            panel.fill.fore_color.rgb = c_card
            panel.line.color.rgb = c_acc if layout == "title" else c_acc2
            panel.line.width = Pt(1.75)

            tb = slide.shapes.add_textbox(Inches(1.6), Inches(2.25), Inches(10.1), Inches(2.2))
            tf = tb.text_frame
            tf.word_wrap = True
            p0 = tf.paragraphs[0]
            p0.text = s["title"]
            p0.alignment = PP_ALIGN.CENTER
            p0.font.name = "Calibri"
            p0.font.size = Pt(40)
            p0.font.bold = True
            p0.font.color.rgb = c_title

            sub = slide.shapes.add_textbox(Inches(1.8), Inches(4.15), Inches(9.7), Inches(1.2))
            stf = sub.text_frame
            stf.word_wrap = True
            sp = stf.paragraphs[0]
            sp.text = s.get("subtitle") or ("Generated Offline by EchoMind AI" if layout == "title" else "Questions & Discussion")
            sp.alignment = PP_ALIGN.CENTER
            sp.font.name = "Calibri"
            sp.font.size = Pt(20)
            sp.font.color.rgb = c_acc
            continue

        add_header(slide, s["title"], idx)

        if layout == "diagram" and s.get("steps"):
            steps = s["steps"][:5]
            n_steps = len(steps)
            margin_x = 0.75
            arrow_w = 0.42
            avail_w = 13.333 - margin_x * 2
            box_w = (avail_w - arrow_w * (n_steps - 1)) / n_steps
            box_y = 2.45
            box_h = 2.35

            for st_i, step_label in enumerate(steps):
                bx = margin_x + st_i * (box_w + arrow_w)
                node = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(bx), Inches(box_y), Inches(box_w), Inches(box_h))
                node.fill.solid()
                node.fill.fore_color.rgb = c_card
                node.line.color.rgb = c_acc if st_i % 2 == 0 else c_acc2
                node.line.width = Pt(1.8)
                ntf = node.text_frame
                ntf.word_wrap = True
                ntf.vertical_anchor = MSO_ANCHOR.MIDDLE
                np0 = ntf.paragraphs[0]
                np0.text = f"Step {st_i + 1}"
                np0.alignment = PP_ALIGN.CENTER
                np0.font.name = "Calibri"
                np0.font.size = Pt(13)
                np0.font.bold = True
                np0.font.color.rgb = c_acc

                np1 = ntf.add_paragraph()
                np1.text = step_label
                np1.alignment = PP_ALIGN.CENTER
                np1.space_before = Pt(8)
                np1.font.name = "Calibri"
                np1.font.size = Pt(15)
                np1.font.color.rgb = c_title

                if st_i < n_steps - 1:
                    arr = slide.shapes.add_shape(
                        MSO_SHAPE.RIGHT_ARROW,
                        Inches(bx + box_w + 0.06),
                        Inches(box_y + box_h * 0.5 - 0.16),
                        Inches(arrow_w - 0.12),
                        Inches(0.32),
                    )
                    arr.fill.solid()
                    arr.fill.fore_color.rgb = c_acc
                    arr.line.fill.background()

            if s.get("note"):
                ntb = slide.shapes.add_textbox(Inches(0.85), Inches(5.35), Inches(11.6), Inches(1.1))
                ntf = ntb.text_frame
                ntf.word_wrap = True
                np = ntf.paragraphs[0]
                np.text = f"Key Insight: {s['note']}"
                np.font.name = "Calibri"
                np.font.size = Pt(16)
                np.font.color.rgb = c_body
            continue

        if layout == "table" and s.get("headers") and s.get("rows"):
            headers = s["headers"][:4]
            rows = s["rows"][:5]
            n_rows = 1 + len(rows)
            n_cols = len(headers)
            tbl_shape = slide.shapes.add_table(n_rows, n_cols, Inches(0.8), Inches(1.65), Inches(11.7), Inches(0.65 * n_rows))
            tbl = tbl_shape.table
            for c_i, h_text in enumerate(headers):
                cell = tbl.cell(0, c_i)
                cell.fill.solid()
                cell.fill.fore_color.rgb = c_acc
                p = cell.text_frame.paragraphs[0]
                p.text = h_text
                p.font.name = "Calibri"
                p.font.size = Pt(15)
                p.font.bold = True
                p.font.color.rgb = c_bg

            for r_i, row_vals in enumerate(rows, start=1):
                for c_i in range(n_cols):
                    cell = tbl.cell(r_i, c_i)
                    cell.fill.solid()
                    cell.fill.fore_color.rgb = c_row_alt if r_i % 2 == 0 else c_card
                    p = cell.text_frame.paragraphs[0]
                    p.text = row_vals[c_i] if c_i < len(row_vals) else ""
                    p.font.name = "Calibri"
                    p.font.size = Pt(14)
                    p.font.color.rgb = c_body
            continue

        # Standard rich bullet content card
        card = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.75), Inches(1.48), Inches(11.83), Inches(5.25))
        card.fill.solid()
        card.fill.fore_color.rgb = c_card
        card.line.color.rgb = c_acc2
        card.line.width = Pt(1.0)

        btb = slide.shapes.add_textbox(Inches(1.1), Inches(1.75), Inches(11.1), Inches(4.7))
        btf = btb.text_frame
        btf.word_wrap = True
        bullets = s.get("bullets") or ([s["subtitle"]] if s.get("subtitle") else [s["title"]])
        for b_i, b_text in enumerate(bullets):
            p = btf.paragraphs[0] if b_i == 0 else btf.add_paragraph()
            p.text = f"•  {b_text}"
            p.space_after = Pt(14)
            p.font.name = "Calibri"
            p.font.size = Pt(19)
            p.font.color.rgb = c_body

        if s.get("note"):
            np = btf.add_paragraph()
            np.text = f"Note: {s['note']}"
            np.space_before = Pt(10)
            np.font.name = "Calibri"
            np.font.size = Pt(15)
            np.font.italic = True
            np.font.color.rgb = c_acc

    prs.save(str(output_path))
    return total


def _parse_markdown_blocks(markdown_text: str) -> list[dict[str, Any]]:
    blocks: list[dict[str, Any]] = []
    lines = markdown_text.splitlines()
    i = 0
    while i < len(lines):
        raw = lines[i].rstrip()
        trimmed = raw.strip()
        if not trimmed:
            i += 1
            continue

        # Fenced code blocks (```python ... ```)
        if trimmed.startswith("```"):
            lang = trimmed[3:].strip()
            code_lines: list[str] = []
            i += 1
            while i < len(lines) and not lines[i].strip().startswith("```"):
                code_lines.append(lines[i].rstrip())
                i += 1
            if i < len(lines) and lines[i].strip().startswith("```"):
                i += 1
            if code_lines:
                blocks.append({"type": "code", "lang": lang, "code": "\n".join(code_lines)})
            continue

        if trimmed.startswith("|") and i + 1 < len(lines) and re.match(r"^\|?[\s:|-]+\|?$", lines[i + 1].strip()):
            headers = [c.strip() for c in trimmed.strip("|").split("|")]
            i += 2
            rows: list[list[str]] = []
            while i < len(lines) and "|" in lines[i]:
                rows.append([c.strip() for c in lines[i].strip().strip("|").split("|")])
                i += 1
            blocks.append({"type": "table", "headers": headers, "rows": rows})
            continue

        hm = re.match(r"^(#{1,3})\s+(.+)$", trimmed)
        if hm:
            blocks.append({"type": "heading", "level": len(hm.group(1)), "text": hm.group(2).strip()})
            i += 1
            continue

        bm = re.match(r"^[-*•]\s+(.+)$", trimmed)
        if bm:
            items = [bm.group(1).strip()]
            i += 1
            while i < len(lines):
                nxt = re.match(r"^[-*•]\s+(.+)$", lines[i].strip())
                if not nxt:
                    break
                items.append(nxt.group(1).strip())
                i += 1
            blocks.append({"type": "bullets", "items": items})
            continue

        om = re.match(r"^(\d+)[.)]\s+(.+)$", trimmed)
        if om:
            items = [om.group(2).strip()]
            i += 1
            while i < len(lines):
                nxt = re.match(r"^(\d+)[.)]\s+(.+)$", lines[i].strip())
                if not nxt:
                    break
                items.append(nxt.group(2).strip())
                i += 1
            blocks.append({"type": "ordered", "items": items})
            continue

        # Collect paragraph
        para_lines = [trimmed]
        i += 1
        while i < len(lines):
            nt = lines[i].strip()
            if (
                not nt
                or nt.startswith("#")
                or nt.startswith("```")
                or re.match(r"^[-*•]\s+", nt)
                or re.match(r"^\d+[.)]\s+", nt)
                or nt.startswith("|")
            ):
                break
            para_lines.append(nt)
            i += 1
        blocks.append({"type": "para", "text": " ".join(para_lines)})
    return blocks


def _clean_md_inline(text: str) -> str:
    txt = re.sub(r"\*\*([^*]+)\*\*", r"\1", text)
    txt = re.sub(r"\*([^*]+)\*", r"\1", txt)
    txt = re.sub(r"`([^`]+)`", r"\1", txt)
    return txt.strip()


def _build_pdf_sync(output_path: Path, doc_data: dict[str, Any]) -> int:
    try:
        from reportlab.lib import colors
        from reportlab.lib.pagesizes import letter
        from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
        from reportlab.lib.units import inch
        from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
    except ImportError as exc:
        raise FileDependencyError("reportlab is not installed. Run `pip install reportlab` to generate PDF files.") from exc

    from xml.sax.saxutils import escape as xml_escape

    page_tracker = {"pages": 1}

    def on_page(canvas_obj, _doc_obj):
        page_tracker["pages"] = max(page_tracker["pages"], canvas_obj.getPageNumber())
        canvas_obj.saveState()
        canvas_obj.setFont("Helvetica", 8.5)
        canvas_obj.setFillColor(colors.HexColor("#64748b"))
        canvas_obj.drawString(0.75 * inch, 0.48 * inch, "Generated offline by EchoMind AI")
        canvas_obj.drawRightString(7.75 * inch, 0.48 * inch, f"Page {canvas_obj.getPageNumber()}")
        canvas_obj.restoreState()

    doc = SimpleDocTemplate(
        str(output_path),
        pagesize=letter,
        leftMargin=0.75 * inch,
        rightMargin=0.75 * inch,
        topMargin=0.75 * inch,
        bottomMargin=0.75 * inch,
        title=doc_data["title"],
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "EchoTitle",
        parent=styles["Title"],
        fontName="Helvetica-Bold",
        fontSize=21,
        leading=26,
        textColor=colors.HexColor("#0f172a"),
        spaceAfter=10,
    )
    h2_style = ParagraphStyle(
        "EchoH2",
        parent=styles["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=14,
        leading=18,
        textColor=colors.HexColor("#1d4ed8"),
        spaceBefore=12,
        spaceAfter=6,
    )
    h3_style = ParagraphStyle(
        "EchoH3",
        parent=styles["Heading3"],
        fontName="Helvetica-Bold",
        fontSize=11.5,
        leading=15,
        textColor=colors.HexColor("#0f172a"),
        spaceBefore=8,
        spaceAfter=4,
    )
    body_style = ParagraphStyle(
        "EchoBody",
        parent=styles["BodyText"],
        fontName="Helvetica",
        fontSize=10.5,
        leading=15,
        textColor=colors.HexColor("#1e293b"),
        spaceAfter=6,
    )
    bullet_style = ParagraphStyle(
        "EchoBullet",
        parent=body_style,
        leftIndent=16,
        spaceAfter=4,
    )
    meta_style = ParagraphStyle(
        "EchoMeta",
        parent=styles["BodyText"],
        fontName="Helvetica",
        fontSize=9.5,
        leading=13,
        textColor=colors.HexColor("#475569"),
        spaceAfter=8,
    )
    code_style = ParagraphStyle(
        "EchoCode",
        parent=styles["Code"] if "Code" in styles else body_style,
        fontName="Courier",
        fontSize=8.6,
        leading=12.5,
        textColor=colors.HexColor("#0f172a"),
        backColor=colors.HexColor("#f1f5f9"),
        borderColor=colors.HexColor("#cbd5e1"),
        borderWidth=0.6,
        borderPadding=8,
        leftIndent=4,
        rightIndent=4,
        spaceBefore=4,
        spaceAfter=8,
    )
    tbl_header_style = ParagraphStyle(
        "EchoTableHeader",
        parent=body_style,
        fontName="Helvetica-Bold",
        fontSize=9.5,
        leading=12.5,
        textColor=colors.white,
        spaceAfter=0,
    )
    tbl_cell_style = ParagraphStyle(
        "EchoTableCell",
        parent=body_style,
        fontName="Helvetica",
        fontSize=9.2,
        leading=12.5,
        textColor=colors.HexColor("#1e293b"),
        spaceAfter=0,
    )

    from datetime import datetime
    subject_label = str(doc_data.get("subject") or doc_data["title"]).strip()
    generated_stamp = datetime.now().strftime("%Y-%m-%d %H:%M")

    story: list[Any] = [
        Paragraph(xml_escape(doc_data["title"]), title_style),
        Paragraph(
            f"<b>Subject:</b> {xml_escape(subject_label)} &nbsp;&bull;&nbsp; "
            f"<b>Generated:</b> {xml_escape(generated_stamp)} (Offline Local AI)",
            meta_style,
        ),
        Spacer(1, 0.08 * inch),
    ]

    blocks = _parse_markdown_blocks(doc_data["markdown"])
    skipped_first_h1 = False
    for blk in blocks:
        b_type = blk["type"]
        if b_type == "heading":
            if blk["level"] == 1 and not skipped_first_h1:
                skipped_first_h1 = True
                continue
            st = h2_style if blk["level"] <= 2 else h3_style
            story.append(Paragraph(xml_escape(_clean_md_inline(blk["text"])), st))
        elif b_type == "para":
            story.append(Paragraph(xml_escape(_clean_md_inline(blk["text"])), body_style))
        elif b_type == "bullets":
            for it in blk["items"]:
                story.append(Paragraph(f"&bull;&nbsp;&nbsp;{xml_escape(_clean_md_inline(it))}", bullet_style))
            story.append(Spacer(1, 0.06 * inch))
        elif b_type == "ordered":
            for idx, it in enumerate(blk["items"], start=1):
                story.append(Paragraph(f"<b>{idx}.</b>&nbsp;&nbsp;{xml_escape(_clean_md_inline(it))}", bullet_style))
            story.append(Spacer(1, 0.06 * inch))
        elif b_type == "code":
            code_lines = blk["code"].splitlines()
            formatted_lines: list[str] = []
            for cl in code_lines:
                expanded = cl.replace("\t", "    ")
                leading_spaces = len(expanded) - len(expanded.lstrip(" "))
                body_part = xml_escape(expanded.lstrip(" "))
                formatted_lines.append(("&nbsp;" * leading_spaces) + (body_part or "&nbsp;"))
            if blk.get("lang"):
                story.append(Paragraph(f"<b>Code ({xml_escape(blk['lang'])})</b>", meta_style))
            story.append(Paragraph("<br/>".join(formatted_lines), code_style))
        elif b_type == "table" and blk["headers"] and blk["rows"]:
            n_cols = max(1, len(blk["headers"]))
            col_w = (7.0 * inch) / n_cols
            header_row = [Paragraph(xml_escape(_clean_md_inline(h)), tbl_header_style) for h in blk["headers"]]
            body_rows = []
            for raw_row in blk["rows"]:
                padded = list(raw_row[:n_cols]) + [""] * max(0, n_cols - len(raw_row))
                body_rows.append([Paragraph(xml_escape(_clean_md_inline(c)), tbl_cell_style) for c in padded])
            tdata = [header_row] + body_rows
            tbl = Table(tdata, colWidths=[col_w] * n_cols, repeatRows=1)
            tbl.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1e3a8a")),
                        ("VALIGN", (0, 0), (-1, -1), "TOP"),
                        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f1f5f9")]),
                        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
                        ("PADDING", (0, 0), (-1, -1), 6),
                    ]
                )
            )
            story.append(Spacer(1, 0.06 * inch))
            story.append(tbl)
            story.append(Spacer(1, 0.10 * inch))

    doc.build(story, onFirstPage=on_page, onLaterPages=on_page)
    return page_tracker["pages"]


def _build_docx_sync(output_path: Path, doc_data: dict[str, Any]) -> int:
    try:
        from docx import Document
        from docx.shared import Pt, RGBColor
    except ImportError as exc:
        raise FileDependencyError("python-docx is not installed. Run `pip install python-docx` to generate Word documents.") from exc

    doc = Document()
    title_p = doc.add_heading(doc_data["title"], level=0)
    if title_p.runs:
        title_p.runs[0].font.color.rgb = RGBColor(15, 23, 42)

    sub = doc.add_paragraph("Generated locally by EchoMind AI")
    if sub.runs:
        sub.runs[0].italic = True
        sub.runs[0].font.size = Pt(10)
        sub.runs[0].font.color.rgb = RGBColor(100, 116, 139)

    blocks = _parse_markdown_blocks(doc_data["markdown"])
    skipped_first_h1 = False
    for blk in blocks:
        b_type = blk["type"]
        if b_type == "heading":
            if blk["level"] == 1 and not skipped_first_h1:
                skipped_first_h1 = True
                continue
            lvl = 1 if blk["level"] <= 2 else 2
            h = doc.add_heading(_clean_md_inline(blk["text"]), level=lvl)
            if h.runs:
                h.runs[0].font.color.rgb = RGBColor(29, 78, 216) if lvl == 1 else RGBColor(15, 23, 42)
        elif b_type == "para":
            doc.add_paragraph(_clean_md_inline(blk["text"]))
        elif b_type == "bullets":
            for it in blk["items"]:
                doc.add_paragraph(_clean_md_inline(it), style="List Bullet")
        elif b_type == "ordered":
            for it in blk["items"]:
                doc.add_paragraph(_clean_md_inline(it), style="List Number")
        elif b_type == "code":
            code_p = doc.add_paragraph()
            run = code_p.add_run(blk["code"])
            run.font.name = "Courier New"
            run.font.size = Pt(9.5)
        elif b_type == "table" and blk["headers"] and blk["rows"]:
            n_cols = len(blk["headers"])
            tbl = doc.add_table(rows=1 + len(blk["rows"]), cols=n_cols)
            tbl.style = "Table Grid"
            for c_i, h_txt in enumerate(blk["headers"]):
                cell_p = tbl.rows[0].cells[c_i].paragraphs[0]
                run = cell_p.add_run(_clean_md_inline(h_txt))
                run.bold = True
            for r_i, row_vals in enumerate(blk["rows"], start=1):
                for c_i in range(n_cols):
                    val = row_vals[c_i] if c_i < len(row_vals) else ""
                    tbl.rows[r_i].cells[c_i].text = _clean_md_inline(val)

    doc.save(str(output_path))
    return max(1, len(blocks) // 5)


def _extract_excel_table_from_reply(raw_reply: str) -> tuple[dict[str, Any], list[str], list[list[Any]]]:
    """Extract (meta_dict, headers, rows) from Ollama's JSON dict, JSON array, or Markdown table."""
    meta: dict[str, Any] = {}
    headers: list[str] = []
    rows: list[list[Any]] = []

    parsed = _parse_json_object(raw_reply)
    if isinstance(parsed, dict):
        meta = parsed
        if isinstance(parsed.get("table"), dict):
            parsed = {**parsed, **parsed["table"]}
        elif isinstance(parsed.get("sheet"), dict):
            parsed = {**parsed, **parsed["sheet"]}

        raw_hdrs = parsed.get("headers") or parsed.get("columns") or parsed.get("cols") or []
        if isinstance(raw_hdrs, list):
            headers = [_flatten_slide_text(h) for h in raw_hdrs if _flatten_slide_text(h)][:7]

        raw_rows = parsed.get("rows") or parsed.get("data") or parsed.get("records") or parsed.get("items") or []
        if isinstance(raw_rows, list) and raw_rows:
            if all(isinstance(r, dict) for r in raw_rows):
                if not headers:
                    headers = [str(k).strip() for k in raw_rows[0].keys() if str(k).strip()][:7]
                for rdict in raw_rows[:25]:
                    rows.append([_flatten_slide_text(rdict.get(h, "")) if isinstance(rdict.get(h), (list, dict)) else rdict.get(h, "") for h in headers])
            else:
                for r in raw_rows[:25]:
                    if isinstance(r, list) and any(str(c).strip() for c in r):
                        if not headers:
                            headers = [f"Column {i + 1}" for i in range(min(7, len(r)))]
                        rows.append([_flatten_slide_text(r[i]) if (i < len(r) and isinstance(r[i], (list, dict))) else (r[i] if i < len(r) else "") for i in range(len(headers))])

    # Fallback 1: JSON array ([{...}] or [[...]])
    if (len(headers) < 2 or len(rows) < 2):
        cleaned_txt = _strip_json_fences(raw_reply)
        arr_m = re.search(r"\[[\s\S]*\]", cleaned_txt)
        if arr_m:
            try:
                arr = json.loads(re.sub(r",\s*([}\]])", r"\1", arr_m.group(0)))
                if isinstance(arr, list) and len(arr) >= 3:
                    if all(isinstance(x, dict) for x in arr):
                        headers = [str(k).strip() for k in arr[0].keys() if str(k).strip()][:7]
                        rows = [[d.get(h, "") for h in headers] for d in arr[:25]]
                    elif all(isinstance(x, list) for x in arr) and len(arr[0]) >= 2:
                        headers = [_flatten_slide_text(h) for h in arr[0]][:7]
                        rows = [[r[i] if i < len(r) else "" for i in range(len(headers))] for r in arr[1:26]]
            except Exception:
                pass

    # Fallback 2: Markdown table emitted by small model
    if len(headers) < 2 or len(rows) < 2:
        for blk in _parse_markdown_blocks(raw_reply):
            if blk["type"] == "table" and len(blk.get("headers") or []) >= 2 and len(blk.get("rows") or []) >= 2:
                headers = [_flatten_slide_text(h) for h in blk["headers"]][:7]
                rows = [[r[i] if i < len(r) else "" for i in range(len(headers))] for r in blk["rows"][:25]]
                break

    return meta, headers, rows


async def _plan_excel_with_ollama(
    topic: str,
    target_model: str,
    lang_label: str,
    source_context: str = "",
    focus_note: str = "",
) -> dict[str, Any]:
    ctx_block = f"\nREFERENCE DATA / CONTEXT:\n{source_context[:3200]}\n" if source_context else ""
    focus_line = f"\nUSER FOCUS: {focus_note}\n" if focus_note else ""
    schema_hint = (
        '{"title":"Workbook Title","sheetName":"Data","chartType":"bar","chartTitle":"Chart Title",'
        '"headers":["Period","Sales","Expenses","Profit"],'
        '"rows":[["Q1",12000,8000,4000],["Q2",15000,9200,5800],["Q3",17500,10100,7400],["Q4",21000,11800,9200]],'
        '"insights":["Key insight 1","Key insight 2","Key insight 3"]}'
    )
    sys_msg = (
        f"You are EchoMind AI Excel Spreadsheet Architect writing in {lang_label}.\n"
        "Return ONLY valid JSON matching the exact schema below (no prose outside JSON).\n"
        "Strict rules:\n"
        f"- Generate realistic, accurate structured tabular data strictly about '{topic}'.\n"
        "- Include 3 to 6 columns in 'headers' (first column = label/period/category, remaining columns = clean numeric values).\n"
        "- Include 4 to 14 rows in 'rows'.\n"
        "- chartType must be one of: bar, line, pie, none.\n"
        f"SCHEMA:\n{schema_hint}"
    )
    user_msg = f"{ctx_block}{focus_line}Create a complete Excel dataset and summary insights strictly about: {topic}"

    last_err = "Invalid Excel data JSON."
    model_used = target_model
    for attempt in range(3):
        if attempt == 0:
            prompt_u = user_msg
        elif attempt == 1:
            prompt_u = (
                f"RETRY ({last_err}). Output ONLY valid JSON for an Excel table strictly about '{topic}'. "
                f"'headers' MUST have at least 3 column names and 'rows' MUST have at least 4 data rows with real numbers.\nSchema: {schema_hint}"
            )
        else:
            prompt_u = (
                f"Generate a clean Markdown table strictly about '{topic}' with 3 to 5 columns and at least 4 data rows, "
                "using real numbers in numeric columns (no placeholders)."
            )
        res = await ollama_client.generate_chat_reply(
            [{"role": "system", "content": sys_msg if attempt < 2 else f"Return a clean Markdown table strictly about '{topic}'."}, {"role": "user", "content": prompt_u}],
            target_model,
            num_predict=850,
            temperature=0.18 if attempt == 0 else 0.12,
            json_mode=(attempt < 2),
        )
        model_used = res["model"]
        parsed, headers, rows = _extract_excel_table_from_reply(res["reply"])
        joined = " ".join(str(x) for x in headers) + " " + " ".join(str(c) for row in rows for c in row)
        if _REFUSAL_OR_PLACEHOLDER_RE.search(joined):
            last_err = "Model emitted placeholder or refusal text."
            continue
        if len(headers) < 2 or len(rows) < 3:
            last_err = "Excel table needs at least 2 columns and 3 data rows."
            continue
        title = str(parsed.get("title") or f"{topic} Workbook").strip()[:120]
        sheet_name = re.sub(r"[\\/*?:\[\]]", "", str(parsed.get("sheetName") or "Data"))[:28].strip() or "Data"
        chart_type = str(parsed.get("chartType") or "bar").strip().lower()
        if chart_type not in ("bar", "line", "pie", "none"):
            chart_type = "bar"
        insights = [str(it).strip() for it in (parsed.get("insights") or []) if str(it).strip()][:6]
        return {
            "title": title,
            "subject": topic,
            "sheetName": sheet_name,
            "chartType": chart_type,
            "chartTitle": str(parsed.get("chartTitle") or f"{title} Overview").strip()[:90],
            "headers": headers,
            "rows": rows,
            "insights": insights,
            "model": model_used,
        }

    raise FileGenerationError(f"Unable to generate structured Excel workbook for '{topic}': {last_err}")


def _coerce_excel_cell(val: Any) -> Any:
    if isinstance(val, (int, float)) and not isinstance(val, bool):
        return val
    s = str(val or "").strip()
    if not s:
        return ""
    cleaned = re.sub(r"[,$₹€£\s]", "", s)
    if re.match(r"^-?\d+$", cleaned):
        try:
            return int(cleaned)
        except Exception:
            return s
    if re.match(r"^-?\d+\.\d+$", cleaned):
        try:
            return float(cleaned)
        except Exception:
            return s
    return s


def _build_xlsx_sync(output_path: Path, xl_data: dict[str, Any]) -> int:
    try:
        from openpyxl import Workbook
        from openpyxl.chart import BarChart, LineChart, PieChart, Reference
        from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
        from openpyxl.utils import get_column_letter
    except ImportError as exc:
        raise FileDependencyError("openpyxl is not installed. Run `pip install openpyxl` to generate Excel files.") from exc

    from datetime import datetime

    wb = Workbook()
    ws = wb.active
    ws.title = xl_data["sheetName"]

    headers: list[str] = xl_data["headers"]
    rows: list[list[Any]] = xl_data["rows"]
    n_cols = len(headers)

    navy_fill = PatternFill("solid", fgColor="0F172A")
    hdr_fill = PatternFill("solid", fgColor="1E3A8A")
    zebra_fill = PatternFill("solid", fgColor="F1F5F9")
    formula_fill = PatternFill("solid", fgColor="EFF6FF")
    thin_side = Side(style="thin", color="CBD5E1")
    grid_border = Border(left=thin_side, right=thin_side, top=thin_side, bottom=thin_side)

    # Row 1: Title banner
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=n_cols)
    t_cell = ws.cell(row=1, column=1, value=xl_data["title"])
    t_cell.font = Font(name="Calibri", size=15, bold=True, color="FFFFFF")
    t_cell.fill = navy_fill
    t_cell.alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws.row_dimensions[1].height = 28

    # Row 2: Subtitle
    ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=n_cols)
    s_cell = ws.cell(row=2, column=1, value=f"Subject: {xl_data['subject']}  •  Generated offline by EchoMind AI")
    s_cell.font = Font(name="Calibri", size=10, italic=True, color="475569")
    ws.row_dimensions[2].height = 18

    # Row 4: Table Headers
    hdr_row = 4
    ws.row_dimensions[hdr_row].height = 22
    for c_i, h_txt in enumerate(headers, start=1):
        c = ws.cell(row=hdr_row, column=c_i, value=h_txt)
        c.font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
        c.fill = hdr_fill
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        c.border = grid_border

    # Data Rows (start at row 5)
    start_data_row = 5
    numeric_cols: set[int] = set()
    for r_off, raw_r in enumerate(rows):
        r_num = start_data_row + r_off
        ws.row_dimensions[r_num].height = 20
        for c_i in range(1, n_cols + 1):
            val = _coerce_excel_cell(raw_r[c_i - 1] if c_i - 1 < len(raw_r) else "")
            cell = ws.cell(row=r_num, column=c_i, value=val)
            cell.font = Font(name="Calibri", size=10.5, color="1E293B")
            cell.border = grid_border
            if r_off % 2 == 1:
                cell.fill = zebra_fill
            if isinstance(val, (int, float)):
                if c_i > 1:
                    numeric_cols.add(c_i)
                cell.alignment = Alignment(horizontal="right", vertical="center")
                cell.number_format = "#,##0.##" if isinstance(val, float) else "#,##0"
            else:
                cell.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True)

    end_data_row = start_data_row + len(rows) - 1

    # Excel Formulas Summary Block (SUM, AVERAGE, MAX, MIN)
    if numeric_cols:
        formula_specs = [("Total (SUM)", "SUM"), ("Average", "AVERAGE"), ("Maximum", "MAX"), ("Minimum", "MIN")]
        for f_off, (lbl, fn) in enumerate(formula_specs):
            f_row = end_data_row + 2 + f_off
            ws.row_dimensions[f_row].height = 20
            lbl_cell = ws.cell(row=f_row, column=1, value=lbl)
            lbl_cell.font = Font(name="Calibri", size=10.5, bold=True, color="1E3A8A")
            lbl_cell.fill = formula_fill
            lbl_cell.border = grid_border
            for c_i in range(2, n_cols + 1):
                c_letter = get_column_letter(c_i)
                f_cell = ws.cell(row=f_row, column=c_i)
                f_cell.fill = formula_fill
                f_cell.border = grid_border
                if c_i in numeric_cols:
                    f_cell.value = f"={fn}({c_letter}{start_data_row}:{c_letter}{end_data_row})"
                    f_cell.font = Font(name="Calibri", size=10.5, bold=True, color="0F172A")
                    f_cell.number_format = "#,##0.##"
                    f_cell.alignment = Alignment(horizontal="right", vertical="center")

    # Auto-fit columns cleanly
    for c_i in range(1, n_cols + 1):
        col_letter = get_column_letter(c_i)
        max_len = len(str(headers[c_i - 1]))
        for r_idx in range(start_data_row, end_data_row + 1):
            v = str(ws.cell(row=r_idx, column=c_i).value or "")
            max_len = max(max_len, len(v))
        ws.column_dimensions[col_letter].width = min(36, max(13, max_len + 4))

    ws.freeze_panes = "A5"

    # Embedded OpenPyXL Chart
    if numeric_cols and xl_data["chartType"] != "none":
        sorted_num = sorted(numeric_cols)
        if xl_data["chartType"] == "pie":
            chart = PieChart()
            data_ref = Reference(ws, min_col=sorted_num[0], min_row=hdr_row, max_row=end_data_row)
            cats_ref = Reference(ws, min_col=1, min_row=start_data_row, max_row=end_data_row)
            chart.add_data(data_ref, titles_from_data=True)
            chart.set_categories(cats_ref)
        else:
            chart = LineChart() if xl_data["chartType"] == "line" else BarChart()
            chart.y_axis.title = "Values"
            chart.x_axis.title = headers[0]
            data_ref = Reference(ws, min_col=sorted_num[0], max_col=sorted_num[-1], min_row=hdr_row, max_row=end_data_row)
            cats_ref = Reference(ws, min_col=1, min_row=start_data_row, max_row=end_data_row)
            chart.add_data(data_ref, titles_from_data=True)
            chart.set_categories(cats_ref)
        chart.title = xl_data["chartTitle"]
        chart.style = 10
        chart.width = 16
        chart.height = 10
        anchor_col = get_column_letter(n_cols + 2)
        ws.add_chart(chart, f"{anchor_col}4")

    # Sheet 2: Summary & Report with Live Formula Links
    ws_rep = wb.create_sheet(title="Summary & Report")
    ws_rep.column_dimensions["A"].width = 24
    ws_rep.column_dimensions["B"].width = 62
    rep_rows = [
        ("Workbook Title", xl_data["title"]),
        ("Subject", xl_data["subject"]),
        ("Primary Data Sheet", xl_data["sheetName"]),
        ("Total Records", f"=COUNTA('{xl_data['sheetName']}'!A{start_data_row}:A{end_data_row})"),
        ("Generated Locally With", f"EchoMind AI ({xl_data.get('model') or 'Ollama'})"),
        ("Generated Date", datetime.now().strftime("%Y-%m-%d %H:%M")),
    ]
    ws_rep["A1"] = "Executive Summary & Report"
    ws_rep["A1"].font = Font(name="Calibri", size=14, bold=True, color="1E3A8A")
    for idx, (k, v) in enumerate(rep_rows, start=3):
        kc = ws_rep.cell(row=idx, column=1, value=k)
        vc = ws_rep.cell(row=idx, column=2, value=v)
        kc.font = Font(name="Calibri", size=10.5, bold=True, color="0F172A")
        kc.fill = formula_fill
        kc.border = grid_border
        vc.font = Font(name="Calibri", size=10.5, color="1E293B")
        vc.border = grid_border

    if xl_data.get("insights"):
        ins_start = len(rep_rows) + 5
        ws_rep.cell(row=ins_start, column=1, value="Key Analytical Insights").font = Font(name="Calibri", size=12, bold=True, color="1E3A8A")
        for i_off, ins in enumerate(xl_data["insights"], start=1):
            c = ws_rep.cell(row=ins_start + i_off, column=1, value=f"• {ins}")
            c.font = Font(name="Calibri", size=10.5, color="1E293B")
            ws_rep.merge_cells(start_row=ins_start + i_off, start_column=1, end_row=ins_start + i_off, end_column=2)

    wb.save(str(output_path))
    return len(wb.sheetnames)


async def generate_file_for_user(
    user_id: str,
    *,
    file_type: str,
    topic: str,
    slide_count: int = 8,
    theme: str = "midnight",
    doc_style: str = "report",
    language: str = "auto",
    requested_model: str | None = None,
    conversation_id: str | None = None,
    source_context: str = "",
    include_diagrams: bool = True,
    focus_note: str = "",
    detail_level: str = "detailed",
    is_notes_mode: bool = False,
    academic_meta: dict[str, Any] | None = None,
    progress_cb: Any = None,
) -> dict[str, Any]:
    fmt = (file_type or "").strip().lower()
    if fmt not in ("pptx", "pdf", "docx", "xlsx"):
        raise FileValidationError("Unsupported file type. Choose pptx, pdf, docx, or xlsx.")

    clean_topic = re.sub(r"\s+", " ", (topic or "")).strip()
    if len(clean_topic) < 2:
        raise FileValidationError("Please provide a topic for the generated file.")

    safe_theme = theme if theme in PPT_THEMES else "midnight"
    slides_n = max(3, min(25, int(slide_count or 8)))

    with database.get_db() as conn:
        prefs = database.get_user_preferences(conn, user_id)

    health = await ollama_client.check_ollama_health()
    if not health.get("connected"):
        raise ollama_client.OllamaUnavailableError(health.get("error") or "Local AI model is not running.")

    target_model = (requested_model or "").strip() or prefs["preferredModel"] or health.get("activeModel") or ""
    lang_res = multilingual.resolve_target_language(clean_topic, language, target_model)
    if not lang_res["supportedByModel"]:
        raise FileValidationError(lang_res["unsupportedReason"] or "Selected language is not supported by this model.")

    await asyncio.to_thread(_cleanup_old_files_sync)

    user_dir = GENERATED_DIR / _safe_user_folder(user_id)
    user_dir.mkdir(parents=True, exist_ok=True)

    file_id = f"file_{uuid.uuid4().hex[:14]}"
    slug = _safe_slug(clean_topic)
    if fmt in ("pdf", "xlsx"):
        display_name = f"{slug}.{fmt}"
    else:
        suffix_label = "Presentation" if fmt == "pptx" else "Report"
        display_name = f"{slug}_{suffix_label}.{fmt}"
    storage_filename = f"{slug}_{file_id}.{fmt}"
    output_path = (user_dir / storage_filename).resolve()
    if not output_path.is_relative_to(GENERATED_DIR.resolve()):
        raise FileValidationError("Unsafe output path rejected.")

    if fmt == "pptx":
        if progress_cb:
            progress_cb(f"Planning {slides_n}-slide PowerPoint on '{clean_topic}'...")
        deck = await _plan_slides_with_ollama(
            clean_topic,
            slides_n,
            target_model,
            lang_res["responseLabel"],
            source_context=source_context,
            include_diagrams=include_diagrams,
        )
        if progress_cb:
            progress_cb("Rendering editable .pptx slides...")
        actual_slides = await asyncio.to_thread(_build_pptx_sync, output_path, deck, safe_theme)
        doc_title = deck["title"]
        model_used = deck["model"]
        actual_pages = 0
        doc_data = {"subject": clean_topic}
    elif fmt == "xlsx":
        if progress_cb:
            progress_cb(f"Generating Excel data & formulas for '{clean_topic}'...")
        xl_data = await _plan_excel_with_ollama(
            clean_topic,
            target_model,
            lang_res["responseLabel"],
            source_context=source_context,
            focus_note=focus_note,
        )
        if progress_cb:
            progress_cb("Building .xlsx workbook & chart...")
        actual_pages = await asyncio.to_thread(_build_xlsx_sync, output_path, xl_data)
        doc_title = xl_data["title"]
        model_used = xl_data["model"]
        actual_slides = 0
        doc_data = {"subject": xl_data["subject"], "rowCount": len(xl_data["rows"]), "sheetCount": actual_pages}
    elif fmt == "pdf" and (is_notes_mode or doc_style == "study_notes"):
        meta = academic_meta or _extract_academic_notes_metadata(clean_topic, clean_topic, focus_note)
        try:
            notes_data = await notes_generator.generate_structured_notes_with_ollama(
                meta,
                target_model,
                lang_res["responseLabel"],
                source_context=source_context,
                progress_cb=progress_cb,
            )
            if progress_cb:
                progress_cb("Compiling formatted Study Notes PDF...")
            actual_pages = await asyncio.to_thread(notes_generator.build_notes_pdf_sync, output_path, notes_data)
        except notes_generator.NotesGenerationError as exc:
            raise FileGenerationError(str(exc)) from exc
        except RuntimeError as exc:
            raise FileDependencyError(str(exc)) from exc
        doc_title = notes_data["title"]
        model_used = notes_data["model"]
        actual_slides = 0
        doc_data = {
            "subject": notes_data["course"],
            "academicLevel": notes_data["academicLevel"],
            "syllabusUsed": notes_data["syllabusUsed"],
            "syllabusNotice": notes_data["syllabusNotice"],
        }
    else:
        doc_data = await _plan_document_with_ollama(
            clean_topic,
            fmt,
            doc_style,
            target_model,
            lang_res["responseLabel"],
            source_context=source_context,
            focus_note=focus_note,
            detail_level=detail_level,
            installed_models=health.get("models"),
            progress_cb=progress_cb,
        )
        doc_title = doc_data["title"]
        model_used = doc_data["model"]
        actual_slides = 0
        if fmt == "pdf":
            actual_pages = await asyncio.to_thread(_build_pdf_sync, output_path, doc_data)
        else:
            actual_pages = await asyncio.to_thread(_build_docx_sync, output_path, doc_data)

    if not output_path.is_file():
        raise FileGenerationError("Generated file could not be written to disk.")

    file_size = output_path.stat().st_size
    with database.get_db() as conn:
        record = database.create_generated_file(
            conn=conn,
            file_id=file_id,
            user_id=user_id,
            conversation_id=conversation_id,
            file_type=fmt,
            filename=storage_filename,
            display_name=display_name,
            storage_path=str(output_path),
            title=doc_title,
            slide_count=actual_slides,
            page_count=actual_pages,
            file_size=file_size,
        )
    record["model"] = model_used
    record["theme"] = safe_theme if fmt == "pptx" else None
    record["subject"] = doc_data.get("subject", clean_topic) if fmt != "pptx" else clean_topic
    if doc_data.get("academicLevel"):
        record["academicLevel"] = doc_data["academicLevel"]
    if "syllabusUsed" in doc_data:
        record["syllabusUsed"] = bool(doc_data["syllabusUsed"])
    if doc_data.get("syllabusNotice"):
        record["syllabusNotice"] = doc_data["syllabusNotice"]
    if doc_data.get("sheetCount"):
        record["sheetCount"] = doc_data["sheetCount"]
    if doc_data.get("rowCount"):
        record["rowCount"] = doc_data["rowCount"]
    return record
