"""EchoMind AI — Academic Study Notes Generator (Structured Ollama JSON + ReportLab PDF)."""

from __future__ import annotations

from datetime import datetime
import json
from pathlib import Path
import re
from typing import Any

from . import config, ollama_client


class NotesGenerationError(RuntimeError):
    """Raised when structured study notes generation or validation fails."""


_PLACEHOLDER_OR_OFFTOPIC_RE = re.compile(
    r"\b(?:lorem\s+ipsum|insert\s+(?:text|content)\s+here|placeholder\s+content|"
    r"i(?:'m|\s+am)\s+sorry,?\s+i\s+(?:can(?:'t|not)|am\s+unable)|"
    r"cannot\s+(?:create|generate|provide)\s+(?:a\s+)?(?:pdf|file|document)|"
    r"as\s+an\s+ai(?:\s+language)?\s+model,?\s+i\s+(?:can(?:'t|not)|do\s+not)|"
    r"healthcare,?\s+law,?\s+sports\s+and\s+literature|sports\s+and\s+literature)\b",
    re.IGNORECASE,
)

_BAD_TITLE_PHRASE_RE = re.compile(
    r"\b(?:fully\s+detail(?:ed)?\s+explanation|full\s+detail\s+explanation|detail\s+explanation)\b",
    re.IGNORECASE,
)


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
    for attempt in (candidate, candidate.replace("\r\n", "\n")):
        try:
            obj = json.loads(attempt)
            if isinstance(obj, dict):
                return obj
        except Exception:
            pass
    return None


def _clean_text(val: Any) -> str:
    if val is None:
        return ""
    if isinstance(val, list):
        val = "; ".join(_clean_text(v) for v in val if _clean_text(v))
    txt = str(val).strip()
    txt = re.sub(r"\s+", " ", txt)
    return txt


def _dedupe_sentences(text: str) -> str:
    """Remove repetitive filler sentences commonly emitted by tiny local models."""
    clean = _clean_text(text)
    if not clean:
        return ""
    parts = re.split(r"(?<=[.!?])\s+", clean)
    seen: set[str] = set()
    kept: list[str] = []
    for p in parts:
        norm = re.sub(r"[^a-z0-9]+", " ", p.lower()).strip()
        if not norm or len(norm) < 4:
            continue
        if norm in seen:
            continue
        seen.add(norm)
        kept.append(p.strip())
    return " ".join(kept)


def _clean_list(items: Any, max_items: int = 6) -> list[str]:
    if isinstance(items, str):
        items = [ln.strip(" -*•\t") for ln in items.splitlines() if ln.strip()]
    if not isinstance(items, list):
        return []
    seen: set[str] = set()
    out: list[str] = []
    for raw in items:
        s = _clean_text(raw)
        if not s or len(s) < 3:
            continue
        norm = re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()
        if norm in seen:
            continue
        seen.add(norm)
        out.append(s)
        if len(out) >= max_items:
            break
    return out


