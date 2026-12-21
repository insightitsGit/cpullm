"""Non-authoritative, label-free review queue and draft adapter.

Never imported by the appliance, production policy pipeline or historical gate.
Only pinned scenario/source data and separately authored candidates may enter.
"""
import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent
FACT = re.compile(r"fact\.([a-z][a-z0-9_]*)\b")


def digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode()).hexdigest()


def prepare(fixture, ids, original_ids, questions, docs, blobs, clean):
    if (fixture.get("status") != "draft_not_reviewed" or fixture.get("original") is not False
            or fixture.get("protocol") != "new-source-backed-draft-review-v1"
            or fixture.get("dataset_blobs") != blobs):
        raise ValueError("draft protocol or pinned source mismatch")
    rows = fixture["cases"]
    by_id = {r["id"]: r for r in rows}
    missing = set(ids) - set(original_ids)
    if len(by_id) != len(rows) or set(by_id) != missing:
        raise ValueError("draft must cover exactly missing originals")
    packets, inputs = [], {}
    for cid in ids:
        if cid not in missing:
            continue
        r = by_id[cid]
        q = questions[cid]
        lines = docs[q["url"]]
        base = {"id", "state", "note"}
        if not isinstance(r.get("note"), str) or not r["note"].strip():
            raise ValueError("review note required")
        p = dict(id=cid, question=q["question"], scenario=q["scenario"], source_url=q["url"],
                 source_sha256=digest(lines), prompt_sha256=digest([q["question"], q["scenario"]]),
                 lines=[dict(number=i, text=clean(s)) for i, s in enumerate(lines, 1)],
                 review_state=r["state"], review_note=r["note"])
        if r["state"] == "deferred":
            if set(r) != base:
                raise ValueError("deferred row must not contain executable data")
        elif r["state"] == "executable_draft":
            if set(r) != base | {"modality", "predicate", "line_ids", "facts", "unknown"}:
                raise ValueError("unexpected draft data (including labels)")
            if r["modality"] not in {"obligation", "prohibition"}:
                raise ValueError("unsupported modality")
            ns = r["line_ids"]
            if (not ns or len(set(ns)) != len(ns) or
                    any(type(n) is not int or not 1 <= n <= len(lines) or not clean(lines[n-1]) for n in ns)):
                raise ValueError("invalid source line")
            vals = {}
            bindings = []
            for key, f in r["facts"].items():
                if set(f) != {"value", "scenario_span"}:
                    raise ValueError("invalid fact schema")
                quote = f["scenario_span"]
                if not isinstance(quote, str) or not quote or quote not in q["scenario"]:
                    raise ValueError("fact lacks exact scenario span")
                if type(f["value"]) not in (int, float, bool, str):
                    raise ValueError("unsupported scalar")
                vals[key] = f["value"]
                start = q["scenario"].index(quote)
                bindings.append(dict(key=key, value=f["value"], quote=quote, start=start, end=start+len(quote)))
            unresolved = r["unknown"]
            unknown = None
            if unresolved is not None:
                if set(unresolved) != {"key", "reason"} or not unresolved["reason"].strip():
                    raise ValueError("unknown needs a reason")
                unknown = unresolved["key"]
                if unknown in vals:
                    raise ValueError("unknown cannot be known")
            if set(FACT.findall(r["predicate"])) != set(vals) | ({unknown} if unknown else set()):
                raise ValueError("predicate/fact mismatch")
            # Existing reviewed evaluator accepts a single unknown Boolean.
            # Candidate has no target/expected label and cannot be an original.
            inputs[cid] = (cid, None, r["modality"], r["predicate"], ns, vals, unknown)
            p["candidate"] = dict(modality=r["modality"], predicate=r["predicate"],
                                  source_line_ids=ns, fact_bindings=bindings, unknown=unresolved)
        else:
            raise ValueError("unknown review state")
        packets.append(p)
    return dict(protocol="label-free-review-packets-v1", original=False, approved=False,
                dataset_blobs=blobs, draft_fixture_sha256=digest(fixture), cases=packets), inputs


def execute(cid, question, entry, lines, rows, scope, evaluator, replay):
    """Call the original policy evaluator; never confer historical authority."""
    result = evaluator(cid, question, entry, lines, rows, scope)
    if result["decision"] in {"yes", "no", "conditional"} and not replay(result.get("evidence", []), rows, scope):
        raise ValueError("draft source receipt failed")
    return dict(status="draft_not_reviewed", authoritative=False, result=result)
