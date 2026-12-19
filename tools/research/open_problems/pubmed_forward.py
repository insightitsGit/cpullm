"""Generalized primary-sourced forward discovery over MULTIPLE conditions.

Same method as pubmed_kb.py (PubMed-attested mechanism edges with PMID provenance, literature-gap novelty,
ABC bridge + independent oracle, approved drugs as internal controls) but driven by a disease REGISTRY so
the pipeline is shown to be domain-general, not hand-tuned to one condition.

HONESTY unchanged: edges are literature-attested co-occurrence associations (direction/causality need
expert review); forward agent->disease leads are UNVALIDATED research hypotheses, not medical advice; no
user identity/email is sent to NCBI.

usage: python tools/research/open_problems/pubmed_forward.py [disease_key ...]   # default: all
"""
from __future__ import annotations
import json, os, time, sys, urllib.parse, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
EUTILS = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi"
TOOL = "cpullm-research"
MIN_SUPPORT = int(os.environ.get("PUBMED_MIN_SUPPORT", "3"))

DISEASES = {
    "ipf": dict(
        disease="pulmonary fibrosis",
        drivers=["tgf-beta", "fibroblast proliferation", "oxidative stress", "epithelial mesenchymal transition",
                 "collagen deposition", "pdgf", "fgf signaling", "cellular senescence", "autophagy", "inflammation"],
        agents={
            "pirfenidone": ["tgf-beta", "oxidative stress", "fibroblast proliferation", "collagen deposition"],
            "nintedanib": ["pdgf", "fibroblast proliferation", "fgf signaling"],
            "metformin": ["tgf-beta", "oxidative stress", "fibroblast proliferation"],
            "rapamycin": ["fibroblast proliferation", "cellular senescence", "autophagy"],
            "simvastatin": ["oxidative stress", "epithelial mesenchymal transition", "inflammation"],
            "losartan": ["tgf-beta", "collagen deposition", "inflammation"],
            "quercetin": ["cellular senescence", "oxidative stress", "inflammation"],
            "spironolactone": ["inflammation", "collagen deposition"],
            "n-acetylcysteine": ["oxidative stress"],
        },
        controls={"pirfenidone", "nintedanib"}),
    "als": dict(
        disease="amyotrophic lateral sclerosis",
        drivers=["glutamate excitotoxicity", "oxidative stress", "neuroinflammation", "mitochondrial dysfunction",
                 "protein aggregation", "autophagy"],
        agents={
            "riluzole": ["glutamate excitotoxicity", "oxidative stress"],
            "edaravone": ["oxidative stress", "mitochondrial dysfunction"],
            "lithium": ["autophagy", "protein aggregation", "mitochondrial dysfunction"],
            "rapamycin": ["autophagy", "protein aggregation"],
            "metformin": ["oxidative stress", "mitochondrial dysfunction", "neuroinflammation"],
            "minocycline": ["neuroinflammation", "oxidative stress"],
            "memantine": ["glutamate excitotoxicity", "oxidative stress"],
            "ceftriaxone": ["glutamate excitotoxicity"],   # single shared driver -> negative control
        },
        controls={"riluzole", "edaravone"}),
    "gbm": dict(
        disease="glioblastoma",
        drivers=["angiogenesis", "vegf signaling", "egfr signaling", "pi3k akt mtor signaling",
                 "oxidative stress", "autophagy", "cancer stem cells", "inflammation",
                 "cell proliferation", "apoptosis", "invasion", "hypoxia"],
        agents={
            "bevacizumab": ["angiogenesis", "vegf signaling"],                                   # control (approved)
            "metformin": ["pi3k akt mtor signaling", "oxidative stress", "inflammation"],
            "chloroquine": ["autophagy", "cancer stem cells"],
            "disulfiram": ["oxidative stress", "cancer stem cells", "apoptosis"],
            "mebendazole": ["angiogenesis", "cell proliferation"],
            "itraconazole": ["angiogenesis", "autophagy", "hypoxia"],
            "celecoxib": ["inflammation", "apoptosis", "angiogenesis"],
            "valproic acid": ["apoptosis", "cell proliferation"],
            "atorvastatin": ["oxidative stress", "invasion", "apoptosis"],
            "propranolol": ["angiogenesis", "invasion"],
            "captopril": ["angiogenesis", "invasion"],
            "quercetin": ["autophagy", "oxidative stress", "apoptosis"],
            "niclosamide": ["pi3k akt mtor signaling", "cancer stem cells", "oxidative stress"],
            "ivermectin": ["pi3k akt mtor signaling", "angiogenesis"],
            "fluoxetine": ["autophagy", "apoptosis"],
            "verapamil": ["invasion"],                                                           # single -> negative control
        },
        controls={"bevacizumab"}),
}
NOVELTY_MAX = int(os.environ.get("PUBMED_NOVELTY_MAX", "5"))  # agent+disease papers below this = under-explored


def esearch(term, cache):
    if term in cache:
        return cache[term]
    q = urllib.parse.urlencode(dict(db="pubmed", term=term, retmax=3, retmode="json", tool=TOOL))
    for attempt in range(4):
        try:
            with urllib.request.urlopen(f"{EUTILS}?{q}", timeout=30) as r:
                res = json.loads(r.read().decode())["esearchresult"]
                out = dict(count=int(res.get("count", 0)), pmids=res.get("idlist", []))
                cache[term] = out
                time.sleep(0.4)
                return out
        except Exception as e:
            if attempt == 3:
                return dict(count=0, pmids=[], error=str(e))
            time.sleep(1.5 * (attempt + 1))


