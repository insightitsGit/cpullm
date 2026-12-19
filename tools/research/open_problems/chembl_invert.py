"""INVERTED discovery: data-driven drug list from ChEMBL, not the LLM's memory.

The earlier forward runs were limited by *my* hand-picked drug lists (biased toward famous drugs, which are
already studied). This inverts the search to remove that bias:

  1. Fix a set of established GBM driver TARGETS (real oncology; target->disease asserted).
  2. For each target, pull EVERY approved drug with a known mechanism of action against it FROM ChEMBL
     (drug->target edges are real database facts, not recalled by an LLM).
  3. Keep approved drugs that hit >=2 distinct GBM targets (a multi-mechanism ABC bridge).
  4. Rank by PubMed novelty -- an approved drug hitting >=2 GBM targets but with ~0 glioblastoma papers is
     a GENUINELY under-explored, mechanistically-grounded repurposing hypothesis.
  5. Grade each with the independent oracle (no engine import).

HONESTY. target->GBM links are established-biology assertions; drug->target links are ChEMBL mechanism
facts (in vitro / pharmacological activity). "Hits a target" does NOT mean the drug reaches a brain tumor
(blood-brain-barrier penetrance is a separate, decisive gate) nor that it helps -- these are UNVALIDATED
research hypotheses for expert triage, not medical advice. No user identity/email is sent to any service.

usage: python tools/research/open_problems/chembl_invert.py
"""
from __future__ import annotations
import json, os, time, sys, urllib.parse, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "output" / "open_problems" / "chembl_gbm"
CHEMBL = "https://www.ebi.ac.uk/chembl/api/data"
EUTILS = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi"
TOOL = "cpullm-research"
DISEASE = "glioblastoma"
NOVELTY_MAX = int(os.environ.get("NOVELTY_MAX", "5"))

# salt / ester / hydrate words to strip so the PubMed novelty query uses the base INN, not the salt form
_SALT = ("hydrochloride", "dihydrochloride", "hydrobromide", "mesylate", "maleate", "s-malate", "malate",
         "citrate", "sulfate", "sulphate", "phosphate", "fumarate", "succinate", "tartrate", "acetate",
         "sodium", "potassium", "calcium", "besylate", "tosylate", "dimaleate", "hydrate", "monohydrate",
         "disodium", "trihydrate", "fosfate", "ditosylate", "lactate", "bromide")


def base_name(name: str) -> str:
    toks = name.lower().replace(",", " ").split()
    toks = [t for t in toks if t not in _SALT]
    return " ".join(toks).strip() or name.lower()

# established GBM driver targets (gene -> ChEMBL target id), each a recognised glioblastoma driver
TARGETS = {
    "EGFR": "CHEMBL203", "VEGFR2": "CHEMBL279", "PDGFRA": "CHEMBL2007",
    "MET": "CHEMBL3717", "mTOR": "CHEMBL2842", "PI3Ka": "CHEMBL4005", "CDK4": "CHEMBL331",
}


def _get(url, cache):
    if url in cache:
        return cache[url]
    for attempt in range(4):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": TOOL})
            with urllib.request.urlopen(req, timeout=40) as r:
                out = json.loads(r.read().decode())
                cache[url] = out
                time.sleep(0.25)
                return out
        except Exception as e:
            if attempt == 3:
                print(f"  ! GET failed: {url[:80]} :: {e}", file=sys.stderr)
                return {}
            time.sleep(1.5 * (attempt + 1))


def pubmed_count(term, cache):
    key = "PM::" + term
    if key in cache:
        return cache[key]
    q = urllib.parse.urlencode(dict(db="pubmed", term=term, retmax=0, retmode="json", tool=TOOL))
    for attempt in range(4):
        try:
            with urllib.request.urlopen(f"{EUTILS}?{q}", timeout=30) as r:
                n = int(json.loads(r.read().decode())["esearchresult"].get("count", 0))
                cache[key] = n
                time.sleep(0.4)
                return n
        except Exception:
            if attempt == 3:
                return -1
            time.sleep(1.5 * (attempt + 1))


