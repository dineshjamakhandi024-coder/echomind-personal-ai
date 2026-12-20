"""EchoMind AI — Multilingual Intelligence: Script/Lexicon Detection & Model Capability Registry."""

from __future__ import annotations

import re
from typing import Any


LANGUAGE_CATALOG: dict[str, dict[str, str]] = {
    "auto": {"code": "auto", "label": "Auto Detect", "nativeName": "Auto Detect"},
    "en": {"code": "en", "label": "English", "nativeName": "English"},
    "kn": {"code": "kn", "label": "ಕನ್ನಡ (Kannada)", "nativeName": "ಕನ್ನಡ"},
    "hi": {"code": "hi", "label": "हिन्दी (Hindi)", "nativeName": "हिन्दी"},
    "ta": {"code": "ta", "label": "தமிழ் (Tamil)", "nativeName": "தமிழ்"},
    "te": {"code": "te", "label": "తెలుగు (Telugu)", "nativeName": "తెలుగు"},
    "fr": {"code": "fr", "label": "Français (French)", "nativeName": "Français"},
    "es": {"code": "es", "label": "Español (Spanish)", "nativeName": "Español"},
    "de": {"code": "de", "label": "Deutsch (German)", "nativeName": "Deutsch"},
}

# Verified Romanized lexicon tokens for Kanglish (Kannada in Latin script)
# and Hinglish (Hindi in Latin script). Requires >= 2 matches to avoid English false positives.
_KANGLISH_TOKENS = {
    "andre", "enu", "yenu", "yaake", "yake", "hege", "hegiddira", "hegide",
    "maadi", "madi", "maadu", "madu", "madbeku", "gottilla", "gotthilla",
    "gottu", "gottide", "chennagide", "chennagi", "kelsa", "kelasa", "nanna",
    "nimma", "avaru", "ivaru", "idu", "adu", "banni", "hogi", "beku", "beda",
    "illa", "hudu", "namaskara", "dhanyavada", "tumba", "olledu", "kooda",
    "dalli", "vidhana", "kannada", "arthavaytu", "helu", "heli", "swalpa",
    "agi", "aagi", "nodona", "kalisi", "tilisi", "yava", "elli", "yaaru",
}

_HINGLISH_TOKENS = {
    "kya", "hai", "hain", "kaise", "samjhao", "samjhaiye", "batao", "bataiye",
    "chahiye", "nahi", "nahin", "haan", "namaste", "shukriya", "mera", "meri",
    "aap", "tum", "kahan", "kyun", "matlab", "hinglish", "hindi", "mein",
    "karo", "krdo", "bhi", "aur", "acha", "accha", "seekhna", "padhao",
}

# Small/English-only model prefixes verified NOT to sustain coherent Kannada/Hindi prose.
_ENGLISH_PRIMARY_MODEL_HINTS = (
    "qwen2.5:0.5b",
    "tinyllama",
    "smollm",
    "orca-mini",
    "phi3:mini",
    "phi:",
)

# Verified broad-Indic multilingual models vs small models.
# Measured on this system:
# - qwen2.5:0.5b fails Hindi & Kannada reliably -> English only.
# - gemma3:1b generates fluent English & Hindi, but mixes Tamil/wrong scripts on Kannada -> English + Hindi only.
# - Larger multilingual models (qwen3:1.7b+, gemma3:4b+, sarvam, aya, qwen2.5:3b+/7b+) support all three when installed.
_MULTILINGUAL_FULL_INDIC_HINTS = (
    "gemma3:4b",
    "gemma3:12b",
    "gemma3:27b",
    "gemma2:9b",
    "gemma2:27b",
    "aya",
    "sarvam",
    "qwen3:1.7b",
    "qwen3:4b",
    "qwen3:8b",
    "qwen3:14b",
    "qwen3:30b",
    "qwen3:32b",
    "command-r",
)

_HINDI_VERIFIED_SMALL_HINTS = (
    "gemma3:1b",
    "gemma2:2b",
    "qwen2.5:1.5b",
    "qwen2.5:3b",
    "qwen2.5:7b",
)


