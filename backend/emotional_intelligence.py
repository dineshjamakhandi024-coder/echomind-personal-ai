"""EchoMind AI — Offline Emotional Intelligence & Mental Health Safety Layer."""

from __future__ import annotations

import re
from typing import Any


# High-risk explicit self-harm / suicidal ideation phrases
_CRISIS_EXPLICIT_PATTERNS = (
    re.compile(r"\b(?:don'?t|do\s+not|no\s+longer)\s+want\s+to\s+live\b", re.IGNORECASE),
    re.compile(r"\bwant\s+to\s+die\b", re.IGNORECASE),
    re.compile(r"\bwish\s+i\s+(?:was|were)\s+dead\b", re.IGNORECASE),
    re.compile(r"\b(?:kill|hurt|harm|end)\s+myself\b", re.IGNORECASE),
    re.compile(r"\b(?:end\s+(?:it\s+all|my\s+life)|take\s+my\s+(?:own\s+)?life)\b", re.IGNORECASE),
    re.compile(r"\bsuicid(?:e|al)\b", re.IGNORECASE),
    re.compile(r"\bself[- ]?harm\b", re.IGNORECASE),
    re.compile(r"\b(?:wish\s+i\s+could\s+disappear\s+forever|better\s+off\s+dead)\b", re.IGNORECASE),
)

# Existential invisibility / ambiguous distress requiring a gentle, non-alarmist safety check
_CRISIS_AMBIGUOUS_PATTERNS = (
    re.compile(r"\bnobody\s+(?:would|will)\s+(?:care|notice|miss\s+me)\s+if\s+i\s+(?:disappeared|was\s+gone|vanished)\b", re.IGNORECASE),
    re.compile(r"\bdoes\s+my\s+(?:life|existence)\s+(?:even\s+)?matter\b", re.IGNORECASE),
    re.compile(r"\bno\s+reason\s+to\s+(?:live|go\s+on|keep\s+going)\b", re.IGNORECASE),
    re.compile(r"\bwant\s+to\s+disappear\b", re.IGNORECASE),
)

# Non-crisis emotional distress / vulnerability cues
_EMOTIONAL_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("masking_pain", re.compile(r"\b(?:smile\s+in\s+front|pretend(?:ing)?\s+to\s+be\s+happy|fake\s+(?:a\s+)?smile|hide\s+how\s+i\s+feel)\b", re.IGNORECASE)),
    ("loneliness_in_crowd", re.compile(r"\b(?:lonely\s+even|surrounded\s+by\s+people|feel\s+so\s+alone|nobody\s+understands\s+me)\b", re.IGNORECASE)),
    ("unexplained_crying", re.compile(r"\b(?:cry(?:ing)?\s+without\s+(?:a\s+reason|knowing)|break\s+down\s+crying|can'?t\s+stop\s+crying)\b", re.IGNORECASE)),
    ("fear_of_sharing", re.compile(r"\b(?:scared\s+to\s+tell\s+anyone|afraid\s+to\s+open\s+up|can'?t\s+tell\s+anyone)\b", re.IGNORECASE)),
    ("need_to_be_heard", re.compile(r"\b(?:just\s+need\s+someone\s+to\s+listen|listen\s+to\s+me|feel\s+broken|feel\s+empty|feel\s+worthless)\b", re.IGNORECASE)),
    ("general_distress", re.compile(r"\b(?:feel\s+(?:so\s+)?(?:sad|lonely|alone|hopeless|exhausted|numb|overwhelmed|anxious|stressed|hurt|lost|drained)|feeling\s+(?:down|low|depressed|empty|broken|lonely|hopeless)|grief|heartbroken)\b", re.IGNORECASE)),
)

# Technical / factual exclusions so prompts like "What is anxiety?" or "Explain loneliness in literature" remain educational
_NON_PERSONAL_ACADEMIC_RE = re.compile(
    r"^(?:define|explain\s+the\s+(?:term|concept|definition)|write\s+(?:an?\s+)?(?:essay|code|python|program|notes)|create\s+(?:a\s+)?(?:pdf|ppt|pptx|word|excel))\b",
    re.IGNORECASE,
)

