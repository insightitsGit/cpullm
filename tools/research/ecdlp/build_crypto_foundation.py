"""Feed a cryptography block into the semantic foundation (research seed, not fact).

The bundled semantic_foundation.json ships a film/physics pilot seed; it has no crypto concepts, so on
ECDLP terms the typed layer abstains. This appends a cryptography concept/predicate/edge/rule block so the
foundation can TYPE and DISAMBIGUATE elliptic-curve terms (stop the hub-token collisions) and carry the real
attack taxonomy as typed, grounded structure -- including the genuine classical foothold:

    index calculus  --requires-->  summation polynomial / point decomposition  --requires-->  Grobner basis,
    and  ECDLP  --resists-->  index calculus  over a PRIME field (the distinction that keeps secp256k1 safe).

Everything is labelled research seed: concepts/edges are candidate_template, rules are draft_rule. This encodes
KNOWN cryptography, cited to the literature in the write-up; it invents nothing and breaks nothing.

Idempotent: re-running replaces the crypto block (entries tagged domain="cryptography").

usage: python tools/research/ecdlp/build_crypto_foundation.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
DATA = ROOT / "src" / "cpu_llm" / "data" / "semantic_foundation.json"
TAG = "cryptography"


def C(cid, aliases, definition, context=None):
    c = dict(id=cid, aliases=aliases, definition=definition, domain=TAG, status="research_seed")
    if context:
        c["context"] = context
    return c


def P(pid, subject, object_, inverse, aliases, family, templates=()):
    # extraction_templates authorize a reviewed-in-code regex (see
    # semantic_foundation.source_claims) to emit source_stated claims for this
    # predicate; data can never supply the regex itself.
    return dict(id=pid, subject=subject, object=object_, inverse=inverse, aliases=aliases,
                family=family, domain=TAG, extraction_templates=list(templates))


def E(s, p, o, conditions):
    return dict(subject=s, predicate=p, object=o, conditions=conditions,
                status="candidate_template", domain=TAG)


def R(rid, concepts, formula, conditions):
    return dict(id=rid, concepts=concepts, formula=formula, conditions=conditions,
                units="", status="draft_rule", domain=TAG)


CONCEPTS = [
    C("elliptic_curve", ["elliptic curve", "curve E", "EC"], "A genus-1 curve with a group law on its points over a field."),
    C("ecdlp", ["ECDLP", "elliptic curve discrete logarithm problem", "elliptic curve discrete logarithm",
                "discrete logarithm on an elliptic curve"], "Given P and Q=kP on an elliptic curve, recover the integer k."),
    C("finite_field", ["finite field", "Galois field", "GF"], "A field with finitely many elements."),
    C("prime_field", ["prime field", "F_p", "GF(p)", "prime-order field"], "A finite field of prime order p (secp256k1's base field)."),
    C("extension_field", ["extension field", "binary field", "composite field", "F_q^n", "F_{q^n}"], "A finite field F_{q^n} with n>1."),
    C("factor_base", ["factor base"], "A chosen set of points used to build relations in index calculus."),
    C("summation_polynomial", ["summation polynomial", "Semaev polynomial", "Semaev summation polynomial", "Semaev's summation polynomials"],
      "Semaev's polynomial S_m that vanishes iff m points with given x-coordinates sum to the identity."),
    C("point_decomposition", ["point decomposition", "point decomposition problem", "PDP"],
      "Expressing a point as a sum of factor-base points; the relation-generation step of EC index calculus."),
    C("index_calculus", ["index calculus", "elliptic curve index calculus"], "Relation-collection + linear algebra DLP method."),
    C("groebner_basis", ["Grobner basis", "Groebner basis", "Groebner", "polynomial system solving", "multivariate system"],
      "Canonical basis of a polynomial ideal; the cost bottleneck of point decomposition."),
    C("embedding_degree", ["embedding degree"], "Smallest k with n | q^k - 1; controls pairing/MOV reductions."),
    C("anomalous_curve", ["anomalous curve", "anomalous elliptic curve", "trace one curve"], "A curve with #E(F_p)=p (trace 1)."),
    C("mov_reduction", ["MOV attack", "MOV reduction", "Menezes-Okamoto-Vanstone", "pairing reduction", "Frey-Ruck"],
      "Reduction of ECDLP to a finite-field DLP via the Weil/Tate pairing."),
    C("weil_descent", ["Weil descent", "Weil restriction", "GHS", "cover attack"], "Transfer of ECDLP to a higher-genus curve DLP by restriction of scalars."),
    C("pollard_rho", ["Pollard rho", "rho method", "parallel collision search"], "Generic O(sqrt n) DLP collision algorithm."),
    C("pohlig_hellman", ["Pohlig-Hellman", "Pohlig Hellman"], "DLP reduction to prime-power subgroups; needs a smooth group order."),
    C("private_key", ["private key", "secret scalar", "discrete logarithm k"], "The scalar k being recovered."),
    C("secp256k1", ["secp256k1", "Bitcoin curve"], "The 256-bit prime-field curve used by Bitcoin."),
    # --- ECDSA signature-scheme layer (key recovery from signature flaws) ---
    C("ecdsa", ["ECDSA", "elliptic curve digital signature algorithm", "EC-DSA"],
      "Elliptic-curve digital signature scheme producing an (r,s) pair from a per-message nonce."),
    C("signature", ["ECDSA signature", "signature", "(r,s) pair", "r s pair"], "An ECDSA (r,s) output over a message hash."),
    C("nonce", ["nonce", "ephemeral key", "per-message secret", "per-message nonce", "secret k", "k value"],
      "The one-time secret scalar k used to form a signature; its secrecy is essential."),
    C("biased_nonce", ["biased nonce", "biased nonces", "nonce bias", "non-uniform nonce"],
      "A nonce whose distribution deviates from uniform (e.g. fixed high bits), leaking information about k."),
    C("nonce_reuse", ["nonce reuse", "repeated nonce", "reused nonce", "reused k", "duplicate nonce"],
      "Signing two messages with the same k, which exposes the key by linear algebra."),
    C("partial_nonce_leakage", ["partial nonce leakage", "nonce leakage", "leaked nonce bits", "known nonce bits",
                                "most significant bits of the nonce", "MSB leak", "side-channel nonce leak"],
      "A side channel revealing some bits of each nonce."),
    C("hidden_number_problem", ["hidden number problem", "HNP"],
      "Recover a hidden scalar from many noisy modular linear approximations; the reduction target for biased/leaky nonces."),
    C("lattice_reduction", ["lattice reduction", "LLL", "BKZ", "lattice attack", "Boneh-Venkatesan", "lattice basis reduction"],
      "Finding short vectors in a lattice; the solver for the HNP form of the nonce-leak attack."),
    C("fault_injection", ["fault injection", "fault attack", "glitching"], "Inducing a computation fault to leak secret-dependent data."),
    C("differential_fault_analysis", ["differential fault analysis", "DFA"],
      "Recovering the key by comparing a correct and a faulted signature."),
    C("invalid_curve_attack", ["invalid curve attack", "invalid-curve attack", "small-subgroup curve attack"],
      "Feeding a point from a weak curve so the scalar leaks modulo small factors."),
    C("deterministic_nonce", ["deterministic nonce", "RFC 6979", "RFC6979 nonce", "hedged nonce"],
      "A nonce derived deterministically from key and message; a defense against nonce bias and reuse."),
]

PREDICATES = [
    P("requires", "method", "method", "required_by", ["requires", "needs", "depends on", "relies on"], "dependency",
      templates=["structural_dependency"]),
    P("applies_to_field", "method", "field", "field_of", ["applies to", "works over", "over the field", "requires field type"], "scope",
      templates=["structural_dependency"]),
    P("resists", "problem", "method", "ineffective_against", ["resists", "is hard against", "secure against", "not vulnerable to"], "resistance"),
    P("solves", "method", "problem", "solved_by", ["solves", "recovers", "breaks", "computes"], "capability",
      templates=["structural_dependency"]),
    P("reduces_to", "problem", "problem", "reduced_from", ["reduces to", "transfers to", "maps to"], "reduction",
      templates=["structural_dependency"]),
    P("enables", "flaw", "outcome", "enabled_by", ["enables", "allows", "permits", "leads to", "drives"], "enablement"),
    P("leaks", "flaw", "information", "leaked_by", ["leaks", "reveals", "exposes"], "disclosure"),
]

EDGES = [
    E("index_calculus", "requires", "summation_polynomial", ["build relations via Semaev's polynomials"]),
    E("index_calculus", "requires", "point_decomposition", ["each relation is a point decomposition"]),
    E("point_decomposition", "requires", "groebner_basis", ["solve the multivariate Semaev system"]),
    E("summation_polynomial", "requires", "groebner_basis", ["resultant / Grobner elimination of symmetric variables"]),
    E("index_calculus", "applies_to_field", "extension_field", ["subexponential regime mainly for F_{q^n}, n>1"]),
    E("ecdlp", "resists", "index_calculus", ["over a prime field no subexponential method is known"]),
    E("weil_descent", "applies_to_field", "extension_field", ["needs a field extension / cover; not a prime field"]),
    E("ecdlp", "resists", "weil_descent", ["prime-field curve has no useful cover"]),
    E("pollard_rho", "solves", "ecdlp", ["generic, expected O(sqrt n), no curve structure needed"]),
    E("pohlig_hellman", "solves", "ecdlp", ["only when the group order is smooth"]),
    E("anomalous_curve", "solves", "ecdlp", ["#E(F_p)=p: linear-time p-adic elliptic-log (Smart/SSSA)"]),
    E("mov_reduction", "solves", "ecdlp", ["only when the embedding degree is small"]),
    E("mov_reduction", "requires", "embedding_degree", ["low embedding degree for a feasible pairing image"]),
    E("secp256k1", "applies_to_field", "prime_field", ["256-bit prime base field; prime group order; large embedding degree; not anomalous"]),
    # --- ECDSA key-recovery edges ---
    E("biased_nonce", "leaks", "nonce", ["non-uniform k exposes bits of the nonce"]),
    E("partial_nonce_leakage", "leaks", "nonce", ["side channel reveals nonce bits directly"]),
    E("biased_nonce", "reduces_to", "hidden_number_problem", ["each biased signature is an HNP approximation"]),
    E("partial_nonce_leakage", "reduces_to", "hidden_number_problem", ["known MSBs give the HNP inequalities"]),
    E("hidden_number_problem", "requires", "lattice_reduction", ["Boneh-Venkatesan solves HNP by lattice reduction"]),
    E("nonce_reuse", "enables", "private_key", ["shared k across two signatures solves for d linearly"]),
    E("biased_nonce", "enables", "private_key", ["via HNP + lattice reduction once enough bits accumulate"]),
    E("partial_nonce_leakage", "enables", "private_key", ["via HNP once per-signature leak times count exceeds log2 n"]),
    E("differential_fault_analysis", "enables", "private_key", ["compare correct and faulted signatures"]),
    E("fault_injection", "enables", "private_key", ["induced fault makes the signature key-dependent in a solvable way"]),
    E("invalid_curve_attack", "enables", "private_key", ["scalar leaks modulo small-order factors, then CRT"]),
    E("deterministic_nonce", "resists", "biased_nonce", ["RFC 6979 removes the entropy flaw that bias/reuse exploit"]),
]

RULES = [
    R("ecdlp.generic_sqrt_bound", ["ecdlp", "pollard_rho"],
      "expected work ~ sqrt(pi*n/4) group operations",
      ["generic group model", "prime group order n"]),
    R("ecdlp.index_calculus_field_dependence", ["index_calculus", "prime_field", "extension_field", "summation_polynomial", "point_decomposition"],
      "subexponential L_q(1/2) regime arises for F_{q^n} with n>1; over a prime field no subexponential algorithm is known",
      ["relations built from Semaev summation polynomials", "field type decides feasibility"]),
    R("ecdlp.point_decomposition_cost", ["point_decomposition", "groebner_basis", "summation_polynomial"],
      "relation-collection cost is governed by the Grobner-basis degree of regularity of the Semaev system",
      ["this is the research bottleneck; lowering it over prime fields is the open lever"]),
    R("ecdlp.anomalous_linear", ["anomalous_curve", "ecdlp"],
      "if trace = 1 (#E(F_p)=p) then ECDLP is solvable in ~O(log p) via the p-adic elliptic logarithm",
      ["prime field", "trace one (anomalous)"]),
    R("ecdlp.mov_reduction", ["mov_reduction", "embedding_degree", "ecdlp"],
      "ECDLP reduces to DLP in F_{p^k} via the Weil/Tate pairing when the embedding degree k is small",
      ["low embedding degree"]),
    R("ecdsa.hnp_lattice_bound", ["hidden_number_problem", "lattice_reduction", "biased_nonce", "partial_nonce_leakage"],
      "with l leaked bits per signature over d signatures, the key is lattice-recoverable once l*d exceeds ~log2(n); "
      "recentering saves ~1 bit (observed floor dropped 8->4 in this repo)",
      ["Boneh-Venkatesan HNP via LLL/BKZ", "verified empirically for the 4-bit floor"]),
    R("ecdsa.nonce_reuse_linear", ["nonce_reuse", "signature", "private_key"],
      "two signatures with the same k give k=(z1-z2)/(s1-s2) mod n and d=(s1*k - z1)/r mod n",
      ["identical nonce across two signatures", "no lattice needed; direct linear solve"]),
]


def main():
    data = json.loads(DATA.read_text())
    for key, items in (("concepts", CONCEPTS), ("predicates", PREDICATES), ("rules", RULES)):
        kept = [x for x in data.get(key, []) if x.get("domain") != TAG]
        by_id = {x["id"]: x for x in kept}
        appended = []
        for item in items:
            existing = by_id.get(item["id"])
            if existing is None:
                appended.append(item)
                continue
            # Reuse an id another domain already defines (e.g. predicates
            # "requires"/"enables"). Do not redefine it; only union in the
            # extraction_templates this crypto layer needs for grounding.
            merged = sorted(set(existing.get("extraction_templates", []))
                            | set(item.get("extraction_templates", [])))
            if merged:
                existing["extraction_templates"] = merged
        data[key] = kept + appended
    # Edges carry no id; key them by (subject, predicate, object) to stay idempotent.
    kept_edges = [e for e in data.get("edges", []) if e.get("domain") != TAG]
    seen = {(e["subject"], e["predicate"], e["object"]) for e in kept_edges}
    data["edges"] = kept_edges + [e for e in EDGES if (e["subject"], e["predicate"], e["object"]) not in seen]
    # Preserve whatever pilot release label is already in the file; the content sha256
    # (computed by FoundationStore) already reflects the crypto block.
    data.setdefault("release", "sfg-pilot-0.1")
    DATA.write_text(json.dumps(data, indent=1))
    # validate by constructing the store (raises on bad edge/rule)
    sys.path.insert(0, str(ROOT / "src"))
    from cpu_llm.foundation_store import FoundationStore
    store = FoundationStore(DATA)
    print("foundation rebuilt OK")
    print("  release:", store.release)
    for k in ("concepts", "predicates", "edges", "rules"):
        print(f"  {k}: {len(data[k])} total ({sum(1 for x in data[k] if x.get('domain')==TAG)} crypto)")


if __name__ == "__main__":
    main()
