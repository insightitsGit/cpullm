"""FORWARD run: generate repurposing HYPOTHESES for idiopathic pulmonary fibrosis (IPF).

Unlike the held-out controls (which hide a KNOWN answer and measure rediscovery), this is a genuine
forward use: the KB states agent->mechanism and mechanism->disease facts but NO agent->IPF link, and the
Swanson ABC bridge proposes agent->IPF repurposing candidates. The two approved IPF drugs (pirfenidone,
nintedanib) are left in as INTERNAL POSITIVE CONTROLS: a method that works should rediscover them with a
strong bridge. Every other bridge is a forward candidate the independent oracle stamps UNVALIDATED.

HONESTY / PROVENANCE. The KB below is a CURATED, ILLUSTRATIVE set of standard textbook IPF pathobiology
and general pharmacology mechanism associations, assembled for a METHODOLOGY demonstration. It is not
primary-sourced (no DOIs), it is not exhaustive, and the mechanism links must be checked against primary
literature by a domain expert before any weight is placed on a candidate. Nothing here is medical advice,
a treatment recommendation, or a validated claim. Forward candidates are research hypotheses for expert
triage only. The engine proposes; it never certifies -- certification would need preclinical/clinical work.

Pure edge logic + the independent oracle; no engine, no DB. Deterministic.

usage: python tools/research/open_problems/biomed_forward.py
"""
from __future__ import annotations
import json, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools" / "research"))
sys.path.insert(0, str(ROOT / "tools" / "research" / "open_problems"))
from orchestrate_discovery import _abc_bridges
from independent_verify import verify_biomed_abc

DISEASE = "pulmonary fibrosis"
OUT = ROOT / "output" / "open_problems" / "biomed_forward"

# mechanism drivers of IPF (each is a mechanism -> disease fact); standard pathobiology
DISEASE_DRIVERS = [
    "tgf-beta signaling", "fibroblast proliferation", "oxidative stress",
    "epithelial mesenchymal transition", "collagen deposition", "pdgf signaling",
    "fgf signaling", "cellular senescence", "autophagy", "alveolar epithelial injury",
    "inflammation",
]

# agent -> its mechanism targets (A -> B facts). Approved IPF drugs marked as controls in comments.
AGENTS = {
    "pirfenidone": ["tgf-beta signaling", "oxidative stress", "fibroblast proliferation", "collagen deposition"],  # control
    "nintedanib": ["pdgf signaling", "fibroblast proliferation", "fgf signaling", "vegf signaling"],               # control
    "metformin": ["tgf-beta signaling", "oxidative stress", "fibroblast proliferation", "ampk pathway"],
    "rapamycin": ["mtor signaling", "fibroblast proliferation", "cellular senescence", "autophagy"],
    "simvastatin": ["oxidative stress", "epithelial mesenchymal transition", "inflammation"],
    "losartan": ["tgf-beta signaling", "collagen deposition", "inflammation"],
    "quercetin": ["cellular senescence", "oxidative stress", "inflammation"],
    "spironolactone": ["inflammation", "collagen deposition"],
    "n-acetylcysteine": ["oxidative stress"],   # single shared driver -> below >=2 threshold (negative control)
}
CONTROLS = {"pirfenidone", "nintedanib"}


def build_kb():
    OUT.mkdir(parents=True, exist_ok=True)
    edges, seeds, paras = [], [], []

    def link(x, y, tag, verb):
        edges.append(dict(subject=x, object=y))
        seeds.append(dict(subject=x, relation="affects", object=y, conditions=[tag]))
        paras.append(f"{x.capitalize()} {verb} {y}.")

    for b in DISEASE_DRIVERS:
        link(b, DISEASE, "B-C", "drives")
    for a, mids in AGENTS.items():
        for b in mids:
            link(a, b, "A-B", "modulates")
    (OUT / "sources.json").write_text(json.dumps([{"name": "IPF illustrative mechanism KB", "paragraphs": paras}], indent=1))
    (OUT / "seeds.json").write_text(json.dumps(seeds, indent=1))
    return edges


def main():
    edges = build_kb()
    bridges = _abc_bridges(edges)
    # keep only agent <-> disease bridges (ignore mechanism-mechanism / agent-agent co-occurrence bridges)
    agent_bridges = [b for b in bridges
                     if {b["subject"], b["object"]} & {DISEASE}
                     and ({b["subject"], b["object"]} - {DISEASE}) <= set(AGENTS)]
    agent_bridges.sort(key=lambda b: b["score"], reverse=True)

    results = []
    for b in agent_bridges:
        agent = next(iter({b["subject"], b["object"]} - {DISEASE}))
        # orient the lead agent -> disease for the oracle
        lead = dict(b, subject=agent, object=DISEASE)
        v = verify_biomed_abc(lead, str(OUT))
        results.append(dict(agent=agent, is_control=agent in CONTROLS,
                            n_shared=len(b["shared_intermediates"]), shared=b["shared_intermediates"],
                            oracle=v["result"], novel_vs_kb=v["novel_vs_kb"],
                            status=("CONFIRMED" if "CONFIRMED" in v["external_validation"]
                                    else "UNVALIDATED"),
                            external=v["external_validation"]))

    controls = [r for r in results if r["is_control"]]
    forward = [r for r in results if not r["is_control"]]
    control_rediscovered = [r for r in controls if r["status"] == "CONFIRMED" and r["oracle"] == "verified_structure"]
    # negative control: NAC shares only 1 driver -> must NOT appear as a bridge
    nac_bridged = any(r["agent"] == "n-acetylcysteine" for r in results)

    summary = dict(
        disease=DISEASE,
        controls_total=len(controls), controls_rediscovered=len(control_rediscovered),
        negative_control_nac_bridged=nac_bridged,   # expected False (1 shared driver, below threshold)
        forward_candidates=len(forward),
        forward_all_unvalidated=all(r["status"] == "UNVALIDATED" for r in forward),
        ranked=results,
        disclaimer=("Illustrative curated KB for methodology demonstration. Forward candidates are "
                    "UNVALIDATED research hypotheses for expert triage against primary literature. "
                    "Not medical advice; no treatment recommendation."),
    )
    (OUT / "FORWARD.json").write_text(json.dumps(summary, indent=2))

    print(f"IPF forward run -- controls rediscovered: {len(control_rediscovered)}/{len(controls)} "
          f"(pirfenidone/nintedanib); NAC negative control bridged: {nac_bridged} (want False)")
    print(f"forward candidates (all UNVALIDATED = {summary['forward_all_unvalidated']}):")
    for r in sorted(forward, key=lambda r: r["n_shared"], reverse=True):
        print(f"  {r['agent']:16s} shared={r['n_shared']} via {', '.join(r['shared'])}  [{r['status']}]")
    print("wrote", OUT / "FORWARD.json")


if __name__ == "__main__":
    main()
