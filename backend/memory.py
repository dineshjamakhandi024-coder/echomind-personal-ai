"""EchoMind AI — Privacy-First Long-Term Memory, Continuity & Hybrid Offline Retrieval."""

from __future__ import annotations

import re
from typing import Any
import uuid

import numpy as np

from . import database, ollama_client


MEMORY_CATEGORIES: dict[str, str] = {
    "preferred_name": "Preferred Name",
    "learning_goal": "Learning Goal",
    "programming_language": "Programming Language",
    "interest": "Interest",
    "style": "Communication Style",
    "preference": "Preference",
    "project": "Ongoing Project",
    "context": "Shared Context",
}

MAX_MEMORY_CHARS = 280
MAX_RECENT_WINDOW_MESSAGES = 10
MAX_RECENT_WINDOW_CHARS = 3600

# Strictly block storing passwords, credentials, keys, PINs, or payment details
_SECRET_PATTERNS = (
    re.compile(r"\b(?:password|passphrase|passwd|passcode)\s*(?:is|=|:)\s*\S+", re.IGNORECASE),
    re.compile(r"\bmy\s+(?:password|pin|otp|secret\s+key|private\s+key)\b", re.IGNORECASE),
    re.compile(r"\b(?:api[_ -]?key|secret[_ -]?key|access[_ -]?token|auth[_ -]?token|refresh[_ -]?token)\s*(?:is|=|:)?\s*\S{6,}", re.IGNORECASE),
    re.compile(r"\b(?:ssn|social\s+security|aadhaar|pan\s+number|cvv)\s*(?:is|=|:)?\s*[A-Za-z0-9-]{4,}", re.IGNORECASE),
    re.compile(r"-----BEGIN\s+[A-Z0-9 ]+PRIVATE\s+KEY-----"),
    re.compile(r"\bsk-[A-Za-z0-9]{14,}\b"),
    re.compile(r"\bghp_[A-Za-z0-9]{16,}\b"),
    re.compile(r"\bBearer\s+[A-Za-z0-9._-]{12,}\b", re.IGNORECASE),
    re.compile(r"\b(?:\d[ -]*?){13,16}\b"),
)

_TEMPORARY_DETAIL_RE = re.compile(
    r"\b(?:just\s+for\s+(?:today|now|this\s+chat|this\s+question)|right\s+now\s+only|temporarily|one-?time)\b",
    re.IGNORECASE,
)

_CASUAL_GREETING_RE = re.compile(
    r"^\s*(?:hi|hello|hey|namaste|namaskara|good\s+(?:morning|afternoon|evening)|thanks?|thank\s+you|ok|okay)\s*[!.?]*\s*$",
    re.IGNORECASE,
)
_NAME_QUERY_RE = re.compile(
    r"\b(?:what(?:'s|\s+is)\s+my\s+name|who\s+am\s+i|call\s+me\s+by\s+name|address\s+me)\b",
    re.IGNORECASE,
)
_LANG_QUERY_RE = re.compile(
    r"\b(?:programming\s+language|which\s+language|coding\s+language|code\s+example|write\s+(?:some\s+)?code|practice\s+coding)\b",
    re.IGNORECASE,
)
_PROGRESSION_QUERY_RE = re.compile(
    r"\b(?:what\s+(?:\w+\s+){0,2}should\s+i\s+(?:learn|study|build|practice|do)\s+next|next\s+(?:step|topic|project)|what\s+next|roadmap|study\s+plan|suggest\s+(?:a\s+)?(?:topic|project))\b",
    re.IGNORECASE,
)
_STYLE_QUERY_RE = re.compile(
    r"\b(?:explain|teach|how\s+does|how\s+to|summarize|describe|difference\s+between)\b",
    re.IGNORECASE,
)
_PRIOR_CHAT_CUE_RE = re.compile(
    r"\b(?:earlier\s+conversation|last\s+time|we\s+(?:discussed|talked)|previous\s+chat|from\s+before|remember\s+what\s+we)\b",
    re.IGNORECASE,
)

