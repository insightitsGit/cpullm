"""Gather every close guess into one documented table (guess | type | method | log | result) and list the
candidate attacks we could build next. Reads the guess-engine receipt; writes a Markdown catalog + JSON.

Run: python tools/research/ecdsa/catalog.py   (no Appliance / Postgres needed -- it reads the receipt).
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
GRAPH = ROOT / "output" / "ecdsa" / "graph"


def kind_of(g):
    v = g["verification"]
    if v.get("verified"):
        return "number: recovers the private key d (an actual integer), given its precondition"
    if g["verdict"] in ("supported", "contested"):
        return "algorithm/mechanism: a grounded attack path, no executable recovery wired"
    return "rejected: the gated logic vetoed or found no grounded chain"


def result_of(g):
    v = g["verification"]
    if v.get("verified"):
        tail = f"; mitigation exists ({', '.join(g['contested'])})" if g.get("contested") else ""
        return (f"VERIFIED  d·G==Q True, d={v.get('recovered_d','')[:16]}…  "
                f"(needs: {v.get('precondition','?')}{tail})")
    if g["verdict"] == "contested":
        return f"contested — grounded, but a KB defense undermines: {', '.join(g.get('contested', []))}"
    if g["verdict"] == "supported":
        plan = v.get("plan", "")
        return f"supported (not yet executable){'; ' + plan if plan else ''}"
    return f"against — {g['why']}"


def main():
    receipt = json.loads((GRAPH / "guess-engine.json").read_text())
    guesses = receipt["guesses"]
    order = {"supported": 0, "contested": 1}
    guesses.sort(key=lambda g: (not g["verification"].get("verified"),
                                order.get(g["verdict"], 2), g["hops"], g["subject"]))

    rows = []
    for g in guesses:
        v = g["verification"]
        method = v.get("test", "—")
        log = f"order {'>'.join(g['order'])}; gate={g['gate']}; support={g['support']}; opposing={g['opposing']}"
        path = " → ".join(g["path"]) if g["path"] else "(no grounded path)"
        rows.append(dict(subject=g["subject"], hops=g["hops"], path=path,
                         type=kind_of(g), verdict=g["verdict"], verified=bool(v.get("verified")),
                         method=method, log=log, result=result_of(g)))

    n_ver = sum(r["verified"] for r in rows)
    n_sup = sum(r["verdict"] == "supported" for r in rows)
    n_con = sum(r["verdict"] == "contested" for r in rows)
    n_against = sum(r["verdict"] == "against" for r in rows)
    n_grounded = n_sup + n_con

    md = []
    md.append("# Close-guess catalog — ECDSA / ECDLP private-key recovery\n")
    md.append(f"Goal: **{receipt['goal']}**  ·  KB namespace: `{receipt['namespace']}`  ·  "
              f"`index_write={receipt['index_write']}`  ·  every row stays an `UNVERIFIED_HYPOTHESIS` "
              f"until a deterministic recovery flips it to VERIFIED.\n")
    md.append(f"**{len(rows)} close guesses** (all graph-connected to the goal, reverse-BFS radius 4). "
              f"Gated 18-node logic: **{n_grounded} grounded** "
              f"({n_sup} supported + {n_con} contested) · **{n_against} against**. "
              f"**{n_ver} VERIFIED** by an executable recovery against `d·G == Q`.\n")
    md.append("Verdicts: **supported** = grounded chain, no mitigated step; **contested** = grounded, but a "
              "KB defense undermines a step on the path (still executes when its precondition holds); "
              "**against** = the entry node is directly defeated or no grounded chain exists.\n")

    md.append("## Are these numbers or algorithms?\n")
    md.append("- The guesses are **attack mechanisms (algorithms)**, each with a precondition — not a general "
              "numeric break of the discrete-log problem.\n"
              "- Two of them produce an **actual number** — the recovered private key `d` — but only when "
              "their precondition holds (a reused nonce, or biased/leaked nonces). On a correct signature "
              "with a fresh uniform nonce they yield nothing.\n"
              "- The rest are algorithm-level paths the KB grounds but this engine does not execute (no number "
              "comes out), or mechanisms the logic rejected.\n"
              "- **None breaks the ECDLP.** The two that give a number need the signer to have made a mistake.\n")

    md.append("## All close guesses\n")
    md.append("| # | guess (entry node) | hops | type | execution method | log (dynamic logic) | result |")
    md.append("|---|---|---|---|---|---|---|")
    for i, r in enumerate(rows, 1):
        md.append(f"| {i} | `{r['subject']}` | {r['hops']} | {r['type'].split(':')[0]} | {r['method']} "
                  f"| {r['log']} | {r['result']} |")
    md.append("")

    md.append("### Verified mechanisms — the full chain for each\n")
    for r in rows:
        if r["verified"]:
            md.append(f"- **{r['subject']}** — {r['path']}")
    md.append("")

    md.append("## The 5 candidate attacks — all BUILT and verified\n")
    md.append("Each is a *close* guess (graph-connected to recovery). All five are now implemented and recover "
              "the key exactly on their target (synthetic secp256k1 for DFA / few-bit HNP; toy curves for the "
              "other three, which are blocked on secp256k1 for the reasons noted).\n")
    for c in CANDIDATES:
        md.append(f"### {c['n']}. {c['name']}  ·  *{c['entry']}*  — **{c['status']}**")
        md.append(f"- **Mechanism:** {c['mechanism']}")
        md.append(f"- **Execution method{'' if c['status']=='BUILT' else ' we would build'}:** {c['build']}")
        md.append(f"- **Verification test:** {c['test']}")
        md.append(f"- **Gives a number on secp256k1?** {c['secp']}")
        md.append("")

    out_md = GRAPH / "close-guesses.md"
    out_md.write_text("\n".join(md))
    (GRAPH / "close-guesses.json").write_text(json.dumps(
        dict(schema="close-guess-catalog-v1", goal=receipt["goal"], total=len(rows),
             supported=n_sup, verified=n_ver, rows=rows, candidates=CANDIDATES), indent=2))

    print(f"{len(rows)} guesses | {n_sup} supported | {n_ver} verified")
    print(f"Catalog : {out_md}")
    print(f"JSON    : {GRAPH / 'close-guesses.json'}")


CANDIDATES = [
    dict(n=1, name="Differential fault analysis (DFA)", entry="Fault injection / signature fault",
         status="BUILT",
         mechanism="A correct signature with nonce k and a faulty one whose nonce is k+e for a known/bounded "
                   "e give the key from one linear equation: d = (h2 − s2·s1⁻¹·h1 − s2·e)/(s2·s1⁻¹·r1 − r2).",
         build="tools/research/ecdsa/dfa.py — synthetic correct+faulty signatures; recovers d with e known, "
               "or by searching a bounded e and checking each against the curve. Verified exact (receipt dfa.json).",
         test="recovered d satisfies d·G == Q on the synthetic instance",
         secp="Yes, IF the signer can be glitched — it is an implementation fault, not a curve weakness."),
    dict(n=2, name="Invalid-curve / small-subgroup attack", entry="Invalid curve attacks",
         status="BUILT",
         mechanism="Feed points on curves E(a, b') sharing the addition law to a static-ECDH oracle that "
                   "skips on-curve validation; d mod small primes leaks via small-order points, CRT recovers d.",
         build="tools/research/ecdsa/weak_attacks.py invalid_curve_attack — toy oracle, harvests small-order "
               "points, CRT. Verified exact on a toy curve (receipt weak-attacks.json).",
         test="recovered d satisfies d·G == Q",
         secp="Only against an implementation that fails to validate input points; secp256k1 itself is fine."),
    dict(n=3, name="Pohlig–Hellman on a smooth-order curve", entry="smooth group order / Pohlig Hellman",
         status="BUILT",
         mechanism="If the group order factors into small primes, solve the discrete log independently in "
                   "each small subgroup (BSGS) and CRT the results.",
         build="tools/research/ecdsa/weak_attacks.py pohlig_hellman — per-prime-power subgroup DLP + CRT. "
               "Verified exact on a smooth-order toy curve (receipt weak-attacks.json).",
         test="recovered d satisfies d·G == Q on the toy curve",
         secp="No — secp256k1 has prime order, so Pohlig–Hellman does not apply. Demonstrable only on weak "
              "parameters."),
    dict(n=4, name="Pollard's rho on toy parameters", entry="Pollard rho → collision → discrete logarithm",
         status="BUILT",
         mechanism="Generic sqrt-time collision search for the discrete log; feasible only at small bit sizes.",
         build="tools/research/ecdsa/weak_attacks.py pollard_rho — Floyd cycle detection, 3-way iterating "
               "map, on a prime-order toy curve. Verified exact (receipt weak-attacks.json).",
         test="recovered d satisfies d·G == Q on the toy curve",
         secp="No — at 256-bit the ~2^128 work is infeasible; the engine would hit the bound and report the "
              "wall. Verifiable on toy curves only."),
    dict(n=5, name="HNP with few leaked bits (real-world regime)", entry="biased nonces / partial nonce leakage",
         status="BUILT",
         mechanism="The HNP attack pushed to the realistic case: a few leaked bits per nonce over many "
                   "signatures, which needs a stronger lattice reducer than the pure-Python LLL.",
         build="tools/research/ecdsa/hnp_fewbits.py — hnp_lattice.reduce_lattice now uses fpylll LLL+BKZ when "
               "installed (falling back to the exact LLL). Verified exact down to a few leaked MSBs per nonce "
               "over dozens of signatures (receipt hnp-fewbits.json).",
         test="recovered d satisfies d·G == Q (same check; only the reducer changes)",
         secp="Yes — a real attack on secp256k1 whenever nonces are even slightly biased (the Minerva / "
              "LadderLeak class)."),
]


if __name__ == "__main__":
    main()
