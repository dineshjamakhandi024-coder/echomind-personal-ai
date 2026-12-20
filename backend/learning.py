"""EchoMind AI — Smart Learning Mode (Study Tutor, Quiz Engine, Notes, Exam Prep & Progress)."""

from __future__ import annotations

from datetime import date, datetime, timedelta
import json
import re
from typing import Any
import uuid

from . import database, multilingual, ollama_client, rag


VALID_LEVELS = {
    "Beginner",
    "Intermediate",
    "Advanced",
    "High School",
    "First Year",
    "Second Year",
    "Third Year",
    "Final Year",
}
_LEVEL_LOOKUP = {item.lower(): item for item in VALID_LEVELS}
VALID_DIFFICULTIES = {"Easy", "Medium", "Hard"}
VALID_QUIZ_TYPES = {"mcq", "true_false", "short_answer", "mixed"}


class LearningValidationError(ValueError):
    """Raised on invalid Study Mode inputs or missing prerequisites."""


class LearningGenerationError(RuntimeError):
    """Raised when the connected local LLM fails to return usable study content."""


def _normalize_level(level: str | None) -> str:
    raw = (level or "Beginner").strip().lower()
    return _LEVEL_LOOKUP.get(raw, "Beginner")


def _normalize_difficulty(diff: str | None) -> str:
    raw = (diff or "Medium").strip().capitalize()
    return raw if raw in VALID_DIFFICULTIES else "Medium"


def _normalize_quiz_type(qtype: str | None) -> str:
    raw = (qtype or "mcq").strip().lower().replace("-", "_").replace(" ", "_")
    if raw in ("multiple_choice", "multiplechoice"):
        raw = "mcq"
    elif raw in ("truefalse", "tf"):
        raw = "true_false"
    elif raw in ("short", "shortanswer"):
        raw = "short_answer"
    return raw if raw in VALID_QUIZ_TYPES else "mcq"


async def _resolve_model_and_lang(user_id: str, prompt_text: str, language: str | None, requested_model: str | None):
    with database.get_db() as conn:
        prefs = database.get_user_preferences(conn, user_id)
    health = await ollama_client.check_ollama_health()
    if not health.get("connected"):
        raise ollama_client.OllamaUnavailableError(
            health.get("error") or "Local AI model runtime is not connected. Start Ollama (`ollama serve`) first."
        )
    target_model = (requested_model or "").strip() or prefs["preferredModel"] or health.get("activeModel") or ""
    lang_res = multilingual.resolve_target_language(prompt_text, language, target_model)
    return target_model, lang_res


async def _optional_doc_context(user_id: str, query: str, document_ids: list[str] | None) -> str:
    clean_ids = [d.strip() for d in (document_ids or []) if d and d.strip()]
    if not clean_ids:
        return ""
    with database.get_db() as conn:
        owned = {d["id"] for d in database.list_user_documents(conn, user_id)}
    allowed = [d for d in clean_ids if d in owned]
    if not allowed:
        return ""
    ctx, _sources = await rag.retrieve_context_for_query(user_id, query, allowed, top_k=5)
    return ctx


async def explain_topic(
    user_id: str,
    topic: str,
    level: str = "Beginner",
    language: str | None = "auto",
    document_ids: list[str] | None = None,
    requested_model: str | None = None,
) -> dict[str, Any]:
    clean_topic = re.sub(r"\s+", " ", (topic or "")).strip()
    if len(clean_topic) < 2:
        raise LearningValidationError("Please enter a valid topic to explain.")

    lvl = _normalize_level(level)
    target_model, lang_res = await _resolve_model_and_lang(user_id, clean_topic, language, requested_model)
    doc_ctx = await _optional_doc_context(user_id, clean_topic, document_ids)

    sys_msg = (
        f"You are EchoMind AI Smart Tutor teaching at a **{lvl}** level.\n"
        f"RESPONSE LANGUAGE: Respond clearly in {lang_res['responseLabel']}.\n"
        "Structure your explanation clearly with Markdown headings:\n"
        "1. **Simple Concept Overview** (start from the core idea in clear, simple language)\n"
        "2. **Real-World Examples** (2 relatable everyday or practical examples)\n"
        "3. **Key Difficult Terms Explained** (define technical terms simply)\n"
        "4. **Quick Summary** (2–3 crisp bullet takeaways)"
    )
    user_turn = (
        f"Reference material:\n{doc_ctx}\n\nExplain this topic ({lvl} level): {clean_topic}"
        if doc_ctx
        else f"Explain this topic clearly at {lvl} level: {clean_topic}"
    )

    ai_res = await ollama_client.generate_chat_reply(
        [{"role": "system", "content": sys_msg}, {"role": "user", "content": user_turn}],
        target_model,
    )

    with database.get_db() as conn:
        topic_rec = database.record_study_topic(conn, user_id, clean_topic, lvl, "explain")

    return {
        "ok": True,
        "topic": clean_topic,
        "level": lvl,
        "model": ai_res["model"],
        "explanation": ai_res["reply"],
        "topicRecord": topic_rec,
    }