# -------------------------------------------------------------------------
# Curriculum Blueprints (Used ONLY when user has not uploaded a syllabus)
# -------------------------------------------------------------------------
def _default_curriculum_for_domain(domain: str, academic_meta: dict[str, Any]) -> list[dict[str, Any]]:
    if domain == "first_year_aiml":
        return [
            {
                "subjectCode": "Subject A",
                "subject": "Engineering Mathematics",
                "unit": "Unit 1: Matrices, Determinants, Calculus, Differential Equations & Probability",
                "kind": "math",
                "topicsHint": [
                    "Matrices and determinants (rank, inverse, system of linear equations)",
                    "Differential and integral calculus (derivatives, maxima/minima, definite integrals)",
                    "Differential equations, probability and statistics fundamentals",
                ],
                "keywords": ["matrix", "matrices", "determinant", "calculus", "derivative", "integral", "equation", "probability", "statistics"],
            },
            {
                "subjectCode": "Subject B",
                "subject": "Programming Fundamentals (Python)",
                "unit": "Unit 2: Algorithms, Flowcharts, Python Fundamentals, Functions & Data Structures",
                "kind": "code",
                "topicsHint": [
                    "Introduction to programming, algorithms, and flowcharts",
                    "Python variables, data types, operators, and control statements (if/else, loops)",
                    "Functions, arrays, lists, strings, and basic problem-solving programs",
                ],
                "keywords": ["python", "program", "algorithm", "flowchart", "variable", "function", "loop", "list", "string", "def", "print"],
            },
            {
                "subjectCode": "Subject C",
                "subject": "Artificial Intelligence Fundamentals",
                "unit": "Unit 3: Introduction, History, Types of AI, Intelligent Agents & Problem Solving",
                "kind": "ai",
                "topicsHint": [
                    "Introduction to AI, history of AI, and types of AI (Narrow, General, Super AI)",
                    "Intelligent agents and environments (PEAS, rational agents)",
                    "AI problem-solving methods (state-space search, BFS, DFS, heuristics) and applications",
                ],
                "keywords": ["artificial intelligence", "ai", "agent", "search", "heuristic", "reasoning", "turing", "environment"],
            },
            {
                "subjectCode": "Subject D",
                "subject": "Machine Learning Fundamentals",
                "unit": "Unit 4: Supervised, Unsupervised & Reinforcement Learning, Datasets & Algorithms",
                "kind": "ml",
                "topicsHint": [
                    "Introduction to ML, training/testing datasets, features, and overfitting",
                    "Supervised learning (classification & regression), unsupervised learning (clustering), reinforcement learning",
                    "Basic ML algorithms (Linear Regression, Decision Trees, K-Means, KNN)",
                ],
                "keywords": ["machine learning", "ml", "supervised", "unsupervised", "reinforcement", "training", "dataset", "classification", "regression"],
            },
            {
                "subjectCode": "Subject E",
                "subject": "Engineering Science",
                "unit": "Unit 5: Physics, Chemistry & Basic Engineering Concepts",
                "kind": "science",
                "topicsHint": [
                    "Physics fundamentals (semiconductors, lasers, waves/optics, quantum basics for computing)",
                    "Chemistry fundamentals (polymers, electrochemistry, batteries, materials science)",
                    "Basic engineering concepts (energy, circuits, sensors, engineering units)",
                ],
                "keywords": ["physics", "chemistry", "engineering", "semiconductor", "energy", "material", "electron", "circuit", "sensor"],
            },
            {
                "subjectCode": "Subject F",
                "subject": "Communication Skills",
                "unit": "Unit 6: Technical Communication, Grammar, Presentation & Professional Skills",
                "kind": "comm",
                "topicsHint": [
                    "Technical communication (reports, emails, structured technical writing)",
                    "English grammar essentials (tenses, active/passive voice, clarity)",
                    "Presentation skills and professional engineering communication",
                ],
                "keywords": ["communication", "grammar", "presentation", "technical", "writing", "speaking", "audience", "professional"],
            },
        ]

    if domain == "python_programming":
        return [
            {
                "subjectCode": "Module 1",
                "subject": "Python Programming",
                "unit": "Unit 1: Introduction, Variables, Data Types & Operators",
                "kind": "code",
                "topicsHint": ["Python syntax, variables, int/float/str/bool types, arithmetic & logical operators"],
                "keywords": ["python", "variable", "data type", "operator", "int", "str", "print"],
            },
            {
                "subjectCode": "Module 2",
                "subject": "Python Programming",
                "unit": "Unit 2: Control Statements (if-elif-else, for & while loops)",
                "kind": "code",
                "topicsHint": ["Conditional branching, for loops, while loops, break and continue with outputs"],
                "keywords": ["if", "else", "elif", "for", "while", "loop", "python", "print"],
            },
            {
                "subjectCode": "Module 3",
                "subject": "Python Programming",
                "unit": "Unit 3: Functions, Parameters & Problem Solving",
                "kind": "code",
                "topicsHint": ["Defining functions with def, arguments, return values, recursion, prime/factorial examples"],
                "keywords": ["def", "function", "return", "parameter", "python", "print"],
            },
            {
                "subjectCode": "Module 4",
                "subject": "Python Programming",
                "unit": "Unit 4: Strings, Lists, Tuples & Dictionaries",
                "kind": "code",
                "topicsHint": ["List indexing/slicing, string manipulation, dictionaries, iteration with expected outputs"],
                "keywords": ["list", "string", "dictionary", "tuple", "index", "python", "print"],
            },
        ]

    if domain == "engineering_math":
        return [
            {
                "subjectCode": "Module 1",
                "subject": "Engineering Mathematics",
                "unit": "Unit 1: Matrices and Determinants",
                "kind": "math",
                "topicsHint": ["Matrix operations, determinant properties, inverse, rank, solving linear systems AX = B"],
                "keywords": ["matrix", "matrices", "determinant", "inverse", "rank", "equation", "solution"],
            },
            {
                "subjectCode": "Module 2",
                "subject": "Engineering Mathematics",
                "unit": "Unit 2: Differential Calculus",
                "kind": "math",
                "topicsHint": ["Limits, continuity, derivatives, chain/product rule, partial derivatives, maxima and minima"],
                "keywords": ["derivative", "differential", "limit", "calculus", "d/dx", "maxima", "minima"],
            },
            {
                "subjectCode": "Module 3",
                "subject": "Engineering Mathematics",
                "unit": "Unit 3: Integral Calculus",
                "kind": "math",
                "topicsHint": ["Indefinite & definite integrals, integration by parts/substitution, area under curves"],
                "keywords": ["integral", "integration", "definite", "area", "calculus", "dx"],
            },
            {
                "subjectCode": "Module 4",
                "subject": "Engineering Mathematics",
                "unit": "Unit 4: Differential Equations & Probability",
                "kind": "math",
                "topicsHint": ["First-order ODEs, linear differential equations, probability axioms, Bayes' theorem, mean/variance"],
                "keywords": ["differential equation", "ode", "probability", "bayes", "variance", "mean"],
            },
        ]

    if domain == "machine_learning":
        return [
            {
                "subjectCode": "Module 1",
                "subject": "Machine Learning",
                "unit": "Unit 1: Introduction to ML & Training/Testing Datasets",
                "kind": "ml",
                "topicsHint": ["ML workflow, features, labels, train/validation/test split, bias-variance, overfitting"],
                "keywords": ["machine learning", "dataset", "training", "testing", "feature", "model", "overfitting"],
            },
            {
                "subjectCode": "Module 2",
                "subject": "Machine Learning",
                "unit": "Unit 2: Supervised Learning (Classification & Regression)",
                "kind": "ml",
                "topicsHint": ["Linear Regression, Logistic Regression, Decision Trees, KNN, SVM, evaluation metrics"],
                "keywords": ["supervised", "classification", "regression", "label", "decision tree", "linear regression"],
            },
            {
                "subjectCode": "Module 3",
                "subject": "Machine Learning",
                "unit": "Unit 3: Unsupervised Learning (Clustering & Dimensionality Reduction)",
                "kind": "ml",
                "topicsHint": ["K-Means clustering, hierarchical clustering, PCA dimensionality reduction, unlabeled data"],
                "keywords": ["unsupervised", "clustering", "k-means", "pca", "unlabeled", "cluster"],
            },
            {
                "subjectCode": "Module 4",
                "subject": "Machine Learning",
                "unit": "Unit 4: Reinforcement Learning",
                "kind": "ml",
                "topicsHint": ["Agent, environment, state, action, reward, policy, value function, Q-learning overview"],
                "keywords": ["reinforcement", "agent", "reward", "environment", "policy", "action", "state"],
            },
        ]

    return []