_STOPWORDS = {
    "the", "and", "for", "with", "that", "this", "what", "from", "into", "about",
    "your", "please", "want", "need", "would", "could", "should", "have", "user",
    "echomind", "remember", "save", "memory", "are", "you", "can",
}


class MemoryValidationError(ValueError):
    """Raised when memory input is empty, invalid, or contains sensitive credentials."""


def _normalize_vector_bytes(vec: list[float]) -> bytes:
    arr = np.asarray(vec, dtype=np.float32)
    norm = float(np.linalg.norm(arr))
    if norm > 0.0:
        arr = arr / norm
    return arr.tobytes()


def _tokenize(text: str) -> set[str]:
    words = re.findall(r"[a-z0-9]+", (text or "").lower())
    out: set[str] = set()
    for w in words:
        if len(w) < 3 or w in _STOPWORDS:
            continue
        out.add(w)
        # Light stem normalization so learn <-> learning, build <-> building match cleanly
        if w.endswith("ing") and len(w) > 5:
            out.add(w[:-3])
        elif w.endswith("ed") and len(w) > 4:
            out.add(w[:-2])
        elif w.endswith("s") and len(w) > 4:
            out.add(w[:-1])
    return out


def contains_sensitive_secret(text: str) -> bool:
    return any(pat.search(text or "") for pat in _SECRET_PATTERNS)


def validate_and_clean_memory(content: str, category: str = "context") -> tuple[str, str]:
    clean = re.sub(r"\s+", " ", (content or "")).strip()
    if not clean or len(clean) < 3:
        raise MemoryValidationError("Memory content must be at least 3 characters.")
    if len(clean) > MAX_MEMORY_CHARS:
        clean = clean[:MAX_MEMORY_CHARS].rstrip()
    if contains_sensitive_secret(clean):
        raise MemoryValidationError(
            "Sensitive information (passwords, PINs, API keys, tokens, or card numbers) cannot be saved in EchoMind memory."
        )
    cat = (category or "context").strip().lower()
    if cat not in MEMORY_CATEGORIES:
        cat = "context"
    return clean, cat


async def _try_embed(text: str) -> bytes | None:
    try:
        vectors, _ = await ollama_client.generate_embeddings([text])
        if vectors and len(vectors[0]) > 0:
            return _normalize_vector_bytes(vectors[0])
    except Exception:
        pass
    return None


async def create_memory_for_user(
    user_id: str,
    content: str,
    category: str = "context",
    *,
    require_enabled: bool = True,
) -> dict[str, Any]:
    with database.get_db() as conn:
        if require_enabled and not database.get_memory_enabled(conn, user_id):
            raise PermissionError("Long-term memory is disabled. Enable Memory in Settings before saving memories.")
    clean, cat = validate_and_clean_memory(content, category)
    emb_blob = await _try_embed(clean)
    memory_id = f"mem_{uuid.uuid4().hex[:14]}"
    with database.get_db() as conn:
        return database.create_user_memory(conn, memory_id, user_id, cat, clean, emb_blob)


async def update_memory_for_user(
    user_id: str,
    memory_id: str,
    content: str,
    category: str | None = None,
) -> dict[str, Any] | None:
    cat_arg = category if category in MEMORY_CATEGORIES else None
    clean, resolved_cat = validate_and_clean_memory(content, cat_arg or "context")
    emb_blob = await _try_embed(clean)
    with database.get_db() as conn:
        return database.update_user_memory(
            conn,
            memory_id,
            user_id,
            cat_arg if category is not None else None,
            clean,
            emb_blob,
        )