async def generate_study_notes(
    user_id: str,
    topic: str,
    level: str = "Beginner",
    language: str | None = "auto",
    document_ids: list[str] | None = None,
    save_note: bool = True,
    requested_model: str | None = None,
) -> dict[str, Any]:
    clean_topic = re.sub(r"\s+", " ", (topic or "")).strip()
    if len(clean_topic) < 2:
        raise LearningValidationError("Please enter a topic to generate study notes.")

    lvl = _normalize_level(level)
    target_model, lang_res = await _resolve_model_and_lang(user_id, clean_topic, language, requested_model)
    doc_ctx = await _optional_doc_context(user_id, clean_topic, document_ids)

    sys_msg = (
        f"You are EchoMind AI Study Note Generator ({lvl} level).\n"
        f"RESPONSE LANGUAGE: Write cleanly in {lang_res['responseLabel']}.\n"
        "Produce well-structured Markdown study notes including these exact sections:\n"
        "## Topic Headings & Overview\n"
        "## Important Definitions\n"
        "## Key Points\n"
        "## Examples\n"
        "## Formulas / Core Rules (if applicable to this subject)\n"
        "## Quick Revision Summary"
    )
    user_turn = (
        f"Reference material:\n{doc_ctx}\n\nGenerate structured study notes for: {clean_topic}"
        if doc_ctx
        else f"Generate comprehensive yet concise study notes for: {clean_topic}"
    )

    ai_res = await ollama_client.generate_chat_reply(
        [{"role": "system", "content": sys_msg}, {"role": "user", "content": user_turn}],
        target_model,
    )

    saved_note = None
    with database.get_db() as conn:
        database.record_study_topic(conn, user_id, clean_topic, lvl, "notes")
        if save_note:
            note_id = f"note_{uuid.uuid4().hex[:14]}"
            saved_note = database.create_study_note(
                conn,
                note_id,
                user_id,
                f"{clean_topic} ({lvl})",
                clean_topic,
                lvl,
                ai_res["reply"],
            )

    return {
        "ok": True,
        "topic": clean_topic,
        "level": lvl,
        "model": ai_res["model"],
        "notesMarkdown": ai_res["reply"],
        "savedNote": saved_note,
    }


async def generate_practice_questions(
    user_id: str,
    topic: str,
    difficulty: str = "Medium",
    count: int = 4,
    language: str | None = "auto",
    document_ids: list[str] | None = None,
    requested_model: str | None = None,
) -> dict[str, Any]:
    clean_topic = re.sub(r"\s+", " ", (topic or "")).strip()
    if len(clean_topic) < 2:
        raise LearningValidationError("Please enter a topic for practice questions.")

    diff = _normalize_difficulty(difficulty)
    q_count = max(2, min(6, int(count)))
    target_model, lang_res = await _resolve_model_and_lang(user_id, clean_topic, language, requested_model)
    doc_ctx = await _optional_doc_context(user_id, clean_topic, document_ids)

    sys_msg = (
        f"You are EchoMind AI Practice Coach ({diff} difficulty).\n"
        f"RESPONSE LANGUAGE: Respond in {lang_res['responseLabel']}.\n"
        f"Generate {q_count} thoughtful practice questions on '{clean_topic}' at {diff} difficulty. "
        "For each question, provide:\n"
        "- The numbered question\n"
        "- A short **Hint**\n"
        "- A clear **Sample Solution**"
    )
    user_turn = (
        f"Reference material:\n{doc_ctx}\n\nCreate {q_count} {diff} practice questions on: {clean_topic}"
        if doc_ctx
        else f"Create {q_count} {diff} practice questions with hints and solutions on: {clean_topic}"
    )

    ai_res = await ollama_client.generate_chat_reply(
        [{"role": "system", "content": sys_msg}, {"role": "user", "content": user_turn}],
        target_model,
    )

    with database.get_db() as conn:
        database.record_study_topic(conn, user_id, clean_topic, diff, "practice")

    return {
        "ok": True,
        "topic": clean_topic,
        "difficulty": diff,
        "model": ai_res["model"],
        "contentMarkdown": ai_res["reply"],
    }


