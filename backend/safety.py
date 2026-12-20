"""EchoMind AI — Women's Safety Covert SOS Engine (100% Offline-First, Modular Channels & Wearable Spec)."""

from __future__ import annotations

import asyncio
from datetime import datetime
import http.client
import ipaddress
import json
import os
import re
import socket
import ssl
import subprocess
from typing import Any
from urllib.parse import urlparse
import urllib.error
import urllib.request
import time
import uuid

from . import config, database, ollama_client


class SafetyValidationError(ValueError):
    """Raised when SOS inputs (contacts, timers, location, URLs) are invalid."""


class SafetyDuplicateError(RuntimeError):
    """Raised to prevent accidental duplicate rapid SOS activation."""


_RECENT_ACTIVATIONS: dict[str, float] = {}
_RECENT_TEST_SMS: dict[str, float] = {}
_LIVE_DISPATCH_PROGRESS: dict[str, dict[str, Any]] = {}
_DUPLICATE_GUARD_WINDOW_SEC = 6.0
_TEST_SMS_COOLDOWN_SEC = 8.0
_MAX_SMS_ATTEMPTS = 3
_SMS_RETRY_DELAYS_SEC: tuple[float, ...] = (0.0, 1.5, 3.0)

_COM_PORT_RE = re.compile(r"^(?:serial://)?(COM\d{1,2})$", re.IGNORECASE)


def _normalize_phone_number(raw: str) -> str:
    clean = re.sub(r"[^+\d]", "", (raw or "").strip())
    return clean


def _phone_dedup_key(raw: str) -> str:
    digits = re.sub(r"\D", "", raw or "")
    return digits[-10:] if len(digits) >= 10 else digits


STATIC_SAFETY_PROTOCOLS: list[dict[str, Any]] = [
    {
        "id": "immediate_danger",
        "title": "Immediate Physical Danger",
        "icon": "fa-person-running",
        "steps": [
            "Move immediately toward a lit, populated place (shop, security desk, bus stand, neighbor's door).",
            "Keep EchoMind in Covert Mode (silent screen) if visible sound could escalate risk.",
            "Call local emergency services directly from your phone dialer (112 in India / 911 / local number) when safe to speak or text.",
            "Notice landmarks, vehicle plates, and exits rather than engaging in confrontation.",
        ],
    },
    {
        "id": "blackmail_threats",
        "title": "Threats, Harassment or Blackmail",
        "icon": "fa-shield-halved",
        "steps": [
            "Do not panic, pay money, or comply with extortion demands — compliance rarely stops blackmail.",
            "Do not delete threatening chats, emails, call logs, or profiles; preserve them immediately.",
            "Mute or pause engagement instead of provoking, and alert a trusted friend or family member.",
            "Report cyber/blackmail threats to local cybercrime authorities when safe.",
        ],
    },
    {
        "id": "preserve_evidence",
        "title": "Preserving Evidence Safely",
        "icon": "fa-folder-closed",
        "steps": [
            "Take uncropped screenshots showing full dates, usernames, URLs, and phone numbers.",
            "Export chat transcripts and write down exact dates, times, locations, and witness names while fresh.",
            "EchoMind records your local SOS timestamp and location locally — never secretly record audio/video where unsafe or unlawful.",
        ],
    },
    {
        "id": "trusted_contact",
        "title": "Contacting Trusted People Discreetly",
        "icon": "fa-user-check",
        "steps": [
            "Use a pre-agreed short code word with your Priority 1 contact when you cannot explain openly.",
            "Share your location verbally or via your mobile phone's native SMS/call app if laptop LAN relay is unavailable.",
            "Keep battery above 20% and switch screen brightness low in discreet situations.",
        ],
    },
]


def _is_private_or_local_url(raw_url: str) -> bool:
    clean = (raw_url or "").strip()
    if not clean:
        return False
    try:
        parsed = urlparse(clean)
        if parsed.scheme not in ("http", "https"):
            return False
        host = (parsed.hostname or "").strip().lower()
        if not host:
            return False
        if host in ("localhost", "127.0.0.1", "::1") or host.endswith(".local"):
            return True
        ip = ipaddress.ip_address(host)
        return ip.is_private or ip.is_loopback or ip.is_link_local
    except ValueError:
        return False


def _validate_channel_url(raw_url: str, label: str, allow_com: bool = False) -> str:
    clean = (raw_url or "").strip()
    if not clean:
        return ""
    if allow_com and _COM_PORT_RE.match(clean):
        return _COM_PORT_RE.match(clean).group(1).upper()  # type: ignore[union-attr]
    parsed = urlparse(clean)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        hint = " or COM port (e.g. COM3)" if allow_com else ""
        raise SafetyValidationError(f"{label} must be a valid http:// or https:// endpoint URL{hint}.")
    return clean[:300]


def _normalize_location_snapshot(
    incoming: dict[str, Any] | None,
    saved_last_known: dict[str, Any],
) -> dict[str, Any]:
    """Resolve current vs last_known vs unavailable location without inventing coordinates."""
    if incoming and isinstance(incoming, dict):
        lat = incoming.get("latitude")
        lng = incoming.get("longitude")
        acc = incoming.get("accuracyM")
        raw_status = str(incoming.get("status") or "").strip().lower()
        if isinstance(lat, (int, float)) and isinstance(lng, (int, float)):
            if -90.0 <= float(lat) <= 90.0 and -180.0 <= float(lng) <= 180.0:
                ts_sec = int(time.time())
                return {
                    "status": "current",
                    "latitude": round(float(lat), 6),
                    "longitude": round(float(lng), 6),
                    "accuracyM": round(float(acc), 1) if isinstance(acc, (int, float)) and float(acc) >= 0 else None,
                    "timestamp": ts_sec,
                    "reason": "Current browser/device coordinates captured.",
                }
        reason_note = str(incoming.get("reason") or raw_status or "Device location permission unavailable.")
    else:
        reason_note = "No live location sample received."

    # Fall back transparently to previously saved timestamped location ONLY if real coordinates exist
    if (
        isinstance(saved_last_known.get("latitude"), (int, float))
        and isinstance(saved_last_known.get("longitude"), (int, float))
        and int(saved_last_known.get("timestamp") or 0) > 0
    ):
        return {
            "status": "last_known",
            "latitude": float(saved_last_known["latitude"]),
            "longitude": float(saved_last_known["longitude"]),
            "accuracyM": saved_last_known.get("accuracyM"),
            "timestamp": int(saved_last_known["timestamp"] // 1000),
            "reason": f"Current GPS unavailable ({reason_note}); attached last known saved location.",
        }

    return {
        "status": "unavailable",
        "latitude": None,
        "longitude": None,
        "accuracyM": None,
        "timestamp": 0,
        "reason": reason_note,
    }


def _http_post_json_with_safety(
    url: str,
    payload: dict[str, Any],
    timeout: float = 16.0,
    extra_headers: dict[str, str] | None = None,
) -> tuple[bool, int, dict[str, Any], str, bool]:
    """POST JSON and distinguish pre-send connect failures from post-send read timeouts.

    Returns (ok, status_code, resp_json, detail, may_have_succeeded).
    """
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    hdrs = {"Content-Type": "application/json", "Accept": "application/json"}
    if extra_headers:
        hdrs.update(extra_headers)
    parsed = urlparse(url)
    host = parsed.hostname or ""
    port = parsed.port or (443 if parsed.scheme == "https" else 80)
    path = (parsed.path or "/") + (f"?{parsed.query}" if parsed.query else "")

    if parsed.scheme not in ("http", "https") or not host:
        return False, 0, {}, f"Invalid gateway URL '{url}'", False

    conn: http.client.HTTPConnection | None = None
    request_sent = False
    try:
        conn_cls = http.client.HTTPSConnection if parsed.scheme == "https" else http.client.HTTPConnection
        conn_kwargs: dict[str, Any] = {"timeout": min(5.0, float(timeout))}
        if parsed.scheme == "https":
            conn_kwargs["context"] = ssl.create_default_context()
        conn = conn_cls(host, port, **conn_kwargs)
        conn.connect()
        if conn.sock is not None:
            conn.sock.settimeout(float(timeout))
        request_sent = True
        conn.request("POST", path, body=body, headers=hdrs)
        resp = conn.getresponse()
        raw_txt = resp.read().decode("utf-8", errors="replace").strip()
        parsed_json: dict[str, Any] = {}
        if raw_txt:
            try:
                obj = json.loads(raw_txt)
                if isinstance(obj, dict):
                    parsed_json = obj
            except Exception:
                pass
        code = int(resp.status)
        if 200 <= code < 300:
            return True, code, parsed_json, raw_txt or f"HTTP {code}", True
        detail = str(parsed_json.get("error") or parsed_json.get("detail") or raw_txt or f"HTTP {code}")
        may_succeed = bool(parsed_json.get("submittedToAndroid") or parsed_json.get("commandAccepted") or code == 504)
        return False, code, parsed_json, f"HTTP {code}: {detail[:180]}", may_succeed
    except (TimeoutError, socket.timeout, http.client.RemoteDisconnected) as exc:
        if request_sent:
            return (
                False,
                0,
                {},
                f"Gateway read timeout after sending request ({exc}); skipped duplicate retry.",
                True,
            )
        return False, 0, {}, f"Unreachable ({exc})", False
    except Exception as exc:
        return False, 0, {}, f"Unreachable ({exc})", False
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass


def _http_post_json_sync(
    url: str,
    payload: dict[str, Any],
    timeout: float = 4.0,
    extra_headers: dict[str, str] | None = None,
) -> tuple[bool, int, dict[str, Any], str]:
    ok, code, obj, detail, _may = _http_post_json_with_safety(url, payload, timeout=timeout, extra_headers=extra_headers)
    return ok, code, obj, detail


def _http_get_json_sync(
    url: str,
    timeout: float = 3.0,
    extra_headers: dict[str, str] | None = None,
) -> tuple[bool, int, dict[str, Any], str]:
    hdrs = {"Accept": "application/json"}
    if extra_headers:
        hdrs.update(extra_headers)
    req = urllib.request.Request(url, headers=hdrs, method="GET")
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({})) if _is_private_or_local_url(url) else urllib.request.build_opener()
    try:
        with opener.open(req, timeout=timeout) as resp:
            raw_txt = resp.read().decode("utf-8", errors="replace").strip()
            parsed_json: dict[str, Any] = {}
            if raw_txt:
                try:
                    obj = json.loads(raw_txt)
                    if isinstance(obj, dict):
                        parsed_json = obj
                except Exception:
                    pass
            return (200 <= resp.status < 300), int(resp.status), parsed_json, raw_txt[:220] or f"HTTP {resp.status}"
    except urllib.error.HTTPError as exc:
        err_body = exc.read().decode("utf-8", errors="replace").strip()
        return False, int(exc.code), {}, f"HTTP {exc.code}: {err_body[:180] or exc.reason}"
    except Exception as exc:
        return False, 0, {}, f"Unreachable ({exc})"


