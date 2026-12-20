"""EchoMind AI — Universal Offline Intelligence Engine v3.0.

Provides:
- 30-domain lightweight topic & intent classification (zero hardcoded answers)
- Real-time / unavailable-offline query detection (honesty guard)
- Robust multi-turn follow-up & topic-switch continuity (fixes Turn-3 context loss)
- 6 intelligence modes with RAM-aware anti-repetition sampling profiles
- Answer quality & repetition inspection with safe deduplication + retry signal
- Grounded source-distinction, math-verification, and domain-safety prompts
"""

from __future__ import annotations

from collections import Counter
import re
from typing import Any


CHAT_MODES: dict[str, dict[str, str]] = {
    "smart_chat": {
        "id": "smart_chat",
        "label": "Smart Chat",
        "description": "Natural conversation, general knowledge, reasoning, and everyday help.",
    },
    "deep_think": {
        "id": "deep_think",
        "label": "Deep Think",
        "description": "Structured analytical reasoning, math derivations, and thorough explanations.",
    },
    "study": {
        "id": "study",
        "label": "Study Mode",
        "description": "Engineering, CS, AI/ML, math notes, examples, and step-by-step exam prep.",
    },
    "coding": {
        "id": "coding",
        "label": "Coding Mode",
        "description": "Clean code, debugging, error explanations, and practical programming examples.",
    },
    "emotional": {
        "id": "emotional",
        "label": "Emotional Support",
        "description": "Empathetic listening, emotional understanding, and safe crisis support.",
    },
    "document": {
        "id": "document",
        "label": "Document Mode",
        "description": "Grounded Q&A from uploaded documents and local indexed knowledge.",
    },
}

# 30 supported general-purpose knowledge & assistant domains (routing labels, NOT canned answers)
DOMAIN_LABELS: dict[str, str] = {
    "general_knowledge": "General Knowledge",
    "science": "Science",
    "mathematics": "Mathematics",
    "physics": "Physics",
    "chemistry": "Chemistry",
    "biology": "Biology",
    "history": "History",
    "geography": "Geography",
    "technology": "Technology",
    "artificial_intelligence": "Artificial Intelligence",
    "machine_learning": "Machine Learning",
    "computer_science": "Computer Science",
    "programming": "Programming",
    "engineering": "Engineering",
    "medicine_health_edu": "Health & Medical Education",
    "psychology": "Psychology",
    "philosophy": "Philosophy",
    "business": "Business",
    "finance_edu": "Finance Education",
    "law_legal_edu": "Law & Legal Education",
    "writing": "Writing & Editing",
    "translation": "Translation",
    "creative_story": "Creative Writing",
    "personal_advice": "Personal Advice",
    "emotional": "Emotional Support",
    "logical_reasoning": "Logical Reasoning",
    "problem_solving": "Problem Solving",
    "research": "Research Assistance",
    "document_analysis": "Document Analysis",
    "everyday": "Everyday Questions",
    "realtime_unavailable": "Live Data (Offline Unavailable)",
}