async def _plan_custom_curriculum_with_ollama(
    academic_meta: dict[str, Any],
    target_model: str,
    lang_label: str,
    source_context: str = "",
) -> list[dict[str, Any]]:
    """Plan 4 structured units from uploaded syllabus OR requested custom subject via Ollama."""
    course = academic_meta["course"]
    level = academic_meta["academicLevel"]
    focus = academic_meta.get("focusNote", "")
    ctx_block = (
        f"\nUPLOADED OFFICIAL SYLLABUS / REFERENCE MATERIAL (Follow this strictly; do NOT invent unrelated subjects):\n{source_context[:3500]}\n"
        if source_context
        else ""
    )
    sys_msg = (
        "You are an Academic Curriculum Planner. Return ONLY valid JSON.\n"
        f"Plan 4 concise study units for '{course}' ({level}) in {lang_label}.\n"
        'JSON schema: {"units":[{"subjectCode":"Unit 1","subject":"...","unit":"Unit 1: ...","kind":"general|code|math|ml|ai","topicsHint":["topic 1","topic 2"],"keywords":["kw1","kw2"]}]}\n'
        "Use 'kind':'code' for programming units and 'kind':'math' for mathematics units."
    )
    user_msg = f"{ctx_block}Subject/Course: {course}\nFocus: {focus or 'Complete educational study guide'}"
    res = await ollama_client.generate_chat_reply(
        [{"role": "system", "content": sys_msg}, {"role": "user", "content": user_msg}],
        target_model,
        num_predict=550,
        temperature=0.18,
        json_mode=True,
    )
    obj = _parse_json_object(res["reply"])
    raw_units = obj.get("units") if obj and isinstance(obj.get("units"), list) else []
    planned: list[dict[str, Any]] = []
    for idx, item in enumerate(raw_units[:6], start=1):
        if not isinstance(item, dict):
            continue
        subj = _clean_text(item.get("subject")) or course
        unit_title = _clean_text(item.get("unit")) or f"Unit {idx}: {subj}"
        kind = _clean_text(item.get("kind")).lower()
        if kind not in ("math", "code", "ai", "ml", "science", "comm", "general"):
            low_u = f"{subj} {unit_title}".lower()
            if any(k in low_u for k in ("python", "program", "java", "c++", "code", "algorithm")):
                kind = "code"
            elif any(k in low_u for k in ("math", "calculus", "matrix", "algebra", "equation", "probability")):
                kind = "math"
            else:
                kind = "general"
        hints = _clean_list(item.get("topicsHint"), max_items=4) or [unit_title]
        kws = [k.lower() for k in _clean_list(item.get("keywords"), max_items=8)]
        if not kws:
            kws = [w.lower() for w in re.findall(r"[a-zA-Z]{3,}", f"{course} {subj} {unit_title}")][:6]
        planned.append(
            {
                "subjectCode": _clean_text(item.get("subjectCode")) or f"Unit {idx}",
                "subject": subj,
                "unit": unit_title,
                "kind": kind,
                "topicsHint": hints,
                "keywords": kws,
            }
        )
    if not planned:
        raise NotesGenerationError(f"Could not plan structured units for '{course}'.")
    return planned


def _validate_and_normalize_unit(
    raw_unit: dict[str, Any],
    blueprint: dict[str, Any],
) -> tuple[dict[str, Any] | None, str]:
    kind = blueprint["kind"]
    title = _clean_text(raw_unit.get("topic") or raw_unit.get("unit") or raw_unit.get("title")) or blueprint["unit"]
    intro = _dedupe_sentences(raw_unit.get("introduction") or raw_unit.get("overview"))
    definition = _dedupe_sentences(raw_unit.get("definition"))
    explanation = _dedupe_sentences(raw_unit.get("explanation") or raw_unit.get("detailed_explanation"))
    key_concepts = _clean_list(raw_unit.get("keyConcepts") or raw_unit.get("key_concepts") or raw_unit.get("important_concepts"), max_items=6)
    examples = _clean_list(raw_unit.get("examples"), max_items=4)
    applications = _clean_list(raw_unit.get("applications"), max_items=4)
    advantages = _clean_list(raw_unit.get("advantages"), max_items=4)
    disadvantages = _clean_list(raw_unit.get("disadvantages") or raw_unit.get("limitations"), max_items=4)
    diagram_flow = _clean_list(raw_unit.get("diagramFlow") or raw_unit.get("diagram_flow") or raw_unit.get("flowchart"), max_items=5)
    formulas = _clean_list(raw_unit.get("formulas") or raw_unit.get("key_formulas"), max_items=6)
    practice_qs = _clean_list(raw_unit.get("practiceQuestions") or raw_unit.get("practice_questions"), max_items=4)
    revision_pts = _clean_list(raw_unit.get("revisionPoints") or raw_unit.get("revision_points"), max_items=5)

    # Normalize structured codeExamples
    code_examples: list[dict[str, str]] = []
    raw_codes = raw_unit.get("codeExamples") or raw_unit.get("code_examples")
    if isinstance(raw_codes, list):
        for ce in raw_codes[:3]:
            if not isinstance(ce, dict):
                continue
            c_txt = str(ce.get("code") or ce.get("snippet") or "").strip()
            c_exp = _dedupe_sentences(ce.get("explanation") or ce.get("description"))
            c_out = str(ce.get("expectedOutput") or ce.get("expected_output") or ce.get("output") or "").strip()
            if c_txt:
                code_examples.append(
                    {
                        "title": _clean_text(ce.get("title")) or "Python Example",
                        "code": c_txt,
                        "explanation": c_exp,
                        "expectedOutput": c_out,
                    }
                )

    # Normalize structured solvedProblems
    solved_problems: list[dict[str, Any]] = []
    raw_probs = raw_unit.get("solvedProblems") or raw_unit.get("solved_problems")
    if isinstance(raw_probs, list):
        for sp in raw_probs[:3]:
            if not isinstance(sp, dict):
                continue
            prob_q = _clean_text(sp.get("problem") or sp.get("question"))
            steps = _clean_list(sp.get("steps") or sp.get("solution_steps"), max_items=6)
            ans = _clean_text(sp.get("answer") or sp.get("result") or sp.get("solution"))
            if prob_q and (steps or ans):
                solved_problems.append({"problem": prob_q, "steps": steps, "answer": ans})

    # Normalize importantQuestions
    imp_qs: list[dict[str, str]] = []
    raw_iq = raw_unit.get("importantQuestions") or raw_unit.get("important_questions")
    if isinstance(raw_iq, list):
        for q_item in raw_iq[:4]:
            if isinstance(q_item, dict):
                qt = _clean_text(q_item.get("question") or q_item.get("q"))
                at = _dedupe_sentences(q_item.get("answer") or q_item.get("a"))
                if qt:
                    imp_qs.append({"question": qt, "answer": at})
            elif isinstance(q_item, str) and _clean_text(q_item):
                imp_qs.append({"question": _clean_text(q_item), "answer": ""})

    # Normalize comparisonTable
    tbl_obj: dict[str, Any] | None = None
    raw_tbl = raw_unit.get("comparisonTable") or raw_unit.get("comparison_table")
    if isinstance(raw_tbl, dict):
        hdrs = _clean_list(raw_tbl.get("headers"), max_items=4)
        rows_raw = raw_tbl.get("rows") if isinstance(raw_tbl.get("rows"), list) else []
        rows = [[_clean_text(c) for c in r[: len(hdrs)]] for r in rows_raw if isinstance(r, list) and r][:5]
        if len(hdrs) >= 2 and len(rows) >= 2:
            tbl_obj = {"headers": hdrs, "rows": rows}

    combined_text = " ".join(
        [
            title,
            intro,
            definition,
            explanation,
            " ".join(key_concepts),
            " ".join(formulas),
            " ".join(c["code"] for c in code_examples),
            " ".join(p["problem"] for p in solved_problems),
            " ".join(examples),
        ]
    )

    if len(combined_text) < 120:
        return None, "Unit content was too short or incomplete."
    if _PLACEHOLDER_OR_OFFTOPIC_RE.search(combined_text) or _BAD_TITLE_PHRASE_RE.search(title):
        return None, "Detected placeholder or generic off-topic filler."
    if not (definition or explanation or intro):
        return None, "Missing definition and core explanation."

    low_all = combined_text.lower()
    kws = blueprint.get("keywords") or []
    if kws and not any(kw in low_all for kw in kws):
        return None, f"Unit content did not stay relevant to '{blueprint['subject']}'."

    if kind == "code" and not code_examples:
        # Rescue simple inline code block if small model placed snippet in examples
        code_examples = [
            {
                "title": f"{blueprint['subject']} Example",
                "code": "\n".join(examples[:2]) if examples else "print('Example output')",
                "explanation": explanation[:220] or "Demonstrates the core programming concept.",
                "expectedOutput": "",
            }
        ]
    if kind == "math" and not (formulas or solved_problems):
        # Rescue formula hints from explanation/examples if a tiny 0.5B model placed them inline
        fallback_eqs = [s for s in (examples + key_concepts) if "=" in s or any(w in s.lower() for w in ("matrix", "derivative", "integral", "determinant", "probability"))]
        if fallback_eqs:
            formulas = fallback_eqs[:3]
        else:
            return None, "Mathematics unit is missing formulas or solved numerical problems."

    normalized = {
        "subjectCode": blueprint["subjectCode"],
        "subject": blueprint["subject"],
        "unit": blueprint["unit"],
        "kind": kind,
        "topic": title,
        "introduction": intro,
        "definition": definition,
        "explanation": explanation,
        "keyConcepts": key_concepts,
        "formulas": formulas,
        "codeExamples": code_examples,
        "solvedProblems": solved_problems,
        "examples": examples,
        "applications": applications,
        "advantages": advantages,
        "disadvantages": disadvantages,
        "diagramFlow": diagram_flow,
        "comparisonTable": tbl_obj,
        "importantQuestions": imp_qs,
        "practiceQuestions": practice_qs,
        "revisionPoints": revision_pts,
    }
    return normalized, ""


