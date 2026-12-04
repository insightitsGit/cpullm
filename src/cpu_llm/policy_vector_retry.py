"""Search for an open policy claim using a bounded dense-vector shift."""
from dataclasses import dataclass

import numpy as np
from vectorprism.tensor_contract import PSMTensorContract


@dataclass(frozen=True)
class PolicyVectorShift:
    target: str
    subtract: str
    claim_id: str


def select_policy_shift(payload):
    if payload["status"] != "partial":
        return None
    gap = next((row for row in payload.get("policy_gaps", [])
                if row.get("kind") == "rule_or_evidence" and isinstance(row.get("query"), str)), None)
    quote = next((span["quote"] for claim in payload.get("reviewed_claims", [])
                  for span in claim.get("evidence", []) if span.get("quote")), None)
    if gap and quote and 0 < len(gap["query"].strip()) <= 500 and gap["query"].isprintable():
        return PolicyVectorShift(gap["query"], quote[:500], gap["claim_id"])
    return None


def shifted_tensor(index, original_tensor, shift):
    """Keep non-dense channels intact and renormalize the adjusted dense slice."""
    dense = PSMTensorContract.DENSE_CORE
    span = slice(dense.start, dense.end)
    tensor = np.asarray(original_tensor, dtype=np.float32).reshape(-1).copy()
    minus = np.asarray(index.encode_query(shift.subtract), dtype=np.float32).reshape(-1)[span]
    plus = np.asarray(index.encode_query(shift.target), dtype=np.float32).reshape(-1)[span]
    values = tensor[span] - minus + plus
    norm = np.linalg.norm(values)
    if not np.isfinite(norm) or norm <= 0:
        return None
    tensor[span] = values / norm
    return tensor


def retrieve_policy_shift(index, question, shift, *, allowed=None, as_of=None):
    """Retrieve candidates directly, independently of request parsing."""
    tensor = shifted_tensor(index, index.encode_query(question), shift)
    if tensor is None:
        return []
    options = {"top_k": 5, "query_tensor": tensor, "as_of": as_of}
    if allowed is None:
        return index.search(shift.target, **options)
    if not allowed:
        return []
    return index.search_allowed(shift.target, set(allowed), **options)
