"""EchoMind AI — Local Offline Voice Engine (Windows SAPI TTS & STT + Clean Speech Prep)."""

from __future__ import annotations

import asyncio
from pathlib import Path
import re
import subprocess
import tempfile
from typing import Any


MAX_TTS_CHARS = 2400
MAX_STT_WAV_BYTES = 15 * 1024 * 1024  # 15 MB limit for uploaded voice clips
VOICE_SUBPROCESS_TIMEOUT = 25


class VoiceError(Exception):
    """Base error for EchoMind local voice operations."""


class VoiceValidationError(VoiceError):
    """Raised when voice request input or audio format is invalid."""


class VoiceUnsupportedError(VoiceError):
    """Raised when a requested language/voice pack is unavailable offline."""


# Extensible multi-language registry.
# Languages without verified local offline packs are explicitly marked supported=False
# so the UI can prepare/disable them honestly instead of pretending they work offline.
LANGUAGE_PACKS: dict[str, dict[str, Any]] = {
    "en-US": {
        "code": "en-US",
        "label": "English (US)",
        "supported": True,
        "ttsOffline": True,
        "ttsVoice": "Microsoft Zira Desktop",
        "sttOffline": True,
        "sttCulture": "en-GB",
        "sttNote": "Offline Windows SAPI recognizer (en-GB English model)",
        "browserSpeechLang": "en-US",
    },
    "en-GB": {
        "code": "en-GB",
        "label": "English (UK)",
        "supported": True,
        "ttsOffline": True,
        "ttsVoice": "Microsoft Hazel Desktop",
        "sttOffline": True,
        "sttCulture": "en-GB",
        "sttNote": "Offline Windows SAPI recognizer (en-GB English model)",
        "browserSpeechLang": "en-GB",
    },
    "kn-IN": {
        "code": "kn-IN",
        "label": "Kannada (India)",
        "supported": False,
        "ttsOffline": False,
        "sttOffline": False,
        "ttsVoice": None,
        "sttCulture": None,
        "reason": "Coming soon — local offline Kannada speech pack is not installed on this system.",
        "browserSpeechLang": "kn-IN",
    },
    "hi-IN": {
        "code": "hi-IN",
        "label": "Hindi (India)",
        "supported": False,
        "ttsOffline": False,
        "sttOffline": False,
        "ttsVoice": None,
        "sttCulture": None,
        "reason": "Coming soon — local offline Hindi speech pack is not installed on this system.",
        "browserSpeechLang": "hi-IN",
    },
}


