"""Drive the engine's own discovery nodes over the 50 open-problem topics; capture a log per topic.

NO bridge. For each topic we (1) fetch a real corpus (PubMed or arXiv), (2) ingest it as cited
SourceDocuments, and run the engine's own nodes:
  * Frontier         -- ask("Frontier: <anchor>.", frontier={screen, deepen_top})   (relation-combination search)
  * conceptual_frontier(anchor)                                                       (the synthetic/analogy frontier)
Both return UNVERIFIED_HYPOTHESIS entries with citations; nothing is promoted or indexed. We write a per-topic
LOG.md + raw receipts and a master SUMMARY.json. All leads are research hypotheses for expert triage.

Resumable: a topic whose LOG.md exists is skipped. Robust: one topic's failure never aborts the sweep.

usage: python tools/research/open_problems/survey50.py [--n 60] [--only slug1,slug2] [--max-seconds 45]
"""
from __future__ import annotations
import json, os, sys, time, traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tools" / "research" / "open_problems"))
os.environ.setdefault("VECTORPRISM_PG_DSN", "postgresql://vectorprism:vectorprism@localhost:5433/vectorprism")
from frontier_discovery import build_corpus     # engine-free fetch helpers (PubMed + arXiv)

BASE = ROOT / "output" / "open_problems" / "survey50"

# anchors are relationally-active mechanism/quantity terms (NOT broad disease/field labels), the lesson from
# earlier runs: Frontier needs the anchor to be a frequent subject/object of extracted causal sentences.
def P(q):  # PubMed
    return ("pubmed", q)
def A(q):  # arXiv
    return ("arxiv", q)

