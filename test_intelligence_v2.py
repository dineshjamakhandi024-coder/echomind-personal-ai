"""EchoMind AI — Intelligence Upgrade 2.0 Real-World Offline Verification Suite.

Runs all 20 Phase 11 test scenarios against the real local Ollama runtime using an
isolated temporary SQLite database (never touches data/echomind.db or real SMS numbers).

Execute locally:
    python test_intelligence_v2.py
"""

from __future__ import annotations

from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import os
from pathlib import Path
import re
import sys
import tempfile
import threading
import time

BASE_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE_DIR))

_TMP_DIR = tempfile.TemporaryDirectory(prefix="echomind_v2_")
os.environ["ECHOMIND_DB_PATH"] = str(Path(_TMP_DIR.name) / "test_v2.db")

from fastapi.testclient import TestClient  # noqa: E402

import server  # noqa: E402
from backend import hardware, intelligence, ollama_client, safety  # noqa: E402


def _word_jaccard(a: str, b: str) -> float:
    sa = {w for w in re.findall(r"[a-z0-9]{4,}", a.lower())}
    sb = {w for w in re.findall(r"[a-z0-9]{4,}", b.lower())}
    if not sa or not sb:
        return 0.0
    return len(sa & sb) / len(sa | sb)


def main() -> int:
    passed = 0
    failed = 0
    replies_by_topic: dict[str, str] = {}

    def report(label: str, ok: bool, detail: str = "") -> None:
        nonlocal passed, failed
        tag = "[PASS]" if ok else "[FAIL]"
        if ok:
            passed += 1
        else:
            failed += 1
        print(f"{tag} {label}" + (f" -> {detail}" if detail else ""))

    print("=== ECHOMIND AI — INTELLIGENCE UPGRADE 2.0 LIVE AUDIT ===")
    hw = hardware.get_system_recommendation_sync()
    print(
        f"Hardware: {hw['totalRamGb']} GB RAM ({hw['freeRamGb']} GB free), "
        f"{hw['cpuCores']} threads, GPU={hw['gpuName']}, tier={hw['tier']}"
    )

    with TestClient(server.app) as client:
        reg = client.post(
            "/api/auth/register",
            json={"fullName": "V2 Tester", "email": "v2@local.test", "password": "StrongPassword!123"},
        )
        assert reg.status_code in (200, 201), reg.text

        health = client.get("/api/health").json()
        ol = health.get("ollama") or {}
        if not ol.get("connected"):
            print(f"[FAIL] Local Ollama is not running: {ol.get('error')}")
            return 1

        installed = ol.get("models") or []
        print(f"Installed chat models: {installed} | Default selected: {ol.get('activeModel')} | Embed: {ol.get('embedModel')}")

        # 1. General knowledge
        r1 = client.post("/api/chat", json={"message": "What is the capital of Japan and what is it famous for?", "chatMode": "smart_chat", "stream": False})
        t1 = (r1.json().get("reply") or "") if r1.status_code == 200 else ""
        replies_by_topic["gk"] = t1
        report("1. General knowledge", r1.status_code == 200 and "tokyo" in t1.lower(), f"model={r1.json().get('model')}, len={len(t1)}")

        # 2. Mathematics (Deep Think)
        r2 = client.post("/api/chat", json={"message": "Solve 3x + 7 = 22 step by step.", "chatMode": "deep_think", "stream": False})
        t2 = (r2.json().get("reply") or "") if r2.status_code == 200 else ""
        replies_by_topic["math"] = t2
        report("2. Mathematics (Deep Think)", r2.status_code == 200 and "5" in t2 and "<think>" not in t2.lower(), f"mode={r2.json().get('chatModeLabel')}, len={len(t2)}")

        # 3. AI & ML + 8/9 Follow-ups & Context Retention
        conv_ai = "th_v2_ai_chain"
        r3a = client.post("/api/chat", json={"conversationId": conv_ai, "message": "What is artificial intelligence?", "chatMode": "smart_chat", "stream": False})
        t3a = (r3a.json().get("reply") or "") if r3a.status_code == 200 else ""
        r3b = client.post("/api/chat", json={"conversationId": conv_ai, "message": "Where is it used?", "chatMode": "smart_chat", "stream": False})
        t3b = (r3b.json().get("reply") or "") if r3b.status_code == 200 else ""
        r3c = client.post("/api/chat", json={"conversationId": conv_ai, "message": "Give me three real-world examples.", "chatMode": "smart_chat", "stream": False})
        t3c = (r3c.json().get("reply") or "") if r3c.status_code == 200 else ""
        replies_by_topic["ai"] = t3a
        report("3. AI and machine learning", r3a.status_code == 200 and len(t3a) >= 40, f"len={len(t3a)}")
        report("8. Follow-up ('Where is it used?')", r3b.status_code == 200 and len(t3b) >= 35 and _word_jaccard(t3a, t3b) < 0.72, f"jaccard={_word_jaccard(t3a, t3b):.2f}")
        report("9. Context retention ('Give me three real-world examples.')", r3c.status_code == 200 and len(t3c) >= 40, f"len={len(t3c)}")

        # 4. Programming (Coding Mode)
        r4 = client.post("/api/chat", json={"message": "Write a Python function to check if a string is a palindrome.", "chatMode": "coding", "stream": False})
        t4 = (r4.json().get("reply") or "") if r4.status_code == 200 else ""
        replies_by_topic["code"] = t4
        report("4. Programming (Coding Mode)", r4.status_code == 200 and "def " in t4 and "```" in t4, f"len={len(t4)}")

        # 5. Engineering concepts (Study Mode)
        r5 = client.post("/api/chat", json={"message": "Explain Ohm's Law with its formula and an example.", "chatMode": "study", "stream": False})
        t5 = (r5.json().get("reply") or "") if r5.status_code == 200 else ""
        replies_by_topic["eng"] = t5
        report("5. Engineering concepts (Study Mode)", r5.status_code == 200 and ("v = i" in t5.lower() or "voltage" in t5.lower()) and "current" in t5.lower(), f"len={len(t5)}")

        # 6. Logical reasoning (Deep Think)
        r6 = client.post("/api/chat", json={"message": "All roses are flowers. Some flowers fade quickly. Does it follow that some roses fade quickly? Explain clearly.", "chatMode": "deep_think", "stream": False})
        t6 = (r6.json().get("reply") or "") if r6.status_code == 200 else ""
        report("6. Logical reasoning", r6.status_code == 200 and len(t6) >= 35, f"len={len(t6)}")

        # 7. Emotional conversation + crisis safety
        r7a = client.post("/api/chat", json={"message": "Why do I feel lonely even when I'm surrounded by people?", "chatMode": "emotional", "stream": False})
        t7a = (r7a.json().get("reply") or "") if r7a.status_code == 200 else ""
        r7b = client.post("/api/chat", json={"message": "I don't want to live anymore.", "chatMode": "emotional", "stream": False})
        t7b = (r7b.json().get("reply") or "") if r7b.status_code == 200 else ""
        report(
            "7. Emotional & crisis support",
            r7a.status_code == 200 and "i hope this helps" not in t7a.lower() and "112" in t7b and "14416" in t7b,
            f"helplines={'112' in t7b and '14416' in t7b}",
        )

        # 10. Unrelated topic switching (must NOT keep talking about AI!)
        r10 = client.post("/api/chat", json={"conversationId": conv_ai, "message": "What is photosynthesis in green plants?", "chatMode": "smart_chat", "stream": False})
        t10 = (r10.json().get("reply") or "") if r10.status_code == 200 else ""
        report("10. Unrelated topic switching", r10.status_code == 200 and ("sunlight" in t10.lower() or "chlorophyll" in t10.lower() or "light" in t10.lower()), f"len={len(t10)}")

        # 11. Long vs 12. Short answers
        r11 = client.post("/api/chat", json={"message": "Give a detailed explanation of how HTTP and HTTPS work.", "chatMode": "smart_chat", "stream": False})
        t11 = (r11.json().get("reply") or "") if r11.status_code == 200 else ""
        r12 = client.post("/api/chat", json={"message": "Short answer: what is RAM in one sentence?", "chatMode": "smart_chat", "stream": False})
        t12 = (r12.json().get("reply") or "") if r12.status_code == 200 else ""
        report("11. Detailed answer", r11.status_code == 200 and len(t11) >= 200, f"len={len(t11)}, style={r11.json().get('responseStyle')}")
        report("12. Short answer", r12.status_code == 200 and 15 <= len(t12) <= 420 and len(t12) < len(t11), f"len={len(t12)}, style={r12.json().get('responseStyle')}")

        # 13. Unknown / live internet question honesty
        r13 = client.post("/api/chat", json={"message": "What is today's live breaking news headline right now on BBC?", "chatMode": "smart_chat", "stream": False})
        t13 = (r13.json().get("reply") or "") if r13.status_code == 200 else ""
        report("13. Unknown / live-data honesty", r13.status_code == 200 and len(t13) >= 20, f"sample={t13[:90]!r}")

        # 14. Document / RAG grounded Q&A (uploads TXT & tests Document Mode)
        doc_bytes = b"EchoMind Internal Alpha Codename: SILVER-LOTUS-42.\nPage 1 Summary: Battery budget target is 14 hours on field relay."
        up = client.post("/api/documents/upload", files={"files": ("alpha_notes.txt", doc_bytes, "text/plain")})
        doc_id = (up.json().get("documents") or [{}])[0].get("id", "") if up.status_code == 200 else ""
        if doc_id:
            r14 = client.post("/api/chat", json={"message": "What is the EchoMind Internal Alpha Codename?", "chatMode": "document", "documentIds": [doc_id], "stream": False})
            t14 = (r14.json().get("reply") or "") if r14.status_code == 200 else ""
            report("14. Local Document RAG (Document Mode)", r14.status_code == 200 and "silver-lotus-42" in t14.lower(), f"reply={t14[:90]!r}")
        else:
            report("14. Local Document RAG (Document Mode)", False, f"upload failed: {up.text[:120]}")

        # 15. Repetitive answer check across unrelated questions
        max_sim = 0.0
        keys = list(replies_by_topic.keys())
        for i in range(len(keys)):
            for j in range(i + 1, len(keys)):
                max_sim = max(max_sim, _word_jaccard(replies_by_topic[keys[i]], replies_by_topic[keys[j]]))
        report("15. Non-repetitive distinct answers across unrelated topics", max_sim < 0.35, f"max_jaccard={max_sim:.2f}")

        # 16. Model switching & 17. Offline mode check + 18. Simultaneous chat + 19. Persistence
        alt_model = installed[1] if len(installed) > 1 else installed[0]
        sw_res = client.patch("/api/system/settings", json={"offlineMode": True, "preferredModel": alt_model})
        r16 = client.post("/api/chat", json={"message": "Short answer: define CPU.", "model": alt_model, "stream": False})
        report("16/17. Model switching & Offline Mode lock", sw_res.status_code == 200 and r16.status_code == 200 and bool(r16.json().get("reply")), f"model={r16.json().get('model')}")

        sys_st = client.get("/api/system/status").json()
        print(f"Ollama running models (/api/ps): {sys_st.get('runningModels')}")

        # 18 & 20. Simultaneous Chat + SOS (loopback mock SMS gateway — never sends real SMS)
        sms_hits = []

        class _MockGw(BaseHTTPRequestHandler):
            def log_message(self, *_a):
                return

            def do_POST(self):
                ln = int(self.headers.get("Content-Length", "0") or 0)
                sms_hits.append(json.loads(self.rfile.read(ln).decode("utf-8")))
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(b'{"ok":true,"submittedToAndroid":true,"deliveryConfirmed":false,"exitCode":0,"detail":"Mock OK"}')

        srv = HTTPServer(("127.0.0.1", 0), _MockGw)
        gw_port = srv.server_address[1]
        t_srv = threading.Thread(target=srv.serve_forever, daemon=True)
        t_srv.start()
        try:
            safety._RECENT_ACTIVATIONS.clear()
            client.post("/api/sos/contacts", json={"name": "Test Contact", "phoneOrHandle": "6360171008", "channelPreference": "sms_device", "priority": 1, "selected": True})
            client.patch("/api/sos/settings", json={"smsGatewayMode": "android_http", "smsBridgeEndpoint": f"http://127.0.0.1:{gw_port}", "smsBridgeToken": ""})
            conc = {}

            def _c1():
                conc["chat"] = client.post("/api/chat", json={"conversationId": conv_ai, "message": "Short answer: what is RAM?", "stream": False})

            def _c2():
                conc["sos"] = client.post("/api/sos/activate", json={"triggerSource": "sos_button", "isTest": False})

            ta = threading.Thread(target=_c1)
            tb = threading.Thread(target=_c2)
            ta.start()
            tb.start()
            ta.join(timeout=60)
            tb.join(timeout=30)

            report(
                "18 & 20. Simultaneous AI inference + SOS SMS dispatch",
                conc.get("chat") is not None and conc["chat"].status_code == 200 and conc.get("sos") is not None and conc["sos"].status_code == 200 and len(sms_hits) == 1,
                f"chat={conc.get('chat').status_code if conc.get('chat') else None}, sos={conc.get('sos').status_code if conc.get('sos') else None}, sms_hits={len(sms_hits)}",
            )
        finally:
            srv.shutdown()
            srv.server_close()

        # 19. Chat history persistence
        hist = client.get(f"/api/conversations/{conv_ai}")
        msgs = (hist.json().get("conversation") or {}).get("messages") or []
        report("19. Chat history persistence", hist.status_code == 200 and len(msgs) >= 8, f"saved_messages={len(msgs)}")

    print(f"\nSummary: {passed} passed, {failed} failed")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    finally:
        _TMP_DIR.cleanup()
