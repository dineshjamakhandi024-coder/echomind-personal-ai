"""EchoMind AI — Local Offline Image Generation & Hardware Compatibility Probe (No Cloud Fallback)."""

from __future__ import annotations

import asyncio
import base64
from datetime import datetime
import json
from pathlib import Path
import re
import shutil
from typing import Any
import urllib.error
import urllib.parse
import urllib.request
import uuid

from . import config, hardware


IMAGES_DIR = config.DATA_DIR / "generated_images"
IMAGES_DIR.mkdir(parents=True, exist_ok=True)

ALLOWED_DIMENSIONS = (
    {"id": "512x512", "label": "Square (512 × 512) — Best for 8 GB RAM", "width": 512, "height": 512},
    {"id": "768x512", "label": "Landscape (768 × 512)", "width": 768, "height": 512},
    {"id": "512x768", "label": "Portrait (512 × 768)", "width": 512, "height": 768},
    {"id": "640x640", "label": "Medium Square (640 × 640)", "width": 640, "height": 640},
)

_IMAGE_REQUEST_RE = re.compile(
    r"^\s*(?:please\s+)?(?:generate|create|make|draw|render|paint)\s+(?:an?\s+|multiple\s+|some\s+)?(?:image|picture|photo|illustration|artwork|wallpaper|logo)\b",
    re.IGNORECASE,
)


class ImageStudioError(RuntimeError):
    """Base error for local image studio operations."""


class ImageUnavailableError(ImageStudioError):
    """Raised when no compatible local offline image model/runtime is installed or running."""


def _is_loopback_url(url: str) -> bool:
    try:
        host = (urllib.parse.urlparse(url).hostname or "").lower()
        return host in ("127.0.0.1", "localhost", "::1")
    except Exception:
        return False


def _safe_user_dir(user_id: str) -> Path:
    safe_uid = re.sub(r"[^A-Za-z0-9_-]", "", str(user_id or "user"))[:40] or "user"
    d = IMAGES_DIR / safe_uid
    d.mkdir(parents=True, exist_ok=True)
    return d


def detect_image_prompt(user_message: str) -> str | None:
    text = re.sub(r"\s+", " ", (user_message or "")).strip()
    if not text or not _IMAGE_REQUEST_RE.search(text):
        return None
    cleaned = re.sub(
        r"^\s*(?:please\s+)?(?:generate|create|make|draw|render|paint)\s+(?:an?\s+|multiple\s+|some\s+)?(?:image|picture|photo|illustration|artwork|wallpaper|logo)\s*(?:of|showing|depicting|about)?\s*",
        "",
        text,
        flags=re.IGNORECASE,
    ).strip(" .!?")
    return cleaned or text


def _probe_loopback_json(url: str, timeout: float = 1.2) -> tuple[bool, Any]:
    if not _is_loopback_url(url):
        return False, None
    try:
        req = urllib.request.Request(url, method="GET")
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status == 200, json.loads(resp.read().decode("utf-8"))
    except Exception:
        return False, None


def _probe_local_image_engines_sync() -> dict[str, Any]:
    a1111_url = "http://127.0.0.1:7860"
    ok_a1111, models_data = _probe_loopback_json(f"{a1111_url}/sdapi/v1/sd-models")
    a1111_models: list[str] = []
    if ok_a1111 and isinstance(models_data, list):
        a1111_models = [str(m.get("model_name") or m.get("title") or "").strip() for m in models_data if isinstance(m, dict)]

    comfy_url = "http://127.0.0.1:8188"
    ok_comfy, _ = _probe_loopback_json(f"{comfy_url}/system_stats")

    sd_cli_path = shutil.which("sd-cli") or shutil.which("sd") or ""

    engine = None
    if ok_a1111 and a1111_models:
        engine = {"kind": "a1111", "label": "Local Stable Diffusion WebUI (127.0.0.1:7860)", "models": a1111_models}
    elif ok_comfy:
        engine = {"kind": "comfyui", "label": "Local ComfyUI detected (127.0.0.1:8188)", "models": []}
    elif sd_cli_path:
        engine = {"kind": "sd_cli", "label": f"Local stable-diffusion.cpp ({sd_cli_path})", "models": []}

    return {
        "a1111Connected": ok_a1111,
        "a1111Models": a1111_models,
        "comfyConnected": ok_comfy,
        "sdCliDetected": bool(sd_cli_path),
        "activeEngine": engine,
    }


def list_user_images(user_id: str) -> list[dict[str, Any]]:
    user_dir = _safe_user_dir(user_id)
    meta_file = user_dir / "gallery.json"
    if not meta_file.is_file():
        return []
    try:
        items = json.loads(meta_file.read_text(encoding="utf-8"))
        if not isinstance(items, list):
            return []
        return [it for it in items if (user_dir / Path(str(it.get("filename") or "")).name).is_file()]
    except Exception:
        return []


def _save_gallery_record(user_id: str, rec: dict[str, Any]) -> None:
    user_dir = _safe_user_dir(user_id)
    items = list_user_images(user_id)
    items.insert(0, rec)
    (user_dir / "gallery.json").write_text(json.dumps(items[:40], indent=2), encoding="utf-8")