_DOMAIN_RULES: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("translation", re.compile(r"\b(?:translate|translation|meaning\s+in\s+(?:hindi|kannada|english|spanish|french|german|tamil|telugu)|how\s+do\s+you\s+say\b.*\bin\b)", re.IGNORECASE)),
    ("creative_story", re.compile(r"\b(?:(?:write|create|compose|tell)\s+(?:me\s+)?(?:a|an)\s+(?:[\w-]+\s+){0,3}(?:story|poem|haiku|dialogue|fable|sci[- ]?fi|bedtime\s+story|script|song)|once\s+upon\s+a\s+time|creative\s+writing)\b", re.IGNORECASE)),
    ("writing", re.compile(r"\b(?:rewrite|proofread|paraphrase|draft\s+(?:an?|the)\s+(?:[\w-]+\s+){0,3}(?:email|letter|resume|cv|essay|application|proposal|speech|message|cover\s+letter)|grammar\s+check|improve\s+this\s+(?:sentence|paragraph|text)|make\s+this\s+(?:professional|formal|polite)|summarize\s+in\s+\d+\s+sentences?)\b", re.IGNORECASE)),
    ("programming", re.compile(r"(?:```|\b(?:python|javascript|typescript|java|c\+\+|c#|golang|rust|kotlin|swift|html|css|sql|bash|powershell|regex|traceback|syntax\s*error|segfault|compile|refactor|unit\s+test|git\s+commit|api\s+endpoint|rest\s+api|nullpointerexception|nonetype|attributeerror|hash\s+table|stack\s+and\s+queue|function|recursion|linked\s+list|binary\s+search|debug|code|script)\b)", re.IGNORECASE)),
    ("machine_learning", re.compile(r"\b(?:machine\s+learning|deep\s+learning|neural\s+network|backpropagation|gradient\s+descent|supervised|unsupervised|reinforcement\s+learning|classification|regression|overfitting|underfitting|random\s+forest|svm|transformer|cnn|rnn|lstm|epoch|loss\s+function|embedding)\b", re.IGNORECASE)),
    ("artificial_intelligence", re.compile(r"\b(?:artificial\s+intelligence|generative\s+ai|llm|large\s+language\s+model|turing\s+test|intelligent\s+agent|chatbot|computer\s+vision|nlp|natural\s+language\s+processing|rag|retrieval[- ]augmented|ollama|qwen|gemma)\b", re.IGNORECASE)),
    ("computer_science", re.compile(r"\b(?:data\s+structure|algorithm|big[- ]o|time\s+complexity|operating\s+system|deadlock|semaphore|paging|virtual\s+memory|tcp|udp|http|dns|osi\s+model|dbms|normalization|acid\s+properties|compiler|cryptography|cybersecurity|encryption|hashing|cpu\s+scheduling)\b", re.IGNORECASE)),
    ("law_legal_edu", re.compile(r"\b(?:constitution|fundamental\s+rights|ipc|bns|contract\s+law|tort|copyright|patent|trademark|intellectual\s+property|jurisdiction|court|plaintiff|defendant|criminal\s+law|civil\s+law|legal\s+rights|fir|consumer\s+rights|habeas\s+corpus|amendment|law|legislation)\b", re.IGNORECASE)),
    ("mathematics", re.compile(r"\b(?:algebra|calculus|derivative|differentiate\s+(?!between\b)|integral|integrate|matrix|determinant|eigenvalue|quadratic|linear\s+equation|probability|statistics|(?:arithmetic\s+)?mean\s+of|calculate\s+(?:the\s+)?mean|find\s+(?:the\s+)?mean|median|mode|variance|standard\s+deviation|theorem|geometry|trigonometry|logarithm|permutation|combination|prime\s+number|factorial|fraction|ratio|percentage|convert\s+\d+)\b|[=+\-*/^]\s*\d|\d+\s*%\s*of\s*\d+", re.IGNORECASE)),
    ("physics", re.compile(r"\b(?:newton|quantum|relativity|thermodynamics|entropy|electromagnetism|ohm'?s\s+law|voltage|electric(?:al)?\s+current|resistance|momentum|kinetic\s+energy|potential\s+energy|gravity|velocity|acceleration|photon|wavelength|frequency|optics|refraction|magnetic\s+field|circuit|capacitor|inductor)\b", re.IGNORECASE)),
    ("chemistry", re.compile(r"\b(?:periodic\s+table|atom|molecule|covalent|ionic\s+bond|molarity|mole\s+concept|stoichiometry|acid|base|ph\s+scale|oxidation|reduction|redox|catalyst|polymer|alkane|benzene|enthalpy|gibbs|chemical\s+equation|electrochemistry|carbon\b.*\bcompounds?)\b", re.IGNORECASE)),
    ("biology", re.compile(r"\b(?:photosynthesis|mitosis|meiosis|dna|rna|protein\s+synthesis|ribosome|mitochondria|cell\s+division|evolution|natural\s+selection|ecosystem|genetics|enzyme|chromosome|bacteria|virus|immune\s+system|neuron|respiration|blood\s+circulation)\b", re.IGNORECASE)),
    ("medicine_health_edu", re.compile(r"\b(?:symptom|disease|diabetes|hypertension|blood\s+pressure|cholesterol|antibiotic|vaccine|infection|fever|headache|migraine|vitamin|nutrition|protein\s+intake|heart\s+attack|stroke|asthma|allergy|first\s+aid|cpr|medicine|medical|dosage|health\s+effect|side\s+effect)\b", re.IGNORECASE)),
    ("engineering", re.compile(r"\b(?:engineering|mechanical|electrical|electronics|civil\s+engineer(?:ing)?|aerospace|semiconductor|transistor|mosfet|diode|amplifier|pid\s+controller|control\s+system|stress\s+and\s+strain|torque|beam|circuit\s+breaker|microcontroller|arduino|embedded\s+system|cad|signal\s+processing)\b", re.IGNORECASE)),
    ("history", re.compile(r"\b(?:world\s+war|industrial\s+revolution|renaissance|mughal|maurya|gupta|harappa|indus\s+valley|french\s+revolution|cold\s+war|independence\s+movement|ancient\s+(?:egypt|greece|rome|india|china)|medieval|colonialism|mahatma\s+gandhi|ashoka|akbar|empire|century|histor(?:y|ical)|printing\s+press)\b", re.IGNORECASE)),
    ("geography", re.compile(r"\b(?:capital\s+of|continent|ocean|river|mountain|himalayas?|equator|latitude|longitude|monsoon|climate|tectonic|volcano|earthquake|desert|plateau|population\s+of|border|country|geography|time\s+zone)\b", re.IGNORECASE)),
    ("psychology", re.compile(r"\b(?:psychology|cognitive|memory\s+bias|confirmation\s+bias|conditioning|maslow|freud|piaget|behaviorism|attachment\s+style|habit\s+formation|motivation|procrastinat(?:e|ion|ing)|burnout|growth\s+mindset|perception|personality\s+trait|social\s+proof|dissonance)\b", re.IGNORECASE)),
    ("philosophy", re.compile(r"\b(?:philosophy|stoicism|ethics|epistemology|metaphysics|existentialism|utilitarianism|kant|aristotle|plato|socrates|descartes|nihilism|free\s+will|moral\s+dilemma|meaning\s+of\s+life|consciousness|logic\s+fallacy)\b", re.IGNORECASE)),
    ("finance_edu", re.compile(r"\b(?:compound\s+interest|simple\s+interest|inflation|gdp|fiscal\s+policy|monetary\s+policy|stock\s+market|mutual\s+fund|bond|dividend|roi|emi|loan\s+interest|budget(?:ing)?|tax|accounting|balance\s+sheet|cash\s+flow|assets?\s+and\s+liabilities|sip|finance|economics)\b", re.IGNORECASE)),
    ("business", re.compile(r"\b(?:business\s+model|startup|marketing|swot|strategy|revenue|profit\s+margin|supply\s+chain|entrepreneurship|product\s+management|negotiation|leadership|kpi|okr|customer\s+retention|branding|pricing\s+strategy|saas)\b", re.IGNORECASE)),
    ("logical_reasoning", re.compile(r"\b(?:riddle|puzzle|syllogism|paradox|deduc(?:e|tion)|induc(?:e|tion)|if\s+all\s+\w+\s+are|logic(?:al)?\s+(?:problem|puzzle|fallacy|reasoning)|straw\s+man|sequence|next\s+number|which\s+is\s+(?:heavier|older|faster|greater)|truth[- ]teller)\b", re.IGNORECASE)),
    ("research", re.compile(r"\b(?:literature\s+review|research\s+(?:methodology|question|paper|design)|hypothesis|p[- ]value|null\s+hypothesis|qualitative|quantitative|sampling\s+method|citation|peer\s+review|compare\s+frameworks|pros\s+and\s+cons|trade[- ]offs)\b", re.IGNORECASE)),
    ("technology", re.compile(r"\b(?:ram|ssd|nvme|gpu|cpu|processor|motherboard|bluetooth|wi[- ]?fi|5g|cloud\s+computing|docker|kubernetes|linux|windows|android|browser|blockchain|iot|robotics|satellite|space\s+tech|hardware|software)\b", re.IGNORECASE)),
    ("science", re.compile(r"\b(?:scientific\s+method|experiment|astronomy|solar\s+system|black\s+hole|galaxy|nebula|eclipse|planet|climate\s+change|renewable\s+energy|fossil\s+fuel|sound\s+wave|greenhouse\s+effect|science)\b", re.IGNORECASE)),
    ("personal_advice", re.compile(r"\b(?:time\s+management|study\s+routine|career\s+choice|how\s+(?:do|can)\s+i\s+(?:stop\s+procrastinating|stay\s+consistent|build\s+confidence|improve\s+my\s+focus|prepare\s+for\s+interviews|make\s+a\s+decision)|advice\s+on|should\s+i\s+choose)\b", re.IGNORECASE)),
    ("problem_solving", re.compile(r"\b(?:troubleshoot|how\s+to\s+fix|not\s+working|solve\s+this\s+problem|root\s+cause|debug\s+my|plan\s+to|break\s+down|step[- ]by[- ]step\s+plan)\b", re.IGNORECASE)),
    ("everyday", re.compile(r"\b(?:recipe|cook(?:ing)?|bake|boil|fry|roast|simmer|saute|ingredients?|dish|meal\s+prep|laundry|stain|clean(?:ing)?|travel\s+packing|checklist|tip(?:s)?\s+for|daily\s+routine|workout\s+basics|sleep\s+tips)\b", re.IGNORECASE)),
)

