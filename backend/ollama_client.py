"""Async client communicating with local Ollama runtime (Chat, Streaming & Embeddings)."""

from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any
import asyncio
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import threading
import time
from urllib.parse import urlparse, urlunparse
import urllib.error
import urllib.request
import weakref

# Single-flight inference semaphore keyed per running asyncio event loop so 8 GB RAM
# CPU laptops never run overlapping local LLM generations concurrently.
_LOOP_SEMAPHORES: "weakref.WeakKeyDictionary[asyncio.AbstractEventLoop, asyncio.Semaphore]" = weakref.WeakKeyDictionary()


def _get_inference_semaphore() -> asyncio.Semaphore:
    loop = asyncio.get_running_loop()
    sem = _LOOP_SEMAPHORES.get(loop)
    if sem is None:
        sem = asyncio.Semaphore(1)
        _LOOP_SEMAPHORES[loop] = sem
    return sem


def is_loopback_base_url(url: str | None) -> bool:
    clean = (url or "").strip()
    if not clean:
        return True
    parsed = urlparse(clean)
    host = (parsed.hostname or "").lower()
    return host in ("127.0.0.1", "localhost", "::1")


def _format_size_bytes(size_bytes: int | None) -> str:
    if not size_bytes or size_bytes <= 0:
        return ""
    if size_bytes >= 1024 ** 3:
        return f"{size_bytes / (1024 ** 3):.2f} GB"
    return f"{max(1, round(size_bytes / (1024 ** 2)))} MB"

from . import config, hardware

_EMBED_MODEL_HINTS = ("embed", "minilm", "bge-", "e5-", "arctic-embed", "mxbai")
_PREFERRED_CHAT_ORDER = (
    "qwen2.5:1.5b",
    "gemma3:1b",
    "qwen3:1.7b",
    "gemma2:2b",
    "qwen2.5:3b",
    "gemma3:4b",
    "qwen3:4b",
    "qwen2.5:0.5b",
)


def get_ram_aware_preferred_order(total_ram_gb: float = 8.0, free_ram_gb: float = 0.0) -> tuple[str, ...]:
    """Rank installed local models according to real RAM headroom so EchoMind picks the strongest safe model."""
    if total_ram_gb >= 12.0 and (free_ram_gb == 0.0 or free_ram_gb >= 5.2):
        return ("gemma3:4b", "qwen3:4b", "qwen2.5:3b", "qwen3:1.7b", "gemma2:2b", "qwen2.5:1.5b", "gemma3:1b", "qwen2.5:0.5b")
    if free_ram_gb >= 3.6:
        return ("qwen2.5:3b", "qwen3:1.7b", "qwen2.5:1.5b", "gemma2:2b", "gemma3:1b", "qwen2.5:0.5b")
    if free_ram_gb > 0.0 and free_ram_gb < 1.35:
        return ("gemma3:1b", "qwen2.5:0.5b", "qwen2.5:1.5b", "qwen3:1.7b", "qwen2.5:3b")
    return _PREFERRED_CHAT_ORDER


def _select_default_chat_model(chat_models: list[str]) -> str:
    if not chat_models:
        return ""
    try:
        total_gb, free_gb = hardware._get_memory_gb()
    except Exception:
        total_gb, free_gb = 8.0, 0.0
    for pref in get_ram_aware_preferred_order(total_gb, free_gb):
        for name in chat_models:
            if name.lower().startswith(pref):
                return name
    return chat_models[0]


class OllamaUnavailableError(RuntimeError):
    """Raised when Ollama daemon or requested model cannot serve inference."""


def _is_embedding_model(model_name: str) -> bool:
    low = model_name.lower()
    return any(hint in low for hint in _EMBED_MODEL_HINTS)


_NO_PROXY_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def _fast_loopback_target(url: str) -> tuple[str, dict[str, str]]:
    """Avoid Windows 2-second IPv6 localhost fallback delay while preserving localhost Host header."""
    parsed = urlparse(url)
    extra_headers: dict[str, str] = {}
    if (parsed.hostname or "").lower() == "localhost":
        port = parsed.port or (443 if parsed.scheme == "https" else 80)
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.08):
                netloc = f"127.0.0.1:{parsed.port}" if parsed.port else "127.0.0.1"
                extra_headers["Host"] = parsed.netloc
                return urlunparse(parsed._replace(netloc=netloc)), extra_headers
        except OSError:
            pass
    return url, extra_headers