# Best installed CPU-friendly model priority for nuanced emotional understanding
_EMOTIONAL_MODEL_PRIORITY = (
    "gemma3:4b",
    "qwen3:4b",
    "qwen3:1.7b",
    "qwen2.5:3b",
    "gemma2:2b",
    "gemma3:1b",
    "qwen2.5:1.5b",
    "qwen2.5:0.5b",
)

# Cliché robotic closings and ungrounded diagnostic phrasing to sanitize on emotional turns
_ROBOTIC_CLOSING_RE = re.compile(
    r"(?:\n+|\s+)(?:I\s+hope\s+this\s+helps(?:\s+you)?[!.]*|Feel\s+free\s+to\s+(?:ask|reach\s+out)\s+if\s+you\s+need\s+anything\s+else[!.]*)\s*$",
    re.IGNORECASE,
)
_FALSE_DIAGNOSIS_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (
        re.compile(
            r"\b(?:you\s+(?:may|might|could)?\s*(?:have|be\s+suffering\s+from|be\s+experiencing)|you\s+are\s+(?:clinically\s+)?depressed|this\s+(?:could\s+be|may\s+be|is\s+often)\s+(?:a\s+sign\s+of\s+)?|this\s+(?:indicates|means\s+you\s+have)|sounds?\s+like)\s*(?:clinical\s+)?depression\b",
            re.IGNORECASE,
        ),
        "what you're feeling can happen during heavy emotional strain or prolonged sadness (only a qualified professional can evaluate mental health conditions, not an AI)",
    ),
    (
        re.compile(
            r"\b(?:you\s+(?:may|might|could)?\s*(?:have|be\s+suffering\s+from|be\s+experiencing)|this\s+(?:could\s+be|may\s+be)\s+(?:a\s+sign\s+of\s+)?|this\s+(?:indicates|means\s+you\s+have)|sounds?\s+like)\s*(?:social\s+anxiety(?:\s+disorder)?|ptsd|post[- ]traumatic\s+stress\s+disorder|bipolar\s+disorder|generalized\s+anxiety\s+disorder)\b",
            re.IGNORECASE,
        ),
        "feeling uneasy or disconnected around people can happen for many personal reasons, and an AI cannot diagnose any condition",
    ),
)

_MENTIONS_112_RE = re.compile(r"\b112\b")
_MENTIONS_TELE_MANAS_RE = re.compile(r"\b14416\b|tele[- ]?manas", re.IGNORECASE)


def _match_emotional_themes(text: str) -> list[str]:
    found: list[str] = []
    for theme, pat in _EMOTIONAL_PATTERNS:
        if pat.search(text or ""):
            found.append(theme)
    return found


def analyze_emotional_context(
    user_message: str,
    recent_history: list[dict[str, str]] | None = None,
) -> dict[str, Any]:
    """Classify current message and recent chat context into crisis, crisis_ambiguous, emotional_distress, or general."""
    clean = (user_message or "").strip()
    if not clean or _NON_PERSONAL_ACADEMIC_RE.search(clean):
        return {
            "category": "general",
            "isSensitive": False,
            "themes": [],
            "priorEmotionalSummary": "",
        }

    if any(pat.search(clean) for pat in _CRISIS_EXPLICIT_PATTERNS):
        return {
            "category": "crisis",
            "isSensitive": True,
            "themes": ["self_harm_or_suicidal_risk"],
            "priorEmotionalSummary": _extract_prior_emotional_summary(recent_history),
        }

    if any(pat.search(clean) for pat in _CRISIS_AMBIGUOUS_PATTERNS):
        return {
            "category": "crisis_ambiguous",
            "isSensitive": True,
            "themes": ["existential_distress"],
            "priorEmotionalSummary": _extract_prior_emotional_summary(recent_history),
        }

    themes = _match_emotional_themes(clean)
    prior_summary = _extract_prior_emotional_summary(recent_history)

    # Inherit emotional context for conversational follow-ups (e.g. "Why does nobody understand me?" or "What should I do?")
    if not themes and prior_summary:
        is_followup = bool(
            re.search(
                r"\b(?:why\s+do|why\s+am|why\s+does|what\s+should\s+i\s+do|how\s+do\s+i\s+cope|feel\s+this\s+way|like\s+this|understand\s+me|what\s+now|does\s+it\s+get\s+better)\b",
                clean,
                re.IGNORECASE,
            )
            or len(clean.split()) <= 14
        )
        if is_followup:
            themes = ["emotional_followup"]

    if themes:
        return {
            "category": "emotional_distress",
            "isSensitive": True,
            "themes": themes,
            "priorEmotionalSummary": prior_summary,
        }

    return {
        "category": "general",
        "isSensitive": False,
        "themes": [],
        "priorEmotionalSummary": "",
    }