# Real-time / post-cutoff questions that offline local models genuinely cannot verify
_REALTIME_UNAVAILABLE_RE = re.compile(
    r"\b(?:today'?s\s+(?:live\s+)?(?:weather|news|headlines|stock|share|bitcoin|btc|crypto|price|score|match|rate|exchange\s+rate|temperature)|"
    r"current\s+(?:live\s+)?(?:weather|stock\s+price|share\s+price|bitcoin\s+price|btc\s+price|crypto\s+price|gold\s+price|silver\s+price|exchange\s+rate|score|match|temperature)|"
    r"live\s+(?:score|news|weather|price|updates?|cricket|football|match)|"
    r"who\s+won\s+(?:today|yesterday|last\s+night)|"
    r"latest\s+(?:breaking\s+)?(?:news|score|price|update)|"
    r"weather\s+(?:right\s+now|today|tomorrow|forecast)|"
    r"price\s+of\s+(?:bitcoin|btc|gold|silver|iphone|petrol|diesel)\s+(?:today|now|right\s+now))\b",
    re.IGNORECASE,
)

# Vague / ambiguous short prompts where a brief clarifying question helps
_AMBIGUOUS_RE = re.compile(
    r"^\s*(?:help|fix\s+(?:it|this)|explain\s+(?:it|this|that)|tell\s+me\s+about\s+it|why\??|how\??|what\s+next\??|more\??|do\s+it)\s*[.?!]*\s*$",
    re.IGNORECASE,
)

_STACK_QUERY_RE = re.compile(
    r"\b(?:ollama|qwen|gemma|fastapi|uvicorn|echomind|all[- ]?minilm|sqlite|local\s+model|termux|sms\s+gateway)\b",
    re.IGNORECASE,
)
_CODE_CUE_RE = re.compile(
    r"(?:```|\b(?:python|javascript|typescript|java|c\+\+|c#|html|css|sql|rust|bash|powershell|code|script|function|class|loop|debug|traceback|syntax\s*error|compile|algorithm|api\s+endpoint|bug|regex)\b)",
    re.IGNORECASE,
)
_MATH_LOGIC_RE = re.compile(
    r"\b(?:solve|calculate|compute|equation|matrix|determinant|eigenvalue|derivative|differentiate|integral|integrate|calculus|probability|statistics|mean|median|std\s*dev|variance|theorem|proof|logic(?:al)?|puzzle|riddle|syllogism|ratio|percentage|algebra|convert\s+\d+|step[- ]by[- ]step|analyze|analyse|compare|pros\s+and\s+cons|why\s+does|how\s+does\s+.*work)\b|[=+\-*/^]\s*\d|\d+\s*%\s*of\s*\d+",
    re.IGNORECASE,
)
_STUDY_CUE_RE = re.compile(
    r"\b(?:syllabus|exam|semester|notes?|viva|quiz|flashcard|revision|1st\s+year|engineering|physics|chemistry|biology|electronics|thermodynamics|data\s+structure|operating\s+system|computer\s+network|dbms|machine\s+learning|deep\s+learning|neural\s+network|definition|explain\s+.*\bconcept)\b",
    re.IGNORECASE,
)

# Robust follow-up markers — fixes Turn-3 drops like "Give an example of each." / "Compare them."
_FOLLOWUP_RE = re.compile(
    r"^\s*(?:and\s+|also\s+|then\s+|now\s+|ok(?:ay)?[,.]?\s+|great[,.]?\s+|thanks?[,.]?\s+)?"
    r"(?:where\s+is\s+(?:it|this|that|they)|"
    r"how\s+(?:is|does|do|can|would)\s+(?:it|this|that|they|each|both|the\s+(?:first|second|third|last)\s+one)|"
    r"why\s+(?:is|does|do|are)\s+(?:it|this|that|they|each|both)|"
    r"what\s+(?:are|is|about)\s+(?:its|their|it|this|that|them|those|these|each|both|the\s+(?:types|kinds|steps|benefits|advantages|disadvantages|differences|examples|pros|cons))|"
    r"give\s+(?:me\s+)?(?:an?\s+|\d+\s+|some\s+|a\s+few\s+|more\s+|one\s+)?(?:real[- ]world\s+|practical\s+|simple\s+|short\s+)?examples?(?:\s+of\s+(?:each|both|them|all|it|that|this|those|these))?|"
    r"compare\s+(?:them|both|these|those|all|each|the\s+two|the\s+above)|"
    r"(?:difference|differences)\s+between\s+(?:them|both|these|those|the\s+two)|"
    r"pros\s+and\s+cons(?:\s+of\s+(?:it|them|each|both|this|that))?|"
    r"advantages\s+and\s+disadvantages|"
    r"explain\s+(?:more|further|that|it|each|both|them|the\s+(?:first|second|third|last|next)|point\s*\d+|step\s*\d+|in\s+simple)|"
    r"elaborate(?:\s+on\s+(?:that|it|each|point\s*\d+|step\s*\d+|the\s+(?:first|second|third)))?|"
    r"translate\s+(?:it|that|this|the\s+above)|"
    r"summarize\s+(?:it|that|this|the\s+above)|"
    r"make\s+(?:it|that|this)\s+(?:shorter|simpler|longer|detailed|clearer|formal|professional|a\s+table)|"
    r"put\s+(?:it|that|this|them)\s+in\s+(?:a\s+table|bullets|code)|"
    r"write\s+(?:python\s+)?code\s+for\s+(?:it|that|this|them|each)|"
    r"quiz\s+me(?:\s+on\s+(?:it|that|this|them))?|"
    r"continue|go\s+on|next(?:\s+step|\s+one)?|in\s+short|more\s+detail|another\s+one|same\s+for\b|"
    r"can\s+you\s+(?:elaborate|expand|simplify|shorten|compare|translate))",
    re.IGNORECASE,
)

