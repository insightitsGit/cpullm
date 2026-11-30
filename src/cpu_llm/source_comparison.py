"""Exact attribution for narrowly phrased source-backed quantitative comparisons."""
from hashlib import sha256
import re

_NAME = r"[a-z0-9][a-z0-9_-]{0,63}"
_METRIC = r"[a-z][a-z0-9-]*(?: [a-z0-9][a-z0-9-]*){0,9}"
_DIRECTION = r"reduce|decrease|lower|increase|raise|improve"
_PROMPT = re.compile(
    rf"How much did (?P<subject>{_NAME}) (?P<verb>{_DIRECTION}) "
    rf"(?:the )?(?P<metric>{_METRIC}) (?:compared (?:with|to)|versus|vs\.?) "
    rf"(?:the )?(?P<baseline>{_NAME})\?", re.I
)
_PERCENT = r"\d+(?:\.\d+)?\s*%"
_AMOUNT = rf"(?:(?:up to|at least|about|approximately)\s+)?{_PERCENT}(?:\s*[-–—]\s*{_PERCENT})?"
_POLARITY = {
    "reduce": "down", "decrease": "down", "lower": "down",
    "increase": "up", "raise": "up", "improve": "improve",
}


def comparison_request(message):
    """Recognize an unqualified named-baseline comparison question."""
    match = _PROMPT.fullmatch(" ".join(message.strip().split()))
    return match.groupdict() if match else None


def select_comparison(request, rows):
    """Return exact attributed evidence, or withhold on inconsistent values."""
    subject = re.escape(request["subject"])
    baseline = re.escape(request["baseline"])
    metric = re.escape(request["metric"])
    verbs = "|".join(verb + "s?" for verb, direction in _POLARITY.items()
                     if direction == _POLARITY[request["verb"].lower()])
    reference = rf"compared (?:with|to) (?:an? |the )?(?:paired )?{baseline}(?: baseline)?"
    claim = rf"{subject} (?:{verbs}) (?:the )?{metric} by (?P<amount>{_AMOUNT})(?![\w%–—-])"
    lead = re.compile(
        rf"^(?:{reference}, {claim}(?=\s|[.,;]|$)|{claim.replace('?P<amount>', '?P<other>')} {reference}(?=\s|[.,;]|$))",
        re.I,
    )
    matches = {}
    for row in rows:
        chunk = row["chunk_text"]
        for sentence in re.finditer(r"(?<!\S)\S.*?(?:[.!?](?=\s|$)|$)", chunk, re.S):
            normalized = " ".join(sentence.group().split())
            match = lead.match(normalized)
            if match is None:
                continue
            amount = match["amount"] or match["other"]
            key = re.sub(r"\s+", "", amount.lower()).replace("–", "-").replace("—", "-")
            matches.setdefault(key, {
                "document_id": row["document_id"], "span": sentence.group(),
                "start": sentence.start(), "end": sentence.end(),
                "chunk_sha256": sha256(chunk.encode("utf-8")).hexdigest(),
            })
    if len(matches) != 1:
        return None
    return next(iter(matches.values()))