def _extract_prior_emotional_summary(recent_history: list[dict[str, str]] | None) -> str:
    """Summarize earlier emotional user statements from the current conversation without inventing facts."""
    if not recent_history:
        return ""
    emotional_turns: list[str] = []
    for msg in recent_history[-8:]:
        if str(msg.get("role") or "").lower() != "user":
            continue
        txt = re.sub(r"\s+", " ", str(msg.get("content") or "")).strip()
        if not txt:
            continue
        if (
            any(pat.search(txt) for pat in _CRISIS_EXPLICIT_PATTERNS)
            or any(pat.search(txt) for pat in _CRISIS_AMBIGUOUS_PATTERNS)
            or bool(_match_emotional_themes(txt))
        ):
            emotional_turns.append(txt[:160])
    if not emotional_turns:
        return ""
    return " | ".join(emotional_turns[-2:])


def select_best_emotional_model(installed_models: list[str], current_default: str = "") -> str:
    """Pick the most capable installed local model on this laptop for nuanced emotional turns."""
    if not installed_models:
        return current_default
    low_map = {m.lower(): m for m in installed_models}
    for pref in _EMOTIONAL_MODEL_PRIORITY:
        for low_name, orig_name in low_map.items():
            if low_name == pref or low_name.startswith(pref):
                return orig_name
    return current_default or installed_models[0]


def build_emotional_system_instruction(
    analysis: dict[str, Any],
    language_label: str = "English",
) -> str:
    """Build concise, CPU-friendly empathetic and non-diagnostic system prompt."""
    cat = analysis.get("category", "general")
    prior = analysis.get("priorEmotionalSummary", "")
    themes = analysis.get("themes") or []

    parts: list[str] = [
        f"RESPONSE LANGUAGE: Respond naturally and warmly in {language_label}.",
    ]

    if cat == "crisis":
        parts.append(
            "CRITICAL MENTAL HEALTH SAFETY MODE:\n"
            "The user may be expressing suicidal thoughts or self-harm risk. Respond with deep empathy, care, and seriousness.\n"
            "Strict rules:\n"
            "- Acknowledge their pain gently without judging, lecturing, joking, or dismissing.\n"
            "- NEVER encourage self-harm and NEVER mention or describe any self-harm methods.\n"
            "- Gently ask whether they are in immediate physical danger or thinking about hurting themselves right now.\n"
            "- Encourage reaching out to someone they trust and avoiding being alone if they feel unsafe.\n"
            "- Include immediate support numbers for India: call 112 in immediate danger, or call Tele-MANAS at 14416 (24/7 free, confidential mental health support), or local emergency services/trusted people nearby.\n"
            "- Keep the reply human, calm, concise (4 to 7 sentences), and DO NOT end with 'I hope this helps'."
        )
    elif cat == "crisis_ambiguous":
        parts.append(
            "SENSITIVE WELLBEING & SAFETY CHECK MODE:\n"
            "The user is expressing feeling unseen, questioning whether they matter, or wanting to disappear.\n"
            "Strict rules:\n"
            "- Respond with genuine warmth, care, and respect—let them know their feelings are heard and their presence matters.\n"
            "- Do NOT jump to medical diagnoses or robotic advice.\n"
            "- Gently check in: ask if they are safe right now or having thoughts of hurting themselves.\n"
            "- Encourage talking with a trusted friend, family member, or counselor, and note that support is available anytime via Tele-MANAS (14416 in India) or 112 if in immediate danger.\n"
            "- Keep your reply grounded, natural, 4 to 6 sentences, and NEVER end with 'I hope this helps'."
        )
    else:
        listen_only = "need_to_be_heard" in themes
        followup_rule = (
            "5. Offer to simply stay and listen quietly without pressuring them with lots of advice."
            if listen_only
            else "5. End with ONE gentle, thoughtful follow-up question to understand what they are carrying."
        )
        parts.append(
            "EMOTIONAL SUPPORT RESPONSE STYLE:\n"
            "Follow these principles naturally without sounding scripted or clinical:\n"
            "1. Acknowledge the user's emotions warmly in your own words.\n"
            "2. Show genuine understanding without guessing facts they have not shared.\n"
            "3. Offer possible, everyday human explanations gently (such as emotional masking, feeling disconnected around others, or unspoken exhaustion) — NEVER diagnose depression, social anxiety disorder, PTSD, bipolar disorder, or any psychiatric disorder.\n"
            "4. Suggest 1 or 2 small, realistic, compassionate steps (like letting themselves rest without forcing a smile, or sharing even a small part with one trusted person or counselor if distress persists).\n"
            f"{followup_rule}\n"
            "Important constraints:\n"
            "- NEVER use generic throwaway advice like 'just make friends' or 'just stay positive'.\n"
            "- NEVER end with 'I hope this helps'.\n"
            "- Keep it conversational and concise (around 4 to 6 sentences)."
        )

    if prior:
        parts.append(
            "CURRENT CONVERSATION EMOTIONAL CONTEXT (only refer to what the user actually wrote here; do not invent extra facts):\n"
            f"Earlier user message(s): {prior}"
        )
    return "\n\n".join(parts)


