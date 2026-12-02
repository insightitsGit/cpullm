"""Live integration: the orchestrator over a real appliance (PostgreSQL + pgvector + encoder).

Skipped when no database is reachable, like the other live suites.
"""
import os
import uuid

import pytest

psycopg = pytest.importorskip("psycopg")
DSN = os.environ.get("VECTORPRISM_PG_DSN", "postgresql://vectorprism:vectorprism@localhost:5433/vectorprism")


def _database_available():
    try:
        with psycopg.connect(DSN, connect_timeout=2):
            return True
    except Exception:
        return False


pytestmark = pytest.mark.skipif(not _database_available(), reason="PostgreSQL with pgvector is not reachable")

CORPUS = """The Aster is a research vessel. The Aster is painted blue.

The Aster carries twelve scientists and a crew of eight.

Helios is a solar observatory. Helios measures coronal temperature every hour.

Higher coronal temperature increases radio noise. Radio noise limits telescope sensitivity.
"""


@pytest.fixture(scope="module")
def app(tmp_path_factory):
    from cpu_llm.pipeline import Appliance
    os.environ.setdefault("VECTORPRISM_PG_DSN", DSN)
    folder = tmp_path_factory.mktemp("compound")
    (folder / "aster.txt").write_text(CORPUS, encoding="utf-8")
    built = Appliance(namespace="compound_live_" + uuid.uuid4().hex[:8], state_dir=folder / "state")
    built.ingest(folder / "aster.txt")
    try:
        yield built
    finally:
        built.close()


def _strip(result):
    result = dict(result)
    result.pop("orchestration", None)
    return result


@pytest.mark.parametrize("question", ["What is the Aster?", "What does Helios measure?",
                                      "What limits telescope sensitivity?"])
def test_single_task_orchestration_matches_the_legacy_answer(app, question):
    legacy = app.ask(question)
    orchestrated = app.ask(question, orchestration={"mode": "adaptive"})
    assert orchestrated["answer_status"] == legacy["answer_status"]
    assert orchestrated["reply"]["text"] == legacy["reply"]["text"]
    assert [e["document_id"] for e in orchestrated["answer_evidence"]] == [e["document_id"] for e in legacy["answer_evidence"]]
    side = orchestrated["orchestration"]
    assert side["plan"]["tasks"][0]["capability"] == "core.answer"
    assert side["executed"][0]["capability_version"] == "1.16.0"


def test_compound_request_runs_two_engines_and_labels_sections(app):
    result = app.ask("What is the Aster? Also, Math: 17 * 24", orchestration=True)
    capabilities = [t["capability"] for t in result["orchestration"]["plan"]["tasks"]]
    assert capabilities == ["core.answer", "symbolic.math"]
    assert "408" in result["reply"]["text"]
    assert "[Computed" in result["reply"]["text"]


def test_strict_orchestration_uses_only_literal_evidence(app):
    result = app.ask("What is the Aster?", orchestration=True, strict_evidence=True)
    assert {t["capability"] for t in result["orchestration"]["plan"]["tasks"]} == {"core.strict_evidence"}
    assert result["orchestration"]["request"]["strict"] is True


def test_frontier_adapter_returns_labelled_unverified_output(app):
    result = app.ask("Frontier: telescope sensitivity.", orchestration={"mode": "research", "deepen_top": 1,
                                                                         "max_seconds": 120})
    side = result["orchestration"]
    assert side["plan"]["tasks"][0]["capability"] == "discovery.frontier"
    assert side["hypotheses_promoted"] == 0
    assert result["answer_status"] in {"hypotheses", "insufficient_evidence", "partial", "needs_clarification"}


def test_hybrid_cpu_judge_verifies_external_claims_against_the_real_snapshot(app):
    from cpu_llm.compound.policy import DataClass, DisclosurePolicy, Feature, TenantPolicy
    from cpu_llm.compound.providers import ProviderConfig, ProviderKind, ProviderRegistry, ScriptedProvider
    from cpu_llm.compound.services import services_for

    services = services_for(app)
    saved = (services.policies.flags, services.providers, services.policies.get(app.tenant_id))
    try:
        services.policies.flags = services.flags.with_overrides({Feature.EXTERNAL_INTELLIGENCE.value: True})
        services.policies.put(TenantPolicy(tenant_id=app.tenant_id, disclosure=DisclosurePolicy(
            allow_external=True, allowed_providers=frozenset({"scripted"}),
            allowed_data_classes=frozenset({DataClass.PUBLIC, DataClass.INTERNAL}))))
        services.providers = ProviderRegistry()
        config = ProviderConfig(provider_id="scripted", tenant_id=app.tenant_id, kind=ProviderKind.SCRIPTED,
                                model="fixture")
        services.providers.add(config, adapter=ScriptedProvider(config, {"producer": {
            "answer": "a", "claims": [{"text": "The Aster carries twelve scientists and a crew of eight."},
                                      {"text": "The Aster was launched in 1990."}]}}))
        result = app.ask("What is the Aster?", hybrid={"mode": "cpu_judge"})
        verdicts = {v["text"]: v["verdict"] for v in result["hybrid"]["verdicts"]}
        assert verdicts["The Aster carries twelve scientists and a crew of eight."] == "supported"
        assert verdicts["The Aster was launched in 1990."] in ("insufficient_evidence", "partially_supported")
        assert "1990" not in result["reply"]["text"]
        assert result["answer_status"] == "answered"
    finally:
        services.policies.flags, services.providers = saved[0], saved[1]
        services.policies.put(saved[2])


def test_orchestrated_discovery_synthesis_over_the_real_snapshot(app):
    result = app.ask("Synthesize: coronal temperature and telescope sensitivity.", orchestration={"mode": "research"})
    assert result["orchestration"]["plan"]["tasks"][0]["capability"] == "discovery.synthesis"
    synthesis = result["discovery_synthesis"]
    assert synthesis["claim_status"] == "UNVERIFIED_HYPOTHESIS" and synthesis["index_write"] is False
    for hypothesis in synthesis["hypotheses"]:
        assert hypothesis["promotion"] == "blocked"
        assert all(p["evidence"]["document_id"] for p in hypothesis["premises"])
    assert result["orchestration"]["ledger"]["hypotheses_promoted"] == 0
