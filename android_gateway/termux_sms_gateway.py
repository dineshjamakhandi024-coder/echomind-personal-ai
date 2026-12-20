"""EchoMind AI — Android Termux Local SMS Gateway & Diagnostic Utility.

Run directly inside Termux on an Android phone (installed from F-Droid/GitHub
alongside the matching Termux:API APK — NOT the Google Play Store stub) with
Android SMS + Phone permissions allowed.

Server Mode (HTTP relay on port 8082):
    export ECHOMIND_SMS_TOKEN="demo-secret-1234"
    export ECHOMIND_SIM_SLOT=""     # Optional: "0" for SIM 1, "1" for SIM 2
    python termux_sms_gateway.py

Direct Single-Number Diagnostic Test (sends 1 labeled SMS directly in Termux):
    python termux_sms_gateway.py --test +919876543210
    python termux_sms_gateway.py --test +919876543210 --slot 0
"""

from __future__ import annotations

import argparse
from datetime import datetime
from http.server import BaseHTTPRequestHandler, HTTPServer
import hmac
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import time


HOST = os.environ.get("ECHOMIND_GATEWAY_HOST", "0.0.0.0")
PORT = int(os.environ.get("ECHOMIND_GATEWAY_PORT", "8082"))
TOKEN = os.environ.get("ECHOMIND_SMS_TOKEN", "").strip()
DEFAULT_SIM_SLOT = os.environ.get("ECHOMIND_SIM_SLOT", "").strip()
LOG_PATH = Path(os.environ.get("ECHOMIND_GATEWAY_LOG", str(Path.home() / "termux_gateway_debug.log")))


def _mask_phone(num: str) -> str:
    clean = re.sub(r"\s+", "", str(num or ""))
    if len(clean) <= 4:
        return "****"
    return f"{clean[:3]}****{clean[-4:]}" if len(clean) > 7 else f"***{clean[-4:]}"


def _write_debug_log(event: str, payload: dict) -> None:
    ts = datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S %Z")
    rec = {"timestamp": ts, "event": event, **payload}
    line = json.dumps(rec, ensure_ascii=False)
    try:
        LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
        with LOG_PATH.open("a", encoding="utf-8") as fh:
            fh.write(line + "\n")
    except Exception:
        pass
    print(f"[{ts}] [{event}] {line}")


def _read_recent_logs(limit: int = 30) -> list[dict]:
    if not LOG_PATH.is_file():
        return []
    try:
        lines = LOG_PATH.read_text(encoding="utf-8", errors="replace").splitlines()
        out = []
        for ln in lines[-max(1, min(100, limit)):]:
            try:
                out.append(json.loads(ln))
            except Exception:
                out.append({"raw": ln})
        return list(reversed(out))
    except Exception:
        return []