async def summarize_documents_for_study(
    user_id: str,
    document_ids: list[str] | None,
    focus_topic: str = "",
    level: str = "Beginner",
    language: str | None = "auto",
    requested_model: str | None = None,
) -> dict[str, Any]:
    with database.get_db() as conn:
        user_docs = database.list_user_documents(conn, user_id)
    if not user_docs:
        raise LearningValidationError("No documents uploaded yet. Attach a PDF or text document first.")

    owned_ids = {d["id"] for d in user_docs}
    selected = [d for d in (document_ids or []) if d in owned_ids]
    if not selected:
        selected = [d["id"] for d in user_docs[:3]]

    lvl = _normalize_level(level)
    query = focus_topic.strip() or "overview summary definitions key points"
    target_model, lang_res = await _resolve_model_and_lang(user_id, query, language, requested_model)

    ctx, sources = await rag.retrieve_context_for_query(user_id, query, selected, top_k=6)
    if not ctx:
        raise LearningValidationError("Could not extract readable study excerpts from the selected document(s).")

    sys_msg = (
        f"You are EchoMind AI Document Study Summarizer ({lvl} level). "
        "Synthesize ONLY facts present in the DOCUMENT EXCERPTS provided by the user, citing page numbers like (Page 2).\n"
        f"RESPONSE LANGUAGE: Respond in {lang_res['responseLabel']}.\n"
        "Include:\n1. **Core Summary**\n2. **Key Definitions & Concepts**\n3. **Important Exam Takeaways**"
    )
    user_turn = f"DOCUMENT EXCERPTS:\n{ctx}\n\nSummarize this document cleanly for studying ({lvl} level)."

    ai_res = await ollama_client.generate_chat_reply(
        [{"role": "system", "content": sys_msg}, {"role": "user", "content": user_turn}],
        target_model,
    )

    doc_label = sources[0]["filename"] if sources else "Uploaded Documents"
    with database.get_db() as conn:
        database.record_study_topic(conn, user_id, focus_topic.strip() or doc_label, lvl, "doc_summary")

    return {
        "ok": True,
        "model": ai_res["model"],
        "summaryMarkdown": ai_res["reply"],
        "sources": sources,
    }


def _strip_json_fences(raw: str) -> str:
    txt = (raw or "").strip()
    txt = re.sub(r"^```(?:json)?\s*", "", txt, flags=re.IGNORECASE)
    txt = re.sub(r"\s*```$", "", txt)
    return txt.strip()