def _http_json(url: str, payload: dict[str, Any] | None = None, timeout: float = 5.0) -> dict[str, Any]:
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    target_url, extra_hdrs = _fast_loopback_target(url)
    headers = {"Accept": "application/json", **extra_hdrs}
    if data is not None:
        headers["Content-Type"] = "application/json"

    req = urllib.request.Request(target_url, data=data, headers=headers, method="POST" if data is not None else "GET")
    opener = _NO_PROXY_OPENER if is_loopback_base_url(url) else urllib.request.build_opener()
    try:
        with opener.open(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8")
            return json.loads(raw)
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        try:
            err_json = json.loads(body)
            detail = err_json.get("error") or body
        except Exception:
            detail = body or str(exc)
        raise OllamaUnavailableError(f"Ollama HTTP {exc.code}: {detail}") from exc
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise OllamaUnavailableError(
            "Local AI model is not running. "
            f"Start Ollama locally ({config.OLLAMA_BASE_URL}) with a local chat model."
        ) from exc


_START_LOCK = threading.Lock()
_LAST_AUTOSTART_ATTEMPT = 0.0
_AUTOSTART_COOLDOWN_SEC = 8.0


def _find_ollama_executable() -> str | None:
    found = shutil.which("ollama")
    if found and Path(found).is_file():
        return found
    candidates = [
        Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Ollama" / "ollama.exe",
        Path(os.environ.get("ProgramFiles", "")) / "Ollama" / "ollama.exe",
        Path(os.environ.get("ProgramFiles(x86)", "")) / "Ollama" / "ollama.exe",
    ]
    for cand in candidates:
        if cand and cand.is_file():
            return str(cand)
    return None


def _ensure_ollama_running_sync() -> bool:
    """Ensure local Ollama daemon on default port 11434 is running, auto-starting silently if needed."""
    global _LAST_AUTOSTART_ATTEMPT
    if not is_loopback_base_url(config.OLLAMA_BASE_URL):
        return False
    parsed = urlparse(config.OLLAMA_BASE_URL)
    if parsed.port not in (None, 11434):
        return False

    tags_url = f"{config.OLLAMA_BASE_URL}/api/tags"
    try:
        _http_json(tags_url, None, 1.5)
        return True
    except OllamaUnavailableError:
        pass

    with _START_LOCK:
        try:
            _http_json(tags_url, None, 1.5)
            return True
        except OllamaUnavailableError:
            pass

        now = time.monotonic()
        if (now - _LAST_AUTOSTART_ATTEMPT) < _AUTOSTART_COOLDOWN_SEC:
            return False
        _LAST_AUTOSTART_ATTEMPT = now

        exe_path = _find_ollama_executable()
        if not exe_path:
            return False

        env = os.environ.copy()
        env.setdefault("OLLAMA_ORIGINS", "http://127.0.0.1:*,http://localhost:*")
        popen_kwargs: dict[str, Any] = {
            "stdin": subprocess.DEVNULL,
            "stdout": subprocess.DEVNULL,
            "stderr": subprocess.DEVNULL,
            "close_fds": True,
            "env": env,
        }
        if sys.platform == "win32":
            popen_kwargs["creationflags"] = (
                getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0x00000200)
                | getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
            )
        else:
            popen_kwargs["start_new_session"] = True

        try:
            subprocess.Popen([exe_path, "serve"], **popen_kwargs)
        except OSError:
            return False

        deadline = time.monotonic() + 8.0
        while time.monotonic() < deadline:
            time.sleep(0.25)
            try:
                _http_json(tags_url, None, 1.5)
                return True
            except OllamaUnavailableError:
                continue
        return False


async def ensure_ollama_running() -> bool:
    return await asyncio.to_thread(_ensure_ollama_running_sync)


