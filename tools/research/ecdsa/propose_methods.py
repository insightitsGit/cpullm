"""Assemble suggested ECDSA key-recovery *methods* (multi-step algorithms) from the engine's KB graph.

Not novelty: these are known attacks. The engine assembles each from its own cited facts and renders it as an
ordered algorithm; the one with an exact algebraic core (recovery from a reused nonce) is verified by the math
node on a concrete instance.

How the paths are built: the relation graph is read from the KB (build_graph). We follow only *forward,
non-preventive* edges (causes / increases / is_a / requires / supports / has) toward the goal node
"private key recovery"; preventive edges (undermines / decreases / constrains) are excluded, so defenses such as
RFC 6979 are not mis-chained into an attack. Each simple path becomes a numbered method, each step a cited fact.

Advisory: every method is an UNVERIFIED_HYPOTHESIS about applicability; the math check proves the recovery
arithmetic on the shown instance only, nothing is promoted or indexed.

usage: python tools/research/ecdsa/propose_methods.py STATE_DIR OUTDIR [NAMESPACE]
"""
import json
import sys
from time import monotonic
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "src"))
from cpu_llm.pipeline import Appliance  # noqa: E402
from cpu_llm.frontier import FrontierLimits, build_graph, term_key  # noqa: E402
from cpu_llm.cycle_exploration import Budget  # noqa: E402

GOAL = "private key recovery"
FORWARD = {"causes", "increases", "is_a", "requires", "supports", "has"}  # non-preventive relations
PREVENTIVE = {"undermines", "decreases", "constrains"}
MAX_DEPTH = 8
MAX_METHODS = 12

NONCE_REUSE_INSTANCE = dict(
    n=23, d=7, k=5, r=11, h1=3, h2=9, s1=16, s2=8,
    checks=[("(16*5 - 3 - 11*7)", "signature 1 residue s1*k - h1 - r*d (must be 0 mod 23)"),
            ("(16*5 - 3 - 11*7) / 23", "...divided by n (integer => divisible)"),
            ("(8*5 - 9 - 11*7)", "signature 2 residue s2*k - h2 - r*d (must be divisible by 23)"),
            ("(8*5 - 9 - 11*7) / 23", "...divided by n (integer => divisible)")])


def _proof(p):
    doc = getattr(p, "document_id", None) or (p.get("document_id") if isinstance(p, dict) else None)
    quote = getattr(p, "quote", None) or (p.get("quote") if isinstance(p, dict) else None)
    return doc, quote


def build_edges(rows):
    budget = Budget(FrontierLimits(max_candidates=2000, max_edges=512, max_results=50, min_results=1,
                                   max_seconds=15), clock=monotonic)
    budget.counters = dict(rounds=0, candidates=0, edges=0, bytes=0)
    graph = build_graph(rows, budget)
    adj = {}
    label = {}
    for e in graph.edges.values():
        if not e.proofs or e.hedged or e.kind in PREVENTIVE or e.kind not in FORWARD:
            continue
        label[e.subject_key] = e.subject
        label[e.object_key] = e.object
        doc, quote = _proof(e.proofs[0])
        adj.setdefault(e.subject_key, []).append(dict(to=e.object_key, kind=e.kind, doc=doc, quote=quote,
                                                       subject=e.subject, object=e.object))
    return adj, label


def build_counter_edges(rows):
    """The preventive side of the graph (undermines / decreases / constrains), for argumentation checks."""
    budget = Budget(FrontierLimits(max_candidates=2000, max_edges=512, max_results=50, min_results=1,
                                   max_seconds=15), clock=monotonic)
    budget.counters = dict(rounds=0, candidates=0, edges=0, bytes=0)
    graph = build_graph(rows, budget)
    counter = {}
    for e in graph.edges.values():
        if not e.proofs or e.hedged or e.kind not in PREVENTIVE:
            continue
        doc, quote = _proof(e.proofs[0])
        counter.setdefault(e.subject_key, []).append(dict(to=e.object_key, kind=e.kind, doc=doc, quote=quote,
                                                           subject=e.subject, object=e.object))
    return counter