_REFERENTIAL_TOKEN_RE = re.compile(
    r"\b(?:it|its|this|that|these|those|they|them|their|each|both|either|neither|above|previous|former|latter|first\s+one|second\s+one|third\s+one|last\s+one|point\s+\d+|step\s+\d+|option\s+[a-d1-4])\b",
    re.IGNORECASE,
)

# Explicit length / style cues requested by the user
_SHORT_STYLE_RE = re.compile(
    r"\b(?:short\s+answer|brief(?:ly)?|in\s+(?:one|1|two|2|three|3)\s+(?:line|lines|sentence|sentences)|tl;?dr|concise(?:ly)?|quick\s+answer|one[- ]liner)\b",
    re.IGNORECASE,
)
_DETAILED_STYLE_RE = re.compile(
    r"\b(?:detailed|in[- ]depth|comprehensive|thorough|elaborate|full\s+explanation|complete\s+guide|explain\s+deeply|everything\s+about)\b",
    re.IGNORECASE,
)
_STEP_STYLE_RE = re.compile(
    r"\b(?:step[- ]by[- ]step|steps\s+to|walk\s+me\s+through|how\s+to\s+solve|derivation)\b",
    re.IGNORECASE,
)
_TABLE_STYLE_RE = re.compile(
    r"\b(?:in\s+a\s+table|as\s+a\s+table|tabular|comparison\s+table|compare\s+.*\bside\s+by\s+side)\b",
    re.IGNORECASE,
)
_BEGINNER_STYLE_RE = re.compile(
    r"\b(?:simple\s+words|eli5|like\s+i'?m\s+5|beginner|for\s+kids|easy\s+to\s+understand|layman|basics?)\b",
    re.IGNORECASE,
)
_TECHNICAL_STYLE_RE = re.compile(
    r"\b(?:technical(?:ly)?|advanced|architecture|formal|rigorous|under\s+the\s+hood|engineering\s+perspective)\b",
    re.IGNORECASE,
)

_STOPWORDS = {
    "the", "and", "for", "with", "that", "this", "what", "from", "into", "about",
    "your", "please", "want", "need", "would", "could", "should", "have", "are",
    "you", "can", "tell", "give", "show", "make", "explain", "describe", "does",
    "how", "why", "who", "when", "where", "which", "been", "being", "will", "just",
}


def normalize_mode(raw_mode: str | None) -> str:
    clean = str(raw_mode or "smart_chat").strip().lower().replace("-", "_").replace(" ", "_")
    aliases = {
        "smart": "smart_chat",
        "chat": "smart_chat",
        "auto": "smart_chat",
        "general": "smart_chat",
        "deep": "deep_think",
        "think": "deep_think",
        "reasoning": "deep_think",
        "code": "coding",
        "dev": "coding",
        "programming": "coding",
        "emotion": "emotional",
        "emotional_support": "emotional",
        "support": "emotional",
        "docs": "document",
        "doc": "document",
        "rag": "document",
        "documents": "document",
        "study_mode": "study",
    }
    clean = aliases.get(clean, clean)
    return clean if clean in CHAT_MODES else "smart_chat"


def _content_terms(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9]{3,}", (text or "").lower()) if w not in _STOPWORDS}


def is_realtime_unavailable_query(user_message: str) -> bool:
    return bool(_REALTIME_UNAVAILABLE_RE.search(user_message or ""))


def classify_question_domain(user_message: str, *, has_docs: bool = False, is_emotional: bool = False) -> dict[str, str]:
    """Classify prompt into one of the 30 EchoMind general-purpose domains (zero canned answers)."""
    msg = (user_message or "").strip()
    if is_emotional:
        return {"domain": "emotional", "domainLabel": DOMAIN_LABELS["emotional"]}
    if is_realtime_unavailable_query(msg):
        return {"domain": "realtime_unavailable", "domainLabel": DOMAIN_LABELS["realtime_unavailable"]}
    if has_docs and re.search(r"\b(?:document|pdf|file|uploaded|attachment|this\s+report|page\s+\d+|sheet|summarize\s+this|compare\s+these)\b", msg, re.IGNORECASE):
        return {"domain": "document_analysis", "domainLabel": DOMAIN_LABELS["document_analysis"]}
    for domain_key, pattern in _DOMAIN_RULES:
        if pattern.search(msg):
            return {"domain": domain_key, "domainLabel": DOMAIN_LABELS[domain_key]}
    if has_docs:
        return {"domain": "document_analysis", "domainLabel": DOMAIN_LABELS["document_analysis"]}
    return {"domain": "general_knowledge", "domainLabel": DOMAIN_LABELS["general_knowledge"]}