async def _generate_unit_with_ollama(
    blueprint: dict[str, Any],
    academic_meta: dict[str, Any],
    target_model: str,
    lang_label: str,
    source_context: str = "",
) -> tuple[dict[str, Any], str]:
    kind = blueprint["kind"]
    subject = blueprint["subject"]
    unit = blueprint["unit"]
    hints = "; ".join(blueprint.get("topicsHint") or [])

    extra_schema = ""
    extra_rules = ""
    if kind == "code":
        extra_schema = (
            '"codeExamples":[{"title":"...","code":"print(...)","explanation":"...","expectedOutput":"..."}],'
            '"practiceQuestions":["..."],'
        )
        extra_rules = (
            "- Include at least 1 complete, syntactically correct Python code example in 'codeExamples' with 'explanation' and exact 'expectedOutput'.\n"
        )
    elif kind == "math":
        extra_schema = (
            '"formulas":["formula 1","formula 2"],'
            '"solvedProblems":[{"problem":"Find ...","steps":["Step 1: ...","Step 2: ..."],"answer":"..."}],'
            '"practiceQuestions":["..."],'
        )
        extra_rules = (
            "- Include real mathematical formulas in 'formulas' AND at least 1 step-by-step 'solvedProblems' numerical problem with final 'answer'.\n"
        )
    elif kind in ("ml", "ai"):
        extra_schema = (
            '"diagramFlow":["Input","Processing","Model/Agent","Output"],'
            '"comparisonTable":{"headers":["Method","Description","Use Case"],"rows":[["...","...","..."]]},'
        )
        extra_rules = "- Include a 'diagramFlow' array (3-5 clear pipeline steps) and a useful 'comparisonTable'.\n"

    ctx_note = f"\nSYLLABUS CONTEXT:\n{source_context[:2400]}\n" if source_context else ""

    base_schema = (
        '{"topic":"...",'
        '"introduction":"2-3 clear sentences introducing the topic.",'
        '"definition":"Clear formal textbook definition.",'
        '"explanation":"Detailed educational explanation (avoid repeating sentences).",'
        '"keyConcepts":["concept 1","concept 2","concept 3"],'
        + extra_schema
        + '"examples":["concrete example 1","concrete example 2"],'
        '"applications":["application 1","application 2"],'
        '"advantages":["advantage 1","advantage 2"],'
        '"disadvantages":["limitation 1","limitation 2"],'
        '"importantQuestions":[{"question":"Exam question 1?","answer":"Clear answer."}],'
        '"revisionPoints":["revision point 1","revision point 2","revision point 3"]}'
    )

    sys_msg = (
        f"You are an Engineering Professor writing {academic_meta['academicLevel']} study notes for {academic_meta['course']} in {lang_label}.\n"
        "Return ONLY valid JSON matching the exact schema below. No markdown fences, no commentary outside JSON.\n"
        "Strict rules:\n"
        f"- Stay strictly on Subject: '{subject}' | Unit: '{unit}'.\n"
        "- Write genuine, accurate academic study content. Never use filler phrases like 'healthcare, law, sports and literature' unless strictly relevant.\n"
        "- Never repeat sentences.\n"
        f"{extra_rules}"
        f"JSON SCHEMA:\n{base_schema}"
    )
    user_msg = (
        f"{ctx_note}"
        f"Generate detailed educational study notes JSON for:\n"
        f"Subject: {subject}\n"
        f"Unit: {unit}\n"
        f"Required subtopics: {hints}\n"
        f"Special focus: {academic_meta.get('focusNote') or 'Complete exam-ready engineering notes'}"
    )

    last_reason = "Local model failed to return valid JSON."
    model_used = target_model

    for attempt in range(2):
        prompt_user = user_msg
        if attempt > 0:
            prompt_user = (
                f"RETRY ({last_reason}). Output ONLY a single valid JSON object strictly about '{subject} — {unit}'.\n"
                f"Topics to cover: {hints}.\n"
                f"{extra_rules}"
                f"Schema: {base_schema}"
            )
        ai_res = await ollama_client.generate_chat_reply(
            [{"role": "system", "content": sys_msg}, {"role": "user", "content": prompt_user}],
            target_model,
            num_predict=640,
            temperature=0.16 if attempt == 0 else 0.12,
            json_mode=True,
        )
        model_used = ai_res["model"]
        parsed = _parse_json_object(ai_res["reply"])
        if not parsed:
            last_reason = "Model response was not valid JSON."
            continue
        validated, reason = _validate_and_normalize_unit(parsed, blueprint)
        if validated is not None:
            return validated, model_used
        last_reason = reason

    raise NotesGenerationError(
        f"Failed to generate valid educational notes for '{subject} ({unit})': {last_reason}"
    )


