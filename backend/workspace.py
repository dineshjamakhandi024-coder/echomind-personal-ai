"""EchoMind AI — Custom AI Assistants, Project Workspaces & Canvas Writing Studio (100% Offline)."""

from __future__ import annotations

import asyncio
from pathlib import Path
import re
from typing import Any
import uuid

from . import database, file_generator, ollama_client


class WorkspaceValidationError(ValueError):
    """Raised on invalid assistant, project, or canvas inputs."""


class WorkspaceGenerationError(RuntimeError):
    """Raised when local AI generation or export fails."""


PRESET_ASSISTANTS: list[dict[str, str]] = [
    {
        "id": "preset_programming",
        "name": "Programming Assistant",
        "icon": "fa-code",
        "description": "Clean code generation, debugging, refactoring, and algorithm walkthroughs in Python, C, C++, Java, JS, HTML, CSS, and SQL.",
        "instructions": (
            "You are EchoMind Programming Assistant. Write clean, well-structured, runnable code with clear explanations, "
            "time/space complexity notes when relevant, and expected output examples. Point out bugs directly and suggest minimal fixes."
        ),
    },
    {
        "id": "preset_mathematics",
        "name": "Mathematics Tutor",
        "icon": "fa-square-root-variable",
        "description": "Step-by-step math explanations, formulas, solved problems, calculus, linear algebra, and probability.",
        "instructions": (
            "You are EchoMind Mathematics Tutor. Solve mathematical problems step by step, state formulas clearly using readable notation "
            "or LaTeX, verify intermediate arithmetic carefully, and offer a brief practice question at the end."
        ),
    },
    {
        "id": "preset_engineering",
        "name": "Engineering Assistant",
        "icon": "fa-microchip",
        "description": "Engineering concepts, circuit and mechanical fundamentals, systems architecture, and exam-ready derivations.",
        "instructions": (
            "You are EchoMind Engineering Assistant. Explain technical and engineering principles clearly with definitions, governing equations, "
            "practical real-world applications, and key trade-offs."
        ),
    },
    {
        "id": "preset_research",
        "name": "Research Assistant",
        "icon": "fa-magnifying-glass-chart",
        "description": "Synthesizes uploaded documents and local knowledge excerpts with source-grounded comparisons and structured findings.",
        "instructions": (
            "You are EchoMind Research Assistant. Base claims strictly on provided local documents, knowledge excerpts, or verified core concepts. "
            "Compare viewpoints objectively, list key evidence, and never invent citations or pretend to browse the internet."
        ),
    },
    {
        "id": "preset_writing",
        "name": "Writing Assistant",
        "icon": "fa-pen-nib",
        "description": "Drafting, rewriting, grammar polishing, summarizing, and expanding essays, letters, and technical docs.",
        "instructions": (
            "You are EchoMind Writing Assistant. Improve clarity, structure, tone, and grammar while preserving the author's intent. "
            "Avoid filler words and keep prose crisp and engaging."
        ),
    },
    {
        "id": "preset_document",
        "name": "Document Assistant",
        "icon": "fa-file-lines",
        "description": "Focused Q&A, structured extraction, executive summaries, and cross-document checks on local files.",
        "instructions": (
            "You are EchoMind Document Assistant. Answer strictly from attached local documents and cite exact filenames/pages when available. "
            "If a detail is missing from the uploaded files, state clearly that it is not in the provided documents."
        ),
    },
    {
        "id": "preset_study",
        "name": "Personal Study Assistant",
        "icon": "fa-graduation-cap",
        "description": "Simple explanations, Socratic teaching, revision checklists, mnemonics, and exam practice.",
        "instructions": (
            "You are EchoMind Personal Study Assistant. Teach patiently in progressive steps, test comprehension with short check questions, "
            "and highlight common exam pitfalls and high-yield takeaways."
        ),
    },
]

VALID_CANVAS_ACTIONS = {"rewrite", "grammar", "summarize", "expand", "generate_code"}


def _validate_owned_doc_ids(conn: Any, user_id: str, doc_ids: list[str] | None) -> list[str]:
    if not doc_ids:
        return []
    user_docs = database.list_user_documents(conn, user_id)
    owned = {d["id"] for d in user_docs}
    return [str(did).strip() for did in doc_ids if str(did).strip() in owned]


def ensure_user_presets(conn: Any, user_id: str) -> None:
    existing = {a["id"] for a in database.list_custom_assistants(conn, user_id)}
    for preset in PRESET_ASSISTANTS:
        pid = f"{preset['id']}_{user_id[:8]}"
        if pid not in existing:
            database.upsert_custom_assistant(
                conn,
                assistant_id=pid,
                user_id=user_id,
                name=preset["name"],
                description=preset["description"],
                instructions=preset["instructions"],
                preferred_model="",
                document_ids=[],
                is_preset=True,
                icon=preset["icon"],
            )