TOPICS = [
    # field, slug, anchor, (source, query)
    ("therapeutics", "repurpose_neglected", "disease progression", P("drug repurposing neglected tropical disease mechanism")),
    ("therapeutics", "cancer_combo_resistance", "drug resistance", P("cancer combination therapy resistance pathway mechanism")),
    ("therapeutics", "microbiome_metabolite", "inflammation", P("gut microbiome metabolite host pathway disease mechanism")),
    ("therapeutics", "amr_nonantibiotic", "bacterial growth", P("non-antibiotic drug antibacterial mechanism resistance")),
    ("therapeutics", "nutraceutical_target", "oxidative stress", P("dietary compound molecular target chronic disease mechanism")),
    ("therapeutics", "comorbidity_mechanism", "inflammation", P("depression inflammation cardiometabolic shared mechanism")),
    ("neuro", "neurodegen_proteostasis", "protein aggregation", P("ALS frontotemporal Alzheimer proteostasis shared mechanism")),
    ("neuro", "senolytic_targets", "cellular senescence", P("senescence senolytic aging tissue mechanism target")),
    ("neuro", "sleep_glymphatic", "glymphatic clearance", P("sleep glymphatic clearance neurodegeneration mechanism")),
    ("neuro", "gut_brain_psych", "neuroinflammation", P("gut immune brain signaling psychiatric disorder mechanism")),
    ("neuro", "metabolic_cognition", "mitochondrial dysfunction", P("metabolic bioenergetic modulator cognitive decline mechanism")),
    ("physics", "superconductor", "superconductivity", A('abs:superconductivity AND (abs:mechanism OR abs:pairing OR abs:"critical temperature")')),
    ("physics", "thermoelectric", "thermoelectric performance", A('abs:thermoelectric AND (abs:"figure of merit" OR abs:ZT OR abs:"band structure")')),
    ("physics", "solid_electrolyte", "ionic conductivity", A('abs:"solid electrolyte" AND (abs:"ionic conductivity" OR abs:"lithium" OR abs:mechanism)')),
    ("physics", "photocatalyst", "water splitting", A('abs:photocatalyst AND (abs:"water splitting" OR abs:bandgap OR abs:"active site")')),
    ("physics", "metamaterial", "wave propagation", A('abs:metamaterial AND (abs:acoustic OR abs:optical OR abs:elastic OR abs:mechanism)')),
    ("physics", "topological_material", "band topology", A('abs:"topological material" AND (abs:symmetry OR abs:"band structure" OR abs:surface)')),
    ("chemistry", "co2_catalyst", "CO2 reduction", A('abs:"CO2 reduction" AND (abs:catalyst OR abs:"single atom" OR abs:selectivity OR abs:mechanism)')),
    ("chemistry", "green_solvent", "solvent", A('abs:"green solvent" AND (abs:replacement OR abs:toxicity OR abs:property OR abs:mechanism)')),
    ("chemistry", "enzyme_promiscuity", "substrate specificity", A('abs:enzyme AND (abs:promiscuity OR abs:"non-natural substrate" OR abs:biocatalysis)')),
    ("chemistry", "mof_gas_capture", "gas adsorption", A('abs:(MOF OR "metal organic framework") AND (abs:"gas capture" OR abs:selectivity OR abs:adsorption)')),
    ("chemistry", "catalysis_transfer", "catalytic activity", A('abs:catalysis AND (abs:"reaction condition" OR abs:transfer OR abs:selectivity OR abs:mechanism)')),
    ("climate", "carbon_sorbent", "CO2 capture", A('abs:"carbon capture" AND (abs:sorbent OR abs:adsorption OR abs:amine OR abs:mechanism)')),
    ("climate", "enhanced_weathering", "CO2 sequestration", A('abs:"enhanced weathering" OR (abs:mineral AND abs:"carbon dioxide" AND abs:sequestration)')),
    ("climate", "plastic_degradation", "plastic degradation", A('abs:(enzyme OR microbial) AND abs:plastic AND (abs:degradation OR abs:depolymerization)')),
    ("climate", "grid_storage", "energy storage", A('abs:"grid storage" OR (abs:battery AND abs:"redox" AND abs:"energy storage")')),
    ("climate", "tipping_coupling", "climate feedback", A('abs:"tipping point" AND abs:climate AND (abs:coupling OR abs:feedback OR abs:teleconnection)')),
    ("biology", "crop_resilience", "drought tolerance", P("crop drought salinity stress tolerance gene pathway mechanism")),
    ("biology", "antiviral_targets", "viral replication", P("host pathogen protein interaction antiviral target mechanism")),
    ("biology", "synthetic_lethality", "synthetic lethality", P("synthetic lethality cancer pathway dependency mechanism")),
    ("biology", "regulatory_element", "gene expression", P("regulatory element CRISPR off-target sequence function mechanism")),
    ("biology", "microbiome_design", "cross-feeding", P("microbiome consortium metabolic cross-feeding design mechanism")),
    ("ai", "method_transfer", "generalization", A('cat:cs.LG AND (abs:regularization OR abs:optimization) AND (abs:transfer OR abs:"across architectures")')),
    ("ai", "hallucination", "hallucination", A('abs:hallucination AND (abs:"language model" OR abs:LLM) AND (abs:cause OR abs:mitigation OR abs:mechanism)')),
    ("ai", "neuro_inspired", "learning", A('abs:"predictive coding" OR (abs:"neuro-inspired" AND abs:"neural network" AND abs:mechanism)')),
    ("ai", "data_capability", "model performance", A('cat:cs.LG AND abs:"data curation" AND (abs:scaling OR abs:capability OR abs:performance)')),
    ("ai", "interpretability_behavior", "model behavior", A('abs:interpretability AND (abs:circuit OR abs:feature) AND (abs:"language model" OR abs:behavior)')),
    ("ai", "cross_modal_transfer", "representation", A('cat:cs.LG AND abs:"cross-modal" AND (abs:vision OR abs:sequence) AND abs:transfer')),
    ("engineering", "biomimetic", "mechanical property", A('abs:biomimetic AND (abs:design OR abs:material) AND (abs:mechanism OR abs:property)')),
    ("engineering", "predictive_maintenance", "failure", A('abs:"predictive maintenance" AND (abs:"failure mechanism" OR abs:degradation OR abs:fault)')),
    ("engineering", "additive_manufacturing", "microstructure", A('abs:"additive manufacturing" AND (abs:microstructure OR abs:"mechanical property") AND abs:alloy')),
    ("engineering", "sensor_fusion", "sensor fusion", A('abs:"sensor fusion" AND (abs:mechanism OR abs:transfer OR abs:robustness)')),
    ("earth_space", "biosignature", "biosignature", A('abs:exoplanet AND (abs:biosignature OR abs:atmosphere) AND (abs:"false positive" OR abs:molecule)')),
    ("earth_space", "mineral_exploration", "mineralization", A('abs:"mineral exploration" AND (abs:geochemical OR abs:vectoring OR abs:association)')),
    ("earth_space", "space_weather", "geomagnetic storm", A('abs:"space weather" AND (abs:infrastructure OR abs:"power grid" OR abs:impact) AND abs:mechanism')),
    ("earth_space", "earthquake_precursor", "seismic precursor", A('abs:earthquake AND (abs:precursor OR abs:forecasting) AND (abs:signal OR abs:anomaly)')),
    ("public_health", "policy_transfer", "intervention effect", P("public health policy intervention mechanism outcome transfer")),
    ("public_health", "epidemic_combo", "transmission", P("epidemic intervention combination mechanism outcome")),
    ("economics", "systemic_risk", "contagion", A('(abs:"systemic risk" OR abs:"supply chain") AND (abs:contagion OR abs:fragility OR abs:propagation)')),
    ("public_health", "behavior_transfer", "behavior change", P("behavioral intervention mechanism health behavior transfer")),
]