def _check_termux_environment() -> dict:
    """Inspect termux-sms-send binary, Google Play stub, Termux:API bridge, SIM status, and telephony."""
    sms_bin = shutil.which("termux-sms-send")
    tel_bin = shutil.which("termux-telephony-deviceinfo")
    info: dict = {
        "termuxSmsSendPath": sms_bin,
        "termuxSmsSendExecutable": bool(sms_bin and os.access(sms_bin, os.X_OK)),
        "telephonyToolPath": tel_bin,
        "bridgeConnected": False,
        "googlePlayStubDetected": False,
        "simState": "unknown",
        "operator": "unknown",
        "networkType": "unknown",
        "permissionNote": "Unknown (checked via Termux:API bridge)",
        "detail": "",
        "ok": False,
    }
    if not sms_bin:
        info["detail"] = "termux-sms-send not found. Run: pkg update && pkg install termux-api"
        return info

    if not tel_bin:
        info["detail"] = "termux-telephony-deviceinfo missing; cannot verify Termux:API APK bridge."
        return info

    try:
        proc = subprocess.run([tel_bin], capture_output=True, text=True, timeout=4, check=False)
        raw = f"{proc.stdout or ''} {proc.stderr or ''}".strip()
        low = raw.lower()
        if "google play" in low or "not yet available" in low:
            info["googlePlayStubDetected"] = True
            info["permissionNote"] = "Blocked: Google Play Store Termux lacks Termux:API SMS subsystem."
            info["detail"] = (
                "Google Play Termux detected ('Termux:API is not yet available on Google Play'). "
                "Uninstall Play Store Termux and install Termux + Termux:API from F-Droid or GitHub."
            )
            return info
        if proc.returncode != 0 or not (proc.stdout or "").strip():
            info["permissionNote"] = "Failed: Termux:API Android app unreachable or Phone permission denied."
            info["detail"] = f"Termux:API APK did not respond (exit={proc.returncode}, output={raw or 'empty'})."
            return info

        parsed = json.loads((proc.stdout or "").strip())
        sim_state = str(parsed.get("sim_state") or "unknown").lower()
        op = str(parsed.get("network_operator_name") or parsed.get("sim_operator_name") or "unknown")
        net_type = str(parsed.get("network_type") or "unknown")
        info["simState"] = sim_state
        info["operator"] = op
        info["networkType"] = net_type
        info["bridgeConnected"] = True
        info["permissionNote"] = "Termux:API bridge responding (Phone state accessible; verify SMS permission is Allowed)."

        if sim_state == "absent":
            info["detail"] = "SIM card state is 'absent' — insert an active SIM card with SMS service."
            return info

        info["ok"] = True
        info["detail"] = f"Gateway Connected (SIM={sim_state}, Carrier={op}, Network={net_type})."
        return info
    except subprocess.TimeoutExpired:
        info["permissionNote"] = "Timed out waiting for Termux:API APK."
        info["detail"] = (
            "Termux:API APK timed out (>4s). Ensure matching F-Droid/GitHub Termux:API APK is installed, "
            "opened once, unrestricted in Battery settings, and granted SMS + Phone permissions."
        )
        return info
    except Exception as exc:
        info["detail"] = f"Termux:API inspection failed: {exc}"
        return info


def _send_sms_via_termux(to_num: str, msg_txt: str, sim_slot: str = "") -> tuple[int, dict]:
    """Execute termux-sms-send, capture exit code/stdout/stderr, log locally, and avoid fake success."""
    env_diag = _check_termux_environment()
    if not env_diag["ok"]:
        resp = {
            "ok": False,
            "stageStatus": "Sending Failed",
            "commandAccepted": False,
            "submittedToAndroid": False,
            "deliveryReportReceived": False,
            "deliveryConfirmed": False,
            "deliveryUnknown": False,
            "recipientMasked": _mask_phone(to_num),
            "simState": env_diag["simState"],
            "operator": env_diag["operator"],
            "permissionStatus": env_diag["permissionNote"],
            "error": env_diag["detail"],
            "detail": env_diag["detail"],
        }
        _write_debug_log("sms_preflight_failed", resp)
        return 503, resp

    slot_val = (sim_slot or DEFAULT_SIM_SLOT or "").strip()
    cmd = [env_diag["termuxSmsSendPath"], "-n", to_num]
    if slot_val in ("0", "1"):
        cmd.extend(["-s", slot_val])
    cmd.append(msg_txt[:900])

    t0 = time.monotonic()
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=15, check=False)
        elapsed_ms = int((time.monotonic() - t0) * 1000)
        stdout_txt = (proc.stdout or "").strip()
        stderr_txt = (proc.stderr or "").strip()
        combined_low = f"{stdout_txt} {stderr_txt}".lower()

        is_stub_or_err = (
            proc.returncode != 0
            or "google play" in combined_low
            or "not yet available" in combined_low
            or "permission" in combined_low
            or "error" in combined_low
            or "exception" in combined_low
        )
        if is_stub_or_err:
            err_msg = f"{stderr_txt} {stdout_txt}".strip() or f"termux-sms-send exited with code {proc.returncode}"
            resp = {
                "ok": False,
                "stageStatus": "Sending Failed",
                "commandAccepted": False,
                "submittedToAndroid": False,
                "deliveryReportReceived": False,
                "deliveryConfirmed": False,
                "deliveryUnknown": False,
                "recipientMasked": _mask_phone(to_num),
                "exitCode": proc.returncode,
                "stdout": stdout_txt[:300],
                "stderr": stderr_txt[:300],
                "simState": env_diag["simState"],
                "operator": env_diag["operator"],
                "permissionStatus": env_diag["permissionNote"],
                "durationMs": elapsed_ms,
                "error": f"Android termux-sms-send failed: {err_msg}",
                "detail": err_msg,
            }
            _write_debug_log("sms_command_failed", resp)
            return 502, resp

        resp = {
            "ok": True,
            "stageStatus": "Delivery Unknown",
            "commandAccepted": True,
            "submittedToAndroid": True,
            "deliveryReportReceived": False,
            "deliveryConfirmed": False,
            "deliveryUnknown": True,
            "device": "android_termux_sim",
            "recipientMasked": _mask_phone(to_num),
            "simSlot": slot_val or "default",
            "exitCode": proc.returncode,
            "stdout": stdout_txt[:200],
            "stderr": stderr_txt[:200],
            "simState": env_diag["simState"],
            "operator": env_diag["operator"],
            "permissionStatus": env_diag["permissionNote"],
            "durationMs": elapsed_ms,
            "detail": (
                f"SMS Command Accepted & Submitted to Android (exit={proc.returncode}, {elapsed_ms} ms, "
                f"SIM={env_diag['operator']}). Delivery Unknown: Termux CLI does not provide carrier delivery reports."
            ),
        }
        _write_debug_log("sms_submitted_delivery_unknown", resp)
        return 200, resp
    except subprocess.TimeoutExpired:
        resp = {
            "ok": False,
            "stageStatus": "Sending Failed",
            "commandAccepted": False,
            "submittedToAndroid": False,
            "deliveryReportReceived": False,
            "deliveryConfirmed": False,
            "deliveryUnknown": False,
            "recipientMasked": _mask_phone(to_num),
            "error": "Timed out (>15s) waiting for Termux:API SMS permission or Android cellular radio.",
        }
        _write_debug_log("sms_command_timeout", resp)
        return 504, resp
    except Exception as exc:
        resp = {
            "ok": False,
            "stageStatus": "Sending Failed",
            "commandAccepted": False,
            "submittedToAndroid": False,
            "deliveryReportReceived": False,
            "deliveryConfirmed": False,
            "deliveryUnknown": False,
            "recipientMasked": _mask_phone(to_num),
            "error": str(exc),
        }
        _write_debug_log("sms_command_exception", resp)
        return 500, resp


