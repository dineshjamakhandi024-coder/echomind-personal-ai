"""EchoMind AI — Local Hardware Inspection (CPU/RAM/GPU) & Model Recommender."""

from __future__ import annotations

import asyncio
import ctypes
from functools import lru_cache
import os
import platform
import subprocess
from typing import Any


class _MEMORYSTATUSEX(ctypes.Structure):
    _fields_ = [
        ("dwLength", ctypes.c_ulong),
        ("dwMemoryLoad", ctypes.c_ulong),
        ("ullTotalPhys", ctypes.c_ulonglong),
        ("ullAvailPhys", ctypes.c_ulonglong),
        ("ullTotalPageFile", ctypes.c_ulonglong),
        ("ullAvailPageFile", ctypes.c_ulonglong),
        ("ullTotalVirtual", ctypes.c_ulonglong),
        ("ullAvailVirtual", ctypes.c_ulonglong),
        ("sullAvailExtendedVirtual", ctypes.c_ulonglong),
    ]


def _get_memory_gb() -> tuple[float, float]:
    """Read live physical RAM total & available GB cleanly without external deps."""
    if os.name == "nt":
        stat = _MEMORYSTATUSEX()
        stat.dwLength = ctypes.sizeof(_MEMORYSTATUSEX)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat)):
            total_gb = round(stat.ullTotalPhys / (1024 ** 3), 2)
            avail_gb = round(stat.ullAvailPhys / (1024 ** 3), 2)
            return total_gb, avail_gb
    return 0.0, 0.0


@lru_cache(maxsize=1)
def _probe_gpu_once() -> dict[str, Any]:
    """Best-effort cached check for GPU name & dedicated VRAM on local machine."""
    # Check NVIDIA first via nvidia-smi
    try:
        res = subprocess.run(
            ["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader,nounits"],
            capture_output=True,
            text=True,
            timeout=3,
            check=False,
        )
        if res.returncode == 0 and res.stdout.strip():
            first = res.stdout.strip().splitlines()[0]
            parts = [p.strip() for p in first.split(",")]
            vram_mb = float(parts[1]) if len(parts) > 1 and parts[1].replace(".", "", 1).isdigit() else 0.0
            return {
                "name": parts[0],
                "vramGb": round(vram_mb / 1024.0, 2),
                "dedicated": vram_mb >= 2048,
            }
    except Exception:
        pass

    # Fallback: Windows CIM video adapter probe
    if os.name == "nt":
        try:
            ps = subprocess.run(
                [
                    "powershell",
                    "-NoProfile",
                    "-NonInteractive",
                    "-Command",
                    "Get-CimInstance Win32_VideoController | Select-Object -First 1 Name, AdapterRAM | ForEach-Object { \"$($_.Name)|$($_.AdapterRAM)\" }",
                ],
                capture_output=True,
                text=True,
                timeout=4,
                check=False,
            )
            if ps.returncode == 0 and "|" in ps.stdout:
                name, raw_ram = ps.stdout.strip().splitlines()[0].split("|", 1)
                vram_bytes = int(raw_ram) if raw_ram.strip().isdigit() else 0
                vram_gb = round(vram_bytes / (1024 ** 3), 2) if vram_bytes else 0.0
                low = name.lower()
                is_dedicated = ("nvidia" in low or "rtx" in low or "radeon rx" in low) and vram_gb >= 2.0
                return {"name": name.strip() or "Integrated Graphics", "vramGb": vram_gb, "dedicated": is_dedicated}
        except Exception:
            pass

    return {"name": "CPU Inference", "vramGb": 0.0, "dedicated": False}


