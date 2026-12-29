"""Stage-one SUN compiler port stays inert unless explicit research flags are set."""

import hashlib

from cpu_llm.logical_compiler import relation_compiler_enabled, source_compilation


def test_sun_compiler_is_shadow_only_by_default(monkeypatch):
    monkeypatch.delenv("CPU_LLM_SUN_RELATION_COMPILER", raising=False)
    monkeypatch.delenv("CPU_LLM_LOGICAL_COMPILER", raising=False)
    assert relation_compiler_enabled() is False


def test_sun_source_compilation_is_bounded_and_preserves_exact_source_digest():
    source = "A sentence outside the reviewed source-rule grammar."
    result = source_compilation(source)
    assert result["schema"] == "semantic-logical-compiler-v1.1"
    assert result["source_sha256"] == hashlib.sha256(source.encode()).hexdigest()
    assert result["blocked"] >= 1
    assert result["rules"] == []
    assert result["budget_exhausted"] is False
