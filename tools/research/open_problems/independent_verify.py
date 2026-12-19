"""Independent verification oracle -- imports NO cpu_llm code, on purpose.

The engine that proposes a lead must never be the thing that certifies it: a novel claim
self-certified by its author is worthless. This program re-derives every check from first
principles (its own elliptic-curve arithmetic, its own primality, its own iteration) and can only
return verified / refuted / not_checkable, with an explicit bound and a witness.

It can run standalone (demonstrate a check) or against an orchestrator leads file:
    python tools/research/open_problems/independent_verify.py --self-test
    python tools/research/open_problems/independent_verify.py LEADS.json OUT.json [--n 2000000]

Instance checks are NOT proofs of the open conjectures. "Goldbach verified to 2e6" means exactly
that range was checked; a `refuted` result means the pipeline generated a false claim (a useful
catch).
"""
from __future__ import annotations

import json
import sys

assert "cpu_llm" not in sys.modules, "independent verifier must not load the engine"

# ---------------------------------------------------------------- Collatz (3n+1), open
def verify_collatz(limit: int, step_cap: int = 10_000_000) -> dict:
    """Independently check that every n in [1, limit] reaches 1 under the Collatz map."""
    worst_n, worst_steps = 0, 0
    for start in range(1, limit + 1):
        n, steps = start, 0
        while n != 1:
            n = n // 2 if n % 2 == 0 else 3 * n + 1
            steps += 1
            if steps > step_cap:
                return dict(check="collatz_reaches_1", result="refuted", bound=limit,
                            witness=dict(n=start, note=f"exceeded {step_cap} steps without reaching 1"),
                            method="direct iteration of the 3n+1 map")
        if steps > worst_steps:
            worst_n, worst_steps = start, steps
    return dict(check="collatz_reaches_1", result="verified", bound=limit,
                witness=dict(max_stopping_time_n=worst_n, steps=worst_steps),
                method="direct iteration of the 3n+1 map to 1 for every n in range")


# ---------------------------------------------------------------- Goldbach (strong), open
def _sieve(n: int) -> list[int]:
    sieve = bytearray([1]) * (n + 1)
    sieve[0:2] = b"\x00\x00"
    for i in range(2, int(n ** 0.5) + 1):
        if sieve[i]:
            sieve[i * i::i] = bytearray(len(sieve[i * i::i]))
    return sieve


