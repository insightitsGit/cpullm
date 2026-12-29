"""Drive the REAL engine nodes (Frontier + Deepen) over a real ingested literature corpus.

This is the correct consumption the earlier runs missed: instead of hand-built seed edges and a Python ABC
bridge, we (1) fetch real PubMed abstracts, (2) ingest each as a cited SourceDocument (PMID = source id),
(3) run the engine's own `ask("Frontier: <topic>.", frontier={screen, deepen_top})` -- which extracts typed
relations FROM THE ABSTRACT PROSE, enumerates chain/convergent/divergent relation combinations, filters each
through abductive -> deductive -> pre-thinker, ranks UNVERIFIED_HYPOTHESIS entries, and runs Deepen (evidence
for/against, confounders, test plan) on the top entries. Then we independently verify.

The relations come from the papers' own sentences, not from me -- removing the curation bias of the earlier
runs. Every hypothesis is UNVERIFIED_HYPOTHESIS with promotion=blocked; all leads are research hypotheses for
expert triage, not medical advice. No user identity/email is sent to NCBI.

usage: python tools/research/open_problems/frontier_discovery.py TOPIC QUERY [N_ABSTRACTS] [--inspect]
  e.g. python .../frontier_discovery.py "glioblastoma" "glioblastoma temozolomide resistance mechanism" 60
env:  VECTORPRISM_PG_DSN (default local 5433)
"""
from __future__ import annotations
import hashlib, json, os, sys, time, urllib.parse, urllib.request, xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tools" / "research" / "open_problems"))
os.environ.setdefault("VECTORPRISM_PG_DSN", "postgresql://vectorprism:vectorprism@localhost:5433/vectorprism")
EUTILS = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"
TOOL = "cpullm-research"


def esearch(term, retmax):
    q = urllib.parse.urlencode(dict(db="pubmed", term=term, retmax=retmax, retmode="json", tool=TOOL))
    with urllib.request.urlopen(f"{EUTILS}/esearch.fcgi?{q}", timeout=40) as r:
        return json.loads(r.read().decode())["esearchresult"].get("idlist", [])


def efetch_abstracts(pmids):
    out = []
    for i in range(0, len(pmids), 40):
        batch = ",".join(pmids[i:i + 40])
        q = urllib.parse.urlencode(dict(db="pubmed", id=batch, rettype="abstract", retmode="xml", tool=TOOL))
        for attempt in range(4):
            try:
                with urllib.request.urlopen(f"{EUTILS}/efetch.fcgi?{q}", timeout=60) as r:
                    root = ET.fromstring(r.read().decode())
                break
            except Exception:
                if attempt == 3:
                    root = None
                time.sleep(1.5 * (attempt + 1))
        if root is None:
            continue
        for art in root.findall(".//PubmedArticle"):
            pmid = art.findtext(".//PMID") or ""
            title = "".join(art.find(".//ArticleTitle").itertext()) if art.find(".//ArticleTitle") is not None else ""
            parts = []
            for ab in art.findall(".//Abstract/AbstractText"):
                label = ab.get("Label")
                txt = "".join(ab.itertext()).strip()
                if txt:
                    parts.append((f"{label}: {txt}" if label else txt))
            if pmid and parts:
                out.append((pmid, title.strip(), parts))
        time.sleep(0.4)
    return out


def fetch_arxiv(query, n):
    """Fetch arXiv abstracts (Atom feed) as (arxiv_id, title, [abstract]). Only the query is sent."""
    ns = {"a": "http://www.w3.org/2005/Atom"}
    q = urllib.parse.urlencode(dict(search_query=query, start=0, max_results=n,
                                    sortBy="relevance", sortOrder="descending"))
    url = f"http://export.arxiv.org/api/query?{q}"
    for attempt in range(4):
        try:
            with urllib.request.urlopen(url, timeout=60) as r:
                root = ET.fromstring(r.read().decode())
            break
        except Exception:
            if attempt == 3:
                return []
            time.sleep(3 * (attempt + 1))
    out = []
    for e in root.findall("a:entry", ns):
        aid = (e.findtext("a:id", default="", namespaces=ns) or "").rsplit("/", 1)[-1]
        title = " ".join((e.findtext("a:title", default="", namespaces=ns) or "").split())
        summary = " ".join((e.findtext("a:summary", default="", namespaces=ns) or "").split())
        if aid and summary:
            out.append((aid.replace(".", "_"), title, [summary]))
    return out