def _extract_quiz_items(raw_text: str, requested_type: str) -> list[dict[str, Any]]:
    cleaned = _strip_json_fences(raw_text)
    parsed_list: list[Any] = []

    match = re.search(r"\[[\s\S]*\]", cleaned)
    if match:
        candidate = match.group(0)
        candidate = re.sub(r",\s*([}\]])", r"\1", candidate)
        try:
            obj = json.loads(candidate)
            if isinstance(obj, list):
                parsed_list = obj
        except Exception:
            parsed_list = []

    normalized: list[dict[str, Any]] = []
    for item in parsed_list:
        if not isinstance(item, dict):
            continue
        q_text = str(item.get("question") or "").strip()
        ans = str(item.get("correctAnswer") or item.get("answer") or "").strip()
        exp = str(item.get("explanation") or "").strip()
        raw_t = str(item.get("type") or requested_type).lower()
        q_t = _normalize_quiz_type(raw_t if requested_type == "mixed" else requested_type)
        opts = item.get("options") if isinstance(item.get("options"), list) else []
        clean_opts = [str(o).strip() for o in opts if str(o).strip()]

        if not q_text or not ans:
            continue
        if q_t == "true_false":
            clean_opts = ["True", "False"]
            ans = "True" if ans.lower().startswith("t") else "False"
        elif q_t == "mcq":
            if len(clean_opts) < 2:
                continue
            # Match letter answers ("A", "B") cleanly to option text if needed
            letter_m = re.match(r"^([A-Da-d])(?:[.):\s]|$)", ans)
            if letter_m and len(ans) <= 3:
                idx = ord(letter_m.group(1).upper()) - ord("A")
                if 0 <= idx < len(clean_opts):
                    ans = clean_opts[idx]
        else:
            clean_opts = []

        normalized.append(
            {
                "id": f"q{len(normalized) + 1}",
                "question": q_text,
                "type": q_t,
                "options": clean_opts,
                "correctAnswer": ans,
                "explanation": exp or f"The expected answer is {ans}.",
            }
        )

    return normalized


async def generate_quiz(
    user_id: str,
    topic: str,
    question_type: str = "mcq",
    difficulty: str = "Medium",
    count: int = 3,
    language: str | None = "auto",
    document_ids: list[str] | None = None,
    requested_model: str | None = None,
) -> dict[str, Any]:
    clean_topic = re.sub(r"\s+", " ", (topic or "")).strip()
    if len(clean_topic) < 2:
        raise LearningValidationError("Please enter a topic to generate a quiz.")

    q_type = _normalize_quiz_type(question_type)
    diff = _normalize_difficulty(difficulty)
    q_count = max(2, min(5, int(count)))
    target_model, lang_res = await _resolve_model_and_lang(user_id, clean_topic, language, requested_model)
    doc_ctx = await _optional_doc_context(user_id, clean_topic, document_ids)

    type_desc = {
        "mcq": 'type="mcq" with exact 4 clear choices in "options" array and "correctAnswer" exactly matching one option string',
        "true_false": 'type="true_false" with "options": ["True", "False"] and "correctAnswer" strictly "True" or "False"',
        "short_answer": 'type="short_answer" with "options": [] and "correctAnswer" holding a concise 1-sentence key answer',
        "mixed": 'mix of "mcq", "true_false", and "short_answer"',
    }[q_type]

    schema_prompt = (
        f"Create exactly {q_count} quiz questions on '{clean_topic}' at {diff} difficulty.\n"
        f"Question format: {type_desc}.\n"
        f"RESPONSE LANGUAGE: Use {lang_res['responseLabel']}.\n"
        "Return ONLY a valid JSON array (no markdown outside JSON) matching:\n"
        '[{"question":"...","type":"mcq","options":["...","...","...","..."],"correctAnswer":"...","explanation":"..."}]'
    )
    user_turn = (
        f"Reference material:\n{doc_ctx}\n\n{schema_prompt}"
        if doc_ctx
        else schema_prompt
    )

    items: list[dict[str, Any]] = []
    last_model = target_model
    # Allow 1 repair retry if the local model outputs malformed JSON on first try
    for attempt in range(2):
        messages = [
            {"role": "system", "content": "You output strictly valid JSON arrays for educational quizzes. No prose before or after."},
            {"role": "user", "content": user_turn if attempt == 0 else f"Output ONLY a valid JSON array of {q_count} questions on '{clean_topic}'. Example element keys: question, type, options, correctAnswer, explanation."},
        ]
        ai_res = await ollama_client.generate_chat_reply(messages, target_model)
        last_model = ai_res["model"]
        items = _extract_quiz_items(ai_res["reply"], q_type)
        if len(items) >= 2:
            break

    if not items:
        raise LearningGenerationError(
            "The local AI model did not return structured quiz questions. Try a clearer topic or fewer questions."
        )

    items = items[:q_count]
    quiz_id = f"qz_{uuid.uuid4().hex[:14]}"
    with database.get_db() as conn:
        database.create_study_quiz(
            conn,
            quiz_id,
            user_id,
            clean_topic,
            diff,
            q_type,
            json.dumps(items, ensure_ascii=False),
            len(items),
        )
        database.record_study_topic(conn, user_id, clean_topic, diff, "quiz")

    # Strip correctAnswer & explanation from initial delivery so grading is genuine!
    public_questions = [
        {"id": it["id"], "question": it["question"], "type": it["type"], "options": it["options"]}
        for it in items
    ]
    return {
        "ok": True,
        "quizId": quiz_id,
        "topic": clean_topic,
        "difficulty": diff,
        "questionType": q_type,
        "model": last_model,
        "questions": public_questions,
    }


