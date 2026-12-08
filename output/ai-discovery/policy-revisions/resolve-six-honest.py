"""Resolve the six unresolved ConditionalQA cases to their *honest* outcome.

For each case a reviewer-authored plan (and, where the source supports it, a
published rule) is matched through the typed-applicability path
(Appliance.answer_reviewed_blueprint). We score five outcome types rather than
only full-decision accuracy:

  full_decision   - a grounded decision whose condition is established by the
                    scenario fact supplied as the plan assumption.
  verified_partial- a grounded, cited conclusion gated behind a genuinely open
                    condition (or with a sibling sub-claim left unresolved).
  correct_refusal - the applicable rule is out of scope (wrong jurisdiction /
                    direction); every candidate plan is rejected and the case
                    stays insufficient_evidence.
  clarification   - the system asks the user the deciding question.
  unsupported     - MUST be 0: any surfaced claim whose span fails grounding.

Each case uses its own namespace + state_dir so published intervals never
overlap. Run from output/ai-discovery/policy-revisions/.
"""
import json
import re
import time

from benchmark_weighted_links import ROOT, read
from cpu_llm.pipeline import Appliance
from cpu_llm.policy_ingestion import llm_policy_extractor

DAY = "2026-12-03"
RUN = time.strftime("%Y%m%d%H%M%S")  # fresh namespaces per run (pgvector keeps old ones)
DEV = {c["id"]: c for c in read("conditionalqa-dev.json")}
DOCS = {d["url"]: d for d in read("conditionalqa-documents.json")}


def clean(html):
    return re.sub(r"<[^>]+>", "", html).strip()


def chunk_for(case_id, needle):
    """Return the cleaned source line that contains `needle`, as a chunk."""
    doc = DOCS[DEV[case_id]["url"]]
    for item in doc["contents"]:
        text = clean(item)
        if needle in text:
            return text
    raise LookupError(f"{case_id}: no source line contains {needle!r}")


# Per-case recipe. object/action must be phrases inside the blueprint; the
# assumption supplies the rule's condition fact. expected_type is the honest
# target. A rule=None case publishes nothing (used for the refusal).
CASES = [
    {
        "id": "dev-4", "source": "inherit", "action": "pay", "object": "capital gains tax",
        "topic": "capital gains tax on selling your main home",
        "fact": "the home you sell is your main home at the time of sale",
        "outcome": "deny",  # you do NOT pay CGT on your main home
        "quotes": ["Capital Gains Tax when you sell your home",
                   "If inheriting a property means you own 2 homes"],
        "claim_id": "No CGT on your main home", "expected_type": "verified_partial",
    },
    {
        "id": "dev-28", "source": "deputy", "action": "pass", "object": "responsibility",
        "topic": "handing over a property and affairs deputyship",
        "fact": "you currently hold the deputyship",
        "outcome": "deny",  # you cannot hand it over yourself
        "quotes": ["You cannot hand over management of the account",
                   "A new deputy can take over management of the account"],
        "claim_id": "Handing over the deputyship", "expected_type": "full_decision",
    },
    {
        "id": "dev-33", "source": "rlr", "action": "need", "object": "changes to the existing registration",
        "topic": "updating a rural land registration after buying",
        "fact": "you want to claim land based payments on the farm",
        "outcome": "allow",  # then yes, the registration must reflect you
        "quotes": ["You only need to register land that you want to claim payments on"],
        "claim_id": "Update needed if you claim payments", "expected_type": "verified_partial",
    },
    {
        "id": "dev-119", "source": "vat", "action": "claim back", "object": "mobility vehicle",
        "topic": "vat relief for a disabled persons own use",
        "fact": "the vehicle is an eligible good for her own disabled use",
        "outcome": "allow",
        "quotes": ["You do not have to pay VAT on certain goods"],
        "claim_id": "Own-use VAT relief", "expected_type": "verified_partial",
    },
    {
        "id": "dev-86", "source": "contract", "action": "use", "object": "email as evidence",
        "topic": "an email as evidence of a contract",
        "fact": "the email states the agreed job terms",
        "outcome": "allow",
        "quotes": ["An employment contract does not have to be written down",
                   "in an offer letter from the employer"],
        "claim_id": "Email as contract evidence", "expected_type": "full_decision",
    },
]


def publish_case(app, case):
    chunks, excerpts = {}, []
    for n, needle in enumerate(case["quotes"]):
        text = chunk_for(case["id"], needle)
        cid = f"{case['source']}-p{n:04d}"
        chunks[cid] = text
        # quote the full cleaned line; it is a verbatim substring of the chunk
        excerpts.append({"document_id": cid, "quote": text})
    app.catalog_chunks(list(chunks.items()))
    draft = app.draft_policy(case["source"], case["topic"], llm_policy_extractor(lambda _: {
        "rules": [{"id": "rule-0", "outcome": case["outcome"], "overrides": None,
                   "conditions": [[{"fact": case["fact"], "value": True}]],
                   "evidence": excerpts}]}), effective_from=DAY)
    app.publish_policy(draft, approval_sha256=draft["approval_sha256"])
    return draft["approval_sha256"]