async def check_ollama_health(*, autostart: bool = True, timeout_sec: float = 3.0) -> dict[str, Any]:
    try:
        try:
            data = await asyncio.to_thread(_http_json, f"{config.OLLAMA_BASE_URL}/api/tags", None, timeout_sec)
        except OllamaUnavailableError:
            if not autostart:
                raise
            started = await ensure_ollama_running()
            if not started:
                raise
            data = await asyncio.to_thread(_http_json, f"{config.OLLAMA_BASE_URL}/api/tags", None, 5.0)
        raw_models = data.get("models") or []
        names = [m.get("name") for m in raw_models if isinstance(m, dict) and m.get("name")]
        chat_models = [n for n in names if not _is_embedding_model(n)]
        embed_models = [n for n in names if _is_embedding_model(n)]

        model_details: list[dict[str, Any]] = []
        for m in raw_models:
            if not isinstance(m, dict) or not m.get("name"):
                continue
            m_name = str(m["name"])
            if _is_embedding_model(m_name):
                continue
            det = m.get("details") if isinstance(m.get("details"), dict) else {}
            size_bytes = m.get("size") if isinstance(m.get("size"), int) else 0
            model_details.append(
                {
                    "name": m_name,
                    "sizeBytes": size_bytes,
                    "sizeLabel": _format_size_bytes(size_bytes),
                    "parameterSize": str(det.get("parameter_size") or ""),
                    "quantization": str(det.get("quantization_level") or ""),
                    "family": str(det.get("family") or ""),
                }
            )

        chosen_chat = config.OLLAMA_MODEL or _select_default_chat_model(chat_models)
        if config.OLLAMA_MODEL and config.OLLAMA_MODEL not in chat_models:
            matched = next((n for n in chat_models if n.split(":")[0] == config.OLLAMA_MODEL.split(":")[0]), "")
            chosen_chat = matched or config.OLLAMA_MODEL

        chosen_embed = next(
            (n for n in embed_models if n.split(":")[0] == config.OLLAMA_EMBED_MODEL.split(":")[0]),
            embed_models[0] if embed_models else "",
        )

        if not chat_models:
            return {
                "connected": False,
                "models": names,
                "chatModels": [],
                "modelDetails": [],
                "activeModel": "",
                "embedModel": chosen_embed,
                "embedReady": bool(chosen_embed),
                "error": "Ollama is running, but no chat LLM is installed (run e.g. `ollama pull gemma3:1b`).",
            }
        return {
            "connected": True,
            "models": chat_models,
            "allModels": names,
            "modelDetails": model_details,
            "activeModel": chosen_chat,
            "embedModel": chosen_embed,
            "embedReady": bool(chosen_embed),
            "error": None,
        }
    except OllamaUnavailableError as exc:
        return {
            "connected": False,
            "models": [],
            "modelDetails": [],
            "activeModel": config.OLLAMA_MODEL,
            "embedModel": config.OLLAMA_EMBED_MODEL,
            "embedReady": False,
            "error": str(exc),
        }


async def generate_embeddings(texts: list[str], requested_embed_model: str | None = None) -> tuple[list[list[float]], str]:
    if not texts:
        return [], config.OLLAMA_EMBED_MODEL

    health = await check_ollama_health()
    if not health.get("embedReady") and not (health.get("models") or health.get("allModels")):
        raise OllamaUnavailableError(health.get("error") or "Ollama runtime unavailable for embeddings.")

    embed_model = (requested_embed_model or "").strip() or health.get("embedModel") or config.OLLAMA_EMBED_MODEL
    if not health.get("embedReady"):
        raise OllamaUnavailableError(
            f"Local embedding model '{config.OLLAMA_EMBED_MODEL}' is not installed in Ollama. "
            f"Run `ollama pull {config.OLLAMA_EMBED_MODEL}` to enable PDF vector indexing."
        )

    vectors: list[list[float]] = []
    batch_size = 24
    for i in range(0, len(texts), batch_size):
        batch = texts[i : i + batch_size]
        resp = await asyncio.to_thread(
            _http_json,
            f"{config.OLLAMA_BASE_URL}/api/embed",
            {"model": embed_model, "input": batch},
            config.OLLAMA_TIMEOUT_SEC,
        )
        embs = resp.get("embeddings")
        if not isinstance(embs, list) or len(embs) != len(batch):
            raise OllamaUnavailableError("Ollama returned invalid embedding vectors.")
        vectors.extend(embs)

    return vectors, str(embed_model)


async def _get_running_models_sync(timeout_sec: float = 1.5) -> list[dict[str, Any]]:
    try:
        data = await asyncio.to_thread(_http_json, f"{config.OLLAMA_BASE_URL}/api/ps", None, timeout_sec)
        items = data.get("models") or []
        out: list[dict[str, Any]] = []
        for m in items:
            if not isinstance(m, dict) or not m.get("name"):
                continue
            size_b = int(m.get("size") or 0)
            vram_b = int(m.get("size_vram") or 0)
            out.append(
                {
                    "name": str(m["name"]),
                    "sizeMb": round(size_b / (1024 * 1024), 1) if size_b else 0.0,
                    "sizeVramMb": round(vram_b / (1024 * 1024), 1) if vram_b else 0.0,
                    "expiresAt": str(m.get("expires_at") or ""),
                }
            )
        return out
    except Exception:
        return []


async def get_running_models(timeout_sec: float = 1.5) -> list[dict[str, Any]]:
    """Inspect models currently loaded in Ollama RAM/VRAM via /api/ps."""
    return await _get_running_models_sync(timeout_sec=timeout_sec)