def _short_answer_match(user_ans: str, expected_ans: str) -> bool:
    u_words = set(re.findall(r"[a-z0-9]{3,}", (user_ans or "").lower()))
    e_words = set(re.findall(r"[a-z0-9]{3,}", (expected_ans or "").lower()))
    if not u_words or not e_words:
        return False
    overlap = len(u_words & e_words)
    return (overlap / max(1, min(len(e_words), 4))) >= 0.45 or overlap >= 2


async def submit_quiz_attempt(
    user_id: str,
    quiz_id: str,
    answers: dict[str, str],
) -> dict[str, Any]:
    with database.get_db() as conn:
        row = database.get_user_study_quiz(conn, quiz_id, user_id)
    if not row:
        raise LearningValidationError("Quiz not found.")

    questions = json.loads(row["questions_json"])
    results: list[dict[str, Any]] = []
    score = 0

    for q in questions:
        qid = q["id"]
        user_ans = str((answers or {}).get(qid) or "").strip()
        correct_ans = str(q["correctAnswer"]).strip()
        q_t = q["type"]

        if q_t in ("mcq", "true_false"):
            is_correct = bool(user_ans) and user_ans.lower() == correct_ans.lower()
        else:
            is_correct = _short_answer_match(user_ans, correct_ans)
            # If lexical overlap is borderline & user wrote something substantive, verify via local AI judge
            if not is_correct and len(user_ans.split()) >= 3:
                try:
                    judge = await ollama_client.generate_chat_reply(
                        [
                            {
                                "role": "system",
                                "content": "Reply ONLY with CORRECT or INCORRECT.",
                            },
                            {
                                "role": "user",
                                "content": (
                                    f"Question: {q['question']}\n"
                                    f"Reference Answer: {correct_ans}\n"
                                    f"Student Answer: {user_ans}\n"
                                    "Is the student's answer essentially correct?"
                                ),
                            },
                        ],
                        None,
                    )
                    verdict = judge["reply"].strip().upper()
                    is_correct = verdict.startswith("CORRECT") and "INCORRECT" not in verdict
                except Exception:
                    pass

        if is_correct:
            score += 1
        results.append(
            {
                "id": qid,
                "question": q["question"],
                "type": q_t,
                "userAnswer": user_ans,
                "correctAnswer": correct_ans,
                "isCorrect": is_correct,
                "explanation": q["explanation"],
            }
        )

    total = len(questions)
    with database.get_db() as conn:
        database.save_study_quiz_submission(
            conn,
            quiz_id,
            user_id,
            json.dumps(answers or {}, ensure_ascii=False),
            score,
            total,
        )
        progress = database.get_user_learning_progress(conn, user_id)

    return {
        "ok": True,
        "quizId": quiz_id,
        "topic": row["topic"],
        "score": score,
        "total": total,
        "percentage": round((score / max(1, total)) * 100.0, 1),
        "results": results,
        "progress": progress,
    }


