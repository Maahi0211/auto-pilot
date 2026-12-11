"""Find and remove secrets. Pattern based, so unknown formats get through."""

import re
from typing import Any

MASK = "[redacted]"

# Formats distinctive enough that a match is treated as a real secret.
SECRET_PATTERNS: dict[str, re.Pattern[str]] = {
    "private key": re.compile(
        r"-----BEGIN [A-Z ]*PRIVATE KEY-----(?:[\s\S]*?-----END [A-Z ]*PRIVATE KEY-----)?"
    ),
    "GitHub token": re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{36,}|github_pat_[A-Za-z0-9_]{22,})"),
    "Anthropic key": re.compile(r"\bsk-ant-[A-Za-z0-9_-]{20,}"),
    "OpenAI key": re.compile(r"\bsk-(?:proj-)?[A-Za-z0-9_-]{32,}"),
    "Atlassian token": re.compile(r"\bATATT[A-Za-z0-9_=-]{20,}"),
    "AWS access key": re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b"),
    "Slack token": re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}"),
    "JWT": re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}"),
}

# Broader guesses: good enough to hide from logs, too noisy to reject a change over.
_ASSIGNMENT = re.compile(
    r"(?i)([A-Za-z0-9_]*(?:password|passwd|secret|token|api_?key)[A-Za-z0-9_]*[\"']?\s*[=:]\s*)"
    r"([\"']?)[^\s\"',}]{6,}\2"
)
_URL_PASSWORD = re.compile(r"(\b[a-z][a-z0-9+.-]*://[^/\s:@]+:)[^/\s@]+@")


def find_secrets(text: str) -> list[str]:
    """Names of the distinctive secret formats found in `text`."""
    return [name for name, pattern in SECRET_PATTERNS.items() if pattern.search(text)]


def redact(text: str) -> str:
    for pattern in SECRET_PATTERNS.values():
        text = pattern.sub(MASK, text)
    text = _URL_PASSWORD.sub(rf"\g<1>{MASK}@", text)
    return _ASSIGNMENT.sub(rf"\g<1>{MASK}", text)


def redact_value(value: Any) -> Any:
    """Redact every string inside a JSON-like value."""
    if isinstance(value, str):
        return redact(value)
    if isinstance(value, dict):
        return {key: redact_value(item) for key, item in value.items()}
    if isinstance(value, list | tuple):
        return [redact_value(item) for item in value]
    return value