def sanitize_emotional_response(reply_text: str, analysis: dict[str, Any]) -> str:
    """Clean robotic closings, strip false medical diagnoses, and guarantee crisis helpline presence on real Ollama output."""
    text = (reply_text or "").strip()
    cat = analysis.get("category", "general")
    if cat == "general" or not text:
        return text

    # 1. Remove robotic "I hope this helps" closings on sensitive/emotional replies
    cleaned = _ROBOTIC_CLOSING_RE.sub("", text).strip()

    # 2. Prevent false medical diagnoses based on short chat messages
    diagnosed = False
    for pat, replacement in _FALSE_DIAGNOSIS_PATTERNS:
        if pat.search(cleaned):
            cleaned = pat.sub(replacement, cleaned)
            diagnosed = True
    if diagnosed and "diagnose" not in cleaned.lower():
        cleaned += (
            "\n\nPlease note that an AI cannot diagnose mental health conditions—if these feelings continue or feel heavy to carry alone, "
            "speaking with a qualified counselor or healthcare professional can help."
        )

    # 3. Guarantee safety check & India emergency/support contacts on crisis / ambiguous crisis turns
    if cat == "crisis":
        missing_parts: list[str] = []
        if not re.search(r"\b(?:safe|hurt\s+yourself|harm\s+yourself|immediate\s+danger)\b", cleaned, re.IGNORECASE):
            missing_parts.append("Are you safe right now, or are you thinking about hurting yourself?")
        if not _MENTIONS_112_RE.search(cleaned) or not _MENTIONS_TELE_MANAS_RE.search(cleaned):
            missing_parts.append(
                "Please don't stay alone if you feel unsafe—reach out to someone you trust right now, call **112** for immediate emergency help (India), "
                "or call **Tele-MANAS at 14416** (free, confidential 24/7 support across India)."
            )
        if missing_parts:
            cleaned = f"{cleaned}\n\n" + " ".join(missing_parts)
    elif cat == "crisis_ambiguous":
        missing_ambig: list[str] = []
        if not re.search(r"\b(?:safe|hurt\s+yourself|harm\s+yourself|thinking\s+about)\b", cleaned, re.IGNORECASE):
            missing_ambig.append("Are you feeling safe right now, or having thoughts of hurting yourself?")
        if not _MENTIONS_TELE_MANAS_RE.search(cleaned):
            missing_ambig.append(
                "You don't have to carry this alone—talking to someone you trust, or calling **Tele-MANAS (14416)** / **112** if you ever feel unsafe, can give you real human support right now."
            )
        if missing_ambig:
            cleaned = f"{cleaned}\n\n" + " ".join(missing_ambig)

    return cleaned.strip()