def detect_memory_candidate(user_id: str, user_message: str) -> dict[str, str] | None:
    """Detect explicit personal preference/name/goal/language/interest/project statements eligible for user approval."""
    text = re.sub(r"\s+", " ", (user_message or "")).strip()
    if not text or len(text) < 8 or contains_sensitive_secret(text) or _TEMPORARY_DETAIL_RE.search(text):
        return None

    with database.get_db() as conn:
        if not database.get_memory_enabled(conn, user_id):
            return None
        existing = database.list_user_memories(conn, user_id)

    # Do not propose pure questions unless explicitly prefaced with "remember..."
    explicit_remember = re.match(
        r"^(?:please\s+)?remember\s+(?:that\s+)?(.+)$",
        text,
        re.IGNORECASE,
    )
    candidate_content = ""
    candidate_category = "context"

    if explicit_remember:
        clause = explicit_remember.group(1).strip().rstrip(".!?")
        clause = re.sub(r"^(?:I\s+am|I'm)\s+", "User is ", clause, flags=re.IGNORECASE)
        clause = re.sub(r"^my\s+", "User's ", clause, flags=re.IGNORECASE)
        clause = re.sub(r"^I\s+", "User ", clause, flags=re.IGNORECASE)
        candidate_content = clause[:200]
        if re.search(r"\b(?:name\s+is|call\s+me)\b", clause, re.IGNORECASE):
            candidate_category = "preferred_name"
        elif re.search(r"\b(?:programming\s+language|coding\s+language|practicing\s+(?:python|rust|javascript|typescript|java|go|c\+\+|sql))\b", clause, re.IGNORECASE):
            candidate_category = "programming_language"
        elif re.search(r"\b(?:learn|learning|study|studying|course|goal)\b", clause, re.IGNORECASE):
            candidate_category = "learning_goal"
        elif re.search(r"\b(?:interest|interested|hobby|hobbies|passion)\b", clause, re.IGNORECASE):
            candidate_category = "interest"
        elif re.search(r"\b(?:project|building|app|developing)\b", clause, re.IGNORECASE):
            candidate_category = "project"
        elif re.search(r"\b(?:explain|concise|simple|short|detailed|style|examples|tone|bullet)\b", clause, re.IGNORECASE):
            candidate_category = "style"
        else:
            candidate_category = "preference"
    elif not text.endswith("?"):
        name_m = re.search(
            r"\b(?:my\s+name\s+is|you\s+can\s+call\s+me|please\s+call\s+me|call\s+me)\s+([A-Za-z][A-Za-z0-9 _.-]{1,40})",
            text,
            re.IGNORECASE,
        )
        prog_m = re.search(
            r"\b(?:my\s+(?:favorite|preferred|main|target)\s+programming\s+language\s+is|i\s+am\s+practicing|i'm\s+practicing)\s+([^.!?\n]{2,60})",
            text,
            re.IGNORECASE,
        )
        learn_m = re.search(
            r"\b(?:I\s+am|I'm|currently|my\s+goal\s+is\s+to)\s+(?:learning|studying|learn)\s+([^.!?\n]{2,90})",
            text,
            re.IGNORECASE,
        )
        proj_m = re.search(
            r"\b(?:I\s+am\s+building|I'm\s+building|I'm\s+working\s+on|my\s+project\s+is)\s+([^.!?\n]{3,90})",
            text,
            re.IGNORECASE,
        )
        interest_m = re.search(
            r"\b(?:I\s+am\s+interested\s+in|I'm\s+interested\s+in|my\s+(?:hobby|hobbies|interest|interests)\s+(?:is|are|include))\s+([^.!?\n]{3,90})",
            text,
            re.IGNORECASE,
        )
        style_m = re.search(
            r"\b(?:explain\s+(?:things\s+)?(?:in\s+)?simple\s+words|prefer\s+(?:short|concise|step-by-step|detailed|simple|bullet)\s+[^.!?\n]{0,60}|prefer\s+examples?\s+in\s+[^.!?\n]{2,40})\b",
            text,
            re.IGNORECASE,
        )
        pref_m = re.search(
            r"\bI\s+prefer\s+([^.!?\n]{3,80})",
            text,
            re.IGNORECASE,
        )

        if name_m:
            raw_name = name_m.group(1).strip().rstrip(".!,")
            candidate_content = f"User's preferred name is {raw_name}"
            candidate_category = "preferred_name"
        elif prog_m:
            candidate_content = f"User is practicing {prog_m.group(1).strip()}"
            candidate_category = "programming_language"
        elif learn_m:
            candidate_content = f"User is learning {learn_m.group(1).strip()}"
            candidate_category = "learning_goal"
        elif proj_m:
            candidate_content = f"User is working on {proj_m.group(1).strip()}"
            candidate_category = "project"
        elif interest_m:
            candidate_content = f"User is interested in {interest_m.group(1).strip()}"
            candidate_category = "interest"
        elif style_m:
            candidate_content = f"Preferred communication style: {style_m.group(0).strip()}"
            candidate_category = "style"
        elif pref_m:
            candidate_content = f"User prefers {pref_m.group(1).strip()}"
            candidate_category = "preference"

    if not candidate_content:
        return None

    try:
        clean_cand, clean_cat = validate_and_clean_memory(candidate_content, candidate_category)
    except MemoryValidationError:
        return None

    # Deduplicate against already-stored memories for this user
    cand_tokens = _tokenize(clean_cand)
    for item in existing:
        ex_text = str(item["content"])
        if ex_text.lower() == clean_cand.lower():
            return None
        ex_tokens = _tokenize(ex_text)
        if cand_tokens and ex_tokens:
            overlap = len(cand_tokens & ex_tokens) / max(len(cand_tokens), len(ex_tokens))
            if overlap >= 0.78:
                return None

    return {
        "category": clean_cat,
        "categoryLabel": MEMORY_CATEGORIES[clean_cat],
        "content": clean_cand,
    }