def _mask_phone_for_log(raw: str) -> str:
    clean = re.sub(r"\s+", "", str(raw or ""))
    if len(clean) <= 4:
        return "****"
    return f"{clean[:3]}****{clean[-4:]}" if len(clean) > 7 else f"***{clean[-4:]}"


_SMS_DEBUG_LOG_PATH = config.DATA_DIR / "sos_sms_debug.log"


def _append_sms_debug_log(entry: dict[str, Any]) -> None:
    """Append masked, token-free SMS gateway debug telemetry to local data/sos_sms_debug.log."""
    safe_rec = {
        "timestamp": datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S %Z"),
        **entry,
    }
    try:
        config.DATA_DIR.mkdir(parents=True, exist_ok=True)
        with _SMS_DEBUG_LOG_PATH.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(safe_rec, ensure_ascii=False) + "\n")
    except Exception:
        pass


def get_sms_debug_logs(user_id: str, limit: int = 30) -> list[dict[str, Any]]:
    if not _SMS_DEBUG_LOG_PATH.is_file():
        return []
    try:
        lines = _SMS_DEBUG_LOG_PATH.read_text(encoding="utf-8", errors="replace").splitlines()
        out: list[dict[str, Any]] = []
        for ln in reversed(lines):
            try:
                obj = json.loads(ln)
            except Exception:
                continue
            if obj.get("userId") == user_id:
                safe_obj = {k: v for k, v in obj.items() if k != "userId"}
                out.append(safe_obj)
                if len(out) >= limit:
                    break
        return out
    except Exception:
        return []


def _send_gsm_com_sms_sync(com_port: str, phone: str, sms_text: str) -> dict[str, Any]:
    """Send SMS directly via Windows COM GSM AT modem without external serial dependencies."""
    if os.name != "nt":
        return {"ok": False, "submitted": False, "deliveryConfirmed": False, "statusLabel": "Delivery Failed", "detail": "Windows COM GSM modem bridge requires Windows."}
    m = _COM_PORT_RE.match((com_port or "").strip())
    if not m:
        return {"ok": False, "submitted": False, "deliveryConfirmed": False, "statusLabel": "Delivery Failed", "detail": f"Invalid COM port '{com_port}'."}
    port_name = m.group(1).upper()
    clean_phone = re.sub(r"[^+\d]", "", phone or "")
    if len(clean_phone) < 5:
        return {"ok": False, "submitted": False, "deliveryConfirmed": False, "statusLabel": "Delivery Failed", "detail": "Invalid recipient phone number."}
    safe_msg = sms_text.replace("\r", " ").replace("\n", " ").replace("\x1a", "")[:320]
    ps_script = (
        "$ErrorActionPreference='Stop';"
        f"$p=New-Object System.IO.Ports.SerialPort('{port_name}',9600,'None',8,'One');"
        "$p.ReadTimeout=4000;$p.WriteTimeout=4000;$p.Open();"
        "try{"
        "$p.WriteLine(\"AT`r\");Start-Sleep -Milliseconds 300;"
        "$p.WriteLine(\"AT+CMGF=1`r\");Start-Sleep -Milliseconds 300;"
        "$null=$p.ReadExisting();"
        f"$p.WriteLine(\"AT+CMGS=`\"{clean_phone}`\"`r\");Start-Sleep -Milliseconds 400;"
        f"$p.Write('{safe_msg.replace(chr(39), '')}'+[char]26);"
        "Start-Sleep -Milliseconds 2500;"
        "$resp=$p.ReadExisting();"
        "Write-Output $resp;"
        "}finally{if($p.IsOpen){$p.Close()}}"
    )
    try:
        proc = subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command", ps_script],
            capture_output=True,
            text=True,
            timeout=12,
            check=False,
        )
        out = (proc.stdout or "").strip()
        err = (proc.stderr or "").strip()
        if proc.returncode == 0 and "+CMGS:" in out:
            return {
                "ok": True,
                "commandAccepted": True,
                "submitted": True,
                "deliveryReportReceived": False,
                "deliveryConfirmed": False,
                "disconnected": False,
                "statusLabel": "Delivery Unknown",
                "detail": f"SMS Submitted to GSM modem ({port_name}); carrier delivery report not received.",
            }
        is_port_missing = "port" in (err or "").lower() and ("exist" in (err or "").lower() or "denied" in (err or "").lower())
        return {
            "ok": False,
            "commandAccepted": False,
            "submitted": False,
            "deliveryReportReceived": False,
            "deliveryConfirmed": False,
            "disconnected": is_port_missing,
            "statusLabel": "Sending Failed",
            "detail": (f"Communication Device Disconnected ({port_name}): {err}" if is_port_missing else (err or out or f"GSM modem ({port_name}) did not acknowledge +CMGS.")),
        }
    except Exception as exc:
        return {
            "ok": False,
            "commandAccepted": False,
            "submitted": False,
            "deliveryReportReceived": False,
            "deliveryConfirmed": False,
            "disconnected": True,
            "statusLabel": "Sending Failed",
            "detail": f"Communication Device Disconnected ({port_name}): {exc}",
        }


def format_emergency_sms_text(
    *,
    user: dict[str, Any],
    settings: dict[str, Any],
    location: dict[str, Any],
    activated_iso: str,
    is_test_sms: bool = False,
) -> str:
    ident = settings.get("emergencyIdentifier") or user.get("name") or "EchoMind User"
    custom_msg = (settings.get("emergencyMessage") or "").strip()
    has_coords = (
        location.get("status") in ("current", "last_known")
        and isinstance(location.get("latitude"), (int, float))
        and isinstance(location.get("longitude"), (int, float))
    )
    if has_coords:
        lat = float(location["latitude"])
        lng = float(location["longitude"])
        loc_tag = "Current location" if location.get("status") == "current" else "Last available location"
        loc_line = f"{loc_tag}: {lat:.6f}, {lng:.6f}"
        map_line = f"Map: https://maps.google.com/?q={lat:.6f},{lng:.6f}"
    else:
        loc_line = "Last available location: Unavailable (no GPS fix)"
        map_line = "Map: Unavailable"

    if is_test_sms:
        return (
            "[TEST ALERT - ECHOMIND DEMO]\n"
            f"{loc_line}\n"
            f"Time: {activated_iso}\n"
            f"{map_line}"
        )

    short_ident = str(ident).strip()[:50] or "EchoMind User"
    alert_line = (
        custom_msg[:80]
        if custom_msg and custom_msg != "Emergency SOS activated. Please check on me immediately."
        else "An emergency alert has been activated."
    )
    return (
        f"EMERGENCY SOS ALERT! ({short_ident})\n"
        f"{alert_line}\n"
        f"{loc_line}\n"
        f"Time: {activated_iso}\n"
        f"{map_line}\n"
        "Please contact the person immediately and seek assistance."
    )