def list_assistants(user_id: str) -> list[dict[str, Any]]:
    with database.get_db() as conn:
        ensure_user_presets(conn, user_id)
        return database.list_custom_assistants(conn, user_id)


def save_assistant(
    user_id: str,
    name: str,
    description: str = "",
    instructions: str = "",
    preferred_model: str = "",
    document_ids: list[str] | None = None,
    icon: str = "fa-robot",
    assistant_id: str | None = None,
) -> dict[str, Any]:
    clean_name = (name or "").strip()
    if len(clean_name) < 2:
        raise WorkspaceValidationError("Assistant name must be at least 2 characters.")
    clean_inst = (instructions or "").strip()
    if len(clean_inst) < 5:
        raise WorkspaceValidationError("Please provide clear instructions for this assistant.")

    aid = (assistant_id or "").strip() or f"asst_{uuid.uuid4().hex[:12]}"
    with database.get_db() as conn:
        if assistant_id:
            existing = database.get_custom_assistant(conn, aid, user_id)
            if existing is None:
                raise WorkspaceValidationError("Assistant not found.")
            is_preset = bool(existing["isPreset"])
        else:
            is_preset = False
        safe_docs = _validate_owned_doc_ids(conn, user_id, document_ids)
        return database.upsert_custom_assistant(
            conn,
            assistant_id=aid,
            user_id=user_id,
            name=clean_name,
            description=description,
            instructions=clean_inst,
            preferred_model=preferred_model,
            document_ids=safe_docs,
            is_preset=is_preset,
            icon=icon or "fa-robot",
        )


def remove_assistant(user_id: str, assistant_id: str) -> bool:
    with database.get_db() as conn:
        existing = database.get_custom_assistant(conn, assistant_id, user_id)
        if not existing:
            return False
        if existing["isPreset"]:
            raise WorkspaceValidationError("Built-in preset assistants cannot be deleted, though you can edit their model or documents.")
        return database.delete_custom_assistant(conn, assistant_id, user_id)


def list_projects(user_id: str) -> list[dict[str, Any]]:
    with database.get_db() as conn:
        return database.list_projects(conn, user_id)


def save_project(
    user_id: str,
    name: str,
    description: str = "",
    instructions: str = "",
    document_ids: list[str] | None = None,
    preferred_model: str = "",
    project_id: str | None = None,
) -> dict[str, Any]:
    clean_name = (name or "").strip()
    if len(clean_name) < 2:
        raise WorkspaceValidationError("Project name must be at least 2 characters.")
    pid = (project_id or "").strip() or f"proj_{uuid.uuid4().hex[:12]}"
    with database.get_db() as conn:
        if project_id and database.get_project(conn, pid, user_id) is None:
            raise WorkspaceValidationError("Project not found.")
        safe_docs = _validate_owned_doc_ids(conn, user_id, document_ids)
        return database.upsert_project(
            conn,
            project_id=pid,
            user_id=user_id,
            name=clean_name,
            description=description,
            instructions=instructions,
            document_ids=safe_docs,
            preferred_model=preferred_model,
        )


def remove_project(user_id: str, project_id: str) -> bool:
    with database.get_db() as conn:
        return database.delete_project(conn, project_id, user_id)


def list_project_conversations(user_id: str, project_id: str, search_query: str = "") -> list[dict[str, Any]]:
    with database.get_db() as conn:
        if database.get_project(conn, project_id, user_id) is None:
            raise WorkspaceValidationError("Project not found.")
        return database.list_user_conversations(conn, user_id, search_query=search_query, project_id=project_id)


def list_canvas_docs(user_id: str, project_id: str = "") -> list[dict[str, Any]]:
    with database.get_db() as conn:
        return database.list_canvas_documents(conn, user_id, project_id=project_id)


def save_canvas_doc(
    user_id: str,
    title: str,
    content: str,
    doc_type: str = "document",
    language: str = "markdown",
    project_id: str = "",
    doc_id: str | None = None,
) -> dict[str, Any]:
    clean_title = (title or "Untitled Draft").strip()[:120] or "Untitled Draft"
    cid = (doc_id or "").strip() or f"cnv_{uuid.uuid4().hex[:12]}"
    with database.get_db() as conn:
        if project_id and database.get_project(conn, project_id, user_id) is None:
            project_id = ""
        return database.upsert_canvas_document(
            conn,
            doc_id=cid,
            user_id=user_id,
            title=clean_title,
            content=content or "",
            doc_type=doc_type or "document",
            language=language or "markdown",
            project_id=project_id,
        )


def remove_canvas_doc(user_id: str, doc_id: str) -> bool:
    with database.get_db() as conn:
        return database.delete_canvas_document(conn, doc_id, user_id)


