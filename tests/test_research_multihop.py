from cpu_llm.inference import InferenceRequest
from cpu_llm.research_multihop import explore_inference

def row(i, text):
    return dict(document_id=f"doc-{i}", chunk_text=text)

def test_disconnected_distractors():
    rows = [row(0, "Alpha is bigger than Beta."), row(1, "Beta is bigger than Gamma.")]
    rows += [row(i+2, f"Noise{i} is bigger than Other{i}.") for i in range(500)]
    result = explore_inference(rows, InferenceRequest("Alpha", "bigger_than", "Gamma"))
    assert result["selected_ids"] == ["doc-0", "doc-1"]
    assert result["result"]["verdict"] == "ENTAILED_BY_RULES"

def test_negative_evidence_retained():
    rows = [row(0, "Alpha is bigger than Beta."), row(1, "Beta is bigger than Gamma."),
            row(2, "Alpha is not bigger than Gamma.")]
    result = explore_inference(rows, InferenceRequest("Alpha", "bigger_than", "Gamma"))
    assert result["selected_rows"] == 3
    assert result["result"]["verdict"] == "CONFLICT"

def test_missing_link():
    rows = [row(0, "Alpha is bigger than Beta."), row(1, "Delta is bigger than Gamma.")]
    result = explore_inference(rows, InferenceRequest("Alpha", "bigger_than", "Gamma"))
    assert result["result"]["verdict"] == "INSUFFICIENT_SUPPORT"

def test_proof_replay_and_order():
    from cpu_llm.inference import verify_receipt
    rows = [row(0, "Alpha is bigger than Beta."), row(1, "Beta is bigger than Gamma."),
            row(2, "Delta is bigger than Epsilon.")]
    request = InferenceRequest("Alpha", "bigger_than", "Gamma")
    first = explore_inference(rows, request)
    second = explore_inference(list(reversed(rows)), request)
    assert first == second
    assert verify_receipt(first["result"], rows[:2])

def test_competing_paths():
    rows = [row(0, "Alpha is bigger than Beta."), row(1, "Beta is bigger than Gamma."),
            row(2, "Alpha is bigger than Delta."), row(3, "Delta is bigger than Gamma.")]
    result = explore_inference(rows, InferenceRequest("Alpha", "bigger_than", "Gamma"))
    assert result["selected_rows"] == 4
    assert result["result"]["verdict"] == "ENTAILED_BY_RULES"

def test_scope():
    rows = [row(0, "Alpha is bigger than Beta."), row(1, "Beta is bigger than Gamma.")]
    result = explore_inference(rows, InferenceRequest("Alpha", "bigger_than", "Gamma"), scope=["doc-0"])
    assert result["selected_ids"] == ["doc-0"]
    assert result["result"]["verdict"] == "INSUFFICIENT_SUPPORT"


def test_symbolic_candidates():
    from cpu_llm.research_multihop import explore_symbolic
    rows = [row(0, "Alpha has Beta."), row(1, "Beta has Gamma."),
            row(2, "Delta has Epsilon.")]
    result = explore_symbolic(rows, InferenceRequest("Alpha", "has", "Gamma"))
    assert result["symbolic_candidate_ids"] == ["doc-0", "doc-1"]
    assert result["learned_channels_used"] is False

def test_symbolic_preserves_conflict():
    from cpu_llm.research_multihop import explore_symbolic
    rows = [row(0, "Alpha is bigger than Beta."), row(1, "Beta is bigger than Gamma."),
            row(2, "Alpha is not bigger than Gamma.")]
    result = explore_symbolic(rows, InferenceRequest("Alpha", "bigger_than", "Gamma"))
    assert result["selected_rows"] == 3
    assert result["result"]["verdict"] == "CONFLICT"
