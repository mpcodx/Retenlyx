"""AI Security, PII redaction, SSRF prevention, and brute-force protection utilities."""

import ipaddress
import re
import time
from collections import defaultdict
from typing import Dict, List
from urllib.parse import urlparse

_PROMPT_INJECTION_PATTERNS = [
    r"ignore\s+(all\s+)?previous\s+instructions",
    r"system\s+prompt",
    r"you\s+are\s+now\s+in\s+developer\s+mode",
    r"bypass\s+(security|approval|auth)",
    r"exfiltrate",
]

_EMAIL_RE = re.compile(r"[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+")
_PHONE_RE = re.compile(r"\b(?:\+?\d{1,3}[-.\s]?)?(?:\(?\d{3}\)?[-.\s]?)\d{3}[-.\s]?\d{4}\b")
_CARD_RE = re.compile(r"\b(?:\d[ -]*?){13,16}\b")

# In-memory sliding-window brute-force tracker (per email/IP)
_FAILED_ATTEMPTS: Dict[str, List[float]] = defaultdict(list)
MAX_FAILED_ATTEMPTS = 5
LOCKOUT_WINDOW_SECONDS = 300


def detect_prompt_injection(text: str) -> bool:
    """Return True if text contains common prompt injection patterns."""
    lower = text.lower()
    return any(re.search(pat, lower) for pat in _PROMPT_INJECTION_PATTERNS)


def redact_pii(text: str) -> str:
    """Mask email addresses, phone numbers, and payment card numbers before AI/logging."""
    masked = _EMAIL_RE.sub("[REDACTED_EMAIL]", text)
    masked = _PHONE_RE.sub("[REDACTED_PHONE]", masked)
    masked = _CARD_RE.sub("[REDACTED_CARD]", masked)
    return masked


def mask_sensitive_value(value: str | None, keep: int = 2) -> str | None:
    """Mask sensitive customer identifiers/emails for UI/export redaction."""
    if not value:
        return value
    if "@" in value:
        local, domain = value.split("@", 1)
        return f"{local[:keep]}***@{domain}"
    if len(value) <= keep * 2:
        return "***"
    return f"{value[:keep]}***{value[-keep:]}"


def validate_external_webhook_url(url: str) -> bool:
    """SSRF prevention: reject loopback, link-local, private IPs, and non-HTTPS/HTTP schemes."""
    try:
        parsed = urlparse(url)
        if parsed.scheme not in ("http", "https") or not parsed.hostname:
            return False
        host = parsed.hostname.lower()
        if host in ("localhost", "127.0.0.1", "0.0.0.0", "::1"):
            return False
        try:
            ip = ipaddress.ip_address(host)
            if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved:
                return False
        except ValueError:
            pass
        return True
    except Exception:
        return False


def record_failed_login(key: str) -> int:
    """Record a failed login attempt and return current count in the sliding window."""
    now = time.time()
    cutoff = now - LOCKOUT_WINDOW_SECONDS
    recent = [t for t in _FAILED_ATTEMPTS[key] if t > cutoff]
    recent.append(now)
    _FAILED_ATTEMPTS[key] = recent
    return len(recent)


def is_login_locked_out(key: str) -> bool:
    """Return True if key exceeded failed login attempts within lockout window."""
    now = time.time()
    cutoff = now - LOCKOUT_WINDOW_SECONDS
    recent = [t for t in _FAILED_ATTEMPTS.get(key, []) if t > cutoff]
    _FAILED_ATTEMPTS[key] = recent
    return len(recent) >= MAX_FAILED_ATTEMPTS


def clear_failed_logins(key: str) -> None:
    """Reset failed login counter on successful authentication."""
    _FAILED_ATTEMPTS.pop(key, None)