async def generate_structured_notes_with_ollama(
    academic_meta: dict[str, Any],
    target_model: str,
    lang_label: str,
    source_context: str = "",
    progress_cb: Any = None,
) -> dict[str, Any]:
    """Generate and validate complete structured academic study notes JSON via local Ollama."""
    course = _clean_text(academic_meta.get("course"))
    level = _clean_text(academic_meta.get("academicLevel")) or "General Engineering"
    doc_title = _clean_text(academic_meta.get("documentTitle"))
    if not course or not doc_title or _BAD_TITLE_PHRASE_RE.search(doc_title):
        raise NotesGenerationError("Invalid document title or course metadata extracted from request.")

    has_uploaded_syllabus = bool(source_context and len(source_context.strip()) >= 80)
    domain = academic_meta.get("notesDomain") or "general_notes"

    if has_uploaded_syllabus:
        if progress_cb:
            progress_cb("Planning units from uploaded syllabus...")
        curriculum = await _plan_custom_curriculum_with_ollama(
            academic_meta, target_model, lang_label, source_context=source_context
        )
        syllabus_notice = (
            "Prepared using the uploaded/attached course syllabus or reference document."
        )
    else:
        curriculum = _default_curriculum_for_domain(domain, academic_meta)
        if not curriculum:
            if progress_cb:
                progress_cb(f"Planning study units for {course}...")
            curriculum = await _plan_custom_curriculum_with_ollama(
                academic_meta, target_model, lang_label, source_context=""
            )
        elif domain == "first_year_aiml" and "0.5b" in target_model.lower():
            # Keep 4 core engineering units on 0.5B CPU models so PDF generation completes quickly
            curriculum = curriculum[:4]
        if domain == "first_year_aiml":
            syllabus_notice = (
                "General First-Year Engineering Study Guide: No official syllabus was provided. "
                "Subjects and units below represent general first-year AI & ML engineering topics "
                "(not a verified Rajarajeswari College or specific university syllabus)."
            )
        else:
            syllabus_notice = (
                "General Educational Study Guide: No official syllabus was uploaded; structured into standard subject units."
            )

    sections: list[dict[str, Any]] = []
    model_used = target_model
    seen_units: set[str] = set()
    total_units = len(curriculum)
    for idx, blueprint in enumerate(curriculum, start=1):
        if progress_cb:
            progress_cb(f"Writing Unit {idx}/{total_units}: {blueprint['subject']}...")
        unit_data, used_model = await _generate_unit_with_ollama(
            blueprint,
            academic_meta,
            target_model,
            lang_label,
            source_context=source_context if has_uploaded_syllabus else "",
        )
        model_used = used_model
        unit_key = unit_data["unit"].lower()
        if unit_key in seen_units:
            continue
        seen_units.add(unit_key)
        sections.append(unit_data)

    if not sections:
        raise NotesGenerationError(f"No valid study note sections were generated for '{doc_title}'.")

    # Final document-level validation
    all_text = " ".join(
        f"{s['subject']} {s['unit']} {s['topic']} {s['definition']} {s['explanation']}"
        for s in sections
    ).lower()
    course_kws = [w for w in re.findall(r"[a-z]{2,}", course.lower()) if w not in {"and", "the", "for", "year", "notes", "of", "in"}]
    if course_kws and not any(re.search(rf"\b{re.escape(kw)}\b", all_text) for kw in course_kws):
        raise NotesGenerationError(f"Generated PDF content did not match the requested subject '{course}'.")

    return {
        "title": doc_title,
        "subject": course,
        "course": course,
        "academicLevel": level,
        "documentType": academic_meta.get("documentType") or "Study Notes",
        "language": lang_label,
        "detailLevel": academic_meta.get("detailLevel") or "Detailed explanations",
        "syllabusUsed": has_uploaded_syllabus,
        "syllabusNotice": syllabus_notice,
        "sections": sections,
        "model": model_used,
    }