def run_topic(cfg, n, max_seconds):
    field, slug, anchor, (source, query) = cfg
    d = BASE / slug
    if (d / "LOG.md").exists() and not os.environ.get("REFRESH"):
        return json.loads((d / "SUMMARY.json").read_text()) if (d / "SUMMARY.json").exists() else {"slug": slug, "skipped": True}
    d.mkdir(parents=True, exist_ok=True)
    row = {"field": field, "slug": slug, "anchor": anchor, "source": source}
    try:
        arts = build_corpus(anchor, query, n, d / "corpus.json", source=source)
        row["abstracts"] = len(arts)
        if not arts:
            row["status"] = "no_corpus"
            (d / "LOG.md").write_text(f"# {slug}\nNo corpus fetched (source={source}, query={query}).\n")
            return row
        from cpu_llm.pipeline import Appliance
        from cpu_llm.documents import SourceDocument
        ns = ("s50" + slug.replace("_", ""))[:28]
        with Appliance(namespace=ns, state_dir=str(d / "state")) as app:
            for pid, title, parts in arts:
                app.ingest(SourceDocument(f"src{pid}", tuple([title, *parts]) if title else tuple(parts)))
            fr_reply = app.ask(f"Frontier: {anchor}.",
                               frontier={"screen": True, "deepen_top": 5,
                                         "limits": {"max_seconds": max_seconds, "max_results": 40, "min_results": 8}})
            try:
                cf = app.conceptual_frontier(anchor)
            except Exception as e:
                cf = {"status": f"error: {e!r}", "candidates": []}
        data = fr_reply if isinstance(fr_reply, dict) else (fr_reply.as_dict() if hasattr(fr_reply, "as_dict") else {})
        fr = data.get("frontier") or {}
        (d / "frontier_raw.json").write_text(json.dumps(data, default=str, indent=1))
        (d / "conceptual_raw.json").write_text(json.dumps(cf, default=str, indent=1))
        H = fr.get("hypotheses") or []
        testable = [h for h in H if h.get("check", {}).get("lead_status") == "testable"]
        row.update(status=fr.get("status"), relation_edges=fr.get("relation_edges"),
                   scoped_edges=fr.get("scoped_edges"), candidates=fr.get("candidates_generated"),
                   frontier_hyps=len(H), testable=len(testable),
                   conceptual=len((cf or {}).get("candidates") or []),
                   top=(H[0].get("text") if H else None))
        # per-topic human log
        lines = [f"# {slug}  ({field})", "",
                 f"- anchor: **{anchor}**  source: {source}  abstracts: {len(arts)}",
                 f"- Frontier: status={fr.get('status')} relation_edges={fr.get('relation_edges')} "
                 f"scoped={fr.get('scoped_edges')} candidates={fr.get('candidates_generated')} "
                 f"hypotheses={len(H)} testable={len(testable)}",
                 f"- conceptual_frontier (synthetic/analogy): candidates={len((cf or {}).get('candidates') or [])} "
                 f"status={(cf or {}).get('status')}", "",
                 "## Frontier hypotheses (top 10, engine-generated, UNVERIFIED)"]
        for h in H[:10]:
            cites = [c.get("document_id", "") if isinstance(c, dict) else str(c) for c in (h.get("citations") or [])]
            cites = sorted({c.split("-p")[0].replace("src", "") for c in cites})
            lines.append(f"- [{h.get('check',{}).get('lead_status')}] {h.get('text')}  "
                         f"(cites: {', '.join(cites[:4])})")
        if testable:
            lines += ["", "## Testable leads"] + [f"- {h.get('text')} — test: {h.get('falsification_test')}" for h in testable]
        (d / "LOG.md").write_text("\n".join(lines) + "\n")
        (d / "SUMMARY.json").write_text(json.dumps(row, indent=1))
        return row
    except Exception as e:
        row["status"] = f"error: {e!r}"
        (d / "LOG.md").write_text(f"# {slug}\nERROR: {e!r}\n\n{traceback.format_exc()}\n")
        (d / "SUMMARY.json").write_text(json.dumps(row, indent=1))
        return row