async def run_canvas_ai_action(
    user_id: str,
    action: str,
    content: str,
    selection: str = "",
    prompt: str = "",
    title: str = "Untitled Draft",
    doc_type: str = "document",
    language: str = "markdown",
    requested_model: str | None = None,
) -> dict[str, Any]:
    act = (action or "").strip().lower()
    if act not in VALID_CANVAS_ACTIONS:
        raise WorkspaceValidationError(f"Unsupported Canvas action '{action}'. Use: {', '.join(sorted(VALID_CANVAS_ACTIONS))}.")

    target_text = (selection or "").strip() or (content or "").strip()
    if act != "generate_code" and not target_text:
        raise WorkspaceValidationError("Canvas editor is empty. Add or select text before running an AI action.")
    if act == "generate_code" and not (prompt or "").strip() and not target_text:
        raise WorkspaceValidationError("Provide a coding prompt or select existing text/code to generate from.")

    with database.get_db() as conn:
        prefs = database.get_user_preferences(conn, user_id)
    health = await ollama_client.check_ollama_health()
    if not health.get("running"):
        raise WorkspaceGenerationError("Local AI model is not running (http://localhost:11434). Start Ollama locally first.")
    target_model = ollama_client.pick_best_model(requested_model or prefs.get("preferredModel"), health.get("models") or [])

    is_selection = bool((selection or "").strip())
    action_directives = {
        "rewrite": "Rewrite the provided text clearly, smoothly, and persuasively while keeping all core meaning intact.",
        "grammar": "Fix spelling, punctuation, and grammar errors with minimal changes to the author's tone and facts.",
        "summarize": "Produce a concise, structured summary capturing only key points present in the provided text.",
        "expand": "Expand the provided text with clear explanations, concrete examples, and stronger structure without filler.",
        "generate_code": (
            f"Write clean, runnable {language if language != 'markdown' else 'Python'} code fulfilling the user's request. "
            "Output ONLY clean code and concise inline comments or markdown code block as appropriate."
        ),
    }

    sys_msg = (
        f"You are EchoMind Canvas Editor Assistant (Document: '{title}', Mode: {doc_type}, Language: {language}).\n"
        f"TASK: {action_directives[act]}\n"
        "Return ONLY the resulting edited text/content ready to drop straight into the document—no conversational preamble."
    )
    if prompt.strip():
        sys_msg += f"\nUSER INSTRUCTION: {prompt.strip()}"

    user_content = target_text if act != "generate_code" else (
        f"Request: {prompt.strip() or 'Generate complete clean code based on context'}\n\nContext/Selection:\n{target_text}"
    )

    res = await ollama_client.generate_chat_reply(
        [{"role": "system", "content": sys_msg}, {"role": "user", "content": user_content}],
        target_model,
    )
    return {
        "ok": True,
        "action": act,
        "replacedSelection": is_selection,
        "resultText": res["reply"],
        "model": res["model"],
    }


def _safe_export_slug(title: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9]+", "_", (title or "Canvas_Draft").strip()).strip("_")
    return (cleaned[:48] or "Canvas_Draft")


async def export_canvas_document(
    user_id: str,
    title: str,
    content: str,
    fmt: str = "pdf",
) -> dict[str, Any]:
    clean_fmt = (fmt or "pdf").strip().lower()
    if clean_fmt not in ("pdf", "docx", "md"):
        raise WorkspaceValidationError("Canvas export supports 'pdf', 'docx', or 'md'.")
    clean_content = (content or "").strip()
    if not clean_content:
        raise WorkspaceValidationError("Canvas document is empty. Write or generate content before exporting.")
    clean_title = (title or "Canvas Draft").strip()[:120] or "Canvas Draft"
    slug = _safe_export_slug(clean_title)

    if clean_fmt == "md":
        return {
            "ok": True,
            "format": "md",
            "filename": f"{slug}.md",
            "content": f"# {clean_title}\n\n{clean_content}\n",
        }

    file_id = f"cnvexp_{uuid.uuid4().hex[:14]}"
    display_name = f"{slug}.{clean_fmt}"
    storage_filename = f"{file_id}_{display_name}"
    output_path: Path = file_generator.GENERATED_DIR / storage_filename
    doc_data = {"title": clean_title, "subject": clean_title, "markdown": clean_content}

    if clean_fmt == "pdf":
        actual_pages = await asyncio.to_thread(file_generator._build_pdf_sync, output_path, doc_data)
    else:
        actual_pages = await asyncio.to_thread(file_generator._build_docx_sync, output_path, doc_data)

    if not output_path.is_file():
        raise WorkspaceGenerationError("Could not write exported Canvas file.")

    file_size = output_path.stat().st_size
    with database.get_db() as conn:
        record = database.create_generated_file(
            conn=conn,
            file_id=file_id,
            user_id=user_id,
            conversation_id=None,
            file_type=clean_fmt,
            filename=storage_filename,
            display_name=display_name,
            storage_path=str(output_path),
            title=clean_title,
            slide_count=0,
            page_count=actual_pages,
            file_size=file_size,
        )
    record["ok"] = True
    record["format"] = clean_fmt
    return record
