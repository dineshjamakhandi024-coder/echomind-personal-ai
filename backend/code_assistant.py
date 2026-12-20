"""EchoMind AI — Restricted Coding Assistant & Isolated Python Sandbox (100% Offline)."""

from __future__ import annotations

import ast
import asyncio
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time
from typing import Any

from . import ollama_client


class CodeAssistantError(RuntimeError):
    """Raised when code assistance or sandbox validation fails."""


SUPPORTED_LANGUAGES = (
    "Python",
    "C",
    "C++",
    "Java",
    "JavaScript",
    "HTML",
    "CSS",
    "SQL",
    "TypeScript",
    "Bash / PowerShell",
)

SUPPORTED_TASKS = {
    "generate": "Write clean, well-structured, runnable code with brief comments and usage example.",
    "explain": "Explain how the code works step by step, line by line or block by block, in clear simple language.",
    "debug": "Identify bugs, syntax issues, runtime errors, or edge-case flaws, explain the root cause, and provide corrected code.",
    "improve": "Refactor and optimize the code for readability, performance, time/space complexity, and safety.",
    "algorithm": "Explain the underlying algorithm, step-by-step trace on sample input, time/space complexity, and clean implementation.",
    "examples": "Provide practical runnable programming examples with clear explanations and expected output.",
}

_ALLOWED_SANDBOX_MODULES = {
    "math", "cmath", "statistics", "random", "itertools", "functools",
    "collections", "datetime", "json", "re", "string", "heapq", "bisect",
    "decimal", "fractions", "typing",
}

_FORBIDDEN_NAMES = {
    "eval", "exec", "compile", "__import__", "open", "input", "breakpoint",
    "globals", "locals", "vars", "dir", "getattr", "setattr", "delattr",
    "memoryview", "exit", "quit",
}


def validate_safe_python_ast(code: str, extra_allowed_modules: set[str] | None = None) -> tuple[bool, str]:
    """Statically reject dangerous imports, builtins, and dunder reflection before sandbox execution."""
    allowed_mods = _ALLOWED_SANDBOX_MODULES | (extra_allowed_modules or set())
    try:
        tree = ast.parse(code)
    except SyntaxError as exc:
        return False, f"Syntax error on line {exc.lineno}: {exc.msg}"

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                root_pkg = alias.name.split(".")[0]
                if root_pkg not in allowed_mods:
                    return False, f"Import '{alias.name}' is blocked in the restricted offline sandbox."
        elif isinstance(node, ast.ImportFrom):
            root_pkg = (node.module or "").split(".")[0]
            if root_pkg not in allowed_mods:
                return False, f"Import from '{node.module}' is blocked in the restricted offline sandbox."
        elif isinstance(node, ast.Name):
            if node.id in _FORBIDDEN_NAMES or (node.id.startswith("__") and node.id.endswith("__")):
                return False, f"Restricted identifier '{node.id}' is not allowed in the sandbox."
        elif isinstance(node, ast.Attribute):
            if node.attr.startswith("__"):
                return False, f"Dunder attribute access '.{node.attr}' is blocked in the sandbox."
    return True, ""