def delete_user_image(user_id: str, filename: str) -> bool:
    safe_name = Path(filename or "").name
    user_dir = _safe_user_dir(user_id).resolve()
    target = (user_dir / safe_name).resolve()
    if not target.is_relative_to(user_dir) or not target.is_file():
        return False
    target.unlink(missing_ok=True)
    items = [it for it in list_user_images(user_id) if it.get("filename") != safe_name]
    (user_dir / "gallery.json").write_text(json.dumps(items, indent=2), encoding="utf-8")
    return True


async def check_local_image_capabilities(user_id: str) -> dict[str, Any]:
    hw = await hardware.get_system_recommendation()
    engines = await asyncio.to_thread(_probe_local_image_engines_sync)

    total_ram = float(hw.get("totalRamGb") or 0.0)
    gpu_ded = bool(hw.get("gpuDedicated"))
    gpu_name = str(hw.get("gpuName") or "Integrated Graphics")

    if gpu_ded and float(hw.get("gpuVramGb") or 0.0) >= 6.0:
        hw_status = "Compatible (Dedicated GPU)"
        hw_note = f"Detected {gpu_name} with dedicated VRAM; supports local diffusion models."
    else:
        hw_status = "Limited (8 GB RAM CPU / Integrated Graphics)" if total_ram <= 9.0 else "CPU-Only Inference"
        hw_note = (
            f"Hardware Audit: {total_ram or '8'} GB RAM with {gpu_name} and no dedicated NVIDIA GPU. "
            "Large diffusion models (SDXL 6+ GB, Flux 12+ GB) exceed safe system RAM and will not be auto-installed. "
            "Only lightweight quantized local models (e.g., SD 1.5 LCM / SD-Turbo via a local loopback engine on 127.0.0.1:7860 with --lowvram) are practical offline, and no cloud API fallback is ever used."
        )

    ready = bool(engines["activeEngine"] and engines["activeEngine"]["kind"] == "a1111")
    return {
        "ok": True,
        "ready": ready,
        "hardwareStatus": hw_status,
        "hardwareNote": hw_note,
        "hardware": hw,
        "engines": engines,
        "dimensions": list(ALLOWED_DIMENSIONS),
        "maxVariations": 2 if (total_ram <= 9.0 and not gpu_ded) else 4,
        "gallery": list_user_images(user_id),
    }


def _call_a1111_txt2img_sync(
    prompt: str,
    negative_prompt: str,
    width: int,
    height: int,
    variations: int,
    seed: int,
) -> list[bytes]:
    url = "http://127.0.0.1:7860/sdapi/v1/txt2img"
    if not _is_loopback_url(url):
        raise ImageUnavailableError("Non-loopback image endpoint blocked by offline policy.")
    payload = json.dumps(
        {
            "prompt": prompt,
            "negative_prompt": negative_prompt,
            "width": width,
            "height": height,
            "batch_size": 1,
            "n_iter": variations,
            "steps": 12,
            "cfg_scale": 5.5,
            "seed": seed,
        }
    ).encode("utf-8")
    req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=180) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    raw_imgs = data.get("images") or []
    return [base64.b64decode(b64.split(",", 1)[-1]) for b64 in raw_imgs if isinstance(b64, str) and b64]


async def generate_local_images(
    user_id: str,
    *,
    prompt: str,
    negative_prompt: str = "",
    width: int = 512,
    height: int = 512,
    variations: int = 1,
    seed: int = -1,
) -> dict[str, Any]:
    clean_prompt = re.sub(r"\s+", " ", (prompt or "")).strip()
    if len(clean_prompt) < 3:
        raise ImageStudioError("Enter a descriptive prompt to generate an image.")

    caps = await check_local_image_capabilities(user_id)
    if not caps["ready"]:
        raise ImageUnavailableError(
            "No local offline image-generation runtime is active on this machine. "
            + caps["hardwareNote"]
        )

    safe_w = max(256, min(768, (int(width) // 64) * 64))
    safe_h = max(256, min(768, (int(height) // 64) * 64))
    safe_vars = max(1, min(int(caps["maxVariations"]), int(variations or 1)))

    png_list = await asyncio.to_thread(
        _call_a1111_txt2img_sync,
        clean_prompt,
        (negative_prompt or "").strip(),
        safe_w,
        safe_h,
        safe_vars,
        int(seed),
    )
    if not png_list:
        raise ImageStudioError("Local image engine returned no images.")

    user_dir = _safe_user_dir(user_id)
    saved: list[dict[str, Any]] = []
    now_ms = int(datetime.now().timestamp() * 1000)
    for idx, png_bytes in enumerate(png_list, start=1):
        fname = f"img_{uuid.uuid4().hex[:12]}.png"
        (user_dir / fname).write_bytes(png_bytes)
        rec = {
            "filename": fname,
            "url": f"/api/images/files/{fname}",
            "prompt": clean_prompt,
            "width": safe_w,
            "height": safe_h,
            "variationIndex": idx,
            "engine": caps["engines"]["activeEngine"]["label"],
            "createdAt": now_ms,
        }
        _save_gallery_record(user_id, rec)
        saved.append(rec)

    return {"images": saved, "hardwareNote": caps["hardwareNote"]}
