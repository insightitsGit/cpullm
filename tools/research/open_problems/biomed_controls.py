"""Measure the ABC-bridge rediscovery rate on held-out, independently-validated repurposings.

For each case we build a KB of A-B and B-C mechanism facts with the direct A-C link REMOVED, run the
full consumption layer (orchestrate_discovery.py), then the independent oracle (independent_verify.py,
no engine import). We record whether the held-out A-C link was rediscovered, at what rank, and what
the external validation table says (CONFIRMED / REFUTED / UNVALIDATED).

Sensitivity = rediscovered CONFIRMED cases / CONFIRMED cases. The REFUTED case is a specificity probe:
the bridge should still fire structurally, but the oracle must report the real-world refutation.

usage: python tools/research/open_problems/biomed_controls.py
"""
from __future__ import annotations
import json, os, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
BASE = ROOT / "output" / "open_problems" / "biomed_controls"
PY = sys.executable
ORCH = str(ROOT / "tools" / "research" / "orchestrate_discovery.py")
VERIFY = str(ROOT / "tools" / "research" / "open_problems" / "independent_verify.py")

# (case, A, C, [intermediates]) -- each intermediate B gives an A-B and a B-C fact. A-C never stated.
CASES = [
    ("magnesium_migraine", "magnesium", "migraine",
     ["vasospasm", "platelet aggregation", "serotonin", "calcium channel"]),
    ("fishoil_raynaud", "fish oil", "raynaud",
     ["blood viscosity", "platelet aggregation", "vasodilation"]),
    ("sildenafil_pah", "sildenafil", "pulmonary hypertension",
     ["pde5", "cgmp", "vasodilation"]),
    ("thalidomide_myeloma", "thalidomide", "multiple myeloma",
     ["angiogenesis", "tnf alpha", "immune modulation"]),
    ("aspirin_crc", "aspirin", "colorectal cancer",
     ["cox2", "inflammation", "prostaglandins"]),
    ("minoxidil_hairloss", "minoxidil", "hair loss",
     ["vasodilation", "potassium channel", "blood flow"]),
    # specificity probe -- bridge fires, but the real-world outcome is REFUTED:
    ("vitaminc_cold", "vitamin c", "common cold",
     ["immune function", "oxidative stress", "antioxidant capacity"]),
]


def write_case(case, a, c, mids):
    d = BASE / case
    d.mkdir(parents=True, exist_ok=True)
    ab = [f"{a.capitalize()} affects {b}." for b in mids]
    bc = [f"{b.capitalize()} affects {c}." for b in mids]
    (d / "sources.json").write_text(json.dumps([
        {"name": f"{a} mechanisms (A-B)", "paragraphs": ab},
        {"name": f"{c} mechanisms (B-C)", "paragraphs": bc}], indent=1))
    seeds = [dict(subject=a, relation="affects", object=b, conditions=["A-B"]) for b in mids] + \
            [dict(subject=b, relation="affects", object=c, conditions=["B-C"]) for b in mids]
    (d / "seeds.json").write_text(json.dumps(seeds, indent=1))
    return d


def run_case(case, a, c, mids):
    d = write_case(case, a, c, mids)
    env = dict(os.environ, CPU_LLM_FOUNDATION_MODE="query", CPU_LLM_CONDITION_BINDING="1")
    out = d / "orchestrated-run.json"
    # full consumption layer (ingest is unnecessary: ABC bridge works from seeds; generators add 0 here)
    subprocess.run([PY, ORCH, "--seeds", str(d / "seeds.json"), str(ROOT / "output/open_problems/biomed/state"),
                    "biomed", str(out), c, a], env=env, cwd=ROOT, check=True,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    ver = d / "verification.json"
    subprocess.run([PY, VERIFY, str(out), str(ver)], cwd=ROOT, check=True,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    leads = json.loads(out.read_text())["leads"]
    # rank of the held-out A->C bridge among all leads
    rank, target = None, None
    for i, l in enumerate(leads, 1):
        s, o = str(l.get("subject", "")).lower(), str(l.get("object", "")).lower()
        if "abc_bridge" in (l.get("routes") or []) and {s, o} == {a.lower(), c.lower()}:
            rank, target = i, l
            break
    vres = {}
    for ann in json.loads(ver.read_text())["leads"]:
        iv = ann.get("independent", {})
        if iv.get("check", "").startswith("biomed_abc[") and a.lower() in iv["check"] and c.lower() in iv["check"]:
            vres = iv
            break
    return dict(case=case, a=a, c=c, surfaced=rank is not None, rank=rank,
                shared=(target or {}).get("shared_intermediates"),
                oracle=vres.get("result"), novel=vres.get("novel_vs_kb"),
                external=vres.get("external_validation", "")[:80])


def main():
    rows = [run_case(*c) for c in CASES]
    confirmed = [r for r in rows if "CONFIRMED" in (r["external"] or "")]
    rediscovered = [r for r in confirmed if r["surfaced"]]
    summary = dict(cases=len(rows), confirmed_positives=len(confirmed),
                   rediscovered=len(rediscovered),
                   rediscovery_rate=round(len(rediscovered) / max(1, len(confirmed)), 3),
                   ranked_first=sum(1 for r in rediscovered if r["rank"] == 1),
                   rows=rows)
    (BASE / "REDISCOVERY.json").write_text(json.dumps(summary, indent=2))
    print(f"rediscovery rate (CONFIRMED positives): {summary['rediscovered']}/{summary['confirmed_positives']} "
          f"= {summary['rediscovery_rate']}  ({summary['ranked_first']} ranked #1)")
    for r in rows:
        print(f"  {r['case']:22s} surfaced={r['surfaced']} rank={r['rank']} oracle={r['oracle']} "
              f"novel={r['novel']} :: {r['external']}")
    print("wrote", BASE / "REDISCOVERY.json")


if __name__ == "__main__":
    main()