def _send_single_sms_sync(
    *,
    endpoint: str,
    gateway_mode: str,
    token: str,
    phone: str,
    sms_text: str,
    event_id: str,
    is_test_sms: bool,
    user_id: str = "",
    attempt_num: int = 1,
) -> dict[str, Any]:
    clean_phone = _normalize_phone_number(phone)
    masked = _mask_phone_for_log(clean_phone)
    if len(re.sub(r"\D", "", clean_phone)) < 5:
        res_err = {
            "ok": False,
            "httpStatus": 400,
            "mayHaveSucceeded": False,
            "commandAccepted": False,
            "submitted": False,
            "deliveryReportReceived": False,
            "deliveryConfirmed": False,
            "statusLabel": "Sending Failed",
            "detail": f"Invalid recipient phone number '{masked}'.",
            "gatewayResponse": {},
        }
        _append_sms_debug_log({"userId": user_id, "eventId": event_id, "attempt": attempt_num, "to": masked, "mode": gateway_mode, "status": "Sending Failed", "error": res_err["detail"]})
        return res_err

    if gateway_mode == "usb_gsm_com" or _COM_PORT_RE.match(endpoint):
        res_gsm = _send_gsm_com_sms_sync(endpoint, clean_phone, sms_text.replace("\n", " | "))
        res_gsm.setdefault("httpStatus", 200 if res_gsm.get("ok") else 503)
        res_gsm.setdefault("mayHaveSucceeded", bool(res_gsm.get("submitted")))
        _append_sms_debug_log({
            "userId": user_id,
            "eventId": event_id,
            "attempt": attempt_num,
            "to": masked,
            "mode": "usb_gsm_com",
            "endpoint": endpoint,
            "status": res_gsm["statusLabel"],
            "detail": res_gsm["detail"],
        })
        return res_gsm

    headers: dict[str, str] = {}
    if token:
        headers["Authorization"] = token if gateway_mode == "traccar_http" else f"Bearer {token}"
        headers["X-EchoMind-Token"] = token

    target_url = endpoint
    if gateway_mode == "android_http":
        parsed = urlparse(endpoint)
        if parsed.path in ("", "/"):
            target_url = endpoint.rstrip("/") + "/send"

    payload = {
        "to": clean_phone,
        "message": sms_text,
        "eventId": event_id,
        "test": is_test_sms,
        "attempt": attempt_num,
    }
    ok, code, resp_obj, raw_detail, may_succeed = _http_post_json_with_safety(
        target_url,
        payload,
        timeout=16.0,
        extra_headers=headers,
    )
    safe_gw_resp = {k: v for k, v in (resp_obj or {}).items() if "token" not in k.lower()}
    if not ok:
        is_disconnected = (code == 0 and not may_succeed) or str(raw_detail).startswith("Unreachable")
        err_detail = str((resp_obj or {}).get("error") or raw_detail)
        res_fail = {
            "ok": False,
            "httpStatus": code,
            "mayHaveSucceeded": bool(may_succeed),
            "commandAccepted": bool((resp_obj or {}).get("commandAccepted", False)),
            "submitted": bool((resp_obj or {}).get("submittedToAndroid", False)),
            "deliveryReportReceived": False,
            "deliveryConfirmed": False,
            "disconnected": is_disconnected,
            "statusLabel": "Sending Failed",
            "detail": f"Communication Device Disconnected: {err_detail}" if is_disconnected else err_detail,
            "gatewayResponse": safe_gw_resp,
        }
        _append_sms_debug_log({
            "userId": user_id,
            "eventId": event_id,
            "attempt": attempt_num,
            "to": masked,
            "mode": gateway_mode,
            "httpStatus": code,
            "mayHaveSucceeded": bool(may_succeed),
            "status": "Sending Failed",
            "error": res_fail["detail"],
            "exitCode": (resp_obj or {}).get("exitCode"),
            "stderr": (resp_obj or {}).get("stderr"),
            "simState": (resp_obj or {}).get("simState"),
        })
        return res_fail

    if resp_obj and resp_obj.get("ok") is False:
        err_msg = str(resp_obj.get("error") or raw_detail)
        _append_sms_debug_log({
            "userId": user_id,
            "eventId": event_id,
            "attempt": attempt_num,
            "to": masked,
            "mode": gateway_mode,
            "httpStatus": code,
            "status": "Sending Failed",
            "error": err_msg,
            "exitCode": resp_obj.get("exitCode"),
            "stderr": resp_obj.get("stderr"),
        })
        return {
            "ok": False,
            "httpStatus": code,
            "mayHaveSucceeded": bool(resp_obj.get("submittedToAndroid", False)),
            "commandAccepted": bool(resp_obj.get("commandAccepted", False)),
            "submitted": bool(resp_obj.get("submittedToAndroid", False)),
            "deliveryReportReceived": False,
            "deliveryConfirmed": False,
            "disconnected": False,
            "statusLabel": "Sending Failed",
            "detail": err_msg,
            "gatewayResponse": safe_gw_resp,
        }

    confirmed = bool(resp_obj.get("deliveryConfirmed") or resp_obj.get("delivered") is True or str(resp_obj.get("status") or "").lower() == "confirmed")
    report_received = bool(resp_obj.get("deliveryReportReceived") or confirmed)
    submitted = bool(resp_obj.get("submittedToAndroid", resp_obj.get("submitted", True)))
    cmd_accepted = bool(resp_obj.get("commandAccepted", True))
    if confirmed:
        stage_lbl = "Delivery Confirmed"
    elif report_received:
        stage_lbl = "Delivery Report Received"
    elif submitted:
        stage_lbl = "Delivery Unknown"
    else:
        stage_lbl = "SMS Command Accepted"

    detail = str(resp_obj.get("detail") or raw_detail or f"Gateway accepted request (HTTP {code})")
    gw_meta = {
        "httpStatus": code,
        "exitCode": resp_obj.get("exitCode"),
        "simState": resp_obj.get("simState"),
        "operator": resp_obj.get("operator"),
        "permissionStatus": resp_obj.get("permissionStatus"),
        "detail": detail,
    }
    _append_sms_debug_log({
        "userId": user_id,
        "eventId": event_id,
        "attempt": attempt_num,
        "to": masked,
        "mode": gateway_mode,
        "httpStatus": code,
        "status": stage_lbl,
        "submittedToAndroid": submitted,
        "deliveryReportReceived": report_received,
        "deliveryConfirmed": confirmed,
        "exitCode": resp_obj.get("exitCode"),
        "simState": resp_obj.get("simState"),
        "operator": resp_obj.get("operator"),
        "permissionStatus": resp_obj.get("permissionStatus"),
        "detail": detail,
    })
    return {
        "ok": True,
        "httpStatus": code,
        "mayHaveSucceeded": True,
        "commandAccepted": cmd_accepted,
        "submitted": submitted,
        "deliveryReportReceived": report_received,
        "deliveryConfirmed": confirmed,
        "disconnected": False,
        "statusLabel": stage_lbl,
        "detail": detail,
        "gatewayMeta": gw_meta,
        "gatewayResponse": gw_meta,
    }


def _is_retryable_sms_failure(res: dict[str, Any]) -> tuple[bool, str]:
    """Decide whether a failed attempt is safe to retry without risking duplicate SMS."""
    if res.get("mayHaveSucceeded") or res.get("submitted") or res.get("commandAccepted"):
        return False, "Skipped auto-retry because previous attempt may already have submitted the SMS (duplicate prevention)."
    code = int(res.get("httpStatus") or 0)
    if code in (400, 401, 403, 404, 422):
        return False, f"Non-retryable gateway status HTTP {code}."
    if code == 504:
        return False, "Gateway timed out after command dispatch; skipped auto-retry to avoid duplicate SMS."
    low = str(res.get("detail") or "").lower()
    permanent_markers = (
        "google play",
        "not yet available",
        "invalid recipient",
        "offline mode blocks",
        "no active sim",
        "sim_state == absent",
        "permission denied",
        "unauthorized",
    )
    if any(m in low for m in permanent_markers):
        return False, "Permanent gateway, SIM, or permission error."
    return True, "Temporary transmission failure."


async def _send_single_sms_with_retries(
    *,
    endpoint: str,
    gateway_mode: str,
    token: str,
    phone: str,
    sms_text: str,
    event_id: str,
    is_test_sms: bool,
    user_id: str,
    on_progress: Any = None,
) -> dict[str, Any]:
    """Attempt up to _MAX_SMS_ATTEMPTS with backoff, avoiding duplicate sends on ambiguous timeouts."""
    delays = _SMS_RETRY_DELAYS_SEC if len(_SMS_RETRY_DELAYS_SEC) >= _MAX_SMS_ATTEMPTS else (0.0, 1.5, 3.0)
    attempts: list[dict[str, Any]] = []
    last_res: dict[str, Any] = {}

    for idx in range(1, _MAX_SMS_ATTEMPTS + 1):
        delay_sec = float(delays[idx - 1]) if idx - 1 < len(delays) else 2.0
        if idx > 1 and delay_sec > 0:
            if on_progress:
                on_progress("Sending", "Sending", idx, f"Retrying in {delay_sec:.1f}s (attempt {idx}/{_MAX_SMS_ATTEMPTS})...")
            await asyncio.sleep(delay_sec)

        if on_progress:
            on_progress("Sending", "Sending", idx, f"Sending SMS (attempt {idx}/{_MAX_SMS_ATTEMPTS})...")

        res = await asyncio.to_thread(
            _send_single_sms_sync,
            endpoint=endpoint,
            gateway_mode=gateway_mode,
            token=token,
            phone=phone,
            sms_text=sms_text,
            event_id=event_id,
            is_test_sms=is_test_sms,
            user_id=user_id,
            attempt_num=idx,
        )
        last_res = res
        gw_resp = res.get("gatewayMeta") or res.get("gatewayResponse") or {}

        if res.get("ok"):
            attempts.append({
                "attempt": idx,
                "timestamp": datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S %Z"),
                "delayBeforeSec": delay_sec,
                "statusLabel": res["statusLabel"],
                "submissionState": "Submitted to Android" if res.get("submitted") else "Accepted",
                "httpStatus": res.get("httpStatus"),
                "exitCode": gw_resp.get("exitCode"),
                "temporaryFailure": False,
                "mayHaveSucceeded": True,
                "retrySkippedReason": "",
                "gatewayResponse": gw_resp,
                "detail": res.get("detail", ""),
            })
            return {
                **res,
                "attempts": attempts,
                "attemptCount": len(attempts),
                "submissionState": "Submitted to Android" if res.get("submitted") else "Accepted",
            }

        retryable, retry_reason = _is_retryable_sms_failure(res)
        attempts.append({
            "attempt": idx,
            "timestamp": datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S %Z"),
            "delayBeforeSec": delay_sec,
            "statusLabel": "Failed",
            "submissionState": "Failed",
            "httpStatus": res.get("httpStatus"),
            "exitCode": gw_resp.get("exitCode"),
            "temporaryFailure": bool(retryable),
            "mayHaveSucceeded": bool(res.get("mayHaveSucceeded")),
            "retrySkippedReason": "" if retryable else retry_reason,
            "gatewayResponse": gw_resp,
            "detail": res.get("detail", ""),
        })
        if not retryable:
            break

    final_detail = str(last_res.get("detail") or "Transmission failed.")
    if attempts and attempts[-1].get("retrySkippedReason"):
        final_detail = f"{final_detail} ({attempts[-1]['retrySkippedReason']})"
    elif len(attempts) > 1:
        final_detail = f"Failed after {len(attempts)} attempts: {final_detail}"

    return {
        **last_res,
        "ok": False,
        "statusLabel": "Failed",
        "submissionState": "Failed",
        "detail": final_detail,
        "attempts": attempts,
        "attemptCount": len(attempts),
    }


def get_live_dispatch_progress(user_id: str) -> dict[str, Any]:
    prog = _LIVE_DISPATCH_PROGRESS.get(user_id)
    if not prog:
        return {"active": False, "contacts": [], "eventId": ""}
    return prog