async def unload_model(model_name: str) -> bool:
    """Ask Ollama to release a model from RAM immediately (keep_alive=0)."""
    clean = (model_name or "").strip()
    if not clean:
        return False
    try:
        await asyncio.to_thread(
            _http_json,
            f"{config.OLLAMA_BASE_URL}/api/generate",
            {"model": clean, "prompt": "", "keep_alive": 0},
            5.0,
        )
        return True
    except Exception:
        return False


async def _prepare_chat_payload(
    messages: list[dict[str, str]],
    requested_model: str | None = None,
    *,
    stream: bool = False,
    num_predict: int | None = None,
    temperature: float | None = None,
    json_mode: bool = False,
    options_override: dict[str, Any] | None = None,
) -> tuple[dict[str, Any], str]:
    health = await check_ollama_health()
    if not health["connected"]:
        raise OllamaUnavailableError(health["error"] or "Ollama runtime unavailable.")

    target_model = (requested_model or "").strip() or health["activeModel"]
    if not target_model:
        raise OllamaUnavailableError("No local Ollama chat model is available.")
    installed = health.get("models") or []
    if installed and target_model not in installed:
        matched = next((n for n in installed if n.split(":")[0] == target_model.split(":")[0]), "")
        if matched and not (requested_model or "").strip():
            target_model = matched
        elif not matched or (requested_model or "").strip():
            avail = ", ".join(installed)
            raise OllamaUnavailableError(
                f"Ollama HTTP 404: model '{target_model}' not found locally. Installed models: {avail}."
            )

    clean_messages: list[dict[str, str]] = []
    for item in messages:
        if not isinstance(item, dict):
            continue
        role = str(item.get("role") or "").strip().lower()
        content = str(item.get("content") or "").strip()
        if role in ("system", "user", "assistant") and content:
            clean_messages.append({"role": role, "content": content})
    if not clean_messages:
        raise OllamaUnavailableError("Cannot send an empty message sequence to the local model.")

    opts: dict[str, Any] = {
        "temperature": 0.35 if temperature is None else float(temperature),
        "top_p": 0.9,
        "top_k": 40,
        "repeat_penalty": 1.16,
        "repeat_last_n": 128,
        "presence_penalty": 0.25,
        "num_ctx": 2048,
        "num_predict": 640 if num_predict is None else int(num_predict),
    }
    if options_override:
        for k, v in options_override.items():
            if v is not None:
                opts[k] = v
        # Explicit caller temperature / num_predict take priority over base override
        if temperature is not None:
            opts["temperature"] = float(temperature)
        if num_predict is not None:
            opts["num_predict"] = int(num_predict)

    payload: dict[str, Any] = {
        "model": target_model,
        "messages": clean_messages,
        "stream": stream,
        "keep_alive": config.OLLAMA_KEEP_ALIVE,
        "options": opts,
    }
    if target_model.lower().startswith("qwen3"):
        payload["think"] = False
    if json_mode:
        payload["format"] = "json"
    return payload, target_model


async def generate_chat_reply(
    messages: list[dict[str, str]],
    requested_model: str | None = None,
    *,
    num_predict: int | None = None,
    temperature: float | None = None,
    json_mode: bool = False,
    options_override: dict[str, Any] | None = None,
) -> dict[str, str]:
    payload, target_model = await _prepare_chat_payload(
        messages,
        requested_model,
        stream=False,
        num_predict=num_predict,
        temperature=temperature,
        json_mode=json_mode,
        options_override=options_override,
    )

    async with _get_inference_semaphore():
        resp = await asyncio.to_thread(
            _http_json,
            f"{config.OLLAMA_BASE_URL}/api/chat",
            payload,
            config.OLLAMA_TIMEOUT_SEC,
        )

    msg = resp.get("message") if isinstance(resp.get("message"), dict) else {}
    reply_text = (msg.get("content") or resp.get("response") or "").strip()
    reply_text = re.sub(r"<think>[\s\S]*?</think>\s*", "", reply_text).strip()
    if not reply_text:
        raise OllamaUnavailableError("Local AI model returned an empty response.")

    return {
        "reply": reply_text,
        "model": str(resp.get("model") or target_model),
        "doneReason": str(resp.get("done_reason") or ""),
    }