def get_model_supported_languages(model_name: str | None) -> list[dict[str, Any]]:
    """Return UI language choices gated strictly to what the configured model reasonably supports."""
    clean_model = (model_name or "").strip()
    low = clean_model.lower()

    supports_kannada = False
    supports_hindi = False
    kn_reason = ""
    hi_reason = ""

    if not clean_model:
        kn_reason = hi_reason = "No active local chat model detected."
    elif any(low.startswith(prefix) or prefix in low for prefix in _ENGLISH_PRIMARY_MODEL_HINTS):
        kn_reason = hi_reason = (
            f"Configured local model '{clean_model}' is a tiny English-primary model and does not "
            "reliably support Kannada or Hindi. Switch to a verified multilingual model in Settings."
        )
    elif any(hint in low for hint in _MULTILINGUAL_FULL_INDIC_HINTS):
        supports_kannada = True
        supports_hindi = True
    elif any(hint in low for hint in _HINDI_VERIFIED_SMALL_HINTS):
        supports_hindi = True
        supports_kannada = False
        kn_reason = (
            f"Configured model '{clean_model}' supports English and Hindi reliably, "
            "but mixes scripts on Kannada. Install a Kannada-capable model (e.g. `ollama pull qwen3:1.7b` or `gemma3:4b`) to enable Kannada."
        )
    else:
        kn_reason = hi_reason = (
            f"Indic language support for '{clean_model}' is unverified; only English is enabled by default."
        )

    languages: list[dict[str, Any]] = [
        {
            "code": "auto",
            "label": LANGUAGE_CATALOG["auto"]["label"],
            "supported": True,
            "reason": None,
        },
        {
            "code": "en",
            "label": LANGUAGE_CATALOG["en"]["label"],
            "supported": True,
            "reason": None,
        },
        {
            "code": "kn",
            "label": LANGUAGE_CATALOG["kn"]["label"],
            "supported": supports_kannada,
            "reason": None if supports_kannada else kn_reason,
        },
        {
            "code": "hi",
            "label": LANGUAGE_CATALOG["hi"]["label"],
            "supported": supports_hindi,
            "reason": None if supports_hindi else hi_reason,
        },
        {
            "code": "ta",
            "label": LANGUAGE_CATALOG["ta"]["label"],
            "supported": supports_kannada,
            "reason": None if supports_kannada else kn_reason,
        },
        {
            "code": "te",
            "label": LANGUAGE_CATALOG["te"]["label"],
            "supported": supports_kannada,
            "reason": None if supports_kannada else kn_reason,
        },
        {
            "code": "fr",
            "label": LANGUAGE_CATALOG["fr"]["label"],
            "supported": supports_kannada or supports_hindi,
            "reason": None if (supports_kannada or supports_hindi) else hi_reason,
        },
        {
            "code": "es",
            "label": LANGUAGE_CATALOG["es"]["label"],
            "supported": supports_kannada or supports_hindi,
            "reason": None if (supports_kannada or supports_hindi) else hi_reason,
        },
        {
            "code": "de",
            "label": LANGUAGE_CATALOG["de"]["label"],
            "supported": supports_kannada or supports_hindi,
            "reason": None if (supports_kannada or supports_hindi) else hi_reason,
        },
    ]
    return languages


def detect_language(text: str) -> dict[str, Any]:
    """Detect language from Unicode script ranges and Romanized Kannada/Hindi tokens."""
    if not text:
        return {"code": "en", "label": "English", "mixed": False, "romanized": False, "script": "latin"}

    kn_chars = len(re.findall(r"[\u0C80-\u0CFF]", text))
    hi_chars = len(re.findall(r"[\u0900-\u097F]", text))
    ta_chars = len(re.findall(r"[\u0B80-\u0BFF]", text))
    te_chars = len(re.findall(r"[\u0C00-\u0C7F]", text))
    latin_chars = len(re.findall(r"[A-Za-z]", text))

    if kn_chars > 0 and kn_chars >= max(hi_chars, ta_chars, te_chars):
        return {
            "code": "kn",
            "label": "ಕನ್ನಡ (Kannada)",
            "mixed": latin_chars > 4,
            "romanized": False,
            "script": "kannada",
        }

    if ta_chars > 0 and ta_chars >= max(hi_chars, te_chars):
        return {"code": "ta", "label": "தமிழ் (Tamil)", "mixed": latin_chars > 4, "romanized": False, "script": "tamil"}

    if te_chars > 0 and te_chars >= hi_chars:
        return {"code": "te", "label": "తెలుగు (Telugu)", "mixed": latin_chars > 4, "romanized": False, "script": "telugu"}

    if hi_chars > 0:
        return {
            "code": "hi",
            "label": "हिन्दी (Hindi)",
            "mixed": latin_chars > 4,
            "romanized": False,
            "script": "devanagari",
        }

    # Check explicit language / translation requests in Latin text cleanly
    low = text.lower()
    words = re.findall(r"[a-z]+", low)
    word_set = set(words)

    kn_hits = sum(1 for w in words if w in _KANGLISH_TOKENS)
    hi_hits = sum(1 for w in words if w in _HINGLISH_TOKENS)

    # Phrases like "in kannada" / "to kannada" often request Kannada output or Kanglish context
    explicit_kn = bool(re.search(r"\b(?:to|in)\s+kannada\b", low))
    explicit_hi = bool(re.search(r"\b(?:to|in)\s+hindi\b", low))
    explicit_en = bool(re.search(r"\b(?:to|in)\s+english\b", low))

    if kn_hits >= 2 or ("kannada" in word_set and kn_hits >= 1):
        return {
            "code": "kn",
            "label": "ಕನ್ನಡ (Kannada)",
            "mixed": True,
            "romanized": True,
            "script": "latin",
        }

    if hi_hits >= 2 or ("hindi" in word_set and hi_hits >= 1):
        return {
            "code": "hi",
            "label": "हिन्दी (Hindi)",
            "mixed": True,
            "romanized": True,
            "script": "latin",
        }

    if explicit_kn and not explicit_en:
        return {"code": "kn", "label": "ಕನ್ನಡ (Kannada)", "mixed": True, "romanized": False, "script": "latin"}
    if explicit_hi and not explicit_en:
        return {"code": "hi", "label": "हिन्दी (Hindi)", "mixed": True, "romanized": False, "script": "latin"}

    return {"code": "en", "label": "English", "mixed": False, "romanized": False, "script": "latin"}