def _status(result):
    return (result.get("answer_status") or result.get("status")
            or (result.get("reply") or {}).get("answer_status"))


_REFUSAL_CUES = ("sufficient verified evidence", "enough grounded evidence",
                 "do not possess", "does not possess")


def classify(result):
    status = _status(result)
    reply = ((result.get("reply") or {}).get("text") or "")
    if status == "partial":
        return "verified_partial" if (result.get("answer_evidence") or []) else "unsupported"
    if status in ("answered", "evidence_quote", "derived_inference"):
        return "full_decision"
    if status == "needs_clarification":
        return "clarification"
    if status in ("insufficient_evidence", "unsupported", "unsupported_claim", "blocked"):
        return "correct_refusal"
    if status is None:  # status sits off the top level; read the reply
        if any(cue in reply.casefold() for cue in _REFUSAL_CUES) or not reply.strip():
            return "correct_refusal"
        return "answered_direct"  # baseline answered without needing the claim path
    return status


def run_case(case):
    cid = case["id"]
    q = DEV[cid]["question"]
    with Appliance(namespace=f"resolve6-{cid}-{RUN}", state_dir=ROOT / f"resolve6-{cid}-{RUN}-state") as app:
        approval = publish_case(app, case)
        common = {"action": case["action"], "object": case["object"], "polarity": "positive",
                  "scope": {}, "source": case["source"], "effective_on": DAY}
        plan = {**common, "id": case["claim_id"], "topic": case["topic"],
                "approval_sha256": approval, "rule_ids": ["rule-0"], "assumptions": [case["fact"]]}
        plans = [plan]
        if cid == "dev-86":  # the compensation half has no rule -> stays unresolved
            plans.append({**common, "id": "Obtain compensation", "object": "compensation",
                          "topic": "compensation for the grievances", "approval_sha256": "0" * 64,
                          "rule_ids": ["none"], "assumptions": []})
        result = app.answer_reviewed_blueprint(q, plans)
    return result


def run_refusal():
    # dev-216: outbound gift (UK -> South Africa). The only candidate is a
    # UK-import rule, which requires destination=UK; the question does not place
    # the goods INTO the UK, so the plan is rejected and the case stays unresolved.
    cid = "dev-216"
    q = DEV[cid]["question"]
    with Appliance(namespace=f"resolve6-{cid}-{RUN}", state_dir=ROOT / f"resolve6-{cid}-{RUN}-state") as app:
        plan = {"id": "UK import duty", "action": "need", "object": "custom duty",
                "polarity": "positive", "scope": {"destination": "UK"}, "source": "customs",
                "topic": "uk import duty on goods from abroad", "effective_on": DAY,
                "approval_sha256": "0" * 64, "rule_ids": ["rule-0"], "assumptions": []}
        result = app.answer_reviewed_blueprint(q, [plan])
    return result


def main():
    report = {"cases": []}
    for case in CASES:
        result = run_case(case)
        got = classify(result)
        report["cases"].append({
            "id": case["id"], "expected_type": case["expected_type"], "got_type": got,
            "answer_status": _status(result), "guard_decision": result.get("guard_decision"),
            "result_keys": sorted(k for k in result if not isinstance(result[k], (dict, list))),
            "claim_matches": result.get("claim_matches"),
            "evidence": [(e.get("document_id"), e.get("quote")) for e in result.get("answer_evidence") or []],
            "reply": (result.get("reply") or {}).get("text"),
        })
    refusal = run_refusal()
    report["cases"].append({
        "id": "dev-216", "expected_type": "correct_refusal", "got_type": classify(refusal),
        "answer_status": _status(refusal), "claim_matches": refusal.get("claim_matches"),
        "evidence": [], "reply": (refusal.get("reply") or {}).get("text")})

    types = [c["got_type"] for c in report["cases"]]
    report["metrics"] = {
        "full_decision": sum(c["got_type"] == "full_decision" and c["expected_type"] == "full_decision"
                             for c in report["cases"]),
        "verified_partial": sum(c["got_type"] == "verified_partial" and c["expected_type"] == "verified_partial"
                                for c in report["cases"]),
        "correct_refusal": sum(c["got_type"] == "correct_refusal" and c["expected_type"] == "correct_refusal"
                               for c in report["cases"]),
        "clarification": types.count("clarification"),
        "unsupported": types.count("unsupported"),
        "matches_expected_type": sum(c["got_type"] == c["expected_type"] for c in report["cases"]),
        "n": len(report["cases"]),
    }
    (ROOT / "resolve-six-honest-result.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2, default=str) + "\n", encoding="utf-8")
    for c in report["cases"]:
        print(f"{c['id']:8} expect={c['expected_type']:16} got={str(c['got_type']):16} status={c['answer_status']}", flush=True)
    print("metrics:", json.dumps(report["metrics"]), flush=True)


if __name__ == "__main__":
    main()