def verify_false_claim_demo(limit: int = 100) -> dict:
    """Integrity demo: the oracle must be able to REFUTE. Check the deliberately FALSE claim
    'every odd number > 5 is a sum of two primes' -- it should find a counterexample."""
    sieve = _sieve(limit)
    for odd in range(7, limit + 1, 2):
        if not any(sieve[p] and sieve[odd - p] for p in range(2, odd // 2 + 1)):
            return dict(check="false_claim[odd>5 = sum of two primes]", result="refuted",
                        bound=limit, witness=dict(counterexample=odd),
                        method="sieve + two-prime search (oracle correctly says NO)")
    return dict(check="false_claim[odd>5 = sum of two primes]", result="verified", bound=limit,
                method="unexpected: no counterexample found")


def verify_goldbach(limit: int) -> dict:
    """Independently check every even n in [4, limit] is a sum of two primes."""
    if limit < 4:
        return dict(check="goldbach_even_sum_two_primes", result="not_checkable", bound=limit,
                    method="needs limit >= 4")
    sieve = _sieve(limit)
    primes = [i for i in range(2, limit + 1) if sieve[i]]
    for even in range(4, limit + 1, 2):
        ok = False
        for p in primes:
            if p > even // 2:
                break
            if sieve[even - p]:
                ok = True
                break
        if not ok:
            return dict(check="goldbach_even_sum_two_primes", result="refuted", bound=limit,
                        witness=dict(even=even), method="sieve + two-prime search")
    return dict(check="goldbach_even_sum_two_primes", result="verified", bound=limit,
                witness=dict(all_even_in_range=[4, limit]), method="sieve + two-prime search")


# ---------------------------------------------------------------- ECDSA nonce reuse, SOLVED (ground truth)
# secp256k1 public domain parameters.
_P = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEFFFFFC2F
_N = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364141
_GX = 0x79BE667EF9DCBBAC55A06295CE870B07029BFCDB2DCE28D959F2815B16F81798
_GY = 0x483ADA7726A3C4655DA4FBFC0E1108A8FD17B448A68554199C47D08FFB10D4B8


def _inv(a, m):
    return pow(a % m, -1, m)


def _add(P, Q):
    if P is None:
        return Q
    if Q is None:
        return P
    if P[0] == Q[0] and (P[1] + Q[1]) % _P == 0:
        return None
    if P == Q:
        lam = (3 * P[0] * P[0]) * _inv(2 * P[1], _P) % _P
    else:
        lam = (Q[1] - P[1]) * _inv((Q[0] - P[0]) % _P, _P) % _P
    x = (lam * lam - P[0] - Q[0]) % _P
    y = (lam * (P[0] - x) - P[1]) % _P
    return (x, y)


def _mul(k, P):
    R, k = None, k % _N
    while k:
        if k & 1:
            R = _add(R, P)
        P = _add(P, P)
        k >>= 1
    return R


def verify_ecdsa_nonce_reuse() -> dict:
    """From scratch: forge a reused-nonce signature pair, recover d, confirm d*G == Q."""
    G = (_GX, _GY)
    d_true = 0x1BD4ED12EF9A3F2B7C0D55AA9911223344556677889900AABBCCDDEEFF012345 % _N
    Q = _mul(d_true, G)                       # public key, the only "given"
    k = 0xDEADBEEFCAFE1234567890ABCDEF00112233445566778899AABBCCDDEEFF0011 % _N
    z1, z2 = 0x1111111111111111, 0x2222222222222222
    r = _mul(k, G)[0] % _N
    s1 = _inv(k, _N) * (z1 + r * d_true) % _N
    s2 = _inv(k, _N) * (z2 + r * d_true) % _N
    # recovery (knows only r, s1, s2, z1, z2, Q):
    k_rec = (z1 - z2) * _inv((s1 - s2) % _N, _N) % _N
    d_rec = (s1 * k_rec - z1) * _inv(r, _N) % _N
    ok = _mul(d_rec, G) == Q
    return dict(check="ecdsa_nonce_reuse_recovery", result="verified" if ok else "refuted",
                bound="secp256k1 (1 instance)", method="from-scratch EC arithmetic; d recovered, d*G==Q",
                witness=dict(recovered_equals_true=bool(d_rec == d_true), dG_equals_Q=bool(ok)))


# ---------------------------------------------------------------- biomedical ABC (Swanson LBD)
# Independent real-world validation table: whether an A-C link discovered by ABC bridging was
# later confirmed OUTSIDE this engine. Citable; curated by hand, not produced by the engine.
_BIOMED_VALIDATION = {
    ("magnesium", "migraine"): "CONFIRMED: Swanson 1988 literature-based discovery; later RCTs; "
                               "magnesium is an established migraine prophylactic (AAN/AHS Level B).",
    ("fish oil", "raynaud"): "CONFIRMED: Swanson 1986 literature-based discovery; dietary fish oil "
                             "benefit in Raynaud's supported by subsequent trials.",
    ("sildenafil", "pulmonary hypertension"): "CONFIRMED: approved therapy (sildenafil/Revatio) for "
                             "pulmonary arterial hypertension via PDE5 inhibition.",
    ("thalidomide", "multiple myeloma"): "CONFIRMED: approved therapy for multiple myeloma "
                             "(anti-angiogenic / immunomodulatory).",
    ("aspirin", "colorectal cancer"): "CONFIRMED: strong evidence; aspirin reduces colorectal cancer "
                             "incidence (USPSTF has recommended it for some adults).",
    ("minoxidil", "hair loss"): "CONFIRMED: approved therapy for androgenetic alopecia "
                             "(repurposed from antihypertensive).",
    ("vitamin c", "common cold"): "REFUTED: large RCTs / Cochrane review find no reduction in common "
                             "cold incidence in the general population (only a minor effect on duration).",
    # --- idiopathic pulmonary fibrosis (IPF): internal positive controls for the forward run ---
    ("pirfenidone", "pulmonary fibrosis"): "CONFIRMED: approved therapy for IPF (anti-fibrotic; reduces "
                             "FVC decline) -- an internal positive control for the IPF forward run.",
    ("nintedanib", "pulmonary fibrosis"): "CONFIRMED: approved therapy for IPF (tyrosine-kinase inhibitor "
                             "of PDGFR/FGFR/VEGFR) -- an internal positive control for the IPF forward run.",
    # --- amyotrophic lateral sclerosis (ALS): internal positive controls for the forward run ---
    ("riluzole", "amyotrophic lateral sclerosis"): "CONFIRMED: approved ALS therapy (anti-glutamatergic; "
                             "modest survival benefit) -- an internal positive control for the ALS run.",
    ("edaravone", "amyotrophic lateral sclerosis"): "CONFIRMED: approved ALS therapy (free-radical "
                             "scavenger / anti-oxidative) -- an internal positive control for the ALS run.",
    # --- glioblastoma (GBM): no curative therapy; bevacizumab is an approved (palliative) control ---
    ("bevacizumab", "glioblastoma"): "CONFIRMED: FDA-approved for recurrent glioblastoma (anti-VEGF / "
                             "anti-angiogenic; improves PFS, not OS) -- an internal positive control.",
}


def _read_json(path):
    try:
        return json.loads(open(path).read())
    except Exception:
        return None


def verify_biomed_abc(lead: dict, problem_dir: str) -> dict:
    """Independently re-check a Swanson ABC bridge: (1) the A-C link is genuinely ABSENT from the
    ingested KB (novelty, not retrieval), (2) every A-B and B-C link is grounded in the seeds,
    (3) cross-reference an external validation table. No engine code is used."""
    import os
    a = str(lead.get("subject", "")).lower().strip()
    c = str(lead.get("object", "")).lower().strip()
    shared = [str(s).lower() for s in (lead.get("shared_intermediates") or [])]
    sources = _read_json(os.path.join(problem_dir, "sources.json")) or []
    seeds = _read_json(os.path.join(problem_dir, "seeds.json")) or []
    # (1) novelty: no single KB statement nor seed edge directly links A and C
    text_blobs = [p.lower() for doc in sources for p in doc.get("paragraphs", [])]
    direct_in_text = any(a in t and c in t for t in text_blobs)
    direct_in_seeds = any({str(e["subject"]).lower(), str(e["object"]).lower()} == {a, c} for e in seeds)
    novel = not (direct_in_text or direct_in_seeds)
    # (2) grounding: each shared B has an A-B edge and a B-C edge in the seeds
    seed_pairs = {frozenset((str(e["subject"]).lower(), str(e["object"]).lower())) for e in seeds}
    grounded = [b for b in shared if frozenset((a, b)) in seed_pairs and frozenset((b, c)) in seed_pairs]
    chain_ok = len(grounded) >= 2
    # (3) external validation (independent of the engine); tolerant name match
    external = "UNVALIDATED: a research hypothesis; requires preclinical/clinical validation. Not medical advice."
    for (ka, kc), val in _BIOMED_VALIDATION.items():
        if ((ka in a or a in ka) and (kc in c or c in kc)) or ((ka in c or c in ka) and (kc in a or a in kc)):
            external = val
            break
    result = "verified_structure" if (novel and chain_ok) else "refuted" if not chain_ok else "not_novel"
    return dict(check=f"biomed_abc[{a} -> {c}]", result=result,
                novel_vs_kb=novel, grounded_intermediates=grounded, n_grounded=len(grounded),
                external_validation=external,
                method="independent re-read of KB + seeds; ABC structure + novelty + external table")


# ---------------------------------------------------------------- lead matching
_DOMAINS = {
    "collatz": ("collatz", "3n+1", "3n + 1", "hailstone", "stopping time"),
    "goldbach": ("goldbach", "sum of two primes", "even number"),
    "ecdsa": ("nonce_reuse", "nonce reuse", "biased_nonce", "private_key", "hidden_number_problem", "ecdsa"),
}


def _domain_of(lead) -> str | None:
    blob = " ".join(str(lead.get(k, "")) for k in ("subject", "relation", "object", "text")).lower()
    for dom, keys in _DOMAINS.items():
        if any(key in blob for key in keys):
            return dom
    return None


def verify_leads(leads_path: str, out_path: str, limit: int) -> dict:
    data = json.loads(open(leads_path).read())
    leads = data.get("leads") or data.get("claims") or []
    domains = {d for d in (_domain_of(l) for l in leads) if d}
    checks = {}
    if "collatz" in domains:
        checks["collatz"] = verify_collatz(min(limit, 200_000))      # iteration is per-n; keep bounded
    if "goldbach" in domains:
        checks["goldbach"] = verify_goldbach(limit)
    if "ecdsa" in domains:
        checks["ecdsa"] = verify_ecdsa_nonce_reuse()
    import os
    problem_dir = os.path.dirname(os.path.abspath(leads_path))
    annotated = []
    for l in leads:
        if "abc_bridge" in (l.get("routes") or []) or l.get("shared_intermediates"):
            annotated.append(dict(text=l.get("text"), domain="biomed_abc",
                                  independent=verify_biomed_abc(l, problem_dir)))
            continue
        dom = _domain_of(l)
        annotated.append(dict(text=l.get("text"), domain=dom,
                              independent=checks.get(dom, dict(result="not_checkable"))))
    report = dict(source=leads_path, independent_verifier="no cpu_llm import", limit=limit,
                  domain_checks=checks, leads=annotated)
    open(out_path, "w").write(json.dumps(report, indent=2))
    return report


if __name__ == "__main__":
    if "--self-test" in sys.argv:
        print(json.dumps([verify_collatz(50_000), verify_goldbach(1_000_000),
                          verify_ecdsa_nonce_reuse(), verify_false_claim_demo()], indent=2))
    else:
        args = [a for a in sys.argv[1:] if not a.startswith("--")]
        n = 2_000_000
        if "--n" in sys.argv:
            n = int(sys.argv[sys.argv.index("--n") + 1])
        rep = verify_leads(args[0], args[1], n)
        for dom, c in rep["domain_checks"].items():
            print(f"[{dom}] {c['result']} (bound={c.get('bound')}) :: {c['check']}")
        print("wrote", args[1])