def detect_response_style(user_message: str) -> dict[str, Any]:
    """Detect user's requested depth/style so prompt & token limits adapt naturally."""
    msg = (user_message or "").strip()
    if _SHORT_STYLE_RE.search(msg):
        return {"style": "short", "label": "Short Answer", "numPredictScale": 0.45}
    if _TABLE_STYLE_RE.search(msg):
        return {"style": "table", "label": "Table Comparison", "numPredictScale": 1.2}
    if _DETAILED_STYLE_RE.search(msg):
        return {"style": "detailed", "label": "Detailed Answer", "numPredictScale": 1.45}
    if _STEP_STYLE_RE.search(msg):
        return {"style": "step_by_step", "label": "Step-by-Step", "numPredictScale": 1.25}
    if _BEGINNER_STYLE_RE.search(msg):
        return {"style": "beginner", "label": "Beginner Explanation", "numPredictScale": 0.95}
    if _TECHNICAL_STYLE_RE.search(msg):
        return {"style": "technical", "label": "Technical Explanation", "numPredictScale": 1.25}
    return {"style": "balanced", "label": "Balanced", "numPredictScale": 1.0}


def detect_followup_and_topic_shift(
    user_message: str,
    recent_history: list[dict[str, str]],
) -> dict[str, Any]:
    """Identify explicit/implicit multi-turn follow-ups vs genuine topic shifts cleanly."""
    if not recent_history:
        return {"isFollowUp": False, "isTopicShift": False, "activeTopicHint": "", "anchorTopic": ""}

    user_turns = [
        str(m.get("content") or "").strip()
        for m in recent_history
        if str(m.get("role") or "").lower() == "user" and str(m.get("content") or "").strip()
    ]
    if not user_turns:
        return {"isFollowUp": False, "isTopicShift": False, "activeTopicHint": "", "anchorTopic": ""}

    prev_user = user_turns[-1]
    # Anchor topic = most recent substantive user message (not a tiny follow-up like "What are its types?")
    anchor_user = prev_user
    for ut in reversed(user_turns):
        if not _FOLLOWUP_RE.search(ut) and len(_content_terms(ut)) >= 1:
            anchor_user = ut
            break

    clean = (user_message or "").strip()
    explicit_followup = bool(_FOLLOWUP_RE.search(clean))
    has_ref = bool(_REFERENTIAL_TOKEN_RE.search(clean))
    cur_terms = _content_terms(clean)
    prev_terms = _content_terms(prev_user)
    anchor_terms = _content_terms(anchor_user)

    if explicit_followup or (len(clean.split()) <= 12 and has_ref):
        return {
            "isFollowUp": True,
            "isTopicShift": False,
            "activeTopicHint": prev_user[:140],
            "anchorTopic": anchor_user[:160],
        }

    # Check overlap against BOTH immediately preceding turn and anchor topic (fixes 3-turn chains!)
    shares_context = bool(cur_terms & prev_terms) or bool(cur_terms & anchor_terms)
    if len(cur_terms) >= 2 and (prev_terms or anchor_terms) and not shares_context and not has_ref:
        return {
            "isFollowUp": False,
            "isTopicShift": True,
            "activeTopicHint": "",
            "anchorTopic": "",
        }

    return {
        "isFollowUp": False,
        "isTopicShift": False,
        "activeTopicHint": prev_user[:140] if shares_context else "",
        "anchorTopic": anchor_user[:160] if shares_context else "",
    }


def resolve_effective_mode(
    requested_mode: str | None,
    user_message: str,
    *,
    is_emotional_sensitive: bool = False,
    has_selected_docs: bool = False,
) -> dict[str, Any]:
    """Resolve user-selected mode + smart auto-detection while honoring explicit mode choices."""
    explicit = normalize_mode(requested_mode)
    if is_emotional_sensitive:
        return {"mode": "emotional", "autoRouted": explicit != "emotional", "label": CHAT_MODES["emotional"]["label"]}
    if has_selected_docs and explicit == "smart_chat":
        return {"mode": "document", "autoRouted": True, "label": CHAT_MODES["document"]["label"]}
    if explicit != "smart_chat":
        return {"mode": explicit, "autoRouted": False, "label": CHAT_MODES[explicit]["label"]}

    if _CODE_CUE_RE.search(user_message or ""):
        return {"mode": "coding", "autoRouted": True, "label": CHAT_MODES["coding"]["label"]}
    if _STUDY_CUE_RE.search(user_message or ""):
        return {"mode": "study", "autoRouted": True, "label": CHAT_MODES["study"]["label"]}
    if _MATH_LOGIC_RE.search(user_message or ""):
        return {"mode": "deep_think", "autoRouted": True, "label": CHAT_MODES["deep_think"]["label"]}
    return {"mode": "smart_chat", "autoRouted": False, "label": CHAT_MODES["smart_chat"]["label"]}


def route_question(
    *,
    requested_mode: str | None,
    user_message: str,
    recent_history: list[dict[str, str]],
    is_emotional_sensitive: bool = False,
    has_selected_docs: bool = False,
    math_handled: bool = False,
) -> dict[str, Any]:
    """Unified v3 Intelligent Question Router deciding mode, domain, tools, retrieval & context needs."""
    mode_info = resolve_effective_mode(
        requested_mode,
        user_message,
        is_emotional_sensitive=is_emotional_sensitive,
        has_selected_docs=has_selected_docs,
    )
    domain_info = classify_question_domain(
        user_message,
        has_docs=has_selected_docs,
        is_emotional=(mode_info["mode"] == "emotional"),
    )
    style_info = detect_response_style(user_message)
    followup_info = detect_followup_and_topic_shift(user_message, recent_history)
    realtime_blocked = domain_info["domain"] == "realtime_unavailable"
    is_ambiguous = bool(_AMBIGUOUS_RE.match(user_message or "")) and not followup_info["isFollowUp"] and not recent_history

    if math_handled and mode_info["mode"] == "smart_chat":
        mode_info = {"mode": "deep_think", "autoRouted": True, "label": CHAT_MODES["deep_think"]["label"]}

    needs_kb = (
        mode_info["mode"] != "emotional"
        and not realtime_blocked
        and domain_info["domain"] not in ("creative_story", "translation", "writing")
        and not math_handled
    )
    return {
        **mode_info,
        **domain_info,
        "style": style_info,
        "followup": followup_info,
        "isRealtimeBlocked": realtime_blocked,
        "isAmbiguous": is_ambiguous,
        "needsMathTool": bool(math_handled),
        "needsDocRag": bool(has_selected_docs and mode_info["mode"] != "emotional"),
        "needsKbRetrieval": bool(needs_kb and not has_selected_docs),
        "needsHistory": not followup_info["isTopicShift"],
    }