def get_system_recommendation_sync() -> dict[str, Any]:
    cpu_cores = os.cpu_count() or 4
    cpu_arch = platform.machine() or platform.processor() or "x86_64"
    total_ram, free_ram = _get_memory_gb()
    gpu = _probe_gpu_once()

    if gpu["dedicated"] and gpu["vramGb"] >= 6.0 and total_ram >= 15.0:
        rec_chat = "gemma3:4b"
        tier = "GPU Accelerated"
        reason = (
            f"Detected {gpu['name']} ({gpu['vramGb']} GB VRAM) and {total_ram} GB RAM — "
            "capable of running stronger 4B local models smoothly."
        )
    elif total_ram >= 12.0:
        rec_chat = "qwen3:1.7b"
        tier = "Mid-Memory Local CPU"
        reason = (
            f"Detected {total_ram} GB RAM and {cpu_cores} CPU threads — "
            "supports 1.7B–2B multilingual models comfortably offline."
        )
    elif total_ram >= 6.0 or total_ram == 0.0:
        rec_chat = "gemma3:1b"
        tier = "Balanced Laptop / Low-RAM"
        reason = (
            f"Detected {total_ram} GB total RAM ({free_ram} GB free), {cpu_cores} CPU threads, "
            f"and {gpu['name']}. A ~1B model ({'gemma3:1b'}, ~806 MB) stays fast without heavy memory swapping; "
            "'qwen2.5:0.5b' (~397 MB) is available for ultra-low RAM."
        )
    else:
        rec_chat = "qwen2.5:0.5b"
        tier = "Ultra-Lightweight"
        reason = (
            f"Detected {total_ram} GB RAM — 'qwen2.5:0.5b' (~397 MB) fits best within strict memory limits."
        )

    model_catalog = [
        {
            "name": "qwen2.5:0.5b",
            "downloadSize": "~397 MB",
            "estRamGb": "~0.9 GB",
            "role": "Ultra-Lightweight Fallback",
            "pullCommand": "ollama pull qwen2.5:0.5b",
            "note": "Fastest option when free RAM is below 1.5 GB; limited depth on complex reasoning.",
        },
        {
            "name": "gemma3:1b",
            "downloadSize": "~806 MB",
            "estRamGb": "~1.5 GB",
            "role": "Recommended Everyday (8 GB RAM)",
            "pullCommand": "ollama pull gemma3:1b",
            "note": "Best balance of natural replies, empathy, and low RAM on Intel i5-1135G7.",
        },
        {
            "name": "qwen2.5:1.5b",
            "downloadSize": "~986 MB",
            "estRamGb": "~1.9 GB",
            "minFreeRamGb": 2.2,
            "role": "Recommended Upgrade (Coding & General Q&A)",
            "pullCommand": "ollama pull qwen2.5:1.5b",
            "note": "Noticeably stronger logic, follow-ups, and coding than 0.5B while staying smooth on 8 GB RAM.",
        },
        {
            "name": "qwen3:1.7b",
            "downloadSize": "~1.4 GB",
            "estRamGb": "~2.4 GB",
            "minFreeRamGb": 2.7,
            "role": "Optional Upgrade (Multilingual & Reasoning)",
            "pullCommand": "ollama pull qwen3:1.7b",
            "note": "EchoMind runs it with think=false for snappy CPU replies; stronger Hindi/Kannada & reasoning than 1B.",
        },
        {
            "name": "qwen2.5:3b",
            "downloadSize": "~1.9 GB",
            "estRamGb": "~3.2 GB",
            "minFreeRamGb": 3.5,
            "role": "Strongest Practical 8 GB RAM Model (Close Heavy Apps)",
            "pullCommand": "ollama pull qwen2.5:3b",
            "note": "Best Qwen2.5 quality on 8 GB RAM; slower CPU generation and needs ~3.5 GB free RAM to avoid swapping.",
        },
        {
            "name": "gemma3:4b",
            "downloadSize": "~3.3 GB",
            "estRamGb": "~4.8 GB",
            "minFreeRamGb": 5.0,
            "role": "Heavy (Usually Too Large for 8 GB Windows 11)",
            "pullCommand": "ollama pull gemma3:4b",
            "note": "Strong general knowledge, but typically swaps heavily on 8 GB RAM laptops — use only with 5+ GB free RAM or 12–16 GB systems.",
        },
        {
            "name": "all-minilm",
            "downloadSize": "~45 MB",
            "estRamGb": "~0.1 GB",
            "role": "Local Semantic Embeddings (RAG)",
            "pullCommand": "ollama pull all-minilm",
            "note": "Powers local PDF, document, memory, and knowledge-base search.",
        },
    ]

    return {
        "cpuCores": cpu_cores,
        "cpuArch": cpu_arch,
        "totalRamGb": total_ram,
        "freeRamGb": free_ram,
        "gpuName": gpu["name"],
        "gpuVramGb": gpu["vramGb"],
        "gpuDedicated": gpu["dedicated"],
        "tier": tier,
        "recommendedChatModel": rec_chat,
        "recommendedEmbedModel": "all-minilm",
        "reason": reason,
        "modelCatalog": model_catalog,
        "setupCommands": [
            f"ollama pull {rec_chat}",
            "ollama pull qwen2.5:1.5b",
            "ollama pull all-minilm",
        ],
    }


async def get_system_recommendation() -> dict[str, Any]:
    return await asyncio.to_thread(get_system_recommendation_sync)


_MODEL_MIN_FREE_RAM_GB: tuple[tuple[str, float], ...] = (
    ("gemma3:4b", 5.0),
    ("qwen3:4b", 5.0),
    ("qwen2.5:7b", 7.0),
    ("gemma2:9b", 8.5),
    ("qwen2.5:3b", 3.5),
    ("gemma2:2b", 2.8),
    ("qwen3:1.7b", 2.7),
    ("qwen2.5:1.5b", 2.1),
    ("gemma3:1b", 1.5),
    ("qwen2.5:0.5b", 0.9),
)


def get_model_memory_warning(model_name: str, free_ram_gb: float = 0.0, total_ram_gb: float = 0.0) -> str:
    """Warn honestly when a selected local model may exceed free RAM and cause Windows CPU swapping."""
    low = (model_name or "").strip().lower()
    if not low or free_ram_gb <= 0.0:
        return ""
    for prefix, need_gb in _MODEL_MIN_FREE_RAM_GB:
        if low.startswith(prefix):
            if free_ram_gb < need_gb:
                return (
                    f"Memory heads-up: '{model_name}' typically needs ~{need_gb:.1f} GB free RAM, "
                    f"and Windows currently reports {free_ram_gb:.2f} GB free ({total_ram_gb:.2f} GB total). "
                    "Close unused apps or switch to 'gemma3:1b' / 'qwen2.5:0.5b' if replies slow down."
                )
            return ""
    return ""