def execute_restricted_python_sync(code: str, stdin_text: str = "", timeout_sec: int = 5) -> dict[str, Any]:
    """Execute validated Python code inside an isolated `-I` subprocess with strict timeout & output caps."""
    clean_code = (code or "").strip()
    if not clean_code:
        raise CodeAssistantError("Code cannot be empty.")
    if len(clean_code) > 20000:
        raise CodeAssistantError("Code exceeds 20,000 character sandbox limit.")

    ok, reason = validate_safe_python_ast(clean_code)
    if not ok:
        return {
            "ok": False,
            "blocked": True,
            "stdout": "",
            "stderr": reason,
            "exitCode": -1,
            "durationMs": 0,
        }

    runner_wrapper = (
        "import builtins as _b, sys as _s\n"
        "_SAFE_BUILTINS = {k: getattr(_b, k) for k in ("
        "'abs','all','any','ascii','bin','bool','bytearray','bytes','callable','chr',"
        "'complex','dict','divmod','enumerate','filter','float','format','frozenset',"
        "'hash','hex','int','isinstance','issubclass','iter','len','list','map','max',"
        "'min','next','object','oct','ord','pow','print','range','repr','reversed',"
        "'round','set','slice','sorted','str','sum','tuple','type','zip',"
        "'Exception','ValueError','TypeError','KeyError','IndexError','ZeroDivisionError','StopIteration'"
        ") if hasattr(_b, k)}\n"
        "_ALLOWED_MODS = {'math','cmath','statistics','random','itertools','functools',"
        "'collections','datetime','json','re','string','heapq','bisect','decimal','fractions','typing'}\n"
        "_real_import = _b.__import__\n"
        "def _guarded_import(name, globals=None, locals=None, fromlist=(), level=0):\n"
        "    if level != 0 or name.split('.')[0] not in _ALLOWED_MODS:\n"
        "        raise ImportError(f'Module {name!r} is disabled in restricted sandbox.')\n"
        "    return _real_import(name, globals, locals, fromlist, level)\n"
        "_SAFE_BUILTINS['__import__'] = _guarded_import\n"
        "with _b.open('script_user.py', 'r', encoding='utf-8') as _f:\n"
        "    _src = _f.read()\n"
        "_ns = {'__name__': '__main__', '__builtins__': _SAFE_BUILTINS}\n"
        "exec(compile(_src, 'user_code.py', 'exec'), _ns)\n"
    )

    with tempfile.TemporaryDirectory(prefix="echomind_py_sandbox_") as tmpdir:
        tmp_path = Path(tmpdir)
        (tmp_path / "script_user.py").write_text(clean_code, encoding="utf-8")
        (tmp_path / "_runner.py").write_text(runner_wrapper, encoding="utf-8")

        t0 = time.perf_counter()
        try:
            proc = subprocess.run(
                [sys.executable, "-I", "_runner.py"],
                cwd=str(tmp_path),
                input=stdin_text[:4000],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=max(1, min(8, timeout_sec)),
                env={"PYTHONDONTWRITEBYTECODE": "1", "PYTHONIOENCODING": "utf-8"},
                check=False,
            )
            elapsed_ms = int((time.perf_counter() - t0) * 1000)
            stdout_txt = (proc.stdout or "")[:24000]
            stderr_txt = (proc.stderr or "")[:12000]
            return {
                "ok": proc.returncode == 0,
                "blocked": False,
                "stdout": stdout_txt,
                "stderr": stderr_txt,
                "exitCode": proc.returncode,
                "durationMs": elapsed_ms,
            }
        except subprocess.TimeoutExpired:
            return {
                "ok": False,
                "blocked": False,
                "stdout": "",
                "stderr": f"Execution timed out after {timeout_sec}s (possible infinite loop).",
                "exitCode": -1,
                "durationMs": timeout_sec * 1000,
            }


async def execute_restricted_python(code: str, stdin_text: str = "") -> dict[str, Any]:
    return await asyncio.to_thread(execute_restricted_python_sync, code, stdin_text)


async def run_coding_task(
    *,
    language: str,
    task: str,
    prompt: str,
    code: str = "",
    error_text: str = "",
    target_model: str,
    response_lang_label: str = "English",
) -> dict[str, Any]:
    clean_lang = (language or "Python").strip()[:40]
    clean_task = (task or "generate").strip().lower()
    if clean_task not in SUPPORTED_TASKS:
        clean_task = "generate"
    clean_prompt = (prompt or "").strip()
    clean_code = (code or "").strip()
    clean_err = (error_text or "").strip()

    if not clean_prompt and not clean_code:
        raise CodeAssistantError("Enter a coding prompt or paste code to analyze.")

    task_rule = SUPPORTED_TASKS[clean_task]
    sys_msg = (
        f"You are EchoMind AI Senior Software Engineer specializing in {clean_lang}.\n"
        f"RESPONSE LANGUAGE: Explain in {response_lang_label}, keeping code identifiers accurate.\n"
        f"TASK MODE ({clean_task.upper()}): {task_rule}\n"
        "Always wrap code in fenced Markdown blocks (e.g. ```python ... ```) and clearly explain expected output or edge cases."
    )

    parts: list[str] = [f"Target Language: {clean_lang}"]
    if clean_prompt:
        parts.append(f"Request: {clean_prompt}")
    if clean_code:
        parts.append(f"Code:\n```{clean_lang.lower()}\n{clean_code[:12000]}\n```")
    if clean_err:
        parts.append(f"Observed Error / Output:\n```\n{clean_err[:3000]}\n```")

    res = await ollama_client.generate_chat_reply(
        [{"role": "system", "content": sys_msg}, {"role": "user", "content": "\n\n".join(parts)}],
        target_model,
        num_predict=1250,
        temperature=0.18,
    )
    return {
        "reply": res["reply"],
        "language": clean_lang,
        "task": clean_task,
        "model": res["model"],
    }
