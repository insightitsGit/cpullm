"""Build a PRIMARY-SOURCED IPF mechanism KB from PubMed, with PMIDs as provenance.

Upgrade over biomed_forward.py: instead of a curated illustrative KB, every edge here is attested by a
real PubMed query and carries its top PMIDs. We also score each agent->disease pair by how much it is
ALREADY studied in the literature -- a real novelty signal (low co-occurrence = genuinely under-explored).

HONESTY. A PubMed co-occurrence (both terms in title/abstract) attests that the two concepts are discussed
together; it does NOT by itself prove direction or a causal mechanism. Edges are therefore
"literature-attested associations" with citations for a human to confirm. Forward agent->IPF candidates
remain UNVALIDATED research hypotheses for expert triage; nothing here is medical advice. No user identity
or email is sent to NCBI (generic tool name only).

usage: python tools/research/open_problems/pubmed_kb.py        # builds + caches queries
env:   PUBMED_MIN_SUPPORT (default 3)   PUBMED_REFRESH=1 to ignore cache
"""
from __future__ import annotations
import json, os, time, sys, urllib.parse, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "output" / "open_problems" / "biomed_pubmed_ipf"
CACHE = OUT / "pubmed_cache.json"
EUTILS = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi"
TOOL = "cpullm-research"               # generic; no email (user identity stays private)
MIN_SUPPORT = int(os.environ.get("PUBMED_MIN_SUPPORT", "3"))

DISEASE = "pulmonary fibrosis"
DISEASE_DRIVERS = [
    "tgf-beta", "fibroblast proliferation", "oxidative stress", "epithelial mesenchymal transition",
    "collagen deposition", "pdgf", "fgf signaling", "cellular senescence", "autophagy", "inflammation",
]
AGENTS = {
    "pirfenidone": ["tgf-beta", "oxidative stress", "fibroblast proliferation", "collagen deposition"],   # control
    "nintedanib": ["pdgf", "fibroblast proliferation", "fgf signaling"],                                   # control
    "metformin": ["tgf-beta", "oxidative stress", "fibroblast proliferation"],
    "rapamycin": ["fibroblast proliferation", "cellular senescence", "autophagy"],
    "simvastatin": ["oxidative stress", "epithelial mesenchymal transition", "inflammation"],
    "losartan": ["tgf-beta", "collagen deposition", "inflammation"],
    "quercetin": ["cellular senescence", "oxidative stress", "inflammation"],
    "spironolactone": ["inflammation", "collagen deposition"],
    "n-acetylcysteine": ["oxidative stress"],
}
CONTROLS = {"pirfenidone", "nintedanib"}

_cache = {}


def _load_cache():
    global _cache
    if CACHE.exists() and not os.environ.get("PUBMED_REFRESH"):
        try:
            _cache = json.loads(CACHE.read_text())
        except Exception:
            _cache = {}


def esearch(term):
    if term in _cache:
        return _cache[term]
    q = urllib.parse.urlencode(dict(db="pubmed", term=term, retmax=3, retmode="json", tool=TOOL))
    for attempt in range(4):
        try:
            with urllib.request.urlopen(f"{EUTILS}?{q}", timeout=30) as r:
                res = json.loads(r.read().decode())["esearchresult"]
                out = dict(count=int(res.get("count", 0)), pmids=res.get("idlist", []))
                _cache[term] = out
                time.sleep(0.4)   # NCBI etiquette: <3 req/s
                return out
        except Exception as e:
            if attempt == 3:
                print(f"  ! query failed ({term}): {e}", file=sys.stderr)
                return dict(count=0, pmids=[], error=str(e))
            time.sleep(1.5 * (attempt + 1))


def tiab(a, b):
    return f'"{a}"[tiab] AND "{b}"[tiab]'