def get_sampling_options(
    mode: str,
    style_info: dict[str, Any],
    total_ram_gb: float = 8.0,
    domain: str = "general_knowledge",
) -> dict[str, Any]:
    """Return generation-level sampling & RAM-safe context options to prevent repetition cleanly."""
    low_ram = (0.0 < total_ram_gb <= 9.5)
    base_ctx = 2048 if low_ram else 4096

    profiles: dict[str, dict[str, Any]] = {
        "smart_chat": {
            "temperature": 0.42,
            "top_p": 0.9,
            "top_k": 40,
            "repeat_penalty": 1.20,
            "repeat_last_n": 160,
            "presence_penalty": 0.40,
            "num_predict": 560,
            "num_ctx": base_ctx,
        },
        "deep_think": {
            "temperature": 0.24,
            "top_p": 0.88,
            "top_k": 32,
            "repeat_penalty": 1.16,
            "repeat_last_n": 144,
            "presence_penalty": 0.28,
            "num_predict": 780,
            "num_ctx": 2560 if low_ram else 4096,
        },
        "study": {
            "temperature": 0.34,
            "top_p": 0.9,
            "top_k": 36,
            "repeat_penalty": 1.17,
            "repeat_last_n": 144,
            "presence_penalty": 0.32,
            "num_predict": 720,
            "num_ctx": 2560 if low_ram else 4096,
        },
        "coding": {
            "temperature": 0.16,
            "top_p": 0.85,
            "top_k": 24,
            "repeat_penalty": 1.10,
            "repeat_last_n": 96,
            "presence_penalty": 0.12,
            "num_predict": 820,
            "num_ctx": 2560 if low_ram else 4096,
        },
        "emotional": {
            "temperature": 0.44,
            "top_p": 0.92,
            "top_k": 40,
            "repeat_penalty": 1.20,
            "repeat_last_n": 144,
            "presence_penalty": 0.42,
            "num_predict": 400,
            "num_ctx": base_ctx,
        },
        "document": {
            "temperature": 0.14,
            "top_p": 0.82,
            "top_k": 20,
            "repeat_penalty": 1.15,
            "repeat_last_n": 144,
            "presence_penalty": 0.20,
            "num_predict": 640,
            "num_ctx": 3072 if low_ram else 4096,
        },
    }

    opts = dict(profiles.get(mode, profiles["smart_chat"]))
    if domain == "creative_story":
        opts["temperature"] = 0.72
        opts["presence_penalty"] = 0.48
        opts["repeat_penalty"] = 1.22
    elif domain == "translation":
        opts["temperature"] = 0.15
        opts["top_p"] = 0.85
    elif domain == "realtime_unavailable":
        opts["temperature"] = 0.20
        opts["num_predict"] = 220

    scale = float(style_info.get("numPredictScale") or 1.0)
    opts["num_predict"] = max(140, min(1024, int(round(opts["num_predict"] * scale))))
    return opts


def select_history_for_mode(
    recent_history: list[dict[str, str]],
    followup_info: dict[str, Any],
    *,
    low_ram: bool = True,
) -> list[dict[str, str]]:
    """Keep conversation context clean, bounded, and intact across multi-turn follow-up chains."""
    if not recent_history:
        return []
    if followup_info.get("isTopicShift"):
        return []

    max_msgs = 6 if low_ram else 10
    max_msg_chars = 680 if low_ram else 1100
    trimmed: list[dict[str, str]] = []
    for item in recent_history[-max_msgs:]:
        role = str(item.get("role") or "").lower()
        txt = str(item.get("content") or "").strip()
        if role not in ("user", "assistant") or not txt:
            continue
        if len(txt) > max_msg_chars:
            txt = txt[:max_msg_chars].rstrip() + "..."
        trimmed.append({"role": role, "content": txt})

    while len(trimmed) > 1 and trimmed[0]["role"] == "assistant":
        trimmed.pop(0)
    return trimmed


def detect_question_type(user_message: str) -> str:
    """Classify general explanation archetype (how_to | why | what | compare | general)."""
    msg = (user_message or "").strip()
    if re.search(r"\b(?:how\s+to\b|how\s+do\s+(?:i|we|you)\b|how\s+can\s+i\b|recipe\s+for\b|steps\s+to\b|guide\s+to\b|how\s+is\s+.*\bmade\b)", msg, re.IGNORECASE):
        return "how_to"
    if re.search(r"\b(?:difference\s+between|compare\b|\bvs\.?\b|\bversus\b)", msg, re.IGNORECASE):
        return "compare"
    if re.search(r"^\s*(?:why\b|what\s+causes\b|reason\s+(?:for|why)\b)", msg, re.IGNORECASE):
        return "why"
    if re.search(r"^\s*(?:what\s+(?:is|are|does|do)\b|define\b|meaning\s+of\b)", msg, re.IGNORECASE):
        return "what"
    return "general"


def _explanation_engine_guidance(q_type: str, domain: str) -> str:
    if domain in ("creative_story", "translation", "emotional", "realtime_unavailable"):
        return ""
    if q_type == "how_to":
        return (
            "EXPLANATION STRUCTURE (HOW-TO TASK):\n"
            "1. Briefly state the task/goal.\n"
            "2. List required materials, ingredients, or prerequisites (include realistic quantities, measurements, or tool versions where appropriate).\n"
            "3. Give practical numbered step-by-step instructions with timings, temperatures, or exact commands explained simply.\n"
            "4. Mention 2–3 common mistakes to avoid, and brief safety precautions if heat, sharp tools, electricity, chemicals, or security are involved."
        )
    if q_type == "why":
        return (
            "EXPLANATION STRUCTURE (WHY): State the direct cause clearly first, explain the underlying concept simply, "
            "and add 1 concrete example."
        )
    if q_type == "what":
        return (
            "EXPLANATION STRUCTURE (WHAT): Give a crisp direct definition first, explain it in plain terms, "
            "and include 1 or 2 useful examples."
        )
    if q_type == "compare":
        return (
            "EXPLANATION STRUCTURE (COMPARE): Contrast the key differences clearly (a compact Markdown table or structured bullets), "
            "then briefly note when to choose each."
        )
    return ""


