from types import SimpleNamespace
from unittest.mock import Mock

import numpy as np
from vectorprism.tensor_contract import PSMTensorContract

from cpu_llm.policy_vector_retry import retrieve_policy_shift, select_policy_shift, shifted_tensor


def test_vector_retry_requires_a_verified_partial_and_an_evidence_gap():
    payload = {"status": "partial", "reviewed_claims": [
        {"evidence": [{"quote": "Reduced VAT at purchase."}]},
    ], "policy_gaps": [{"claim_id": "refund", "kind": "rule_or_evidence", "query": "post-purchase refund"}]}
    shift = select_policy_shift(payload)
    assert (shift.claim_id, shift.target, shift.subtract) == (
        "refund", "post-purchase refund", "Reduced VAT at purchase.",
    )
    payload["policy_gaps"] = [{"claim_id": "refund", "kind": "case_fact"}]
    assert select_policy_shift(payload) is None


def test_vector_shift_changes_only_the_dense_channel():
    dense = PSMTensorContract.DENSE_CORE
    original = np.ones(1024, dtype=np.float32)
    minus = np.zeros_like(original)
    plus = np.zeros_like(original)
    minus[dense.start] = 1
    plus[dense.start + 1] = 1
    index = SimpleNamespace(encode_query=lambda term: {"minus": minus, "plus": plus}[term])
    shift = SimpleNamespace(subtract="minus", target="plus")
    result = shifted_tensor(index, original, shift)
    assert result[dense.start] == 0
    assert result[dense.start + 1] > result[dense.start + 2]
    np.testing.assert_allclose(np.linalg.norm(result[dense.start:dense.end]), 1, atol=1e-6)
    np.testing.assert_array_equal(result[:dense.start], original[:dense.start])
    np.testing.assert_array_equal(result[dense.end:], original[dense.end:])


def test_vector_retrieval_uses_original_scope_and_snapshot_without_question_parser():
    index = Mock()
    index.encode_query.return_value = np.ones(1024, dtype=np.float32)
    index.search_allowed.return_value = [{"document_id": "authorized"}]
    shift = SimpleNamespace(target="refund", subtract="purchase")
    hits = retrieve_policy_shift(index, "Can my mother claim it back?", shift,
                                 allowed={"authorized"}, as_of=123)
    assert hits == [{"document_id": "authorized"}]
    assert index.search_allowed.call_args.args == ("refund", {"authorized"})
    assert index.search_allowed.call_args.kwargs["as_of"] == 123
    index.search.assert_not_called()