async def create_exam_prep_plan(
    user_id: str,
    subject: str,
    topic: str,
    exam_date_str: str,
    language: str | None = "auto",
    document_ids: list[str] | None = None,
    requested_model: str | None = None,
) -> dict[str, Any]:
    clean_subj = re.sub(r"\s+", " ", (subject or "")).strip()
    clean_topic = re.sub(r"\s+", " ", (topic or "")).strip()
    if len(clean_subj) < 2 or len(clean_topic) < 2:
        raise LearningValidationError("Please enter both a subject and topic for exam preparation.")

    try:
        exam_dt = datetime.strptime((exam_date_str or "").strip(), "%Y-%m-%d").date()
    except ValueError as exc:
        raise LearningValidationError("Exam date must use YYYY-MM-DD format.") from exc

    today = date.today()
    days_left = max(1, (exam_dt - today).days)
    plan_days = min(7, max(3, days_left))

    target_model, lang_res = await _resolve_model_and_lang(user_id, f"{clean_subj} {clean_topic}", language, requested_model)
    doc_ctx = await _optional_doc_context(user_id, clean_topic, document_ids)

    prompt = (
        f"Create an exam revision plan for Subject: '{clean_subj}', Topic: '{clean_topic}', Exam Date: {exam_dt.isoformat()} ({days_left} days away).\n"
        f"RESPONSE LANGUAGE: Respond in {lang_res['responseLabel']}.\n"
        f"Return ONLY valid JSON matching:\n"
        '{"summary":"Brief overview","dailyTasks":[{"dayLabel":"Day 1","taskText":"Specific actionable study target"}],'
        '"practiceQuestions":["Question 1?","Question 2?","Question 3?"]}\n'
        f"Include {plan_days} dailyTasks entries."
    )
    if doc_ctx:
        prompt = f"Reference material:\n{doc_ctx}\n\n{prompt}"

    ai_res = await ollama_client.generate_chat_reply(
        [
            {"role": "system", "content": "You output strictly valid JSON for an exam preparation timetable and practice questions."},
            {"role": "user", "content": prompt},
        ],
        target_model,
    )

    cleaned = _strip_json_fences(ai_res["reply"])
    parsed: dict[str, Any] = {}
    obj_m = re.search(r"\{[\s\S]*\}", cleaned)
    if obj_m:
        try:
            cand = re.sub(r",\s*([}\]])", r"\1", obj_m.group(0))
            val = json.loads(cand)
            if isinstance(val, dict):
                parsed = val
        except Exception:
            parsed = {}

    summary = str(parsed.get("summary") or f"Focused {days_left}-day revision plan for {clean_subj}: {clean_topic}.").strip()
    raw_tasks = parsed.get("dailyTasks") if isinstance(parsed.get("dailyTasks"), list) else []
    raw_pqs = parsed.get("practiceQuestions") if isinstance(parsed.get("practiceQuestions"), list) else []

    tasks: list[dict[str, str]] = []
    for idx, t in enumerate(raw_tasks[:10]):
        if isinstance(t, dict) and str(t.get("taskText") or "").strip():
            target_dt = (today + timedelta(days=min(days_left - 1, idx))).isoformat()
            tasks.append(
                {
                    "dayLabel": str(t.get("dayLabel") or f"Day {idx + 1}").strip()[:40],
                    "targetDate": target_dt,
                    "taskText": str(t["taskText"]).strip()[:240],
                }
            )

    # Extract bullet/numbered tasks cleanly from AI text if JSON structure wasn't followed
    if not tasks:
        lines = [re.sub(r"^\s*(?:[-*]|\d+[.)])\s*", "", ln).strip() for ln in ai_res["reply"].splitlines() if len(ln.strip()) > 12]
        if not lines:
            raise LearningGenerationError("Local AI model did not produce structured revision tasks. Please retry.")
        for idx, line in enumerate(lines[:plan_days]):
            tasks.append(
                {
                    "dayLabel": f"Day {idx + 1}",
                    "targetDate": (today + timedelta(days=min(days_left - 1, idx))).isoformat(),
                    "taskText": line[:240],
                }
            )

    practice_qs = [str(q).strip() for q in raw_pqs if str(q).strip()][:5]

    plan_id = f"pln_{uuid.uuid4().hex[:14]}"
    with database.get_db() as conn:
        created = database.create_study_plan_with_tasks(
            conn,
            plan_id,
            user_id,
            clean_subj,
            clean_topic,
            exam_dt.isoformat(),
            summary,
            json.dumps(practice_qs, ensure_ascii=False),
            tasks,
        )
        database.record_study_topic(conn, user_id, f"{clean_subj}: {clean_topic}", "Exam Prep", "exam_prep")

    created["practiceQuestions"] = practice_qs
    created["model"] = ai_res["model"]
    created["ok"] = True
    return created