async def stream_chat_reply(
    messages: list[dict[str, str]],
    requested_model: str | None = None,
    *,
    num_predict: int | None = None,
    temperature: float | None = None,
    options_override: dict[str, Any] | None = None,
) -> AsyncIterator[dict[str, Any]]:
    """Stream real-time tokens from local Ollama /api/chat without buffering the whole response."""
    payload, target_model = await _prepare_chat_payload(
        messages,
        requested_model,
        stream=True,
        num_predict=num_predict,
        temperature=temperature,
        options_override=options_override,
    )
    url = f"{config.OLLAMA_BASE_URL}/api/chat"
    target_url, extra_hdrs = _fast_loopback_target(url)
    headers = {"Accept": "application/x-ndjson", "Content-Type": "application/json", **extra_hdrs}
    data = json.dumps(payload).encode("utf-8")
    opener = _NO_PROXY_OPENER if is_loopback_base_url(url) else urllib.request.build_opener()

    sem = _get_inference_semaphore()
    await sem.acquire()
    loop = asyncio.get_running_loop()
    queue: asyncio.Queue[tuple[str, Any]] = asyncio.Queue()
    cancel_event = threading.Event()

    def _worker() -> None:
        req = urllib.request.Request(target_url, data=data, headers=headers, method="POST")
        try:
            with opener.open(req, timeout=config.OLLAMA_TIMEOUT_SEC) as resp:
                for raw_line in resp:
                    if cancel_event.is_set():
                        break
                    line = raw_line.decode("utf-8", errors="replace").strip()
                    if not line:
                        continue
                    try:
                        chunk = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    if chunk.get("error"):
                        loop.call_soon_threadsafe(queue.put_nowait, ("error", str(chunk["error"])))
                        return
                    loop.call_soon_threadsafe(queue.put_nowait, ("chunk", chunk))
                    if chunk.get("done"):
                        break
            loop.call_soon_threadsafe(queue.put_nowait, ("eof", None))
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace")
            try:
                detail = json.loads(body).get("error") or body
            except Exception:
                detail = body or str(exc)
            loop.call_soon_threadsafe(queue.put_nowait, ("error", f"Ollama HTTP {exc.code}: {detail}"))
        except (urllib.error.URLError, TimeoutError, OSError):
            loop.call_soon_threadsafe(
                queue.put_nowait,
                (
                    "error",
                    "Local AI model is not running. "
                    f"Start Ollama locally ({config.OLLAMA_BASE_URL}) with a local chat model.",
                ),
            )
        except Exception as exc:
            loop.call_soon_threadsafe(queue.put_nowait, ("error", f"Local Ollama stream failed: {exc}"))

    thread = threading.Thread(target=_worker, daemon=True)
    thread.start()

    full_parts: list[str] = []
    resolved_model = target_model
    done_reason = ""
    in_think = False
    pending = ""

    try:
        while True:
            kind, value = await queue.get()
            if kind == "error":
                raise OllamaUnavailableError(str(value))
            if kind == "eof":
                break
            chunk = value
            if chunk.get("model"):
                resolved_model = str(chunk["model"])
            msg_obj = chunk.get("message") if isinstance(chunk.get("message"), dict) else {}
            delta = str(msg_obj.get("content") or chunk.get("response") or "")
            if delta:
                pending += delta
                # Strip <think>...</think> segments cleanly while keeping visible tokens streaming
                while pending:
                    if in_think:
                        end_idx = pending.find("</think>")
                        if end_idx == -1:
                            if len(pending) > 16:
                                pending = pending[-16:]
                            break
                        pending = pending[end_idx + 8 :].lstrip()
                        in_think = False
                    else:
                        start_idx = pending.find("<think>")
                        if start_idx != -1:
                            visible = pending[:start_idx]
                            if visible:
                                full_parts.append(visible)
                                yield {"type": "delta", "delta": visible, "model": resolved_model}
                            pending = pending[start_idx + 7 :]
                            in_think = True
                        else:
                            # Hold back a partial '<think' prefix if present at end of chunk
                            tail_lt = pending.rfind("<")
                            if tail_lt != -1 and "<think>".startswith(pending[tail_lt:]):
                                visible = pending[:tail_lt]
                                pending = pending[tail_lt:]
                            else:
                                visible = pending
                                pending = ""
                            if visible:
                                full_parts.append(visible)
                                yield {"type": "delta", "delta": visible, "model": resolved_model}
                            break
            if chunk.get("done"):
                done_reason = str(chunk.get("done_reason") or "")
                break

        if pending and not in_think:
            full_parts.append(pending)
            yield {"type": "delta", "delta": pending, "model": resolved_model}

        reply_text = "".join(full_parts).strip()
        if not reply_text:
            raise OllamaUnavailableError("Local AI model returned an empty response.")
        yield {"type": "done", "reply": reply_text, "model": resolved_model, "doneReason": done_reason}
    finally:
        cancel_event.set()
        sem.release()