async def retrieve_relevant_memories(
    user_id: str,
    query: str,
    top_k: int = 3,
) -> list[dict[str, Any]]:
    """Retrieve strictly relevant saved memories for this user; empty if disabled or unrelated."""
    clean_query = (query or "").strip()
    if not clean_query or _CASUAL_GREETING_RE.match(clean_query):
        return []

    with database.get_db() as conn:
        if not database.get_memory_enabled(conn, user_id):
            return []
        rows = database.get_user_memories_for_retrieval(conn, user_id)

    if not rows:
        return []

    q_arr: np.ndarray | None = None
    try:
        vectors, _ = await ollama_client.generate_embeddings([clean_query])
        if vectors and len(vectors[0]) > 0:
            arr = np.asarray(vectors[0], dtype=np.float32)
            norm = float(np.linalg.norm(arr))
            if norm > 0.0:
                q_arr = arr / norm
    except Exception:
        q_arr = None

    q_tokens = _tokenize(clean_query)
    is_name_query = bool(_NAME_QUERY_RE.search(clean_query))
    is_lang_query = bool(_LANG_QUERY_RE.search(clean_query))
    is_progression = bool(_PROGRESSION_QUERY_RE.search(clean_query))
    is_style_relevant = bool(_STYLE_QUERY_RE.search(clean_query))

    scored: list[tuple[float, dict[str, Any]]] = []
    for row in rows:
        mem_text = str(row["content"])
        mem_cat = str(row["category"])
        mem_tokens = _tokenize(mem_text)

        sem_sim = 0.0
        blob = row["embedding_blob"]
        if q_arr is not None and blob:
            emb = np.frombuffer(blob, dtype=np.float32)
            if emb.shape == q_arr.shape:
                sem_sim = max(0.0, float(np.dot(emb, q_arr)))

        lex_score = 0.0
        if q_tokens and mem_tokens:
            overlap = len(q_tokens & mem_tokens)
            if overlap > 0:
                lex_score = min(1.0, overlap / max(1, min(len(q_tokens), len(mem_tokens))))

        # Hybrid score works smoothly with local embeddings AND degrades cleanly offline without embeddings
        if q_arr is not None and blob:
            score = sem_sim * 0.72 + lex_score * 0.28
        else:
            score = lex_score

        if is_name_query and mem_cat == "preferred_name":
            score += 0.45
        elif is_lang_query and mem_cat in ("programming_language", "learning_goal"):
            score += 0.24
        elif is_progression and mem_cat in ("learning_goal", "programming_language", "project"):
            score += 0.26
        elif is_style_relevant and mem_cat == "style" and (sem_sim >= 0.16 or lex_score > 0):
            score += 0.14

        if score >= 0.24:
            scored.append(
                (
                    score,
                    {
                        "id": str(row["id"]),
                        "category": mem_cat,
                        "categoryLabel": MEMORY_CATEGORIES.get(mem_cat, "Context"),
                        "content": mem_text,
                        "score": round(score, 3),
                    },
                )
            )

    scored.sort(key=lambda item: item[0], reverse=True)
    chosen: list[dict[str, Any]] = []
    char_budget = 550
    used = 0
    for _sc, item in scored[: top_k * 2]:
        if len(chosen) >= top_k:
            break
        if chosen and used + len(item["content"]) > char_budget:
            continue
        chosen.append(item)
        used += len(item["content"])
    return chosen