def markdown_to_speakable_text(text: str) -> str:
    """Strip markdown syntax and code noise so TTS sounds natural and conversational."""
    if not text:
        return ""

    cleaned = text.replace("\r\n", "\n")

    # Replace fenced code blocks with a brief spoken cue
    cleaned = re.sub(
        r"```[\w-]*\n[\s\S]*?```",
        " See the code snippet displayed on screen. ",
        cleaned,
    )
    # Remove inline backticks while keeping identifiers
    cleaned = re.sub(r"`([^`]+)`", r"\1", cleaned)
    # Replace markdown links [label](url) -> label
    cleaned = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", cleaned)
    # Replace raw URLs with brief text
    cleaned = re.sub(r"https?://\S+", "web link on screen", cleaned)
    # Remove markdown headings, blockquotes, horizontal rules, emphasis tokens
    cleaned = re.sub(r"^#{1,6}\s+", "", cleaned, flags=re.MULTILINE)
    cleaned = re.sub(r"^\s*>\s?", "", cleaned, flags=re.MULTILINE)
    cleaned = re.sub(r"^\s*[-*_]{3,}\s*$", "", cleaned, flags=re.MULTILINE)
    cleaned = re.sub(r"^\s*[-*•]\s+", "", cleaned, flags=re.MULTILINE)
    cleaned = re.sub(r"(\*\*|__|\*|_|~~)", "", cleaned)
    # Remove citation page tags' harsh punctuation while keeping natural speech
    cleaned = re.sub(r"\(Page\s+(\d+)\)", r"page \1", cleaned, flags=re.IGNORECASE)
    # Remove residual markdown table pipes
    cleaned = re.sub(r"\|+", ", ", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()

    if len(cleaned) > MAX_TTS_CHARS:
        slice_text = cleaned[:MAX_TTS_CHARS]
        last_stop = max(slice_text.rfind(". "), slice_text.rfind("! "), slice_text.rfind("? "))
        if last_stop > MAX_TTS_CHARS // 2:
            cleaned = slice_text[: last_stop + 1].strip()
        else:
            cleaned = slice_text.rstrip() + "."

    return cleaned


def _run_powershell(script: str, env_overrides: dict[str, str]) -> tuple[int, str, str]:
    import os

    env = os.environ.copy()
    env.update(env_overrides)
    completed = subprocess.run(
        ["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-Command", script],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=env,
        timeout=VOICE_SUBPROCESS_TIMEOUT,
        check=False,
    )
    return completed.returncode, completed.stdout.strip(), completed.stderr.strip()


def _probe_local_voice_system() -> dict[str, Any]:
    """Inspect installed Windows System.Speech offline TTS voices & STT recognizers."""
    script = r"""
Add-Type -AssemblyName System.Speech
$synth = New-Object System.Speech.Synthesis.SpeechSynthesizer
$voices = @()
foreach ($v in $synth.GetInstalledVoices()) {
    $voices += "$($v.VoiceInfo.Name)|$($v.VoiceInfo.Culture.Name)|$($v.VoiceInfo.Gender)"
}
$synth.Dispose()
$recs = @()
foreach ($r in [System.Speech.Recognition.SpeechRecognitionEngine]::InstalledRecognizers()) {
    $recs += "$($r.Id)|$($r.Culture.Name)"
}
Write-Output ("VOICES::" + ($voices -join ";"))
Write-Output ("RECS::" + ($recs -join ";"))
"""
    try:
        code, stdout, stderr = _run_powershell(script, {})
    except Exception as exc:
        return {"ttsVoices": [], "sttRecognizers": [], "error": str(exc)}

    if code != 0:
        return {"ttsVoices": [], "sttRecognizers": [], "error": stderr or "System.Speech check failed"}

    voices: list[dict[str, str]] = []
    recs: list[dict[str, str]] = []
    for line in stdout.splitlines():
        if line.startswith("VOICES::"):
            raw = line[len("VOICES::") :]
            for item in raw.split(";"):
                parts = item.split("|")
                if len(parts) >= 2 and parts[0]:
                    voices.append({"name": parts[0], "culture": parts[1], "gender": parts[2] if len(parts) > 2 else ""})
        elif line.startswith("RECS::"):
            raw = line[len("RECS::") :]
            for item in raw.split(";"):
                parts = item.split("|")
                if len(parts) >= 2 and parts[0]:
                    recs.append({"id": parts[0], "culture": parts[1]})

    return {"ttsVoices": voices, "sttRecognizers": recs, "error": None}


def get_capabilities_sync() -> dict[str, Any]:
    probe = _probe_local_voice_system()
    installed_voice_names = {v["name"] for v in probe["ttsVoices"]}
    installed_rec_cultures = {r["culture"] for r in probe["sttRecognizers"]}

    languages = []
    for code, pack in LANGUAGE_PACKS.items():
        tts_ready = bool(pack["supported"] and pack.get("ttsVoice") in installed_voice_names)
        stt_ready = bool(pack["supported"] and pack.get("sttCulture") in installed_rec_cultures)
        languages.append(
            {
                "code": code,
                "label": pack["label"],
                "supported": bool(pack["supported"]),
                "ttsOffline": tts_ready,
                "sttOffline": stt_ready,
                "ttsVoice": pack.get("ttsVoice"),
                "sttCulture": pack.get("sttCulture"),
                "browserSpeechLang": pack["browserSpeechLang"],
                "reason": pack.get("reason"),
            }
        )

    return {
        "ok": True,
        "offlineTtsAvailable": len(installed_voice_names) > 0,
        "offlineSttAvailable": len(installed_rec_cultures) > 0,
        "installedVoices": probe["ttsVoices"],
        "installedRecognizers": probe["sttRecognizers"],
        "languages": languages,
    }


def synthesize_wav_bytes_sync(
    text: str,
    lang: str = "en-US",
    rate: int = 0,
    voice_name: str | None = None,
) -> bytes:
    pack = LANGUAGE_PACKS.get(lang)
    if not pack:
        raise VoiceValidationError(f"Unknown language code '{lang}'.")

    probe = _probe_local_voice_system()
    installed_names = {v["name"] for v in probe.get("ttsVoices") or []}
    chosen_voice = (voice_name or "").strip()

    if chosen_voice:
        if installed_names and chosen_voice not in installed_names:
            raise VoiceValidationError(f"Selected voice '{chosen_voice}' is not installed on this Windows system.")
    else:
        if not pack["supported"]:
            # Check dynamically in case user installed a Windows language pack manually
            culture_prefix = lang.split("-")[0].lower()
            dyn = next((v["name"] for v in (probe.get("ttsVoices") or []) if v["culture"].lower().startswith(culture_prefix)), "")
            if not dyn:
                raise VoiceUnsupportedError(pack.get("reason") or f"Offline voice for {lang} is unavailable.")
            chosen_voice = dyn
        else:
            chosen_voice = pack.get("ttsVoice") or ""

    speakable = markdown_to_speakable_text(text)
    if not speakable:
        raise VoiceValidationError("No speakable text remained after stripping formatting.")

    clamped_rate = max(-4, min(4, int(rate)))
    target_voice = chosen_voice

    in_path: Path | None = None
    out_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", suffix=".txt", delete=False) as tf_in:
            tf_in.write(speakable)
            in_path = Path(tf_in.name)

        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tf_out:
            out_path = Path(tf_out.name)

        ps_script = r"""
Add-Type -AssemblyName System.Speech
$text = [System.IO.File]::ReadAllText($env:ECHOMIND_TTS_IN, [System.Text.Encoding]::UTF8)
$synth = New-Object System.Speech.Synthesis.SpeechSynthesizer
try {
    if ($env:ECHOMIND_TTS_VOICE) {
        $installed = $synth.GetInstalledVoices() | ForEach-Object { $_.VoiceInfo.Name }
        if ($installed -contains $env:ECHOMIND_TTS_VOICE) {
            $synth.SelectVoice($env:ECHOMIND_TTS_VOICE)
        }
    }
    $synth.Rate = [int]$env:ECHOMIND_TTS_RATE
    $synth.Volume = 100
    $synth.SetOutputToWaveFile($env:ECHOMIND_TTS_OUT)
    $synth.Speak($text)
} finally {
    $synth.SetOutputToNull()
    $synth.Dispose()
}
"""
        code, _out, stderr = _run_powershell(
            ps_script,
            {
                "ECHOMIND_TTS_IN": str(in_path),
                "ECHOMIND_TTS_OUT": str(out_path),
                "ECHOMIND_TTS_VOICE": target_voice,
                "ECHOMIND_TTS_RATE": str(clamped_rate),
            },
        )
        if code != 0 or not out_path.exists():
            raise VoiceError(f"Offline speech synthesis failed: {stderr or 'unknown error'}")

        wav_data = out_path.read_bytes()
        if len(wav_data) < 44 or wav_data[:4] != b"RIFF":
            raise VoiceError("Synthesizer produced invalid audio output.")
        return wav_data
    finally:
        if in_path and in_path.exists():
            in_path.unlink(missing_ok=True)
        if out_path and out_path.exists():
            out_path.unlink(missing_ok=True)


def transcribe_wav_bytes_sync(wav_bytes: bytes, lang: str = "en-GB") -> dict[str, Any]:
    pack = LANGUAGE_PACKS.get(lang)
    if not pack:
        raise VoiceValidationError(f"Unknown language code '{lang}'.")
    if not pack["supported"] or not pack.get("sttCulture"):
        raise VoiceUnsupportedError(pack.get("reason") or f"Offline speech recognition for {lang} is unavailable.")

    if not wav_bytes or len(wav_bytes) < 44:
        raise VoiceValidationError("Audio clip is empty or too short.")
    if len(wav_bytes) > MAX_STT_WAV_BYTES:
        raise VoiceValidationError("Audio clip exceeds 15 MB limit.")
    if wav_bytes[:4] != b"RIFF" or wav_bytes[8:12] != b"WAVE":
        raise VoiceValidationError("Offline STT requires PCM RIFF/WAVE audio format.")

    culture_name = pack["sttCulture"]
    wav_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tf_wav:
            tf_wav.write(wav_bytes)
            wav_path = Path(tf_wav.name)

        ps_script = r"""
Add-Type -AssemblyName System.Speech
$culture = [System.Globalization.CultureInfo]::GetCultureInfo($env:ECHOMIND_STT_CULTURE)
$rec = New-Object System.Speech.Recognition.SpeechRecognitionEngine($culture)
try {
    $rec.LoadGrammar((New-Object System.Speech.Recognition.DictationGrammar))
    $rec.SetInputToWaveFile($env:ECHOMIND_STT_IN)
    $parts = New-Object System.Collections.Generic.List[string]
    try {
        while ($true) {
            $res = $rec.Recognize()
            if ($null -eq $res) { break }
            if ($res.Text) { $parts.Add($res.Text.Trim()) }
        }
    } catch [System.InvalidOperationException] {
        # Normal EOF signal when wave stream is exhausted after Recognize() completes
    }
    Write-Output ($parts -join " ")
} finally {
    $rec.Dispose()
}
"""
        code, stdout, stderr = _run_powershell(
            ps_script,
            {
                "ECHOMIND_STT_IN": str(wav_path),
                "ECHOMIND_STT_CULTURE": culture_name,
            },
        )
        if code != 0:
            raise VoiceError(f"Offline speech recognition failed: {stderr or 'unknown error'}")

        text = re.sub(r"\s+", " ", stdout).strip()
        return {
            "ok": True,
            "text": text,
            "offline": True,
            "culture": culture_name,
        }
    finally:
        if wav_path and wav_path.exists():
            wav_path.unlink(missing_ok=True)


async def get_capabilities() -> dict[str, Any]:
    return await asyncio.to_thread(get_capabilities_sync)


async def synthesize_wav_bytes(
    text: str,
    lang: str = "en-US",
    rate: int = 0,
    voice_name: str | None = None,
) -> bytes:
    return await asyncio.to_thread(synthesize_wav_bytes_sync, text, lang, rate, voice_name)


async def transcribe_wav_bytes(wav_bytes: bytes, lang: str = "en-GB") -> dict[str, Any]:
    return await asyncio.to_thread(transcribe_wav_bytes_sync, wav_bytes, lang)