def build_emergency_payload(
    *,
    event_id: str,
    user: dict[str, Any],
    settings: dict[str, Any],
    contacts: list[dict[str, Any]],
    location: dict[str, Any],
    trigger_source: str,
    device_status: dict[str, Any] | None = None,
    is_test_sms: bool = False,
) -> dict[str, Any]:
    now_iso = datetime.now().astimezone().strftime("%Y-%m-%d %H:%M")
    ident = settings.get("emergencyIdentifier") or user.get("name") or "EchoMind User"
    sms_text = format_emergency_sms_text(
        user=user,
        settings=settings,
        location=location,
        activated_iso=now_iso,
        is_test_sms=is_test_sms,
    )
    return {
        "event": "ECHOMIND_TEST_SOS_ALERT" if is_test_sms else "ECHOMIND_EMERGENCY_SOS_ACTIVATED",
        "eventId": event_id,
        "activatedAt": now_iso,
        "triggerSource": trigger_source,
        "emergencyIdentifier": ident,
        "message": settings.get("emergencyMessage") or "Emergency SOS activated. Please check on me immediately.",
        "formattedSmsText": sms_text,
        "location": {
            "status": location["status"],
            "latitude": location["latitude"],
            "longitude": location["longitude"],
            "accuracyM": location["accuracyM"],
            "capturedAtUnix": location["timestamp"],
            "mapsUrl": (
                f"https://maps.google.com/?q={location['latitude']:.6f},{location['longitude']:.6f}"
                if isinstance(location.get("latitude"), (int, float)) and isinstance(location.get("longitude"), (int, float))
                else None
            ),
            "note": location.get("reason", ""),
        },
        "deviceStatus": device_status or {"platform": "laptop_browser", "offlineMode": True},
        "priorityContacts": [
            {
                "name": c["name"],
                "relationship": c["relationship"],
                "phoneOrHandle": c["phoneOrHandle"],
                "priority": c["priority"],
                "channelPreference": c["channelPreference"],
            }
            for c in contacts[:8]
        ],
    }


async def _dispatch_modular_channels(
    *,
    payload: dict[str, Any],
    settings: dict[str, Any],
    contacts: list[dict[str, Any]],
    is_test: bool,
    offline_mode_locked: bool,
    user_id: str = "",
    selected_contact_ids: list[str] | None = None,
) -> tuple[str, str, list[dict[str, Any]]]:
    """Dispatch alerts across real configured channels in priority order and return (db_status, honest_stage_label, channel_results)."""
    if is_test:
        return "test_no_send", "Saved Locally", [
            {
                "channel": "safe_test_mode",
                "configured": True,
                "status": "skipped_test",
                "detail": "Safety Test Mode (dry-run) — no remote SMS or LAN alert transmitted.",
            }
        ]

    results: list[dict[str, Any]] = []
    any_confirmed = False
    any_submitted = False
    any_attempted_failed = False

    # 1. Connected Mobile / Android SMS Gateway or USB GSM Modem
    sms_ep = (settings.get("smsBridgeEndpoint") or "").strip()
    gw_mode = (settings.get("smsGatewayMode") or "android_http").strip().lower()
    sms_token = str(settings.get("smsBridgeToken") or "")

    # Select contacts matching selection state while strictly preserving SQLite priority order
    ordered_contacts = sorted(contacts, key=lambda item: (int(item.get("priority") or 1), -int(item.get("updatedAt") or 0)))
    selected_filter = set(selected_contact_ids) if selected_contact_ids is not None else None
    eligible_sms_contacts: list[dict[str, Any]] = []
    seen_phone_keys: set[str] = set()
    for c in ordered_contacts:
        if selected_filter is not None:
            if c.get("id") not in selected_filter:
                continue
        elif not c.get("selected", True):
            continue
        if c.get("channelPreference") == "none":
            continue
        norm_p = _normalize_phone_number(str(c.get("phoneOrHandle") or ""))
        if len(re.sub(r"\D", "", norm_p)) < 5:
            continue
        pkey = _phone_dedup_key(norm_p)
        if pkey in seen_phone_keys:
            continue
        seen_phone_keys.add(pkey)
        eligible_sms_contacts.append({**c, "phoneOrHandle": norm_p})

    # Initialize live per-contact status board (Waiting)
    progress_rows: list[dict[str, Any]] = [
        {
            "contactId": c["id"],
            "name": c["name"],
            "phone": c["phoneOrHandle"],
            "priority": c["priority"],
            "status": "Waiting",
            "submissionState": "Waiting",
            "attempt": 0,
            "maxAttempts": _MAX_SMS_ATTEMPTS,
            "detail": f"Waiting in Priority {c['priority']} queue",
        }
        for c in eligible_sms_contacts
    ]
    _LIVE_DISPATCH_PROGRESS[user_id] = {
        "active": True,
        "eventId": payload["eventId"],
        "activatedAt": payload["activatedAt"],
        "contacts": progress_rows,
        "updatedAt": int(time.time() * 1000),
    }

    try:
        if sms_ep and gw_mode != "none" and eligible_sms_contacts:
            is_com = gw_mode == "usb_gsm_com" or bool(_COM_PORT_RE.match(sms_ep))
            if (not is_com) and offline_mode_locked and not _is_private_or_local_url(sms_ep):
                err_txt = "Offline Mode requires a local/LAN Android gateway URL (e.g. http://192.168.x.x:8082 or http://127.0.0.1:8082)."
                contact_outcomes = []
                for idx_row, c in enumerate(eligible_sms_contacts):
                    progress_rows[idx_row]["status"] = "Failed"
                    progress_rows[idx_row]["submissionState"] = "Failed"
                    progress_rows[idx_row]["detail"] = err_txt
                    contact_outcomes.append({
                        "contactId": c["id"],
                        "name": c["name"],
                        "phone": c["phoneOrHandle"],
                        "priority": c["priority"],
                        "statusLabel": "Failed",
                        "submissionState": "Failed",
                        "submitted": False,
                        "deliveryConfirmed": False,
                        "attemptCount": 0,
                        "attempts": [],
                        "gatewayResponse": {},
                        "detail": err_txt,
                    })
                results.append(
                    {
                        "channel": "sms_mobile_bridge",
                        "configured": True,
                        "status": "Sending Failed",
                        "detail": err_txt,
                        "contacts": contact_outcomes,
                    }
                )
                any_attempted_failed = True
            else:
                contact_outcomes = []
                for idx_row, c in enumerate(eligible_sms_contacts):
                    def _update_row(status_txt: str, sub_txt: str, attempt_no: int, detail_txt: str, _i: int = idx_row) -> None:
                        progress_rows[_i]["status"] = status_txt
                        progress_rows[_i]["submissionState"] = sub_txt
                        progress_rows[_i]["attempt"] = attempt_no
                        progress_rows[_i]["detail"] = detail_txt
                        _LIVE_DISPATCH_PROGRESS[user_id]["updatedAt"] = int(time.time() * 1000)

                    res_one = await _send_single_sms_with_retries(
                        endpoint=sms_ep,
                        gateway_mode=gw_mode,
                        token=sms_token,
                        phone=c["phoneOrHandle"],
                        sms_text=payload["formattedSmsText"],
                        event_id=payload["eventId"],
                        is_test_sms=False,
                        user_id=user_id,
                        on_progress=_update_row,
                    )
                    final_row_status = res_one["statusLabel"]
                    final_sub_state = res_one.get("submissionState") or ("Submitted to Android" if res_one.get("submitted") else "Failed")
                    progress_rows[idx_row]["status"] = final_row_status
                    progress_rows[idx_row]["submissionState"] = final_sub_state
                    progress_rows[idx_row]["attempt"] = int(res_one.get("attemptCount") or 1)
                    progress_rows[idx_row]["detail"] = res_one["detail"]
                    _LIVE_DISPATCH_PROGRESS[user_id]["updatedAt"] = int(time.time() * 1000)

                    contact_outcomes.append(
                        {
                            "contactId": c["id"],
                            "name": c["name"],
                            "phone": c["phoneOrHandle"],
                            "priority": c["priority"],
                            "statusLabel": final_row_status,
                            "submissionState": final_sub_state,
                            "submitted": bool(res_one.get("submitted")),
                            "deliveryConfirmed": bool(res_one.get("deliveryConfirmed")),
                            "attemptCount": int(res_one.get("attemptCount") or 1),
                            "attempts": res_one.get("attempts") or [],
                            "gatewayResponse": res_one.get("gatewayResponse") or res_one.get("gatewayMeta") or {},
                            "detail": res_one["detail"],
                        }
                    )
                    if res_one["deliveryConfirmed"]:
                        any_confirmed = True
                    elif res_one["submitted"]:
                        any_submitted = True
                    else:
                        any_attempted_failed = True

                if any_confirmed and not any_attempted_failed:
                    ch_label = "Delivery Confirmed"
                elif any_confirmed or any_submitted:
                    ch_label = "Delivery Unknown"
                else:
                    ch_label = "Failed"

                results.append(
                    {
                        "channel": "sms_mobile_bridge",
                        "gatewayMode": gw_mode,
                        "configured": True,
                        "status": ch_label,
                        "detail": f"Processed {len(contact_outcomes)} selected contact(s) via {gw_mode}.",
                        "contacts": contact_outcomes,
                    }
                )
        elif eligible_sms_contacts and not sms_ep:
            results.append(
                {
                    "channel": "sms_mobile_bridge",
                    "configured": False,
                    "status": "No Communication Channel",
                    "detail": "Emergency contacts selected, but no Android SMS Gateway URL or USB GSM COM port is configured.",
                    "contacts": [
                        {
                            "contactId": c["id"],
                            "name": c["name"],
                            "phone": c["phoneOrHandle"],
                            "priority": c["priority"],
                            "statusLabel": "Failed",
                            "submissionState": "No Communication Channel",
                            "submitted": False,
                            "deliveryConfirmed": False,
                            "attemptCount": 0,
                            "attempts": [],
                            "gatewayResponse": {},
                            "detail": "No SMS gateway configured (Saved Locally).",
                        }
                        for c in eligible_sms_contacts
                    ],
                }
            )
        else:
            results.append(
                {
                    "channel": "sms_mobile_bridge",
                    "configured": bool(sms_ep),
                    "status": "No Communication Channel",
                    "detail": "No selected emergency contacts with valid phone numbers configured for SMS.",
                    "contacts": [],
                }
            )
    finally:
        if user_id in _LIVE_DISPATCH_PROGRESS:
            _LIVE_DISPATCH_PROGRESS[user_id]["active"] = False
            _LIVE_DISPATCH_PROGRESS[user_id]["updatedAt"] = int(time.time() * 1000)

    # 2. Local Network Trusted Device Relay (LAN HTTP JSON receiver)
    relay_url = (settings.get("relayEndpoint") or "").strip()
    if relay_url:
        if offline_mode_locked and not _is_private_or_local_url(relay_url):
            results.append(
                {
                    "channel": "local_lan_relay",
                    "configured": True,
                    "status": "Delivery Failed",
                    "detail": "Offline Mode blocks non-LAN/public relay URLs.",
                }
            )
            any_attempted_failed = True
        else:
            ok, _code, _obj, detail = await asyncio.to_thread(_http_post_json_sync, relay_url, payload, 4.0)
            results.append(
                {
                    "channel": "local_lan_relay",
                    "configured": True,
                    "status": "SMS Delivery Confirmed" if ok else "Delivery Failed",
                    "detail": detail,
                }
            )
            if ok:
                any_confirmed = True
            else:
                any_attempted_failed = True
    else:
        results.append(
            {
                "channel": "local_lan_relay",
                "configured": False,
                "status": "No Communication Channel",
                "detail": "No trusted LAN/local device relay URL configured.",
            }
        )

    # 3. Optional Future Online Relay Slot
    results.append(
        {
            "channel": "optional_online_future",
            "configured": bool(settings.get("allowOptionalOnlineFuture")),
            "status": "No Communication Channel",
            "detail": "Offline-first mode active: cloud SMS APIs are not used.",
        }
    )

    if any_confirmed and not any_attempted_failed:
        return "confirmed", "Recipient Delivery Confirmed", results
    if any_confirmed or any_submitted:
        if any_attempted_failed:
            return "partial", "Delivery Unknown", results
        return "submitted", "Delivery Unknown", results
    if any_attempted_failed:
        return "failed", "Sending Failed", results
    return "local_only", "Saved Locally", results