def build_corpus(topic, query, n, cache_path, source="pubmed"):
    if cache_path.exists() and not os.environ.get("REFRESH"):
        return json.loads(cache_path.read_text())
    if source == "arxiv":
        arts = fetch_arxiv(query, n)
    else:
        arts = efetch_abstracts(esearch(query, n))
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    cache_path.write_text(json.dumps(arts, indent=1))
    return arts


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    inspect = "--inspect" in sys.argv
    source = "arxiv" if "--arxiv" in sys.argv else "pubmed"
    topic = args[0] if args else "glioblastoma"
    query = args[1] if len(args) > 1 else f"{topic} mechanism pathway"
    n = int(args[2]) if len(args) > 2 else 60

    # --tag=<slug> isolates a re-run: its own output dir + namespace, so a retry never mixes
    # with (or overwrites) an earlier corpus/state for the same anchor.
    try:
        tag = next(a.split("=", 1)[1] for a in sys.argv if a.startswith("--tag="))
    except StopIteration:
        tag = ""
    dir_slug = topic.replace(" ", "_")[:40] + (f"_{tag}" if tag else "")
    out = ROOT / "output" / "open_problems" / ("frontier_" + dir_slug)
    out.mkdir(parents=True, exist_ok=True)
    arts = build_corpus(topic, query, n, out / "corpus.json", source=source)
    print(f"corpus: {len(arts)} abstracts for topic '{topic}' (source={source}, query: {query})")
    if not arts:
        print("no abstracts fetched; aborting"); return

    force = "--force" in sys.argv
    try:
        gate_thr = float(next(a.split("=", 1)[1] for a in sys.argv if a.startswith("--gate=")))
    except StopIteration:
        gate_thr = 0.70
    try:
        validation_topic = next(a.split("=", 1)[1] for a in sys.argv if a.startswith("--validation-topic="))
    except StopIteration:
        validation_topic = topic

    from cpu_llm.pipeline import Appliance
    from cpu_llm.documents import SourceDocument, chunks_for, open_source
    ns = "frontier_" + topic.replace(" ", "")[:24] + (tag if tag else "")
    state = out / "state"
    chunk_bundle = {}
    with Appliance(namespace=ns, state_dir=str(state)) as app:
        for pmid, title, parts in arts:
            doc = SourceDocument(f"pmid{pmid}", tuple([title, *parts]) if title else tuple(parts))
            checked = open_source(doc)[0]
            for chunk_id, chunk_text in chunks_for(checked):
                chunk_bundle[chunk_id] = {
                    "source_id": f"pmid{pmid}",
                    "text": chunk_text,
                    "chunk_sha256": hashlib.sha256(chunk_text.encode("utf-8")).hexdigest(),
                }
            app.ingest(doc)
        (out / "source_chunks.json").write_text(json.dumps({
            "schema": "frontier-source-chunk-bundle-v1",
            "topic": topic,
            "namespace": ns,
            "chunks": chunk_bundle,
        }, ensure_ascii=False, indent=1))
        print(f"ingested {len(arts)} docs / {len(chunk_bundle)} chunks into namespace {ns}; validating KB (coverage gate)...")

        # --- KB validation gate: Frontier is starved when the corpus is off-topic (see KB_VALIDATION). ---
        rep = app.validate_kb(validation_topic)
        er = rep["engine_readiness"]
        cov, rel = er["topic_document_share"], er["relations"]
        gate = {"topic": topic, "validation_topic": validation_topic, "query": query,
                "n": len(arts), "grade": rep["grade"],
                "topic_document_share": cov, "relations": rel,
                "weak_relation_share": er["weak_relation_share"], "threshold": gate_thr,
                "pass": bool(cov is not None and cov >= gate_thr), "forced": force}
        (out / "gate.json").write_text(json.dumps(gate, indent=1))
        print(f"  GATE: grade={rep['grade']} topic_document_share={cov} relations={rel} "
              f"weak={er['weak_relation_share']} (threshold {gate_thr})")
        if not gate["pass"] and not force:
            print(f"  GATE FAIL: coverage {cov} < {gate_thr}. Tighten the retrieval query (less-polysemous "
                  f"anchor, restrict arXiv categories) and re-run, or pass --force to run Frontier anyway.")
            print("wrote", out / "gate.json")
            return
        if not gate["pass"]:
            print(f"  GATE FAIL but --force given; running Frontier on a starved corpus.")
        else:
            print(f"  GATE PASS; running Frontier...")
        reply = app.ask(f"Frontier: {topic}.",
                        frontier={"screen": True, "deepen_top": 5,
                                  "limits": {"max_seconds": 90, "max_results": 40, "min_results": 10}})

    data = reply.as_dict() if hasattr(reply, "as_dict") else (reply if isinstance(reply, dict) else getattr(reply, "__dict__", {}))
    (out / "frontier_raw.json").write_text(json.dumps(data, default=str, indent=1))
    if inspect:
        print("TOP-LEVEL KEYS:", list(data.keys()))
        fr = data.get("frontier") or {}
        print("FRONTIER KEYS:", list(fr.keys()) if isinstance(fr, dict) else type(fr))
        hyps = (fr.get("hypotheses") if isinstance(fr, dict) else None) or []
        print("N HYPOTHESES:", len(hyps))
        if hyps:
            print("HYP[0] KEYS:", list(hyps[0].keys()))
            print(json.dumps(hyps[0], default=str, indent=1)[:1500])
        print("wrote", out / "frontier_raw.json")
        return

    fr = data.get("frontier") or {}
    hyps = (fr.get("hypotheses") if isinstance(fr, dict) else None) or []
    print(f"\ndiagnostics: status={fr.get('status')} relation_edges={fr.get('relation_edges')} "
          f"scoped_edges={fr.get('scoped_edges')} candidates={fr.get('candidates_generated')} "
          f"passed={fr.get('candidates_passed')} rejected={fr.get('candidates_rejected')} "
          f"parser={fr.get('parser')}")
    print(f"\nFrontier returned {len(hyps)} UNVERIFIED_HYPOTHESIS entries. Top 10:")
    for h in hyps[:10]:
        txt = h.get("text") or h.get("statement") or f"{h.get('subject')} -> {h.get('object')}"
        cites = h.get("citations") or h.get("documents") or []
        print(f"  - {txt}   [cites: {', '.join(str(c) for c in cites[:4])}]")
    print("\nwrote", out / "frontier_raw.json")


if __name__ == "__main__":
    main()