class SmsGatewayHandler(BaseHTTPRequestHandler):
    server_version = "EchoMindAndroidSmsGateway/2.0"

    def log_message(self, format: str, *args) -> None:
        return

    def _send_json(self, code: int, payload: dict) -> None:
        raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def _check_auth(self) -> bool:
        if not TOKEN:
            return True
        auth_hdr = self.headers.get("Authorization", "").strip()
        alt_hdr = self.headers.get("X-EchoMind-Token", "").strip()
        candidate = auth_hdr[7:].strip() if auth_hdr.lower().startswith("bearer ") else (auth_hdr or alt_hdr)
        return hmac.compare_digest(candidate, TOKEN)

    def do_GET(self) -> None:
        clean_path = self.path.split("?", 1)[0].rstrip("/")
        if clean_path in ("", "/health", "/status"):
            if not self._check_auth():
                self._send_json(401, {"ok": False, "error": "Unauthorized: invalid gateway token."})
                return
            env_diag = _check_termux_environment()
            self._send_json(
                200 if env_diag["ok"] else 503,
                {
                    "ok": env_diag["ok"],
                    "stageStatus": "Gateway Connected" if env_diag["ok"] else "Sending Failed",
                    "device": "android_termux_gateway",
                    "termuxSmsSendAvailable": env_diag["termuxSmsSendExecutable"],
                    "bridgeConnected": env_diag["bridgeConnected"],
                    "googlePlayStubDetected": env_diag["googlePlayStubDetected"],
                    "simState": env_diag["simState"],
                    "operator": env_diag["operator"],
                    "permissionStatus": env_diag["permissionNote"],
                    "tokenProtected": bool(TOKEN),
                    "detail": env_diag["detail"],
                },
            )
            return
        if clean_path == "/logs":
            if not self._check_auth():
                self._send_json(401, {"ok": False, "error": "Unauthorized: invalid gateway token."})
                return
            self._send_json(200, {"ok": True, "logs": _read_recent_logs(30)})
            return
        self._send_json(404, {"ok": False, "error": "Unknown endpoint"})

    def do_POST(self) -> None:
        clean_path = self.path.split("?", 1)[0].rstrip("/")
        if clean_path not in ("", "/send", "/sms"):
            self._send_json(404, {"ok": False, "error": "Unknown endpoint. Use POST /send"})
            return
        if not self._check_auth():
            self._send_json(401, {"ok": False, "error": "Unauthorized: invalid gateway token."})
            return

        length = int(self.headers.get("Content-Length", "0") or 0)
        if length <= 0 or length > 32768:
            self._send_json(400, {"ok": False, "error": "Invalid JSON body size."})
            return

        try:
            body = json.loads(self.rfile.read(length).decode("utf-8"))
        except Exception:
            self._send_json(400, {"ok": False, "error": "Invalid JSON payload."})
            return

        to_num = str(body.get("to") or "").strip()
        msg_txt = str(body.get("message") or "").strip()
        sim_slot = str(body.get("simSlot") or "").strip()
        if len(to_num) < 5 or len(msg_txt) < 3:
            self._send_json(400, {"ok": False, "error": "Both 'to' phone number and 'message' are required."})
            return

        _write_debug_log(
            "http_send_received",
            {"clientIp": self.client_address[0], "recipientMasked": _mask_phone(to_num), "msgLength": len(msg_txt), "isTest": bool(body.get("test"))},
        )
        code, payload = _send_sms_via_termux(to_num, msg_txt, sim_slot=sim_slot)
        self._send_json(code, payload)