def get_wearable_architecture_status() -> dict[str, Any]:
    """Return honest status & modular hardware contract for a future independent wearable device."""
    return {
        "architectureReady": True,
        "hardwareConnected": False,
        "deviceName": None,
        "connectionState": "not_paired",
        "batteryPct": None,
        "gpsFixState": "unavailable",
        "cellularUplinkState": "unavailable",
        "honestLimitationNotice": (
            "No independent physical wearable is paired. The laptop app cannot track a disconnected mobile phone or "
            "simulate wearable GPS/cellular hardware. This module defines the local ingestion & alert-sync contract "
            "for a future standalone SOS wearable."
        ),
        "supportedCapabilitiesSpec": [
            {"component": "Independent Li-Po Battery & PMIC", "status": "architecture_defined", "transport": "telemetry_pct"},
            {"component": "Onboard GNSS / GPS Receiver", "status": "architecture_defined", "transport": "nmea_or_lat_lng_json"},
            {"component": "Standalone Cellular LTE-M / GSM SOS Modem", "status": "architecture_defined", "transport": "direct_carrier_sms_or_packet"},
            {"component": "Covert Physical SOS Trigger Button", "status": "architecture_defined", "transport": "local_usb_ble_or_webhook_ingest"},
        ],
        "ingestContractExample": {
            "deviceId": "wearable_v1_proto",
            "batteryPct": 88,
            "sosTriggered": True,
            "location": {"latitude": 0.0, "longitude": 0.0, "accuracyM": 12.0, "source": "onboard_gnss"},
            "independentCellularDispatched": False,
        },
    }


def get_safety_state(user_id: str) -> dict[str, Any]:
    with database.get_db() as conn:
        settings = database.get_sos_settings(conn, user_id)
        contacts = database.list_sos_contacts(conn, user_id)
        timer = database.get_active_safety_timer(conn, user_id)
        events = database.list_sos_events(conn, user_id, limit=25)
    return {
        "settings": settings,
        "contacts": contacts,
        "activeTimer": timer,
        "events": events,
        "protocols": STATIC_SAFETY_PROTOCOLS,
        "wearable": get_wearable_architecture_status(),
    }


async def get_safety_state_async(user_id: str, *, probe: bool = True) -> dict[str, Any]:
    state = get_safety_state(user_id)
    state["commsStatus"] = await get_sms_delivery_telemetry(user_id, probe_gateway=probe)
    return state


def save_safety_settings(
    user_id: str,
    *,
    emergency_identifier: str | None = None,
    emergency_message: str | None = None,
    silent_default: bool | None = None,
    alarm_sound: str | None = None,
    alarm_volume: float | None = None,
    relay_endpoint: str | None = None,
    sms_bridge_endpoint: str | None = None,
    sms_gateway_mode: str | None = None,
    sms_bridge_token: str | None = None,
    allow_optional_online_future: bool | None = None,
) -> dict[str, Any]:
    clean_relay = _validate_channel_url(relay_endpoint, "Local LAN Relay URL") if relay_endpoint is not None else None
    clean_sms = _validate_channel_url(sms_bridge_endpoint, "Mobile SMS Bridge URL", allow_com=True) if sms_bridge_endpoint is not None else None
    with database.get_db() as conn:
        return database.upsert_sos_settings(
            conn,
            user_id,
            emergency_identifier=emergency_identifier,
            emergency_message=emergency_message,
            silent_default=silent_default,
            alarm_sound=alarm_sound,
            alarm_volume=alarm_volume,
            relay_endpoint=clean_relay,
            sms_bridge_endpoint=clean_sms,
            sms_gateway_mode=sms_gateway_mode,
            sms_bridge_token=sms_bridge_token,
            allow_optional_online_future=allow_optional_online_future,
        )


def save_location_sample(user_id: str, location_input: dict[str, Any] | None) -> dict[str, Any]:
    with database.get_db() as conn:
        settings = database.get_sos_settings(conn, user_id)
        resolved = _normalize_location_snapshot(location_input, settings["lastKnownLocation"])
        if resolved["status"] == "current":
            database.upsert_sos_settings(
                conn,
                user_id,
                last_lat=resolved["latitude"],
                last_lng=resolved["longitude"],
                last_accuracy_m=resolved["accuracyM"],
                last_location_ts=resolved["timestamp"],
                last_location_status="last_known",
            )
        return resolved


def _validate_and_normalize_contact_handle(raw: str, channel_preference: str) -> str:
    clean = (raw or "").strip()
    chan = (channel_preference or "sms_device").strip().lower()
    if len(clean) < 3:
        raise SafetyValidationError("Enter a valid phone number, local device handle, or identifier.")

    is_phone_chars = bool(re.match(r"^[+\d\s\-().]+$", clean))
    if chan == "sms_device" or is_phone_chars:
        if not is_phone_chars:
            raise SafetyValidationError("SMS contact must contain a valid phone number (digits and optional +91 prefix).")
        digits = re.sub(r"\D", "", clean)
        # Support Indian numbers cleanly: 10 digits [6-9], 0 + 10 digits, or 91 + 10 digits
        if len(digits) == 10 and digits[0] in "6789":
            return f"+91{digits}"
        if len(digits) == 11 and digits[0] == "0" and digits[1] in "6789":
            return f"+91{digits[1:]}"
        if len(digits) == 12 and digits.startswith("91") and digits[2] in "6789":
            return f"+{digits}"
        if 7 <= len(digits) <= 15:
            return f"+{digits}" if clean.startswith("+") else digits
        raise SafetyValidationError("Enter a valid 10-digit Indian mobile number (e.g. 9876543210 or +919876543210) or E.164 phone number.")

    return clean[:120]


def save_contact(
    user_id: str,
    *,
    name: str,
    phone_or_handle: str,
    relationship: str = "",
    channel_preference: str = "sms_device",
    priority: int = 1,
    notes: str = "",
    contact_id: str | None = None,
    selected: bool | None = None,
) -> dict[str, Any]:
    clean_name = (name or "").strip()
    if len(clean_name) < 2:
        raise SafetyValidationError("Contact name must be at least 2 characters.")
    clean_chan = (channel_preference or "sms_device").strip().lower()
    if clean_chan not in ("sms_device", "local_relay", "none"):
        clean_chan = "sms_device"
    clean_phone = _validate_and_normalize_contact_handle(phone_or_handle, clean_chan)
    dedup_key = _phone_dedup_key(clean_phone) if re.search(r"\d", clean_phone) and re.match(r"^[+\d]+$", clean_phone) else clean_phone.lower()

    cid = (contact_id or "").strip() or f"sosc_{uuid.uuid4().hex[:12]}"
    with database.get_db() as conn:
        if contact_id and database.get_sos_contact(conn, cid, user_id) is None:
            raise SafetyValidationError("Emergency contact not found.")
        for existing in database.list_sos_contacts(conn, user_id):
            if existing["id"] == cid:
                continue
            ex_raw = str(existing.get("phoneOrHandle") or "")
            ex_key = _phone_dedup_key(ex_raw) if re.match(r"^[+\d\s\-().]+$", ex_raw) else ex_raw.strip().lower()
            if dedup_key and ex_key and dedup_key == ex_key:
                raise SafetyValidationError(f"Duplicate contact: '{clean_phone}' is already saved under '{existing['name']}'.")
        return database.upsert_sos_contact(
            conn,
            contact_id=cid,
            user_id=user_id,
            name=clean_name,
            phone_or_handle=clean_phone,
            relationship=relationship,
            channel_preference=clean_chan,
            priority=priority,
            notes=notes,
            is_selected=selected,
        )


def remove_contact(user_id: str, contact_id: str) -> bool:
    with database.get_db() as conn:
        return database.delete_sos_contact(conn, contact_id, user_id)