def main():
    n = int(_opt("--n", "60"))
    max_seconds = float(_opt("--max-seconds", "45"))
    only = _opt("--only", "")
    topics = [t for t in TOPICS if (not only or t[1] in only.split(","))]
    BASE.mkdir(parents=True, exist_ok=True)
    rows = []
    for i, cfg in enumerate(topics, 1):
        t0 = time.time()
        print(f"[{i}/{len(topics)}] {cfg[1]} (anchor={cfg[2]}, {cfg[3][0]}) ...", flush=True)
        row = run_topic(cfg, n, max_seconds)
        row["seconds"] = round(time.time() - t0, 1)
        rows.append(row)
        print(f"    -> status={row.get('status')} hyps={row.get('frontier_hyps')} "
              f"testable={row.get('testable')} conceptual={row.get('conceptual')} ({row['seconds']}s)", flush=True)
        (BASE / "SUMMARY.json").write_text(json.dumps(rows, indent=1))
    # master markdown table
    hdr = "| field | topic | source | abs | edges | scoped | hyps | testable | conceptual |\n|---|---|---|--:|--:|--:|--:|--:|--:|\n"
    body = "".join(f"| {r.get('field','')} | {r['slug']} | {r.get('source','')} | {r.get('abstracts','')} | "
                   f"{r.get('relation_edges','')} | {r.get('scoped_edges','')} | {r.get('frontier_hyps','')} | "
                   f"{r.get('testable','')} | {r.get('conceptual','')} |\n" for r in rows)
    (BASE / "SUMMARY.md").write_text("# 50-topic engine discovery survey\n\n" + hdr + body)
    print("\nwrote", BASE / "SUMMARY.md")


def _opt(flag, default):
    return sys.argv[sys.argv.index(flag) + 1] if flag in sys.argv else default


if __name__ == "__main__":
    main()