def run(key, cfg, verify_biomed_abc, abc):
    out = ROOT / "output" / "open_problems" / f"biomed_pubmed_{key}"
    out.mkdir(parents=True, exist_ok=True)
    cache_path = out / "pubmed_cache.json"
    cache = json.loads(cache_path.read_text()) if (cache_path.exists() and not os.environ.get("PUBMED_REFRESH")) else {}
    disease = cfg["disease"]
    edges, seeds, provenance = [], [], {}

    def tiab(a, b):
        return f'"{a}"[tiab] AND "{b}"[tiab]'

    def add(x, y, kind):
        r = esearch(tiab(x, y), cache)
        if r["count"] >= MIN_SUPPORT:
            edges.append(dict(subject=x, object=y))
            seeds.append(dict(subject=x, relation="associated_with", object=y, conditions=[kind]))
            provenance[f"{x} -- {y}"] = dict(kind=kind, pubmed_count=r["count"], pmids=r["pmids"])

    for b in cfg["drivers"]:
        add(b, disease, "mechanism-disease")
    for a, mids in cfg["agents"].items():
        for b in mids:
            add(a, b, "agent-mechanism")
    novelty = {a: esearch(tiab(a, disease), cache)["count"] for a in cfg["agents"]}

    cache_path.write_text(json.dumps(cache, indent=1))
    (out / "provenance.json").write_text(json.dumps(provenance, indent=1))
    (out / "seeds.json").write_text(json.dumps(seeds, indent=1))
    paras = [f'{k.split(" -- ")[0].capitalize()} is associated with {k.split(" -- ")[1]}.' for k in provenance]
    (out / "sources.json").write_text(json.dumps([{"name": f"{key} PubMed KB", "paragraphs": paras}], indent=1))

    bridges = abc(edges)
    agent_bridges = [b for b in bridges if disease in {b["subject"], b["object"]}
                     and ({b["subject"], b["object"]} - {disease}) <= set(cfg["agents"])]
    results = []
    for b in agent_bridges:
        agent = next(iter({b["subject"], b["object"]} - {disease}))
        v = verify_biomed_abc(dict(b, subject=agent, object=disease), str(out))
        papers = novelty.get(agent, 0)
        results.append(dict(agent=agent, is_control=agent in cfg["controls"], n_shared=len(b["shared_intermediates"]),
                            shared=b["shared_intermediates"], oracle=v["result"],
                            status="CONFIRMED" if "CONFIRMED" in v["external_validation"] else "UNVALIDATED",
                            pubmed_agent_disease_papers=papers,
                            novel_underexplored=(agent not in cfg["controls"] and papers < NOVELTY_MAX)))
    results.sort(key=lambda r: (r["n_shared"], -r["pubmed_agent_disease_papers"]), reverse=True)
    controls = [r for r in results if r["is_control"]]
    forward = [r for r in results if not r["is_control"]]
    neg = {a for a, m in cfg["agents"].items() if a not in cfg["controls"] and len(set(m) & set(cfg["drivers"])) < 2}
    summary = dict(disease=disease, edges=len(edges),
                   controls_rediscovered=sum(1 for r in controls if r["status"] == "CONFIRMED"),
                   controls_total=len(controls),
                   negative_controls=sorted(neg),
                   negative_controls_bridged=[r["agent"] for r in results if r["agent"] in neg],
                   forward_candidates=len(forward),
                   forward_all_unvalidated=all(r["status"] == "UNVALIDATED" for r in forward),
                   underexplored_leads=[r["agent"] for r in forward if r.get("novel_underexplored")],
                   ranked=results)
    (out / "FORWARD_PUBMED.json").write_text(json.dumps(summary, indent=2))
    return summary


def main():
    sys.path.insert(0, str(ROOT / "tools" / "research"))
    sys.path.insert(0, str(ROOT / "tools" / "research" / "open_problems"))
    from orchestrate_discovery import _abc_bridges
    from independent_verify import verify_biomed_abc

    keys = [k for k in sys.argv[1:] if k in DISEASES] or list(DISEASES)
    combined = {}
    for k in keys:
        s = run(k, DISEASES[k], verify_biomed_abc, _abc_bridges)
        combined[k] = s
        print(f"\n=== {k.upper()} ({s['disease']}) : {s['edges']} attested edges ===")
        print(f"  controls rediscovered {s['controls_rediscovered']}/{s['controls_total']}; "
              f"negative controls {s['negative_controls']} bridged={s['negative_controls_bridged']} (want [])")
        for r in [r for r in s['ranked'] if not r['is_control']]:
            flag = "  <-- UNDER-EXPLORED" if r.get("novel_underexplored") else ""
            print(f"    {r['agent']:16s} shared={r['n_shared']:<2} already_studied={r['pubmed_agent_disease_papers']:<5} [{r['status']}]{flag}")
        if s.get("underexplored_leads"):
            print(f"  under-explored (<{NOVELTY_MAX} prior papers, grounded >=2 mechanisms): {s['underexplored_leads']}")
    agg = ROOT / "output" / "open_problems" / "biomed_pubmed_SUMMARY.json"
    agg.write_text(json.dumps(combined, indent=2))
    print("\nwrote", agg)


if __name__ == "__main__":
    main()