def record_cancelled_countdown(
    user_id: str,
    *,
    trigger_source: str = "sos_button",
    location_input: dict[str, Any] | None = None,
) -> dict[str, Any]:
    with database.get_db() as conn:
        settings = database.get_sos_settings(conn, user_id)
        loc = _normalize_location_snapshot(location_input, settings["lastKnownLocation"])
        ev = database.create_sos_event(
            conn,
            event_id=f"sosev_{uuid.uuid4().hex[:12]}",
            user_id=user_id,
            trigger_source=trigger_source,
            countdown_status="cancelled",
            cancellation_status="cancelled",
            sos_activated=False,
            is_test=False,
            location_status=loc["status"],
            latitude=loc["latitude"],
            longitude=loc["longitude"],
            accuracy_m=loc["accuracyM"],
            location_ts=loc["timestamp"],
            delivery_status="cancelled",
            channels=[],
            alarm_status="silent",
            notes="User cancelled within 5-second safety countdown.",
        )
    return ev


async def activate_covert_sos(
    user: dict[str, Any],
    *,
    trigger_source: str = "sos_button",
    is_test: bool = False,
    location_input: dict[str, Any] | None = None,
    device_status: dict[str, Any] | None = None,
    alarm_status: str = "silent",
    selected_contact_ids: list[str] | None = None,
) -> dict[str, Any]:
    user_id = user["id"]
    now_mono = time.monotonic()
    if not is_test:
        last_ts = _RECENT_ACTIVATIONS.get(user_id, 0.0)
        if (now_mono - last_ts) < _DUPLICATE_GUARD_WINDOW_SEC:
            raise SafetyDuplicateError("SOS was already activated moments ago; duplicate activation prevented.")
        _RECENT_ACTIVATIONS[user_id] = now_mono

    event_id = f"sosev_{uuid.uuid4().hex[:12]}"
    with database.get_db() as conn:
        settings = database.get_sos_settings(conn, user_id, include_secrets=True)
        contacts = database.list_sos_contacts(conn, user_id)
        prefs = database.get_user_preferences(conn, user_id)

    loc = _normalize_location_snapshot(location_input, settings["lastKnownLocation"])
    if loc["status"] == "current" and not is_test:
        with database.get_db() as conn:
            database.upsert_sos_settings(
                conn,
                user_id,
                last_lat=loc["latitude"],
                last_lng=loc["longitude"],
                last_accuracy_m=loc["accuracyM"],
                last_location_ts=loc["timestamp"],
                last_location_status="last_known",
            )

    payload = build_emergency_payload(
        event_id=event_id,
        user=user,
        settings=settings,
        contacts=contacts,
        location=loc,
        trigger_source=trigger_source,
        device_status=device_status,
        is_test_sms=False,
    )

    delivery_status, stage_label, channel_results = await _dispatch_modular_channels(
        payload=payload,
        settings=settings,
        contacts=contacts,
        is_test=is_test,
        offline_mode_locked=bool(prefs.get("offlineMode")),
        user_id=user_id,
        selected_contact_ids=selected_contact_ids,
    )

    contact_statuses: list[dict[str, Any]] = []
    for ch in channel_results:
        if isinstance(ch.get("contacts"), list):
            contact_statuses.extend(ch["contacts"])

    if is_test:
        summary_note = "Safety Test Mode (dry-run) completed locally. Real alerts were NOT sent."
    elif delivery_status == "confirmed":
        summary_note = "Recipient Delivery Confirmed by connected gateway/relay."
    elif delivery_status == "partial":
        summary_note = (
            "Some selected contacts submitted to Android (Delivery Unknown) while others Failed after retries. "
            "Event & full attempt logs Saved Locally."
        )
    elif delivery_status == "submitted":
        summary_note = (
            "SMS Submitted to Android / GSM device, but Delivery Unknown: no carrier delivery report received. "
            "Check the recipient phone to verify receipt. Event Saved Locally."
        )
    elif delivery_status == "failed":
        summary_note = (
            "Sending Failed: Connected SMS gateway or GSM device failed after retry attempts or was disconnected. Event Saved Locally."
        )
    else:
        summary_note = (
            "Saved Locally (Emergency contacts are saved, but remote alert delivery is not configured)."
        )

    loc_stage = "Location Captured" if loc["status"] in ("current", "last_known") else "Location Unavailable"
    if delivery_status in ("confirmed", "submitted", "partial"):
        pipeline_steps = [
            "SOS Activated",
            loc_stage,
            "Sending Alert",
            "SMS Command Accepted",
            "SMS Submitted to Android",
            "Delivery Report Received" if delivery_status == "confirmed" else stage_label,
        ]
    else:
        pipeline_steps = [
            "SOS Activated",
            loc_stage,
            "Sending Alert" if not is_test else "Safety Test Mode",
            stage_label,
            "Saved Locally",
        ]

    clean_alarm = alarm_status if alarm_status in ("silent", "active", "stopped") else "silent"
    if settings.get("silentDefault") and clean_alarm != "active":
        clean_alarm = "silent"

    with database.get_db() as conn:
        event_rec = database.create_sos_event(
            conn,
            event_id=event_id,
            user_id=user_id,
            trigger_source="safe_test" if is_test else trigger_source,
            countdown_status="skipped_test" if is_test else "completed",
            cancellation_status="not_cancelled",
            sos_activated=not is_test,
            is_test=is_test,
            location_status=loc["status"],
            latitude=loc["latitude"],
            longitude=loc["longitude"],
            accuracy_m=loc["accuracyM"],
            location_ts=loc["timestamp"],
            delivery_status=delivery_status,
            channels=channel_results,
            alarm_status=clean_alarm,
            notes=summary_note,
        )

    return {
        "event": event_rec,
        "alertPayloadPreview": payload,
        "activatedAt": payload["activatedAt"],
        "emergencyIdentifier": payload["emergencyIdentifier"],
        "contactStatuses": contact_statuses,
        "deliveryStageLabel": stage_label,
        "deliveryPipeline": pipeline_steps,
        "remoteDelivered": delivery_status in ("confirmed", "submitted", "partial"),
        "deliveryConfirmed": delivery_status == "confirmed",
        "honestStatusMessage": summary_note,
    }


