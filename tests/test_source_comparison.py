import hashlib

import pytest

from cpu_llm.source_comparison import comparison_request, select_comparison

QUESTION = "How much did Flux reduce retained cache blocks compared with Old-Pager?"
QUOTE = (
    "Compared with a paired Old-Pager baseline, Flux reduces retained cache blocks "
    "by 27.2%–72.3% under the reported workloads."
)


def row(text, document_id="source-p0001"):
    return {"document_id": document_id, "chunk_text": text}


def test_literal_comparison_preserves_offsets_and_conditions():
    chunk = "The methods differ. " + QUOTE + " Throughput also improved."
    evidence = select_comparison(comparison_request(QUESTION), [row(chunk)])
    assert evidence["span"] == QUOTE == chunk[evidence["start"]:evidence["end"]]
    assert evidence["chunk_sha256"] == hashlib.sha256(chunk.encode()).hexdigest()


@pytest.mark.parametrize("text", [
    QUOTE.replace("Old-Pager", "Other-Pager"),
    QUOTE.replace("retained cache blocks", "energy per request"),
    QUOTE.replace("reduces", "increases"),
    QUOTE.replace("reduces", "does not reduce"),
    "Flux reduces retained cache blocks. Compared with Old-Pager, energy falls by 27.2%.",
])
def test_comparison_rejects_mismatched_fields(text):
    assert select_comparison(comparison_request(QUESTION), [row(text)]) is None


def test_distinct_quantities_are_not_silently_selected():
    other = QUOTE.replace("27.2%–72.3%", "12%")
    assert select_comparison(comparison_request(QUESTION), [row(QUOTE), row(other, "other-p0001")]) is None


def test_baseline_can_follow_the_measurement():
    quote = "Flux reduces retained cache blocks by up to 15% compared to Old-Pager."
    evidence = select_comparison(comparison_request(QUESTION), [row(quote)])
    assert evidence["span"] == quote


def test_qualified_question_stays_on_ordinary_route():
    assert comparison_request(QUESTION.replace("?", " on an H100?")) is None