def select_conversation_window(
    stored_history: list[dict[str, str]],
    current_query: str,
) -> tuple[list[dict[str, str]], list[str]]:
    """Keep recent active turns bounded while recalling relevant older snippets if thread is long."""
    if not stored_history:
        return [], []

    recent: list[dict[str, str]] = []
    char_count = 0
    for msg in reversed(stored_history):
        content = str(msg.get("content") or "").strip()
        role = str(msg.get("role") or "").strip().lower()
        if not content or role not in ("user", "assistant"):
            continue
        msg_len = len(content)
        if recent and (len(recent) >= MAX_RECENT_WINDOW_MESSAGES or char_count + msg_len > MAX_RECENT_WINDOW_CHARS):
            break
        recent.append({"role": role, "content": content})
        char_count += msg_len
    recent.reverse()
    while len(recent) > 1 and recent[0]["role"] == "assistant":
        recent.pop(0)

    older_count = len(stored_history) - len(recent)
    if older_count <= 0:
        return recent, []

    q_tokens = _tokenize(current_query)
    if not q_tokens:
        return recent, []

    matches: list[tuple[int, str]] = []
    for old_msg in stored_history[:older_count]:
        content = (old_msg.get("content") or "").strip()
        if not content:
            continue
        hits = len(q_tokens & _tokenize(content))
        if hits >= 1:
            role_lbl = "User" if old_msg.get("role") == "user" else "EchoMind"
            snippet = content[:240] + ("..." if len(content) > 240 else "")
            matches.append((hits, f"{role_lbl}: {snippet}"))

    matches.sort(key=lambda item: item[0], reverse=True)
    return recent, [txt for _h, txt in matches[:2]]


def retrieve_prior_thread_context(
    user_id: str,
    exclude_conversation_id: str,
    query: str,
) -> list[str]:
    """Pull concise prior conversation snippets strictly for this user when relevant."""
    clean_query = (query or "").strip()
    if not clean_query or _CASUAL_GREETING_RE.match(clean_query):
        return []

    explicit_cue = bool(_PRIOR_CHAT_CUE_RE.search(clean_query))
    if not explicit_cue:
        # Never allow turns from unrelated older chats to contaminate a new or active conversation
        return []
    q_tokens = _tokenize(clean_query)

    with database.get_db() as conn:
        if not database.get_memory_enabled(conn, user_id):
            return []
        prior_turns = database.list_prior_conversation_turns(conn, user_id, exclude_conversation_id)

    if not prior_turns:
        return []

    scored: list[tuple[float, str]] = []
    for turn in prior_turns:
        content = str(turn["content"]).strip()
        if not content:
            continue
        t_tokens = _tokenize(content)
        overlap = len(q_tokens & t_tokens)
        if explicit_cue and overlap == 0 and turn["role"] == "user":
            score = 0.25
        elif overlap >= 2 or (explicit_cue and overlap >= 1):
            score = float(overlap)
        else:
            continue
        snippet = content[:220] + ("..." if len(content) > 220 else "")
        scored.append((score, f"[{turn['title']}] {turn['role'].capitalize()}: {snippet}"))

    scored.sort(key=lambda item: item[0], reverse=True)
    return [s for _sc, s in scored[:2]]