def main():
    sys.path.insert(0, str(ROOT / "tools" / "research" / "open_problems"))
    from independent_verify import verify_biomed_abc
    OUT.mkdir(parents=True, exist_ok=True)
    cpath = OUT / "chembl_cache.json"
    cache = json.loads(cpath.read_text()) if cpath.exists() and not os.environ.get("REFRESH") else {}

    # 1-2. drug -> targets, from ChEMBL mechanism table (approved drugs only)
    drug_targets, drug_name = {}, {}
    for gene, tid in TARGETS.items():
        offset = 0
        while True:
            d = _get(f"{CHEMBL}/mechanism.json?target_chembl_id={tid}&limit=1000&offset={offset}", cache)
            mechs = d.get("mechanisms", [])
            for m in mechs:
                mid = m.get("molecule_chembl_id")
                if mid:
                    drug_targets.setdefault(mid, set()).add(gene)
            if len(mechs) < 1000:
                break
            offset += 1000
    # names + approval phase (batch)
    ids = list(drug_targets)
    approved = {}
    for i in range(0, len(ids), 40):
        batch = ",".join(ids[i:i + 40])
        d = _get(f"{CHEMBL}/molecule.json?molecule_chembl_id__in={batch}&limit=40&only=molecule_chembl_id,pref_name,max_phase", cache)
        for mol in d.get("molecules", []):
            mid, name, phase = mol.get("molecule_chembl_id"), mol.get("pref_name"), mol.get("max_phase")
            if name and str(phase) in ("4", "4.0"):   # approved for some indication -> repurposable
                approved[mid] = base_name(name)
    cpath.write_text(json.dumps(cache, indent=1))

    # 3. approved drugs hitting >=2 distinct GBM targets
    multi = {approved[mid]: sorted(drug_targets[mid]) for mid in approved if len(drug_targets[mid]) >= 2}

    # build KB artifacts for the independent oracle (drug--target real; target--disease asserted)
    seeds, paras = [], []
    for drug, genes in multi.items():
        for g in genes:
            seeds.append(dict(subject=drug, relation="inhibits", object=g, conditions=["chembl-moa"]))
            paras.append(f"{drug.capitalize()} inhibits {g}.")
    for g in TARGETS:
        seeds.append(dict(subject=g, relation="drives", object=DISEASE, conditions=["gbm-driver"]))
        paras.append(f"{g} drives {DISEASE}.")
    (OUT / "seeds.json").write_text(json.dumps(seeds, indent=1))
    (OUT / "sources.json").write_text(json.dumps([{"name": "ChEMBL+GBM KB", "paragraphs": paras}], indent=1))

    # 4-5. novelty + independent oracle
    rows = []
    for drug, genes in multi.items():
        n = pubmed_count(f'"{drug}"[tiab] AND "{DISEASE}"[tiab]', cache)
        lead = dict(subject=drug, object=DISEASE, shared_intermediates=genes)
        v = verify_biomed_abc(lead, str(OUT))
        rows.append(dict(drug=drug, targets=genes, n_targets=len(genes), gbm_papers=n,
                         oracle=v["result"], grounded=v["n_grounded"],
                         under_explored=(0 <= n < NOVELTY_MAX)))
    cpath.write_text(json.dumps(cache, indent=1))
    rows.sort(key=lambda r: (r["gbm_papers"] if r["gbm_papers"] >= 0 else 1e9, -r["n_targets"]))

    under = [r for r in rows if r["under_explored"] and r["grounded"] >= 2]
    summary = dict(disease=DISEASE, targets=TARGETS,
                   approved_multitarget_drugs=len(multi),
                   under_explored_grounded_leads=len(under),
                   novelty_threshold=NOVELTY_MAX, ranked=rows,
                   disclaimer=("drug->target = ChEMBL in-vitro/pharmacological MoA; target->GBM = established "
                               "driver biology. Hitting a target != reaching a brain tumor (BBB is a separate "
                               "gate). Leads are UNVALIDATED research hypotheses, not medical advice."))
    (OUT / "INVERTED.json").write_text(json.dumps(summary, indent=2))

    print(f"ChEMBL inverted search on {DISEASE}: {len(multi)} approved drugs hit >=2 of {len(TARGETS)} GBM targets")
    print(f"under-explored (<{NOVELTY_MAX} GBM papers, >=2 grounded targets): {len(under)}")
    print("\n  least-studied, multi-target, approved drugs (candidate under-explored leads):")
    for r in rows[:20]:
        flag = "  <== UNDER-EXPLORED" if (r["under_explored"] and r["grounded"] >= 2) else ""
        print(f"    {r['drug']:26s} targets={r['n_targets']} {','.join(r['targets']):28s} gbm_papers={r['gbm_papers']:<5}{flag}")
    print("\nwrote", OUT / "INVERTED.json")


if __name__ == "__main__":
    main()