def _domain_guidance_block(domain: str, is_realtime_blocked: bool, is_ambiguous: bool) -> str:
    if is_realtime_blocked:
        return (
            "OFFLINE REAL-TIME LIMITATION: This question asks for live/real-time information (such as today's weather, "
            "live sports scores, current stock/crypto prices, or breaking news). State clearly right away that EchoMind AI "
            "is running 100% offline without internet access and cannot check live data. Do NOT guess or fabricate current numbers, "
            "scores, or events. Briefly offer helpful offline context or explain how the user could check once online if appropriate."
        )
    if is_ambiguous:
        return (
            "AMBIGUOUS REQUEST: The user's request is very short or unclear. Briefly acknowledge it and ask 1 or 2 crisp "
            "clarifying questions so you can give the exact help they need."
        )
    notes: dict[str, str] = {
        "medicine_health_edu": (
            "DOMAIN NOTE — HEALTH EDUCATION: Provide accurate general health/medical education only. "
            "Do NOT diagnose personal conditions or prescribe medications/dosages; recommend consulting a qualified doctor "
            "(or emergency care for urgent symptoms) for personal medical decisions."
        ),
        "law_legal_edu": (
            "DOMAIN NOTE — LEGAL EDUCATION: Explain legal concepts clearly as general educational information only. "
            "Note that laws depend on jurisdiction (e.g., India vs other countries) and this is not formal legal advice."
        ),
        "finance_edu": (
            "DOMAIN NOTE — FINANCE EDUCATION: Explain financial concepts, formulas, and risks objectively as education only — "
            "not personalized investment, tax, or trading advice."
        ),
        "translation": (
            "DOMAIN NOTE — TRANSLATION: Provide the accurate, natural translation first, preserving tone and meaning. "
            "Add brief notes only if a phrase has an important nuance or literal vs natural variant."
        ),
        "creative_story": (
            "DOMAIN NOTE — CREATIVE WRITING: Write vividly with engaging flow, natural dialogue/imagery, and strong pacing. "
            "Avoid dry textbook bullet lists."
        ),
        "writing": (
            "DOMAIN NOTE — WRITING & EDITING: Deliver the clean, ready-to-use drafted or revised text directly, matching "
            "the requested tone, with minimal filler before or after."
        ),
        "logical_reasoning": (
            "DOMAIN NOTE — LOGICAL REASONING: State assumptions clearly, verify each logical deduction step by step, "
            "check for edge cases or traps, and give a crisp final answer."
        ),
        "mathematics": (
            "DOMAIN NOTE — MATHEMATICS: Show clear equations/steps in clean Markdown/LaTeX and double-check arithmetic. "
            "If a VERIFIED LOCAL COMPUTATION block is provided, use its exact numbers faithfully."
        ),
        "programming": (
            "DOMAIN NOTE — PROGRAMMING: Provide clean, idiomatic, runnable code in properly tagged fenced blocks, "
            "brief explanation, and key edge cases or complexity notes."
        ),
        "research": (
            "DOMAIN NOTE — RESEARCH ASSISTANCE: Organize clearly with objective structure, key trade-offs, methodology notes, "
            "and never invent paper titles, authors, DOIs, or URLs."
        ),
    }
    return notes.get(domain, "")