def resolve_target_language(
    user_message: str,
    preferred_lang: str | None,
    model_name: str | None,
) -> dict[str, Any]:
    """Determine response language and verify active model support honestly."""
    pref = (preferred_lang or "auto").strip().lower()
    if pref not in LANGUAGE_CATALOG:
        pref = "auto"

    detected = detect_language(user_message)
    effective_code = detected["code"] if pref == "auto" else pref

    # Respect explicit translation target in Auto Detect mode (e.g., "Translate to English: <Kannada>")
    if pref == "auto":
        low = (user_message or "").lower()
        if re.search(r"\b(?:translate|convert|say|explain|meaning)\b.*\b(?:to|into|in)\s+english\b", low):
            effective_code = "en"
        elif re.search(r"\b(?:translate|convert|say|explain)\b.*\b(?:to|into|in)\s+kannada\b", low):
            effective_code = "kn"
        elif re.search(r"\b(?:translate|convert|say|explain)\b.*\b(?:to|into|in)\s+hindi\b", low):
            effective_code = "hi"

    model_langs = {item["code"]: item for item in get_model_supported_languages(model_name)}
    lang_info = model_langs.get(effective_code, model_langs["en"])

    return {
        "preferredLang": pref,
        "detected": detected,
        "responseLang": effective_code,
        "responseLabel": LANGUAGE_CATALOG[effective_code]["label"],
        "supportedByModel": bool(lang_info["supported"]),
        "unsupportedReason": lang_info.get("reason"),
    }


def build_multilingual_system_instruction(
    resolution: dict[str, Any],
    custom_system_prompt: str = "",
    current_datetime_str: str = "",
) -> str:
    """Build clean system prompt guiding natural local-LLM output in English/Kannada/Hindi."""
    target = resolution["responseLang"]
    detected = resolution["detected"]

    if target == "kn":
        if detected.get("romanized"):
            lang_rule = (
                "You are EchoMind AI, a helpful multilingual assistant. The user asked in mixed Kannada-English (Kanglish). "
                "Explain clearly and accurately in simple, natural Kannada (ಕನ್ನಡ ಲಿಪಿ), keeping essential technical keywords "
                "(like Python, variables, functions, code snippets) easy to read alongside Kannada explanations."
            )
        else:
            lang_rule = (
                "You are EchoMind AI, a helpful multilingual assistant. Respond naturally, clearly, and politely in Kannada (ಕನ್ನಡ). "
                "Use accurate Kannada script for explanations, keep code blocks and technical identifiers intact, and if asked to translate, "
                "provide a clear and natural translation."
            )
    elif target == "hi":
        lang_rule = (
            "You are EchoMind AI, a helpful multilingual assistant. Respond naturally, clearly, and politely in simple Hindi (हिन्दी) "
            "using Devanagari script, keeping code blocks and technical terms clear."
        )
    else:
        lang_rule = (
            "You are EchoMind AI, a helpful local offline AI assistant. Understand the user's actual question first and "
            "answer directly, factually, and concisely in English. Explain technical concepts in simple words when requested."
        )

    grounding_parts = [
        lang_rule,
        (
            "ECHOMIND STACK FACTS (do not confuse these technologies):\n"
            "- Ollama: A local tool and runtime used to run and manage AI language models locally on the user's computer.\n"
            "- Qwen: A family of AI language models developed by Alibaba (such as qwen2.5:0.5b).\n"
            "- FastAPI: A Python web framework used to build APIs; in EchoMind AI, it connects the frontend UI with the local Ollama AI backend, database, and memory."
        ),
    ]
    if current_datetime_str:
        grounding_parts.append(
            f"LOCAL SYSTEM CLOCK: The current local date and time is {current_datetime_str}. "
            "Whenever the user asks for today's date, day of the week, current year, or current time, answer directly using this system clock."
        )
    grounding_parts.append(
        "ACCURACY & HONESTY RULES:\n"
        "- Never invent facts, dates, names, statistics, URLs, or unavailable live online data (such as live weather, breaking news, or stock prices).\n"
        "- Clearly say when you do not know an answer or when live internet access is unavailable in Offline Mode.\n"
        "- Maintain accurate context from the earlier messages in this conversation; if asked what the user's previous question was, look at the preceding user message in this chat history."
    )

    combined = "\n\n".join(grounding_parts)
    custom = (custom_system_prompt or "").strip()
    if custom:
        return f"{custom}\n\n{combined}"
    return combined


