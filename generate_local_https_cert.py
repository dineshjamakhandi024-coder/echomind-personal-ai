"""Generate a local self-signed HTTPS certificate for mobile LAN mic/GPS & PWA access.

Android Chrome & iOS Safari require HTTPS on non-localhost LAN URLs (e.g., https://192.168.1.5:8000)
to allow microphone capture, geolocation, and Service Worker / PWA installation.

Prefers `mkcert` if installed (trusted automatically on devices where its CA is installed),
otherwise falls back to `cryptography` (already standard in many Python setups) or prints
exact `openssl` / `mkcert` commands.
"""

from __future__ import annotations

import datetime
import ipaddress
from pathlib import Path
import shutil
import socket
import subprocess
import sys

BASE_DIR = Path(__file__).resolve().parent
CERTS_DIR = BASE_DIR / "data" / "certs"
CERT_FILE = CERTS_DIR / "echomind-local.pem"
KEY_FILE = CERTS_DIR / "echomind-local-key.pem"


def _detect_lan_ips() -> list[str]:
    ips = {"127.0.0.1"}
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            addr = info[4][0]
            if addr and not addr.startswith("169.254."):
                ips.add(addr)
    except OSError:
        pass
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("192.0.2.1", 80))
            addr = s.getsockname()[0]
            if addr:
                ips.add(addr)
    except OSError:
        pass
    return sorted(ips)


def _generate_with_mkcert(lan_ips: list[str]) -> bool:
    mkcert = shutil.which("mkcert")
    if not mkcert:
        return False
    CERTS_DIR.mkdir(parents=True, exist_ok=True)
    cmd = [mkcert, "-cert-file", str(CERT_FILE), "-key-file", str(KEY_FILE), "localhost", *lan_ips]
    res = subprocess.run(cmd, check=False)
    return res.returncode == 0 and CERT_FILE.is_file() and KEY_FILE.is_file()


def _generate_with_cryptography(lan_ips: list[str]) -> bool:
    try:
        from cryptography import x509  # type: ignore
        from cryptography.hazmat.primitives import hashes, serialization  # type: ignore
        from cryptography.hazmat.primitives.asymmetric import rsa  # type: ignore
        from cryptography.x509.oid import NameOID  # type: ignore
    except ImportError:
        return False

    CERTS_DIR.mkdir(parents=True, exist_ok=True)
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    subject = issuer = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "EchoMind AI Local")])
    san_items: list[x509.GeneralName] = [x509.DNSName("localhost")]
    for ip_str in lan_ips:
        try:
            san_items.append(x509.IPAddress(ipaddress.ip_address(ip_str)))
        except ValueError:
            pass

    now = datetime.datetime.now(datetime.timezone.utc)
    cert = (
        x509.CertificateBuilder()
        .subject_name(subject)
        .issuer_name(issuer)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - datetime.timedelta(minutes=5))
        .not_valid_after(now + datetime.timedelta(days=365))
        .add_extension(x509.SubjectAlternativeName(san_items), critical=False)
        .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
        .sign(key, hashes.SHA256())
    )
    CERT_FILE.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    KEY_FILE.write_bytes(
        key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.TraditionalOpenSSL,
            encryption_algorithm=serialization.NoEncryption(),
        )
    )
    return True


def main() -> int:
    lan_ips = _detect_lan_ips()
    print(f"Detected local addresses: {', '.join(lan_ips)}")
    if _generate_with_mkcert(lan_ips):
        print(f"[OK] Trusted mkcert certificate created:\n  Cert: {CERT_FILE}\n  Key:  {KEY_FILE}")
        return 0
    if _generate_with_cryptography(lan_ips):
        print(f"[OK] Self-signed local HTTPS certificate created:\n  Cert: {CERT_FILE}\n  Key:  {KEY_FILE}")
        print(
            "\nNote: On Android/iOS, accept the local certificate warning once (or install mkcert's CA "
            "for a green padlock & full PWA install prompt without warnings)."
        )
        return 0
    print(
        "[ERROR] Neither `mkcert` nor Python `cryptography` is installed.\n"
        "Install one option while online:\n"
        "  Option A (recommended): choco install mkcert  &&  mkcert -install\n"
        "  Option B: pip install cryptography\n"
        "Then re-run: python generate_local_https_cert.py"
    )
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