async def probe_sms_gateway(user_id: str, timeout_sec: float = 3.0) -> dict[str, Any]:
    """Verify whether the configured local Android SMS gateway or USB COM port is reachable."""
    with database.get_db() as conn:
        settings = database.get_sos_settings(conn, user_id, include_secrets=True)
        prefs = database.get_user_preferences(conn, user_id)

    ep = (settings.get("smsBridgeEndpoint") or "").strip()
    mode = (settings.get("smsGatewayMode") or "android_http").strip().lower()
    token = str(settings.get("smsBridgeToken") or "")

    if not ep or mode == "none":
        return {
            "ok": False,
            "configured": False,
            "statusLabel": "No Communication Channel",
            "reachable": False,
            "detail": "No Android SMS Gateway URL or USB GSM COM port is saved yet.",
        }

    if mode == "usb_gsm_com" or _COM_PORT_RE.match(ep):
        m = _COM_PORT_RE.match(ep)
        port_name = m.group(1).upper() if m else ep
        if os.name != "nt":
            return {"ok": False, "configured": True, "statusLabel": "Delivery Failed", "reachable": False, "detail": "COM modem check requires Windows."}
        proc = await asyncio.to_thread(
            subprocess.run,
            ["powershell", "-NoProfile", "-NonInteractive", "-Command", "[System.IO.Ports.SerialPort]::GetPortNames() -join ','"],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        ports = [p.strip().upper() for p in (proc.stdout or "").split(",") if p.strip()]
        found = port_name in ports
        return {
            "ok": found,
            "configured": True,
            "statusLabel": "Gateway Connected" if found else "Sending Failed",
            "reachable": found,
            "detail": (
                f"USB COM port {port_name} detected on Windows."
                if found
                else f"COM port {port_name} not found. Detected ports: {', '.join(ports) or 'none'}."
            ),
        }

    if prefs.get("offlineMode") and not _is_private_or_local_url(ep):
        return {
            "ok": False,
            "configured": True,
            "statusLabel": "Sending Failed",
            "reachable": False,
            "detail": "Offline Mode requires a local/LAN Android gateway URL (192.168.x.x / 127.0.0.1).",
        }

    parsed = urlparse(ep)
    probe_url = ep.rstrip("/") + ("/health" if mode == "android_http" and parsed.path in ("", "/") else "")
    hdrs: dict[str, str] = {}
    if token:
        hdrs["Authorization"] = token if mode == "traccar_http" else f"Bearer {token}"
        hdrs["X-EchoMind-Token"] = token

    ok, _code, obj, detail = await asyncio.to_thread(_http_get_json_sync, probe_url, timeout_sec, hdrs)
    if ok and obj.get("ok") is False:
        ok = False
        detail = str(obj.get("detail") or obj.get("error") or detail)
    return {
        "ok": ok,
        "configured": True,
        "statusLabel": "Gateway Connected" if ok else "Sending Failed",
        "reachable": ok,
        "detail": str(obj.get("detail") or detail),
    }


def _detect_local_sms_devices_sync(saved_token: str = "") -> dict[str, Any]:
    """Scan local Windows COM ports, ADB USB devices, Windows Hotspot/Wi-Fi gateway IPs & local SMS gateways."""
    com_ports: list[dict[str, str]] = []
    gateway_ips: list[str] = []
    if os.name == "nt":
        # 1. Fast native ipconfig (<50ms) to get active Wi-Fi/Hotspot Default Gateway IP(s)
        try:
            ip_proc = subprocess.run(["ipconfig"], capture_output=True, text=True, timeout=3, check=False)
            for m in re.finditer(r"Default Gateway[^:]*:\s*(\d+\.\d+\.\d+\.\d+)", ip_proc.stdout or ""):
                gw_ip = m.group(1).strip()
                if gw_ip and gw_ip != "0.0.0.0" and gw_ip not in gateway_ips:
                    gateway_ips.append(gw_ip)
        except Exception:
            pass

        # 2. Fast registry COM port scan (no slow WMI cold-start timeout)
        try:
            reg_proc = subprocess.run(
                ["reg", "query", r"HKLM\HARDWARE\DEVICEMAP\SERIALCOMM"],
                capture_output=True,
                text=True,
                timeout=3,
                check=False,
            )
            for ln in (reg_proc.stdout or "").splitlines():
                m_com = re.search(r"\b(COM\d{1,2})\b", ln, re.IGNORECASE)
                if m_com:
                    pname = m_com.group(1).upper()
                    dev_label = ln.strip().split()[0] if ln.strip() else "Serial Port"
                    if not any(c["port"] == pname for c in com_ports):
                        com_ports.append({"port": pname, "description": dev_label})
        except Exception:
            pass

    adb_devices: list[str] = []
    import shutil
    adb_path = shutil.which("adb")
    if adb_path:
        try:
            aproc = subprocess.run([adb_path, "devices"], capture_output=True, text=True, timeout=3, check=False)
            for ln in (aproc.stdout or "").splitlines()[1:]:
                parts = ln.strip().split()
                if len(parts) >= 2 and parts[1] == "device":
                    adb_devices.append(parts[0])
        except Exception:
            pass

    candidate_urls: list[str] = []
    for ip_addr in [*gateway_ips, "127.0.0.1", "192.168.43.1", "192.168.137.1"]:
        u = f"http://{ip_addr}:8082"
        if u not in candidate_urls:
            candidate_urls.append(u)

    hdrs: dict[str, str] = {}
    if saved_token:
        hdrs["Authorization"] = f"Bearer {saved_token}"
        hdrs["X-EchoMind-Token"] = saved_token

    active_gateways: list[dict[str, Any]] = []
    for candidate_url in candidate_urls:
        ok, code, obj, detail = _http_get_json_sync(candidate_url + "/health", timeout=0.9, extra_headers=hdrs or None)
        if ok or code == 401:
            active_gateways.append(
                {
                    "url": candidate_url,
                    "mode": "android_http",
                    "requiresToken": bool(code == 401),
                    "detail": (
                        "Token-protected Android SMS Gateway detected (enter ECHOMIND_SMS_TOKEN & Save)"
                        if code == 401
                        else str(obj.get("detail") or detail)
                    ),
                }
            )

    return {
        "ok": True,
        "comPorts": com_ports,
        "adbAvailable": bool(adb_path),
        "adbDevices": adb_devices,
        "gatewayIps": gateway_ips,
        "activeGateways": active_gateways,
    }


async def detect_local_sms_devices(user_id: str = "") -> dict[str, Any]:
    tok = ""
    if user_id:
        with database.get_db() as conn:
            s = database.get_sos_settings(conn, user_id, include_secrets=True)
            tok = str(s.get("smsBridgeToken") or "")
    return await asyncio.to_thread(_detect_local_sms_devices_sync, tok)


async def get_sms_delivery_telemetry(user_id: str, *, probe_gateway: bool = False) -> dict[str, Any]:
    """Compute honest SMS gateway, SMS device, last attempt/result, and location delivery telemetry."""
    with database.get_db() as conn:
        settings = database.get_sos_settings(conn, user_id)
        contacts = database.list_sos_contacts(conn, user_id)
        events = database.list_sos_events(conn, user_id, limit=25)

    sms_ep = (settings.get("smsBridgeEndpoint") or "").strip()
    gw_mode = (settings.get("smsGatewayMode") or "android_http").strip().lower()
    has_sms_ep = bool(sms_ep and gw_mode != "none")
    has_relay = bool((settings.get("relayEndpoint") or "").strip())
    comms_configured = has_sms_ep or has_relay

    has_gsm_ep = bool(has_sms_ep and (gw_mode == "usb_gsm_com" or _COM_PORT_RE.match(sms_ep)))
    has_http_gw_ep = bool(has_sms_ep and not has_gsm_ep)

    sms_device_connected = False
    sms_gateway_status = "Not Configured" if not has_http_gw_ep else "Disconnected"
    gsm_device_status = "Not Configured" if not has_gsm_ep else "Disconnected"
    local_relay_status = "Ready" if has_relay else "Not Configured"
    comms_status = "Not Configured"
    sms_device_status = "Disconnected"
    comms_detail = (
        "Emergency contacts are saved, but remote alert delivery is not configured."
        if contacts and not comms_configured
        else "No Android SMS Gateway URL or USB GSM COM port configured in Contacts & Channels."
    )

    if has_sms_ep and probe_gateway:
        probe_res = await probe_sms_gateway(user_id, timeout_sec=1.5)
        if probe_res.get("reachable"):
            sms_device_connected = True
            sms_device_status = "Connected"
            comms_status = "Connected"
            if has_gsm_ep:
                gsm_device_status = "Connected"
            else:
                sms_gateway_status = "Connected"
        else:
            sms_device_status = "Disconnected"
            comms_status = "Disconnected"
            if has_gsm_ep:
                gsm_device_status = "Disconnected"
            else:
                sms_gateway_status = "Disconnected"
        comms_detail = str(probe_res.get("detail") or comms_status)
    elif has_sms_ep:
        comms_status = "Configured (Click Refresh to Verify)"
        sms_device_status = "Disconnected"
        comms_detail = f"Saved {gw_mode} target: {sms_ep} (click Check Gateway Connection to verify)"
    elif has_relay:
        comms_status = "Configured (LAN Relay Only)"
        sms_device_status = "Disconnected"
        comms_detail = "LAN relay configured; no cellular SMS device configured."

    last_loc = settings.get("lastKnownLocation") or {
        "status": "unavailable",
        "latitude": None,
        "longitude": None,
        "accuracyM": None,
        "timestamp": 0,
    }
    has_saved_coords = isinstance(last_loc.get("latitude"), (int, float)) and isinstance(last_loc.get("longitude"), (int, float))
    if last_loc.get("status") == "current":
        loc_capture_status = "Current GPS Captured"
    elif has_saved_coords or last_loc.get("status") == "last_known":
        loc_capture_status = "Last Known Saved"
    else:
        loc_capture_status = "Unavailable"

    # Find latest event that represents an actual SOS activation or Demo Test SMS
    last_sms_event = next(
        (
            ev for ev in events
            if ev.get("triggerSource") == "demo_test_sms" or ev.get("sosActivated") is True
        ),
        None,
    )

    if not last_sms_event:
        last_sms_attempt = "None yet"
        last_sms_result = "No attempt recorded"
        loc_delivery_status = "Not Yet Sent"
    else:
        ts_ms = int(last_sms_event.get("createdAt") or 0)
        ts_str = datetime.fromtimestamp(ts_ms / 1000.0).astimezone().strftime("%Y-%m-%d %H:%M:%S") if ts_ms else "Recorded"
        src_lbl = "Test SMS" if last_sms_event.get("triggerSource") == "demo_test_sms" else "SOS Alert"
        last_sms_attempt = f"{ts_str} ({src_lbl})"

        dstat = str(last_sms_event.get("deliveryStatus") or "local_only")
        if dstat == "confirmed":
            last_sms_result = "Recipient Delivery Confirmed"
        elif dstat in ("submitted", "partial"):
            last_sms_result = "Delivery Unknown (SMS Submitted to Android)"
        elif dstat == "failed":
            last_sms_result = "Sending Failed"
        elif dstat == "local_only":
            last_sms_result = "Saved Locally (No Communication Channel)"
        else:
            last_sms_result = dstat

        ev_has_coords = isinstance(last_sms_event.get("latitude"), (int, float)) and isinstance(last_sms_event.get("longitude"), (int, float))
        if dstat in ("confirmed", "submitted", "partial"):
            loc_delivery_status = "Included in Last SMS" if ev_has_coords else "SMS Sent (Location Unavailable)"
        elif dstat == "failed":
            loc_delivery_status = "Delivery Failed (Not Sent)"
        else:
            loc_delivery_status = "Saved Locally Only (Not Sent)"

    selected_contacts_cnt = sum(1 for c in contacts if c.get("selected", True) and c.get("channelPreference") != "none")

    return {
        "emergencyCommsConfigured": comms_configured,
        "emergencyCommsStatus": comms_status,
        "emergencyCommsDetail": comms_detail,
        "smsGatewayStatus": sms_gateway_status,
        "gsmDeviceStatus": gsm_device_status,
        "localRelayStatus": local_relay_status,
        "smsDeviceConnected": sms_device_connected,
        "smsDeviceStatus": sms_device_status,
        "contactsCount": len(contacts),
        "selectedContactsCount": selected_contacts_cnt,
        "gatewayMode": gw_mode,
        "smsBridgeEndpoint": sms_ep,
        "hasSmsBridge": has_sms_ep,
        "hasRelay": has_relay,
        "lastSmsAttempt": last_sms_attempt,
        "lastSmsResult": last_sms_result,
        "locationCaptureStatus": loc_capture_status,
        "locationDeliveryStatus": loc_delivery_status,
        "lastKnownLocation": last_loc,
        "unconfiguredNotice": (
            "Emergency contacts are saved, but remote alert delivery is not configured."
            if contacts and not comms_configured
            else ""
        ),
    }


async def send_demo_test_sms(
    user: dict[str, Any],
    *,
    contact_id: str = "",
    phone_number: str = "",
    location_input: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Send a clearly labeled '[TEST ALERT - ECHOMIND DEMO]' SMS via the real connected Android/GSM gateway."""
    user_id = user["id"]
    now_mono = time.monotonic()
    last_ts = _RECENT_TEST_SMS.get(user_id, 0.0)
    if (now_mono - last_ts) < _TEST_SMS_COOLDOWN_SEC:
        wait_s = round(_TEST_SMS_COOLDOWN_SEC - (now_mono - last_ts), 1)
        raise SafetyDuplicateError(f"Please wait {wait_s}s before sending another Test SMS.")

    with database.get_db() as conn:
        settings = database.get_sos_settings(conn, user_id, include_secrets=True)
        contacts = database.list_sos_contacts(conn, user_id)
        prefs = database.get_user_preferences(conn, user_id)

    target_phone = (phone_number or "").strip()
    target_name = "Test Recipient"
    if contact_id:
        match = next((c for c in contacts if c["id"] == contact_id), None)
        if not match:
            raise SafetyValidationError("Selected emergency contact not found.")
        target_phone = match["phoneOrHandle"]
        target_name = match["name"]
    elif not target_phone and contacts:
        target_phone = contacts[0]["phoneOrHandle"]
        target_name = contacts[0]["name"]

    if len(re.sub(r"[^+\d]", "", target_phone)) < 5:
        raise SafetyValidationError("Provide a valid recipient phone number (or add an Emergency Contact first).")

    loc = _normalize_location_snapshot(location_input, settings["lastKnownLocation"])
    event_id = f"sostst_{uuid.uuid4().hex[:12]}"
    payload = build_emergency_payload(
        event_id=event_id,
        user=user,
        settings=settings,
        contacts=contacts,
        location=loc,
        trigger_source="demo_test_sms",
        is_test_sms=True,
    )
    sms_ep = (settings.get("smsBridgeEndpoint") or "").strip()
    gw_mode = (settings.get("smsGatewayMode") or "android_http").strip().lower()
    sms_token = str(settings.get("smsBridgeToken") or "")

    if not sms_ep or gw_mode == "none":
        with database.get_db() as conn:
            ev = database.create_sos_event(
                conn,
                event_id=event_id,
                user_id=user_id,
                trigger_source="demo_test_sms",
                countdown_status="skipped_test",
                cancellation_status="not_cancelled",
                sos_activated=False,
                is_test=True,
                location_status=loc["status"],
                latitude=loc["latitude"],
                longitude=loc["longitude"],
                accuracy_m=loc["accuracyM"],
                location_ts=loc["timestamp"],
                delivery_status="local_only",
                channels=[{"channel": "sms_mobile_bridge", "configured": False, "status": "Communication Device Disconnected", "detail": "No Android SMS Gateway URL or USB GSM COM port configured."}],
                alarm_status="silent",
                notes="Test SMS skipped: Communication Device Disconnected (Saved Locally).",
            )
        return {
            "ok": False,
            "recipientName": target_name,
            "recipientPhone": target_phone,
            "smsText": payload["formattedSmsText"],
            "statusLabel": "Communication Device Disconnected",
            "submitted": False,
            "deliveryConfirmed": False,
            "deviceDetail": "Configure your Android SMS Gateway URL or USB GSM COM port first.",
            "event": ev,
        }

    is_com = gw_mode == "usb_gsm_com" or bool(_COM_PORT_RE.match(sms_ep))
    if (not is_com) and prefs.get("offlineMode") and not _is_private_or_local_url(sms_ep):
        raise SafetyValidationError("Offline Mode blocks non-LAN/public SMS gateway URLs.")

    _RECENT_TEST_SMS[user_id] = now_mono
    send_res = await asyncio.to_thread(
        _send_single_sms_sync,
        endpoint=sms_ep,
        gateway_mode=gw_mode,
        token=sms_token,
        phone=target_phone,
        sms_text=payload["formattedSmsText"],
        event_id=event_id,
        is_test_sms=True,
        user_id=user_id,
    )

    db_status = "confirmed" if send_res["deliveryConfirmed"] else ("submitted" if send_res["submitted"] else "failed")
    with database.get_db() as conn:
        ev = database.create_sos_event(
            conn,
            event_id=event_id,
            user_id=user_id,
            trigger_source="demo_test_sms",
            countdown_status="skipped_test",
            cancellation_status="not_cancelled",
            sos_activated=False,
            is_test=True,
            location_status=loc["status"],
            latitude=loc["latitude"],
            longitude=loc["longitude"],
            accuracy_m=loc["accuracyM"],
            location_ts=loc["timestamp"],
            delivery_status=db_status,
            channels=[{"channel": "sms_mobile_bridge", "status": send_res["statusLabel"], "detail": send_res["detail"], "to": target_phone}],
            alarm_status="silent",
            notes=f"Demo Test SMS -> {target_phone}: {send_res['statusLabel']} ({send_res['detail']})",
        )

    return {
        "ok": send_res["ok"],
        "recipientName": target_name,
        "recipientPhone": target_phone,
        "smsText": payload["formattedSmsText"],
        "statusLabel": send_res["statusLabel"],
        "submitted": send_res["submitted"],
        "deliveryConfirmed": send_res["deliveryConfirmed"],
        "deviceDetail": send_res["detail"],
        "gatewayMeta": send_res.get("gatewayMeta") or send_res.get("gatewayResponse"),
        "event": ev,
    }


def start_timer(user_id: str, label: str, duration_minutes: float) -> dict[str, Any]:
    mins = float(duration_minutes or 0)
    if mins < 0.5 or mins > 720:
        raise SafetyValidationError("Safety timer duration must be between 0.5 and 720 minutes.")
    dur_sec = int(round(mins * 60))
    tid = f"tmr_{uuid.uuid4().hex[:12]}"
    with database.get_db() as conn:
        return database.create_safety_timer(conn, tid, user_id, label or "Safe Journey Timer", dur_sec)


def extend_timer(user_id: str, timer_id: str, add_minutes: float = 5.0) -> dict[str, Any] | None:
    add_sec = max(60, min(7200, int(round(float(add_minutes or 5) * 60))))
    with database.get_db() as conn:
        return database.update_safety_timer(conn, timer_id, user_id, status_val="extended", add_seconds=add_sec)


def finish_timer_safely(user_id: str, timer_id: str, outcome: str) -> dict[str, Any] | None:
    status_map = {"confirm_safe": "confirmed_safe", "cancel": "cancelled"}
    st = status_map.get(outcome, "cancelled")
    with database.get_db() as conn:
        return database.update_safety_timer(conn, timer_id, user_id, status_val=st)


async def expire_timer_and_activate(
    user: dict[str, Any],
    timer_id: str,
    *,
    location_input: dict[str, Any] | None = None,
) -> dict[str, Any]:
    with database.get_db() as conn:
        t = database.get_safety_timer(conn, timer_id, user["id"])
        if not t:
            raise SafetyValidationError("Safety timer not found.")
        if t["status"] in ("confirmed_safe", "cancelled", "expired_triggered"):
            raise SafetyValidationError(f"Safety timer already closed ({t['status']}).")
        updated_timer = database.update_safety_timer(conn, timer_id, user["id"], status_val="expired_triggered")

    sos_result = await activate_covert_sos(
        user,
        trigger_source="safety_timer",
        is_test=False,
        location_input=location_input,
        alarm_status="silent",
    )
    return {"timer": updated_timer, **sos_result}


async def get_safety_guidance(
    user_id: str,
    prompt: str = "",
    requested_model: str | None = None,
) -> dict[str, Any]:
    """Return offline safety guidance via local Ollama, degrading gracefully to static protocols if Ollama is stopped."""
    clean_q = (prompt or "").strip()
    if not clean_q:
        return {
            "ok": True,
            "mode": "static_offline",
            "model": None,
            "guidanceMarkdown": (
                "### Immediate Offline Safety Checklist\n"
                "- **Move to safety:** Head toward a lit, populated public area or trusted neighbor.\n"
                "- **Keep discreet:** Covert SOS stays silent by default so it does not alert someone nearby.\n"
                "- **Direct emergency call:** When safe, dial your local emergency helpline (e.g., `112` / `911`) or a trusted contact directly from your phone.\n"
                "- **Preserve proof:** Keep uncropped screenshots, numbers, dates, and locations saved locally."
            ),
            "protocols": STATIC_SAFETY_PROTOCOLS,
        }

    with database.get_db() as conn:
        prefs = database.get_user_preferences(conn, user_id)

    health = await ollama_client.check_ollama_health(autostart=False, timeout_sec=1.0)
    if not health.get("connected"):
        return {
            "ok": True,
            "mode": "static_fallback_ollama_offline",
            "model": None,
            "guidanceMarkdown": (
                "**Local AI model is currently stopped — showing built-in offline safety guidance:**\n\n"
                "1. **Prioritize immediate physical safety:** Move to a lit, populated space or lockable room if in danger.\n"
                "2. **Do not pay or engage with blackmail:** Preserve uncropped screenshots, messages, URLs, and timestamps.\n"
                "3. **Contact trusted people & real authorities:** EchoMind AI cannot dispatch police or emergency services — call local emergency numbers (`112` / `911`) directly from a phone when safe."
            ),
            "protocols": STATIC_SAFETY_PROTOCOLS,
        }

    target_model = (requested_model or "").strip() or prefs.get("preferredModel") or health.get("activeModel") or ""
    sys_msg = (
        "You are EchoMind Offline Women's Safety Assistant. Give calm, practical, concise, numbered steps prioritizing immediate human safety.\n"
        "Strict rules:\n"
        "- Never pretend to contact or dispatch police, ambulances, or emergency services.\n"
        "- Remind briefly to contact trusted people or real local emergency numbers when safe if in immediate danger.\n"
        "- For threats/blackmail: advise not paying/complying, preserving screenshots/timestamps/evidence, and reporting to trusted people/authorities.\n"
        "- Keep response under 220 words, clear bullet points, zero fluff."
    )
    try:
        res = await ollama_client.generate_chat_reply(
            [{"role": "system", "content": sys_msg}, {"role": "user", "content": clean_q}],
            target_model,
            num_predict=360,
            temperature=0.2,
        )
        return {
            "ok": True,
            "mode": "local_ollama",
            "model": res["model"],
            "guidanceMarkdown": res["reply"],
            "protocols": STATIC_SAFETY_PROTOCOLS,
        }
    except ollama_client.OllamaUnavailableError:
        return {
            "ok": True,
            "mode": "static_fallback_ollama_error",
            "model": None,
            "guidanceMarkdown": (
                "**Local AI could not respond right now — follow immediate built-in safety steps:**\n\n"
                "1. Move to a well-lit public or secure place.\n"
                "2. Preserve all messages, screenshots, numbers, and timestamps without deleting them.\n"
                "3. Reach a trusted contact or call local emergency services directly when safe."
            ),
            "protocols": STATIC_SAFETY_PROTOCOLS,
        }