def build():
    OUT.mkdir(parents=True, exist_ok=True)
    _load_cache()
    edges, seeds, provenance = [], [], {}

    def add_edge(x, y, kind):
        r = esearch(tiab(x, y))
        if r["count"] >= MIN_SUPPORT:
            edges.append(dict(subject=x, object=y))
            seeds.append(dict(subject=x, relation="associated_with", object=y, conditions=[kind]))
            provenance[f"{x} -- {y}"] = dict(kind=kind, pubmed_count=r["count"], pmids=r["pmids"])
            return True
        return False

    for b in DISEASE_DRIVERS:
        add_edge(b, DISEASE, "mechanism-disease")
    for a, mids in AGENTS.items():
        for b in mids:
            add_edge(a, b, "agent-mechanism")

    # literature novelty: how much each agent is ALREADY co-studied with the disease
    novelty = {}
    for a in AGENTS:
        r = esearch(tiab(a, DISEASE))
        novelty[a] = r["count"]

    CACHE.write_text(json.dumps(_cache, indent=1))
    (OUT / "provenance.json").write_text(json.dumps(provenance, indent=1))
    (OUT / "seeds.json").write_text(json.dumps(seeds, indent=1))
    # a sources.json so the oracle's novelty re-read works (no agent->disease sentence present)
    paras = [f'{k.split(" -- ")[0].capitalize()} is associated with {k.split(" -- ")[1]}.' for k in provenance]
    (OUT / "sources.json").write_text(json.dumps([{"name": "IPF PubMed-attested KB", "paragraphs": paras}], indent=1))
    return edges, provenance, novelty


def main():
    sys.path.insert(0, str(ROOT / "tools" / "research"))
    sys.path.insert(0, str(ROOT / "tools" / "research" / "open_problems"))
    from orchestrate_discovery import _abc_bridges
    from independent_verify import verify_biomed_abc

    edges, provenance, novelty = build()
    print(f"KB: {len(edges)} literature-attested edges (min support {MIN_SUPPORT} papers each)")
    bridges = _abc_bridges(edges)
    agent_bridges = [b for b in bridges
                     if DISEASE in {b["subject"], b["object"]}
                     and ({b["subject"], b["object"]} - {DISEASE}) <= set(AGENTS)]
    results = []
    for b in agent_bridges:
        agent = next(iter({b["subject"], b["object"]} - {DISEASE}))
        lead = dict(b, subject=agent, object=DISEASE)
        v = verify_biomed_abc(lead, str(OUT))
        results.append(dict(agent=agent, is_control=agent in CONTROLS,
                            n_shared=len(b["shared_intermediates"]), shared=b["shared_intermediates"],
                            oracle=v["result"], novel_vs_kb=v["novel_vs_kb"],
                            status=("CONFIRMED" if "CONFIRMED" in v["external_validation"] else "UNVALIDATED"),
                            pubmed_agent_disease_papers=novelty.get(agent, 0),
                            external=v["external_validation"]))
    results.sort(key=lambda r: (r["n_shared"], -r["pubmed_agent_disease_papers"]), reverse=True)
    controls = [r for r in results if r["is_control"]]
    forward = [r for r in results if not r["is_control"]]
    summary = dict(disease=DISEASE, min_support=MIN_SUPPORT, edges=len(edges),
                   controls_rediscovered=sum(1 for r in controls if r["status"] == "CONFIRMED"),
                   controls_total=len(controls),
                   nac_bridged=any(r["agent"] == "n-acetylcysteine" for r in results),
                   forward_candidates=len(forward),
                   forward_all_unvalidated=all(r["status"] == "UNVALIDATED" for r in forward),
                   ranked=results,
                   disclaimer=("Edges are PubMed co-occurrence associations (PMIDs in provenance.json); "
                               "direction/causality needs expert review. Forward agent->IPF leads are "
                               "UNVALIDATED research hypotheses, not medical advice."))
    (OUT / "FORWARD_PUBMED.json").write_text(json.dumps(summary, indent=2))
    print(f"controls rediscovered: {summary['controls_rediscovered']}/{summary['controls_total']}; "
          f"NAC bridged: {summary['nac_bridged']} (want False)")
    print("forward candidates (shared mechanisms | papers already co-studying agent+IPF):")
    for r in forward:
        print(f"  {r['agent']:16s} shared={r['n_shared']:<2} already_studied={r['pubmed_agent_disease_papers']:<5} [{r['status']}]")
    print("wrote", OUT / "FORWARD_PUBMED.json")


if __name__ == "__main__":
    main()