def format_memory_context_block(
    memories: list[dict[str, Any]],
    earlier_snippets: list[str],
    prior_thread_snippets: list[str],
    conversation_summary: str = "",
) -> str:
    """Compose factual, anti-hallucination personalization block for system instructions."""
    parts: list[str] = []
    if memories:
        lines = [f"- [{m['categoryLabel']}] {m['content']}" for m in memories]
        parts.append(
            "USER-APPROVED LONG-TERM MEMORY (apply these naturally in your answer without repeatedly announcing "
            "that you remember them, unless the user directly asks what you know about them; never invent details "
            "not listed here):\n" + "\n".join(lines)
        )
    if conversation_summary.strip():
        parts.append("CONVERSATION SUMMARY (earlier context from this chat):\n" + conversation_summary.strip())
    if earlier_snippets:
        parts.append("EARLIER IN THIS CONVERSATION:\n" + "\n".join(f"- {s}" for s in earlier_snippets))
    if prior_thread_snippets:
        parts.append("RELEVANT PREVIOUS CONVERSATION CONTEXT:\n" + "\n".join(f"- {s}" for s in prior_thread_snippets))
    return "\n\n".join(parts)


_SUMMARY_LOCKS: dict[str, Any] = {}


async def refresh_conversation_summary(
    conversation_id: str,
    user_id: str,
    target_model: str,
    *,
    force: bool = False,
) -> dict[str, Any] | None:
    """Create or update a concise factual summary of the conversation locally via Ollama."""
    import asyncio

    lock = _SUMMARY_LOCKS.setdefault(conversation_id, asyncio.Lock())
    if lock.locked() and not force:
        return None

    async with lock:
        with database.get_db() as conn:
            conv = database.get_user_conversation(conn, conversation_id, user_id)
            if not conv:
                return None
            meta = database.get_conversation_summary_meta(conn, conversation_id, user_id)

        msgs = [m for m in conv.get("messages", []) if str(m.get("content") or "").strip()]
        msg_count = len(msgs)
        if not force and msg_count < 4:
            return None
        if not force and meta["summary"] and (msg_count - meta["summaryMsgCount"] < 4):
            return None

        recent_slice = msgs[-12:]
        transcript = "\n".join(
            f"{m['role'].capitalize()}: {str(m['content'])[:450]}"
            for m in recent_slice
        )
        prior_sum = f"Previous summary:\n{meta['summary']}\n\n" if meta["summary"] else ""
        sys_msg = (
            "You summarize conversations factually in 3 to 5 concise bullet points. "
            "State only topics discussed, key answers/code/decisions, and the user's stated goal. "
            "Never invent details."
        )
        user_msg = f"{prior_sum}Conversation messages:\n{transcript}\n\nWrite a concise factual summary:"
        try:
            res = await ollama_client.generate_chat_reply(
                [{"role": "system", "content": sys_msg}, {"role": "user", "content": user_msg}],
                target_model,
                num_predict=220,
                temperature=0.15,
            )
            summary_txt = res["reply"].strip()
            if not summary_txt:
                return None
            with database.get_db() as conn:
                return database.set_conversation_summary(conn, conversation_id, user_id, summary_txt, msg_count)
        except Exception:
            return None