def _list_local_ips() -> list[str]:
    ips: list[str] = []
    try:
        out = subprocess.run(["ip", "-4", "addr", "show"], capture_output=True, text=True, timeout=2, check=False).stdout
        for tok in out.split():
            if "/" in tok and tok.count(".") == 3:
                ip = tok.split("/", 1)[0]
                if not ip.startswith("127.") and ip not in ips:
                    ips.append(ip)
    except Exception:
        pass
    return ips


def _run_direct_diagnostic(test_number: str, sim_slot: str) -> int:
    print("=== ECHOMIND TERMUX SMS DIAGNOSTIC ===")
    diag = _check_termux_environment()
    print(json.dumps(diag, indent=2))
    if not diag["ok"]:
        print("\n[FAIL] Environment check failed. Fix the issue above before testing EchoMind.")
        return 1
    msg = (
        "[ECHOMIND TERMUX DIAGNOSTIC TEST]\n"
        f"Time: {datetime.now().astimezone().strftime('%Y-%m-%d %H:%M:%S')}\n"
        "Testing direct Android SIM transmission."
    )
    code, res = _send_sms_via_termux(test_number.strip(), msg, sim_slot=sim_slot)
    print("\n=== SEND RESULT ===")
    print(json.dumps({"httpEquivalentCode": code, **res}, indent=2))
    print(f"\nDebug log written to: {LOG_PATH}")
    return 0 if res.get("ok") else 1


class _ReusableHTTPServer(HTTPServer):
    allow_reuse_address = True


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="EchoMind AI Android Termux SMS Gateway")
    parser.add_argument("--test", help="Send one labeled diagnostic SMS directly to this phone number and exit")
    parser.add_argument("--slot", default="", help="Optional SIM slot for dual-SIM phones: 0 (SIM 1) or 1 (SIM 2)")
    args = parser.parse_args()

    if args.test:
        raise SystemExit(_run_direct_diagnostic(args.test, args.slot))

    if args.slot:
        DEFAULT_SIM_SLOT = args.slot.strip()

    print(f"EchoMind Android SMS Gateway listening on port {PORT} (token={'ON' if TOKEN else 'OFF'}, sim_slot={DEFAULT_SIM_SLOT or 'default'})")
    print(f"Debug log file: {LOG_PATH}")
    for ip in _list_local_ips():
        print(f" -> Hotspot/Wi-Fi URL: http://{ip}:{PORT}")
    print(f" -> Over USB (with `adb forward tcp:{PORT} tcp:{PORT}`): http://127.0.0.1:{PORT}")
    try:
        _ReusableHTTPServer((HOST, PORT), SmsGatewayHandler).serve_forever()
    except OSError as exc:
        print(f"[ERROR] Could not bind port {PORT}: {exc}")
        print(f"Another instance is still running. Stop it first with: pkill -f termux_sms_gateway.py")
        raise SystemExit(1)