def find_paths(adj, goal_key):
    """All simple forward paths that END at goal_key, longest first."""
    paths = []

    def dfs(node, trail, visited):
        if len(trail) > MAX_DEPTH:
            return
        for edge in adj.get(node, []):
            if edge["to"] in visited:
                continue
            step = dict(edge)
            if edge["to"] == goal_key:
                paths.append(trail + [step])
            else:
                dfs(edge["to"], trail + [step], visited | {edge["to"]})

    for start in list(adj):
        if start == goal_key:
            continue
        dfs(start, [], {start})
    # keep maximal paths: drop a path that is a suffix of a longer one
    paths.sort(key=len, reverse=True)
    kept = []
    seen_suffix = set()
    for p in paths:
        sig = tuple((s["subject"], s["kind"], s["object"]) for s in p)
        if sig in seen_suffix:
            continue
        kept.append(p)
        for i in range(1, len(sig)):
            seen_suffix.add(sig[i:])
    return kept


def render_method(path):
    return dict(entry=path[0]["subject"], length=len(path),
                steps=[f'{s["subject"]} {s["kind"].replace("_", " ")} {s["object"]}' for s in path],
                citations=[{"document_id": s["doc"], "quote": s["quote"]} for s in path],
                sources=sorted({s["doc"] for s in path if s["doc"]}))


def verify_nonce_reuse(app):
    results = []
    for expr, labeltext in NONCE_REUSE_INSTANCE["checks"]:
        r = app.ask(f"Calculate {expr}", compute=True)
        results.append(dict(label=labeltext, expression=expr,
                            status=r.get("answer_status") or r.get("status"), answer=r.get("answer")))
    verified = results[0]["answer"] == "0" and results[1]["answer"] == "0" and results[3]["answer"] not in (None, "")
    return dict(instance={k: v for k, v in NONCE_REUSE_INSTANCE.items() if k != "checks"},
                checks=results, verified=verified)


# Goals showcase how the same engine, KB and path search answer different questions: attack goals surface
# attack pipelines; a security goal surfaces the supporting (defensive) factors via `supports` edges.
DEFAULT_GOALS = [
    "private key recovery",
    "the discrete logarithm",
    "the hidden number problem",
    "Shor's algorithm",
    "ECDSA security",
]


def slug(text):
    return "".join(c if c.isalnum() else "-" for c in text.casefold()).strip("-")[:60]


def propose(app, adj, goal):
    goal_key = term_key(goal)
    paths = find_paths(adj, goal_key)[:MAX_METHODS]
    methods = []
    for path in paths:
        method = render_method(path)
        ev = app.reason_about(method["entry"], "enables", goal,
                              premises=[dict(document_id=c["document_id"], quote=c["quote"],
                                             subject=method["entry"], relation="enables", object=goal,
                                             start=0, end=len(c["quote"] or "")) for c in method["citations"]])
        method["panel"] = dict(consensus=ev.get("consensus"), conflict=ev.get("conflict"))
        method["chain"] = [path[0]["subject"]] + [s["object"] for s in path]
        methods.append(method)
    return methods


def main():
    state, out = Path(sys.argv[1]), Path(sys.argv[2])
    namespace = sys.argv[3] if len(sys.argv) > 3 else "ecdsakb"
    goals = sys.argv[4].split(";") if len(sys.argv) > 4 else DEFAULT_GOALS
    out.mkdir(parents=True, exist_ok=True)
    index = dict(schema="ecdsa-methods-index-v1", namespace=namespace, goals=[])
    with Appliance(namespace=namespace, state_dir=state) as app:
        rows, _ = app.index.strict_source_rows(None)
        adj, label = build_edges(rows)
        for goal in goals:
            methods = propose(app, adj, goal)
            payload = dict(schema="ecdsa-methods-v2", goal=goal, namespace=namespace, rows=len(rows),
                           claim_status="UNVERIFIED_HYPOTHESIS", promotion="blocked", index_write=False,
                           methods=methods)
            if "recovery" in goal.casefold():
                payload["nonce_reuse_verification"] = verify_nonce_reuse(app)
            (out / f"methods-{slug(goal)}.json").write_text(json.dumps(payload, indent=1, default=str), "utf-8")
            index["goals"].append(dict(goal=goal, methods=len(methods),
                                       verified=bool(payload.get("nonce_reuse_verification", {}).get("verified"))))
            print(f"\n=== GOAL: {goal!r}  ({len(methods)} methods) ===", flush=True)
            for m in methods:
                print(f"  [{m['length']} steps, panel {m['panel']['consensus']}] " + "  ->  ".join(m["chain"]),
                      flush=True)
    (out / "methods-index.json").write_text(json.dumps(index, indent=1, default=str), "utf-8")
    print("\nWROTE", out / "methods-index.json")


if __name__ == "__main__":
    main()