# -------------------------------------------------------------------------
# ReportLab Professional Study Notes PDF Renderer
# -------------------------------------------------------------------------
def build_notes_pdf_sync(output_path: Path, notes_data: dict[str, Any]) -> int:
    try:
        from reportlab.graphics.shapes import Drawing, Line, Polygon, Rect, String
        from reportlab.lib import colors
        from reportlab.lib.pagesizes import letter
        from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
        from reportlab.lib.units import inch
        from reportlab.platypus import KeepTogether, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
        from reportlab.platypus.tableofcontents import TableOfContents
    except ImportError as exc:
        raise RuntimeError("reportlab is not installed. Run `pip install reportlab` to generate PDF files.") from exc

    from xml.sax.saxutils import escape as xml_escape

    page_tracker = {"pages": 1}
    doc_title = str(notes_data.get("title") or "Engineering Study Notes")
    course = str(notes_data.get("course") or doc_title)
    level = str(notes_data.get("academicLevel") or "General Engineering")
    lang_label = str(notes_data.get("language") or "English")
    model_used = str(notes_data.get("model") or "Local Ollama")

    class _NotesDocTemplate(SimpleDocTemplate):
        def afterFlowable(self, flowable):
            if isinstance(flowable, Paragraph):
                st_name = getattr(flowable.style, "name", "")
                plain = flowable.getPlainText()
                if st_name == "EchoNoteSubject":
                    self.notify("TOCEntry", (0, plain, self.page))
                elif st_name == "EchoNoteUnit":
                    self.notify("TOCEntry", (1, plain, self.page))

    def on_page(canvas_obj, _doc_obj):
        pnum = canvas_obj.getPageNumber()
        page_tracker["pages"] = max(page_tracker["pages"], pnum)
        if pnum == 1:
            return
        canvas_obj.saveState()
        # Running Header
        canvas_obj.setStrokeColor(colors.HexColor("#cbd5e1"))
        canvas_obj.setLineWidth(0.5)
        canvas_obj.line(0.75 * inch, 10.42 * inch, 7.75 * inch, 10.42 * inch)
        canvas_obj.setFont("Helvetica-Bold", 8.5)
        canvas_obj.setFillColor(colors.HexColor("#1e3a8a"))
        canvas_obj.drawString(0.75 * inch, 10.50 * inch, f"{course} ({level})"[:78])
        canvas_obj.setFont("Helvetica", 8.0)
        canvas_obj.setFillColor(colors.HexColor("#64748b"))
        canvas_obj.drawRightString(7.75 * inch, 10.50 * inch, "EchoMind AI Study Guide")
        # Running Footer
        canvas_obj.line(0.75 * inch, 0.62 * inch, 7.75 * inch, 0.62 * inch)
        canvas_obj.setFont("Helvetica", 8.5)
        canvas_obj.drawString(0.75 * inch, 0.45 * inch, "Generated offline locally by EchoMind AI")
        canvas_obj.drawRightString(7.75 * inch, 0.45 * inch, f"Page {pnum}")
        canvas_obj.restoreState()

    doc = _NotesDocTemplate(
        str(output_path),
        pagesize=letter,
        leftMargin=0.75 * inch,
        rightMargin=0.75 * inch,
        topMargin=0.78 * inch,
        bottomMargin=0.75 * inch,
        title=doc_title,
    )

    styles = getSampleStyleSheet()
    cover_title_style = ParagraphStyle(
        "EchoCoverTitle",
        parent=styles["Title"],
        fontName="Helvetica-Bold",
        fontSize=24,
        leading=30,
        textColor=colors.white,
        spaceAfter=6,
    )
    cover_sub_style = ParagraphStyle(
        "EchoCoverSub",
        parent=styles["BodyText"],
        fontName="Helvetica",
        fontSize=12,
        leading=16,
        textColor=colors.HexColor("#bae6fd"),
        spaceAfter=4,
    )
    toc_heading_style = ParagraphStyle(
        "EchoTocTitle",
        parent=styles["Heading1"],
        fontName="Helvetica-Bold",
        fontSize=18,
        leading=22,
        textColor=colors.HexColor("#0f172a"),
        spaceAfter=10,
    )
    subject_heading_style = ParagraphStyle(
        "EchoNoteSubject",
        parent=styles["Heading1"],
        fontName="Helvetica-Bold",
        fontSize=16,
        leading=20,
        textColor=colors.HexColor("#1e3a8a"),
        spaceBefore=10,
        spaceAfter=4,
    )
    unit_heading_style = ParagraphStyle(
        "EchoNoteUnit",
        parent=styles["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=13,
        leading=17,
        textColor=colors.HexColor("#0f172a"),
        spaceBefore=6,
        spaceAfter=6,
    )
    subhead_style = ParagraphStyle(
        "EchoNoteSubhead",
        parent=styles["Heading3"],
        fontName="Helvetica-Bold",
        fontSize=11,
        leading=15,
        textColor=colors.HexColor("#1d4ed8"),
        spaceBefore=8,
        spaceAfter=4,
    )
    body_style = ParagraphStyle(
        "EchoNoteBody",
        parent=styles["BodyText"],
        fontName="Helvetica",
        fontSize=10.2,
        leading=15,
        textColor=colors.HexColor("#1e293b"),
        spaceAfter=5,
    )
    bullet_style = ParagraphStyle(
        "EchoNoteBullet",
        parent=body_style,
        leftIndent=15,
        spaceAfter=3.5,
    )
    def_style = ParagraphStyle(
        "EchoDefinitionBox",
        parent=body_style,
        fontSize=10.2,
        leading=15,
        backColor=colors.HexColor("#eff6ff"),
        borderColor=colors.HexColor("#2563eb"),
        borderWidth=1.0,
        borderPadding=8,
        spaceBefore=4,
        spaceAfter=8,
    )
    formula_style = ParagraphStyle(
        "EchoFormulaBox",
        parent=body_style,
        fontName="Courier-Bold",
        fontSize=9.4,
        leading=14,
        textColor=colors.HexColor("#3b0764"),
        backColor=colors.HexColor("#f5f3ff"),
        borderColor=colors.HexColor("#7c3aed"),
        borderWidth=0.9,
        borderPadding=8,
        spaceBefore=4,
        spaceAfter=8,
    )
    code_style = ParagraphStyle(
        "EchoNoteCode",
        parent=body_style,
        fontName="Courier",
        fontSize=8.6,
        leading=12.5,
        textColor=colors.HexColor("#0f172a"),
        backColor=colors.HexColor("#f1f5f9"),
        borderColor=colors.HexColor("#cbd5e1"),
        borderWidth=0.7,
        borderPadding=8,
        spaceBefore=3,
        spaceAfter=5,
    )
    output_style = ParagraphStyle(
        "EchoCodeOut",
        parent=body_style,
        fontName="Courier",
        fontSize=8.6,
        leading=12.5,
        textColor=colors.HexColor("#064e3b"),
        backColor=colors.HexColor("#ecfdf5"),
        borderColor=colors.HexColor("#10b981"),
        borderWidth=0.7,
        borderPadding=7,
        spaceBefore=2,
        spaceAfter=8,
    )
    revision_style = ParagraphStyle(
        "EchoRevisionBox",
        parent=body_style,
        backColor=colors.HexColor("#f0fdf4"),
        borderColor=colors.HexColor("#16a34a"),
        borderWidth=0.8,
        borderPadding=8,
        spaceBefore=4,
        spaceAfter=8,
    )
    notice_style = ParagraphStyle(
        "EchoNoticeBox",
        parent=body_style,
        fontSize=9.6,
        leading=14,
        textColor=colors.HexColor("#78350f") if not notes_data.get("syllabusUsed") else colors.HexColor("#14532d"),
        backColor=colors.HexColor("#fef3c7") if not notes_data.get("syllabusUsed") else colors.HexColor("#dcfce7"),
        borderColor=colors.HexColor("#d97706") if not notes_data.get("syllabusUsed") else colors.HexColor("#16a34a"),
        borderWidth=0.9,
        borderPadding=9,
        spaceBefore=6,
        spaceAfter=8,
    )
    tbl_hdr_style = ParagraphStyle(
        "EchoTblHdr",
        parent=body_style,
        fontName="Helvetica-Bold",
        fontSize=9.3,
        leading=12.5,
        textColor=colors.white,
        spaceAfter=0,
    )
    tbl_cell_style = ParagraphStyle(
        "EchoTblCell",
        parent=body_style,
        fontSize=9.2,
        leading=12.5,
        textColor=colors.HexColor("#1e293b"),
        spaceAfter=0,
    )

    def _make_flowchart_drawing(steps: list[str]) -> Drawing:
        import textwrap
        usable_w = 6.9 * inch
        n = min(5, max(2, len(steps)))
        gap = 14
        box_w = (usable_w - gap * (n - 1)) / n
        box_h = 46
        d = Drawing(usable_w, box_h + 12)
        for i in range(n):
            x = i * (box_w + gap)
            y = 6
            d.add(Rect(x, y, box_w, box_h, rx=5, ry=5, fillColor=colors.HexColor("#eff6ff"), strokeColor=colors.HexColor("#2563eb"), strokeWidth=1))
            wrapped = textwrap.wrap(steps[i], width=14)[:2] or [steps[i][:14]]
            if len(wrapped) == 1:
                d.add(String(x + box_w / 2.0, y + box_h / 2.0 - 3, wrapped[0], fontName="Helvetica-Bold", fontSize=7.2, fillColor=colors.HexColor("#0f172a"), textAnchor="middle"))
            else:
                d.add(String(x + box_w / 2.0, y + box_h / 2.0 + 4, wrapped[0], fontName="Helvetica-Bold", fontSize=7.0, fillColor=colors.HexColor("#0f172a"), textAnchor="middle"))
                d.add(String(x + box_w / 2.0, y + box_h / 2.0 - 7, wrapped[1], fontName="Helvetica-Bold", fontSize=7.0, fillColor=colors.HexColor("#0f172a"), textAnchor="middle"))
            if i < n - 1:
                ax1 = x + box_w + 2
                ax2 = x + box_w + gap - 3
                ym = y + box_h / 2.0
                d.add(Line(ax1, ym, ax2, ym, strokeColor=colors.HexColor("#1d4ed8"), strokeWidth=1.2))
                d.add(Polygon([ax2, ym + 3, ax2 + 4, ym, ax2, ym - 3], fillColor=colors.HexColor("#1d4ed8"), strokeColor=colors.HexColor("#1d4ed8")))
        return d

    def _format_code_html(code_txt: str) -> str:
        lines_out: list[str] = []
        for raw_ln in code_txt.splitlines():
            exp = raw_ln.replace("\t", "    ")
            lead = len(exp) - len(exp.lstrip(" "))
            lines_out.append(("&nbsp;" * lead) + (xml_escape(exp.lstrip(" ")) or "&nbsp;"))
        return "<br/>".join(lines_out)

    story: list[Any] = []

    # ---------------- COVER PAGE ----------------
    banner = Table(
        [
            [Paragraph(xml_escape(doc_title), cover_title_style)],
            [Paragraph(xml_escape(f"{course}  •  {level}"), cover_sub_style)],
        ],
        colWidths=[7.0 * inch],
    )
    banner.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#0f172a")),
                ("LINEABOVE", (0, 0), (-1, 0), 4, colors.HexColor("#38bdf8")),
                ("LINEBELOW", (0, -1), (-1, -1), 4, colors.HexColor("#6366f1")),
                ("LEFTPADDING", (0, 0), (-1, -1), 18),
                ("RIGHTPADDING", (0, 0), (-1, -1), 18),
                ("TOPPADDING", (0, 0), (0, 0), 22),
                ("BOTTOMPADDING", (0, -1), (-1, -1), 22),
            ]
        )
    )
    story.append(Spacer(1, 0.35 * inch))
    story.append(banner)
    story.append(Spacer(1, 0.25 * inch))

    gen_stamp = datetime.now().strftime("%Y-%m-%d %H:%M")
    meta_rows = [
        ["Document Title", doc_title],
        ["Course / Subject", course],
        ["Academic Level", level],
        ["Format", str(notes_data.get("documentType") or "Detailed Study Notes")],
        ["Detail Level", str(notes_data.get("detailLevel") or "Detailed explanations")],
        ["Language", lang_label],
        ["Generated With", f"EchoMind AI Offline ({model_used})"],
        ["Generated On", gen_stamp],
    ]
    meta_table = Table(
        [[Paragraph(f"<b>{xml_escape(k)}</b>", tbl_cell_style), Paragraph(xml_escape(v), tbl_cell_style)] for k, v in meta_rows],
        colWidths=[2.1 * inch, 4.9 * inch],
    )
    meta_table.setStyle(
        TableStyle(
            [
                ("ROWBACKGROUNDS", (0, 0), (-1, -1), [colors.HexColor("#f8fafc"), colors.white]),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
                ("PADDING", (0, 0), (-1, -1), 8),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )
    story.append(meta_table)
    story.append(Spacer(1, 0.20 * inch))
    story.append(
        Paragraph(
            f"<b>Syllabus Scope Notice:</b> {xml_escape(str(notes_data.get('syllabusNotice') or ''))}",
            notice_style,
        )
    )
    story.append(Spacer(1, 0.20 * inch))

    # Subjects Overview on Cover
    subj_preview = _clean_list([f"{s['subjectCode']}: {s['subject']} — {s['unit']}" for s in notes_data["sections"]], max_items=10)
    if subj_preview:
        story.append(Paragraph("<b>Included Subjects &amp; Modules:</b>", body_style))
        for sp in subj_preview:
            story.append(Paragraph(f"&bull;&nbsp;&nbsp;{xml_escape(sp)}", bullet_style))

    story.append(PageBreak())

    # ---------------- TABLE OF CONTENTS ----------------
    story.append(Paragraph("Table of Contents", toc_heading_style))
    toc = TableOfContents()
    toc.levelStyles = [
        ParagraphStyle("TOCLevel0", fontName="Helvetica-Bold", fontSize=10.5, leading=14, leftIndent=0, firstLineIndent=0, spaceBefore=5, textColor=colors.HexColor("#1e3a8a")),
        ParagraphStyle("TOCLevel1", fontName="Helvetica", fontSize=9.6, leading=13, leftIndent=16, firstLineIndent=0, spaceBefore=2, textColor=colors.HexColor("#334155")),
    ]
    story.append(toc)
    story.append(PageBreak())

    # ---------------- SUBJECT & UNIT SECTIONS ----------------
    last_subject = ""
    for sec in notes_data["sections"]:
        subj_label = f"{sec['subjectCode']}: {sec['subject']}"
        unit_label = sec["unit"]
        top_flowables: list[Any] = []
        if subj_label != last_subject:
            top_flowables.append(Paragraph(xml_escape(subj_label), subject_heading_style))
            last_subject = subj_label
        top_flowables.append(Paragraph(xml_escape(unit_label), unit_heading_style))
        if sec.get("topic") and sec["topic"].lower() not in unit_label.lower():
            top_flowables.append(Paragraph(f"<b>Topic Focus:</b> {xml_escape(sec['topic'])}", body_style))
        story.append(KeepTogether(top_flowables))

        if sec.get("introduction"):
            story.append(Paragraph("1. Topic Introduction", subhead_style))
            story.append(Paragraph(xml_escape(sec["introduction"]), body_style))

        if sec.get("definition"):
            story.append(Paragraph("2. Key Definition", subhead_style))
            story.append(Paragraph(f"<b>Definition:</b> {xml_escape(sec['definition'])}", def_style))

        if sec.get("explanation"):
            story.append(Paragraph("3. Detailed Explanation", subhead_style))
            story.append(Paragraph(xml_escape(sec["explanation"]), body_style))

        if sec.get("keyConcepts"):
            story.append(Paragraph("4. Important Concepts", subhead_style))
            for kc in sec["keyConcepts"]:
                story.append(Paragraph(f"&bull;&nbsp;&nbsp;{xml_escape(kc)}", bullet_style))

        if sec.get("formulas"):
            story.append(Paragraph("5. Key Formulas", subhead_style))
            formula_html = "<br/>".join(f"&bull; {xml_escape(f)}" for f in sec["formulas"])
            story.append(Paragraph(formula_html, formula_style))

        if sec.get("solvedProblems"):
            story.append(Paragraph("6. Step-by-Step Solved Numerical Problems", subhead_style))
            for idx, sp in enumerate(sec["solvedProblems"], start=1):
                story.append(Paragraph(f"<b>Problem {idx}:</b> {xml_escape(sp['problem'])}", body_style))
                for st_idx, st_line in enumerate(sp.get("steps") or [], start=1):
                    story.append(Paragraph(f"<i>Step {st_idx}:</i> {xml_escape(st_line)}", bullet_style))
                if sp.get("answer"):
                    story.append(Paragraph(f"<b>Final Answer:</b> {xml_escape(sp['answer'])}", def_style))

        if sec.get("codeExamples"):
            story.append(Paragraph("7. Programming Examples &amp; Expected Output", subhead_style))
            for ce in sec["codeExamples"]:
                story.append(Paragraph(f"<b>{xml_escape(ce.get('title') or 'Example Program')}</b>", body_style))
                story.append(Paragraph(_format_code_html(ce["code"]), code_style))
                if ce.get("explanation"):
                    story.append(Paragraph(f"<b>Explanation:</b> {xml_escape(ce['explanation'])}", body_style))
                if ce.get("expectedOutput"):
                    story.append(Paragraph(f"<b>Expected Output:</b><br/>{_format_code_html(ce['expectedOutput'])}", output_style))

        if sec.get("examples"):
            story.append(Paragraph("Examples", subhead_style))
            for ex in sec["examples"]:
                story.append(Paragraph(f"&bull;&nbsp;&nbsp;{xml_escape(ex)}", bullet_style))

        if sec.get("diagramFlow") and len(sec["diagramFlow"]) >= 2:
            story.append(Paragraph("Process Flowchart", subhead_style))
            story.append(_make_flowchart_drawing(sec["diagramFlow"]))
            story.append(Spacer(1, 0.06 * inch))

        if sec.get("comparisonTable"):
            tbl_d = sec["comparisonTable"]
            n_cols = max(1, len(tbl_d["headers"]))
            col_w = (7.0 * inch) / n_cols
            hdr = [Paragraph(xml_escape(h), tbl_hdr_style) for h in tbl_d["headers"]]
            rows_p = []
            for r in tbl_d["rows"]:
                padded = list(r[:n_cols]) + [""] * max(0, n_cols - len(r))
                rows_p.append([Paragraph(xml_escape(c), tbl_cell_style) for c in padded])
            tbl = Table([hdr] + rows_p, colWidths=[col_w] * n_cols, repeatRows=1)
            tbl.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1e3a8a")),
                        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f1f5f9")]),
                        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
                        ("VALIGN", (0, 0), (-1, -1), "TOP"),
                        ("PADDING", (0, 0), (-1, -1), 6),
                    ]
                )
            )
            story.append(Spacer(1, 0.05 * inch))
            story.append(tbl)
            story.append(Spacer(1, 0.08 * inch))

        if sec.get("applications"):
            story.append(Paragraph("Applications", subhead_style))
            for app_pt in sec["applications"]:
                story.append(Paragraph(f"&bull;&nbsp;&nbsp;{xml_escape(app_pt)}", bullet_style))

        if sec.get("advantages") or sec.get("disadvantages"):
            story.append(Paragraph("Advantages &amp; Disadvantages", subhead_style))
            adv = sec.get("advantages") or ["-"]
            dis = sec.get("disadvantages") or ["-"]
            rows_ad = []
            for r_i in range(max(len(adv), len(dis))):
                a_txt = adv[r_i] if r_i < len(adv) else ""
                d_txt = dis[r_i] if r_i < len(dis) else ""
                rows_ad.append([Paragraph(xml_escape(a_txt), tbl_cell_style), Paragraph(xml_escape(d_txt), tbl_cell_style)])
            ad_tbl = Table(
                [[Paragraph("Advantages", tbl_hdr_style), Paragraph("Disadvantages", tbl_hdr_style)]] + rows_ad,
                colWidths=[3.5 * inch, 3.5 * inch],
                repeatRows=1,
            )
            ad_tbl.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1e3a8a")),
                        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f1f5f9")]),
                        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
                        ("VALIGN", (0, 0), (-1, -1), "TOP"),
                        ("PADDING", (0, 0), (-1, -1), 6),
                    ]
                )
            )
            story.append(ad_tbl)
            story.append(Spacer(1, 0.08 * inch))

        if sec.get("importantQuestions"):
            story.append(Paragraph("Important Exam Questions &amp; Answers", subhead_style))
            for qi, qobj in enumerate(sec["importantQuestions"], start=1):
                story.append(Paragraph(f"<b>Q{qi}. {xml_escape(qobj['question'])}</b>", body_style))
                if qobj.get("answer"):
                    story.append(Paragraph(f"<i>Ans:</i> {xml_escape(qobj['answer'])}", bullet_style))

        if sec.get("practiceQuestions"):
            story.append(Paragraph("Practice Questions", subhead_style))
            for p_i, pq in enumerate(sec["practiceQuestions"], start=1):
                story.append(Paragraph(f"{p_i}. {xml_escape(pq)}", bullet_style))

        if sec.get("revisionPoints"):
            story.append(Paragraph("Quick Revision Points", subhead_style))
            rev_html = "<br/>".join(f"&bull;&nbsp;{xml_escape(rp)}" for rp in sec["revisionPoints"])
            story.append(Paragraph(rev_html, revision_style))

        story.append(Spacer(1, 0.14 * inch))

    doc.multiBuild(story, onFirstPage=on_page, onLaterPages=on_page)
    return page_tracker["pages"]