def _extract_flashcards(raw_text: str) -> list[dict[str, str]]:
    cleaned = _strip_json_fences(raw_text)
    cards: list[dict[str, str]] = []
    match = re.search(r"\[[\s\S]*\]", cleaned)
    if match:
        candidate = re.sub(r",\s*([}\]])", r"\1", match.group(0))
        try:
            obj = json.loads(candidate)
            if isinstance(obj, list):
                for item in obj:
                    if not isinstance(item, dict):
                        continue
                    front = str(item.get("front") or item.get("question") or item.get("term") or "").strip()
                    back = str(item.get("back") or item.get("answer") or item.get("definition") or "").strip()
                    hint = str(item.get("hint") or "").strip()
                    if front and back:
                        cards.append({"front": front[:260], "back": back[:600], "hint": hint[:180]})
        except Exception:
            cards = []

    if not cards:
        # Fallback parser for small models emitting Front:/Back: or Q:/A: pairs
        blocks = re.split(r"\n(?=\s*(?:Card\s*\d+|Flashcard\s*\d+|Front:|Q\d*[:.]))", cleaned, flags=re.IGNORECASE)
        for blk in blocks:
            f_m = re.search(r"(?:Front|Term|Question|Q\d*)\s*[:.-]\s*(.+)", blk, flags=re.IGNORECASE)
            b_m = re.search(r"(?:Back|Answer|Definition|A\d*)\s*[:.-]\s*([\s\S]+?)(?=\n\s*(?:Hint)\s*:|$)", blk, flags=re.IGNORECASE)
            h_m = re.search(r"Hint\s*[:.-]\s*(.+)", blk, flags=re.IGNORECASE)
            if f_m and b_m:
                front = f_m.group(1).strip()
                back = re.sub(r"\s+", " ", b_m.group(1)).strip()
                hint = h_m.group(1).strip() if h_m else ""
                if front and back:
                    cards.append({"front": front[:260], "back": back[:600], "hint": hint[:180]})
    return cards


async def generate_flashcards(
    user_id: str,
    topic: str,
    level: str = "Beginner",
    count: int = 8,
    document_ids: list[str] | None = None,
    language: str | None = "auto",
    requested_model: str | None = None,
) -> dict[str, Any]:
    """Generate structured study flashcards using the local Ollama model."""
    clean_topic = (topic or "").strip()
    if len(clean_topic) < 2:
        raise LearningValidationError("Please enter a subject or topic for flashcards.")

    lvl = _normalize_level(level)
    card_count = max(3, min(int(count or 8), 15))
    target_model, lang_res = await _resolve_model_and_lang(user_id, clean_topic, language, requested_model)
    doc_ctx, _ = await _optional_doc_context(user_id, clean_topic, document_ids)

    sys_msg = (
        f"You are EchoMind AI Flashcard Generator for {lvl} students. "
        f"Return STRICT JSON array of {card_count} objects, NO extra prose outside JSON.\n"
        'Schema: [{"front": "Concise question or term", "back": "Clear direct answer or definition", "hint": "Optional short memory cue"}]\n'
        f"RESPONSE LANGUAGE: {lang_res['responseLabel']}."
    )
    user_turn = (
        f"Reference material:\n{doc_ctx}\n\nGenerate {card_count} {lvl}-level flashcards on: {clean_topic}"
        if doc_ctx
        else f"Generate {card_count} {lvl}-level study flashcards covering core concepts of: {clean_topic}"
    )

    ai_res = await ollama_client.generate_chat_reply(
        [{"role": "system", "content": sys_msg}, {"role": "user", "content": user_turn}],
        target_model,
    )
    cards = _extract_flashcards(ai_res["reply"])
    if not cards:
        raise LearningGenerationError("Local AI model could not produce valid flashcards. Please retry or try Gemma3:1b.")

    with database.get_db() as conn:
        database.record_study_topic(conn, user_id, clean_topic, lvl, "flashcards")

    return {
        "ok": True,
        "topic": clean_topic,
        "level": lvl,
        "model": ai_res["model"],
        "cards": cards[:card_count],
    }
