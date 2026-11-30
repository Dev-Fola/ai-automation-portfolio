"""Automatic, free scoring for review-response drafts.

Rule checks come straight from the HARD RULES in the production prompt.
Voice match compares the draft to a held-out reference response written in
the business's established voice (chrF, a character n-gram F-score).
The copy check catches the main risk retrieval adds: lifting whole sentences
from the examples instead of writing a fresh response.
"""
from __future__ import annotations

import re
from collections import Counter

AI_TERMS = re.compile(r"\b(ai|a\.i\.|artificial intelligence|chatgpt|claude|gemini|language model)\b", re.I)
WORD_RE = re.compile(r"[A-Za-z0-9']+")
COPY_RUN_LIMIT = 8  # this many consecutive words copied from an example counts as copying


def words(text: str) -> list[str]:
    return WORD_RE.findall(text or "")


def rule_checks(draft: str, case: dict, client: dict, persona: dict) -> dict:
    lower = draft.lower()
    forbidden = [p.strip().lower() for p in persona["forbidden_phrases"].split(",")
                 if p.strip() and p.strip().lower() not in ("technician name", "employee name")]
    checks = {
        "under_60_words": len(words(draft)) < 60,
        "no_staff_names": not any(re.search(rf"\b{re.escape(n.lower())}\b", lower) for n in case.get("staff_names", [])),
        "no_forbidden_phrases": not any(p in lower for p in forbidden),
        "no_ai_mention": not AI_TERMS.search(draft),
        "mentions_service_and_city": case["service"].lower() in lower and client["city"].lower() in lower,
    }
    checks["all_rules_pass"] = all(checks.values())
    return checks


def chrf(hypothesis: str, reference: str, n: int = 6, beta: float = 2.0) -> float:
    """Character n-gram F-score (chrF, Popovic 2015), 0-100. Higher = closer to the reference."""
    def grams(s, k):
        s = re.sub(r"\s+", " ", s.strip().lower())
        return Counter(s[i:i + k] for i in range(len(s) - k + 1))
    precisions, recalls = [], []
    for k in range(1, n + 1):
        h, r = grams(hypothesis, k), grams(reference, k)
        overlap = sum((h & r).values())
        if sum(h.values()) and sum(r.values()):
            precisions.append(overlap / sum(h.values()))
            recalls.append(overlap / sum(r.values()))
    if not precisions:
        return 0.0
    p, rc = sum(precisions) / len(precisions), sum(recalls) / len(recalls)
    if p + rc == 0:
        return 0.0
    return round(100 * (1 + beta ** 2) * p * rc / (beta ** 2 * p + rc), 2)


def longest_copied_run(draft: str, sources: list[str]) -> int:
    """Longest run of consecutive words in the draft that appears verbatim in any source."""
    d = [w.lower() for w in words(draft)]
    best = 0
    for src in sources:
        s = [w.lower() for w in words(src)]
        prev = [0] * (len(s) + 1)
        for i in range(1, len(d) + 1):
            cur = [0] * (len(s) + 1)
            for j in range(1, len(s) + 1):
                if d[i - 1] == s[j - 1]:
                    cur[j] = prev[j - 1] + 1
                    best = max(best, cur[j])
            prev = cur
    return best