def build_mode_system_prompt(
    *,
    mode: str,
    user_message: str,
    language_label: str,
    style_info: dict[str, Any],
    followup_info: dict[str, Any],
    current_datetime_str: str = "",
    custom_system_prompt: str = "",
    domain: str = "general_knowledge",
    is_realtime_blocked: bool = False,
    is_ambiguous: bool = False,
    verified_math_note: str = "",
) -> str:
    """Construct compact, focused, non-repetitive instructions tailored to mode, domain & verified tools."""
    mode_instructions: dict[str, str] = {
        "smart_chat": (
            "MODE — SMART CHAT: Answer the user's exact question directly first, then add concise, useful explanation or examples. "
            "Write naturally like a knowledgeable, grounded assistant. Never echo the question verbatim, never pad with generic fluff, "
            "and never reuse stock phrasing from previous answers."
        ),
        "deep_think": (
            "MODE — DEEP THINK: Break complex problems, logic, math, and technical analysis into clear, structured sections with a verified final conclusion. "
            "Double-check arithmetic and logic before finalizing. Do NOT expose hidden scratchpad or <think> tags—present clean reasoning."
        ),
        "study": (
            "MODE — STUDY MODE: Teach clearly for students and engineering learners. Give a crisp definition/concept first, key points, "
            "a concrete example or formula (use clean LaTeX/Markdown math when helpful), and concise exam-ready takeaways."
        ),
        "coding": (
            "MODE — CODING MODE: Provide clean, accurate, runnable code in fenced Markdown blocks with the language tag. "
            "Explain briefly how it works, highlight edge cases or bugs when debugging, and skip unrelated prose."
        ),
        "document": (
            "MODE — DOCUMENT & KNOWLEDGE MODE: Rely strictly on the provided document/knowledge excerpts and cite filenames with page/section numbers. "
            "Clearly distinguish:\n"
            "1. **From local documents/knowledge:** facts directly supported by the excerpts.\n"
            "2. **General local model knowledge:** background explanation not in the excerpts (if helpful, clearly labeled).\n"
            "3. **Not available offline:** explicitly state when the excerpts do not contain the answer rather than guessing."
        ),
    }

    parts: list[str] = [
        f"You are EchoMind AI, a local offline assistant. Respond clearly in {language_label}.",
        mode_instructions.get(mode, mode_instructions["smart_chat"]),
    ]

    domain_note = _domain_guidance_block(domain, is_realtime_blocked, is_ambiguous)
    if domain_note:
        parts.append(domain_note)

    q_type = detect_question_type(user_message)
    exp_note = _explanation_engine_guidance(q_type, domain)
    if exp_note and not is_realtime_blocked and not is_ambiguous:
        parts.append(exp_note)

    if verified_math_note:
        parts.append(verified_math_note)

    style_key = style_info.get("style", "balanced")
    if style_key == "short":
        parts.append("LENGTH STYLE: Give a crisp, direct short answer (1 to 3 sentences or tight bullets). No preamble.")
    elif style_key == "table":
        parts.append("LENGTH STYLE: Present key comparisons cleanly using a Markdown table followed by brief takeaways.")
    elif style_key == "detailed":
        parts.append("LENGTH STYLE: Give a well-structured, detailed, comprehensive answer using clear headings, bullets, and examples.")
    elif style_key == "step_by_step":
        parts.append("LENGTH STYLE: Explain step by step in numbered stages so every transition is easy to follow.")
    elif style_key == "beginner":
        parts.append("LENGTH STYLE: Use simple everyday words, short sentences, and an intuitive analogy suitable for a beginner.")
    elif style_key == "technical":
        parts.append("LENGTH STYLE: Use accurate technical terminology, architecture/mechanism details, and concise precision.")

    if followup_info.get("isFollowUp") and (followup_info.get("anchorTopic") or followup_info.get("activeTopicHint")):
        anchor = followup_info.get("anchorTopic") or followup_info.get("activeTopicHint")
        parts.append(
            "FOLLOW-UP CONTINUITY: This message continues the active topic from earlier in this conversation "
            f"(main topic: \"{anchor}\"). Resolve references like 'it', 'its', 'they', 'each', 'both', or 'the second one' "
            "using the conversation history above. Answer ONLY the new follow-up question — do NOT restart or repeat earlier definitions."
        )
    elif followup_info.get("isTopicShift"):
        parts.append("TOPIC CHANGE: The user switched to a new, unrelated topic. Answer only the current question cleanly.")

    if _STACK_QUERY_RE.search(user_message or ""):
        parts.append(
            "ECHOMIND STACK FACTS:\n"
            "- Ollama: Local tool/runtime that runs and manages AI language models offline on the user's computer.\n"
            "- Qwen: Family of AI language models developed by Alibaba (e.g., qwen2.5:0.5b, qwen2.5:1.5b, qwen2.5:3b).\n"
            "- Gemma: Family of open AI language models developed by Google (e.g., gemma3:1b).\n"
            "- FastAPI: Python API framework connecting EchoMind's frontend to Ollama, SQLite, RAG, and SOS."
        )

    if current_datetime_str and re.search(r"\b(?:date|day|today|time|clock|year|month|tomorrow|yesterday)\b", user_message or "", re.IGNORECASE):
        parts.append(
            f"LOCAL SYSTEM CLOCK: {current_datetime_str}. Answer date/time questions strictly from this clock."
        )

    parts.append(
        "HONESTY & QUALITY RULES:\n"
        "- Do NOT claim internet access, live web search, real-time news/weather/stock prices, or unlimited knowledge.\n"
        "- If you genuinely do not know a fact, say so directly instead of inventing names, dates, numbers, or citations.\n"
        "- Vary wording naturally, stay focused strictly on the user's prompt, and stop cleanly when the answer is complete."
    )

    if custom_system_prompt and custom_system_prompt.strip():
        parts.insert(0, custom_system_prompt.strip())
    return "\n\n".join(parts)


# -------------------------------------------------------------------------
# Lightweight Answer Quality & Anti-Repetition Inspector
# -------------------------------------------------------------------------
def _normalize_line_sig(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", (text or "").lower()).strip()


def _token_jaccard(a: str, b: str) -> float:
    ta = _content_terms(a)
    tb = _content_terms(b)
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / len(ta | tb)


def inspect_and_clean_response(
    reply_text: str,
    prior_assistant_msgs: list[str] | None = None,
    *,
    is_followup: bool = False,
) -> dict[str, Any]:
    """Detect & strip repetitive looping sentences and flag severe degeneracy or prior-turn echoes."""
    raw = re.sub(r"<think>[\s\S]*?</think>\s*", "", (reply_text or "").strip()).strip()
    if not raw:
        return {"text": "", "hadRepetition": False, "echoedPrior": False, "droppedRepeats": 0, "needsRetry": True}

    lines = raw.splitlines()
    kept_lines: list[str] = []
    seen_counts: Counter[str] = Counter()
    dropped_repeats = 0
    prev_sig = ""
    in_code_block = False

    for line in lines:
        if line.strip().startswith("```"):
            in_code_block = not in_code_block
            kept_lines.append(line)
            prev_sig = ""
            continue
        if in_code_block:
            kept_lines.append(line)
            continue

        sig = _normalize_line_sig(line)
        if len(sig) >= 28:
            if sig == prev_sig or seen_counts[sig] >= 2:
                dropped_repeats += 1
                continue
            seen_counts[sig] += 1
            prev_sig = sig
        elif not sig:
            prev_sig = ""
        kept_lines.append(line)

    cleaned = "\n".join(kept_lines)
    # Collapse consecutive duplicate prose sentences within a single paragraph
    cleaned = re.sub(r"([.!?])\s+([A-Z][^.!?\n]{28,}[.!?])\s+\2(?:\s+\2)*", r"\1 \2", cleaned)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned).strip()

    # Detect repeating 6-word n-gram loop anywhere in cleaned output
    words = re.findall(r"[a-z0-9]+", cleaned.lower())
    ngram_loop = False
    if len(words) >= 24:
        ngrams = Counter(tuple(words[i : i + 6]) for i in range(len(words) - 5))
        if ngrams and ngrams.most_common(1)[0][1] >= 4:
            ngram_loop = True

    echoed_prior = False
    if prior_assistant_msgs and not is_followup and len(cleaned) >= 60:
        for prev in prior_assistant_msgs[-3:]:
            if prev and _token_jaccard(cleaned, prev) >= 0.86:
                echoed_prior = True
                break

    had_rep = dropped_repeats > 0 or ngram_loop
    needs_retry = (dropped_repeats >= 3) or ngram_loop or echoed_prior or len(cleaned) < 8
    return {
        "text": cleaned,
        "hadRepetition": had_rep,
        "echoedPrior": echoed_prior,
        "droppedRepeats": dropped_repeats,
        "needsRetry": needs_retry,
    }
