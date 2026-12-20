"""Offline ERG/ACE feasibility only; never imports or calls CPU-LLM runtime."""
import argparse
from collections import Counter
import hashlib
import importlib.metadata
import importlib.util
import json
from pathlib import Path
import re
import subprocess
import time

MISSES = {"dev-4", "dev-28", "dev-119", "dev-33", "dev-216", "dev-86"}
CONTROLS = [
    "The glass can break.", "The glass cannot break.",
    "You are not required to apply.", "You are required not to apply.",
    "You qualify if you hold a permit.", "You qualify only if you hold a permit.",
    "She sends the parcel from France to Spain.",
    "She sends the parcel from Spain to France.",
    "You qualify unless your licence is suspended.",
    "Dogs sleep.",
]


def sha(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def file_sha(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def spans(text, nlp):
    """Preserve raw sentence offsets; normalize whitespace only for ACE stdin."""
    result = []
    for sent in nlp(text).sents:
        raw = sent.text
        if not raw.strip():
            continue
        normalized, mapping = [], []
        for m in re.finditer(r"\s+|\S", raw):
            if m.group().isspace():
                if normalized:
                    normalized.append(" ")
                    mapping.append([sent.start_char + m.start(), sent.start_char + m.end()])
            else:
                normalized.append(m.group())
                mapping.append([sent.start_char + m.start(), sent.start_char + m.end()])
        if normalized[-1] == " ":
            normalized.pop()
            mapping.pop()
        result.append(dict(raw=raw, start=sent.start_char, end=sent.end_char,
                           text="".join(normalized), offset_map=mapping))
    assert re.sub(r"\s+", "", "".join(s["raw"] for s in result)) == re.sub(r"\s+", "", text)
    return result


def summarize_reading(m, segment):
    from delphin import mrs
    mapping = segment["offset_map"]
    eps = []
    for ep in m.rels:
        a, b = ep.cfrom, ep.cto
        original = [mapping[a][0], mapping[b-1][1]] if 0 <= a < b <= len(mapping) else None
        eps.append(dict(predicate=ep.predicate, label=ep.label, args=dict(ep.args),
                        ace_span=[a, b], original_span=original))
    return dict(top=m.top, index=m.index, variables=m.variables, eps=eps,
                hcons=[dict(hi=h.hi, relation=h.relation, lo=h.lo) for h in m.hcons],
                icons=[dict(left=i.left, relation=i.relation, right=i.right) for i in m.icons],
                well_formed=mrs.is_well_formed(m))


def mrs_blocks(stdout):
    """Extract whole MRS records without mistaking nested EPs for results."""
    for match in re.finditer(r"(?m)^\s*\[\s*(?:LTOP|TOP|INDEX|RELS):", stdout):
        start = stdout.index("[", match.start(), match.end())
        depth = 0
        quote = False
        escape = False
        for i in range(start, len(stdout)):
            c = stdout[i]
            if quote:
                if escape:
                    escape = False
                elif c == "\\":
                    escape = True
                elif c == '"':
                    quote = False
            elif c == '"':
                quote = True
            elif c == "[":
                depth += 1
            elif c == "]":
                depth -= 1
                if depth == 0:
                    yield stdout[start:i+1]
                    break
        else:
            yield stdout[start:]  # decode_error, not silent coverage


def parse(segment, command, timeout):
    from delphin.codecs import simplemrs
    start = time.perf_counter()
    row = dict(segment, readings=[], status="error")
    try:
        p = subprocess.run(command, input=segment["text"]+"\n", capture_output=True,
                           encoding="utf-8", errors="replace", timeout=timeout)
        row.update(returncode=p.returncode, stdout=p.stdout, stderr=p.stderr)
        if p.returncode != 0:
            row["status"] = "process_error"
        else:
            # ACE may pretty-print MRS across lines. Extract only balanced
            # top-level structures, respecting quoted strings and escapes.
            for line in mrs_blocks(p.stdout):
                try:
                    row["readings"].append(summarize_reading(simplemrs.decode(line), segment))
                except Exception as e:
                    row.setdefault("decode_errors", []).append(repr(e))
            if row.get("decode_errors"):
                row["status"] = "decode_error"
            elif row["readings"]:
                row["status"] = "parsed"
            elif re.search(r"\b0 readings\b|\bparsed 0 / 1\b", p.stderr) or "SKIP:" in p.stdout:
                row["status"] = "no_parse"
            else:
                row["status"] = "unexpected_output"
    except subprocess.TimeoutExpired as e:
        row.update(status="timeout", stdout=str(e.stdout or ""), stderr=str(e.stderr or ""))
    row["elapsed_ms"] = round((time.perf_counter()-start)*1000, 3)
    return row


def parse_field(text, nlp, command, timeout):
    rows = [parse(s, command, timeout) for s in spans(text, nlp)]
    complete = bool(rows) and all(s["status"] == "parsed" for s in rows)
    return dict(text=text, sha256=sha(text), complete=complete, segments=rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ace", type=Path, required=True)
    parser.add_argument("--grammar", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--timeout", type=int, default=20)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    import spacy
    nlp = spacy.blank("en")
    nlp.add_pipe("sentencizer")
    version = subprocess.check_output([str(args.ace.resolve()), "-V"], text=True, stderr=subprocess.STDOUT)
    assert "0.9.34" in version, version
    command = [str(args.ace.resolve()), "-g", str(args.grammar.resolve()), "-T", "-n", "3",
               "--max-chart-megabytes=512", "--max-unpack-megabytes=512"]
    receipt = dict(schema="sun-mrs-feasibility-v1", proof_admissions=0,
                   semantic_correctness="not_adjudicated", command=command, ace_version=version,
                   ace_sha256=file_sha(args.ace), grammar_sha256=file_sha(args.grammar),
                   dependencies={n: importlib.metadata.version(n) for n in ("pydelphin", "spacy")},
                   timeout_seconds=args.timeout, controls=[], cases=[])
    path = args.out / "receipt.json"
    def save():
        path.write_text(json.dumps(receipt, ensure_ascii=False, indent=2), encoding="utf-8")
    for control in CONTROLS:
        field = parse_field(control, nlp, command, args.timeout)
        receipt["controls"].append(field)
        print("SUN_MRS_CONTROL="+json.dumps(dict(text=control, complete=field["complete"],
              statuses=[s["status"] for s in field["segments"]], readings=[len(s["readings"]) for s in field["segments"]])), flush=True)
        save()
    assert receipt["controls"][-1]["complete"], "ACE smoke failed; inspect receipt stdout/stderr"
    spec = importlib.util.spec_from_file_location("frozen24", Path(__file__).with_name("probe-foundation-24.py"))
    archive = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(archive)
    frozen = json.loads(archive.FROZEN.read_text(encoding="utf-8"))
    ids = re.findall(r"^### A\d+\. (dev-\d+)$", archive.ARTICLE.read_text(encoding="utf-8"), re.M)
    assert ids == [row["id"] for row in frozen["cases"]] and len(set(ids)) == 24
    assert {r["id"] for r in frozen["cases"] if r["expected"] != r["full_decision"]} == MISSES
    qs = {q["id"]: q for q in archive.fetch("dev.json", archive.FILES["dev.json"], args.out)}
    docs = {d["url"]: d for d in archive.fetch("documents.json", archive.FILES["documents.json"], args.out)}
    receipt["archived_input_blobs"] = archive.FILES
    # Group A parser runs completely independently of B and gold labels.
    for cid in ids:
        case = qs[cid]
        item = dict(id=cid, group_a=dict(question=parse_field(case["question"], nlp, command, args.timeout),
                                        scenario=parse_field(case["scenario"], nlp, command, args.timeout)),
                    group_b=[])
        receipt["cases"].append(item)
        save()
        print("SUN_MRS_A="+json.dumps(dict(id=cid, question=item["group_a"]["question"]["complete"],
              scenario=item["group_a"]["scenario"]["complete"])), flush=True)
    # Gold evidence is used only as a passage-selection mechanism for offline B coverage.
    for item in receipt["cases"]:
        cid = item["id"]
        if cid not in MISSES:
            continue
        case = qs[cid]
        contents = [archive.clean(c) for c in docs[case["url"]]["contents"]]
        for gold in dict.fromkeys(map(archive.clean, case["evidences"])):
            # Full source text match preferred; any substring match is explicitly recorded.
            exact = [i for i, t in enumerate(contents) if t == gold]
            contained = [i for i, t in enumerate(contents) if gold and gold in t]
            matches = exact or contained
            entry = dict(evidence_sha256=sha(gold), document_url=case["url"], source_indices=matches,
                         source_match="exact" if exact else "substring" if contained else "missing",
                         field=parse_field(gold, nlp, command, args.timeout) if matches else None)
            item["group_b"].append(entry)
            save()
        print("SUN_MRS_B="+json.dumps(dict(id=cid, passages=len(item["group_b"]),
              matched=sum(e["field"] is not None for e in item["group_b"]),
              complete=sum(bool(e["field"] and e["field"]["complete"]) for e in item["group_b"]))), flush=True)
    a = [item["group_a"] for item in receipt["cases"]]
    b = [entry for item in receipt["cases"] for entry in item["group_b"]]
    def metrics(fields):
        rows = [s for field in fields for s in field["segments"]]
        return dict(fields=len(fields), complete_fields=sum(f["complete"] for f in fields),
                    sentences=len(rows), statuses=dict(Counter(s["status"] for s in rows)),
                    readings=sum(len(s["readings"]) for s in rows),
                    well_formed_readings=sum(r["well_formed"] for s in rows for r in s["readings"]),
                    elapsed_ms=round(sum(s["elapsed_ms"] for s in rows), 3))
    receipt["summary"] = dict(questions=metrics([x["question"] for x in a]),
         scenarios=metrics([x["scenario"] for x in a]),
         complete_a_cases=sum(x["question"]["complete"] and x["scenario"]["complete"] for x in a),
         evidence_passages=len(b), evidence_unique_hashes=len({x["evidence_sha256"] for x in b}),
         evidence_source_matches=dict(Counter(x["source_match"] for x in b)),
         evidence=metrics([x["field"] for x in b if x["field"] is not None]),
         semantic_correctness="not_adjudicated", executable_goals="not_tested",
         proof_admissions=0)
    save()
    print("SUN_MRS_SUMMARY="+json.dumps(receipt["summary"]), flush=True)
    assert len(a) == 24 and len(b) == 22, "Frozen cohort mismatch"
    assert all(x["field"] is not None for x in b), "Annotated passage not found in source"


if __name__ == "__main__":
    main()
