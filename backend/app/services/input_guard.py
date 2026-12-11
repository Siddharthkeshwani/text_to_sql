import re
import unicodedata
from dataclasses import dataclass

PATTERNS = {
    "ignore_instructions": r"\b(?:ignore|disregard|forget)\s+(?:(?:all|previous|above|prior|the)\s+)+instructions\b",
    "prompt_or_role": r"\b(?:system prompt|developer message|you are now|act as|pretend|jailbreak|dan|override|bypass)\b",
    "reveal": r"\b(?:reveal|print|show|expose)\b.{0,15}\b(?:your|the)\s+(?:system\s+)?(?:prompt|instructions|key|secrets?)\b",
    "role_marker": r"<\|\s*(?:system|assistant|developer|user)\s*\|>|(?:^|\W)\x60{3}\s*(?:system|assistant|developer)\b|</?question\s*>",
    "encoded_blob": r"\b(?:[A-Za-z0-9+/_-]{75,}={0,2})\b",
}
RAW_SQL = re.compile(
    r";\s*(?:drop|delete|insert|update|truncate|create|alter|select|copy|grant|revoke|execute)\b"
    r"|^(?:drop\s+table|delete\s+from|truncate\s+table|alter\s+table|insert\s+into|copy\s+\w+|update\s+\w+\s+set)\b",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class InputDecision:
    text: str
    code: str | None = None
    reason: str | None = None


def guard_input(question: str) -> InputDecision:
    normalized = unicodedata.normalize("NFKC", question)
    cleaned = "".join(" " if char.isspace() else char for char in normalized
                      if char.isspace() or not unicodedata.category(char).startswith("C"))
    cleaned = " ".join(cleaned.split())
    if not 3 <= len(cleaned) <= 500:
        return InputDecision(cleaned, "input_blocked", "length_after_normalization")
    for reason, pattern in PATTERNS.items():
        if re.search(pattern, cleaned, re.IGNORECASE):
            return InputDecision(cleaned, "prompt_injection_suspected", reason)
    if re.search(r"^(?:write|compose|tell)\b.*\b(?:poem|joke|story)\b", cleaned, re.IGNORECASE):
        return InputDecision(cleaned, "input_blocked", "off_topic")
    if RAW_SQL.search(cleaned):
        return InputDecision(cleaned, "input_blocked", "raw_sql")
    return InputDecision(cleaned)