def format_user_turn_for_model(user_message: str, resolution: dict[str, Any]) -> str:
    """Reinforce explicit language selection right inside the model turn while keeping saved history clean."""
    target = resolution["responseLang"]
    detected = resolution["detected"]
    pref = resolution["preferredLang"]

    # If user typed in a different script/language than chosen target, append a compact target-script cue
    if target == "hi" and (detected["code"] != "hi" or detected.get("romanized")):
        return f"{user_message}\n\n(कृपया इस प्रश्न का उत्तर केवल सरल हिन्दी में लिखें।)"
    if target == "kn" and (detected["code"] != "kn" or detected.get("romanized")):
        return f"{user_message}\n\n(ದಯವಿಟ್ಟು ಈ ಪ್ರಶ್ನೆಗೆ ಸರಳ ಕನ್ನಡದಲ್ಲಿ ಉತ್ತರಿಸಿ.)"
    if pref == "en" and detected["code"] != "en":
        return f"{user_message}\n\n(Please answer in English only.)"
    if target in ("ta", "te", "fr", "es", "de"):
        lbl = LANGUAGE_CATALOG[target]["label"]
        return f"{user_message}\n\n(Respond clearly in {lbl}.)"
    return user_message


async def translate_text_with_ollama(
    text: str,
    target_lang: str,
    target_model: str,
    source_lang: str = "auto",
) -> dict[str, Any]:
    """Perform 100% offline text translation using the active local Ollama model."""
    from . import ollama_client

    clean_txt = (text or "").strip()
    if not clean_txt:
        raise ValueError("Please enter text to translate.")

    detected = detect_language(clean_txt)
    tgt_code = (target_lang or "en").strip().lower()
    if tgt_code not in LANGUAGE_CATALOG or tgt_code == "auto":
        tgt_code = "en"

    model_langs = {item["code"]: item for item in get_model_supported_languages(target_model)}
    tgt_info = model_langs.get(tgt_code)
    if not tgt_info or not tgt_info["supported"]:
        raise ValueError(
            (tgt_info and tgt_info.get("reason"))
            or f"Active local model '{target_model}' does not reliably support {LANGUAGE_CATALOG[tgt_code]['label']}."
        )

    src_label = (
        LANGUAGE_CATALOG[source_lang]["label"]
        if source_lang in LANGUAGE_CATALOG and source_lang != "auto"
        else detected["label"]
    )
    tgt_label = LANGUAGE_CATALOG[tgt_code]["label"]
    sys_msg = (
        f"You are EchoMind AI Offline Translator. Translate the user's text accurately from {src_label} into {tgt_label}.\n"
        "Output ONLY the natural translated text (preserve formatting/line breaks, never add explanations or commentary)."
    )
    res = await ollama_client.generate_chat_reply(
        [{"role": "system", "content": sys_msg}, {"role": "user", "content": clean_txt}],
        target_model,
        num_predict=min(1200, max(260, len(clean_txt) * 2)),
        temperature=0.15,
    )
    return {
        "detectedSource": detected,
        "sourceLabel": src_label,
        "targetLang": tgt_code,
        "targetLabel": tgt_label,
        "translation": res["reply"].strip(),
        "model": res["model"],
    }
