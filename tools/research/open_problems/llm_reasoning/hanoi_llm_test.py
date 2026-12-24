#!/usr/bin/env python3
"""Discovery #7 — REAL-LLM test of the reasoning-collapse diagnostic (Tower of Hanoi).

Central prediction: near the failure edge, a genuine-but-budget-limited reasoner's collapse
MOVES when you raise the output-token budget (max_tokens); a pattern-matcher's does not, and a
pattern-matcher is also fragile to surface relabeling. We sweep:
  * complexity   = number of disks d           (optimal solution has 2^d - 1 moves)
  * output budget= max_tokens                  (the exact knob the Illusion-of-Thinking rebuttal blames)
  * perturbation = relabel pegs + reword       (surface change, same structure)
and measure exact-solve accuracy with an independent Hanoi verifier.

Model: a cheap OpenAI model via the agent proxy (the proxy injects the real key; we send a
placeholder Authorization header). Writes output/open_problems/llm_reasoning/HANOI_LLM.json.
"""
import json, os, re, sys, time
import urllib.request

OUT = "/home/user/cpullm/output/open_problems/llm_reasoning"
os.makedirs(OUT, exist_ok=True)
CA = "/root/.ccr/ca-bundle.crt"
# Provider: "openai" (key injected by proxy) or "anthropic" (key in ANTHROPIC_API_KEY env var).
PROVIDER = os.environ.get("HANOI_PROVIDER",
                          "anthropic" if os.environ.get("ANTHROPIC_API_KEY") else "openai")
if PROVIDER == "anthropic":
    MODEL = os.environ.get("HANOI_MODEL", "claude-3-5-haiku-latest")
    ENDPOINT = "https://api.anthropic.com/v1/messages"
else:
    MODEL = os.environ.get("HANOI_MODEL", "gpt-4o-mini")
    ENDPOINT = "https://api.openai.com/v1/chat/completions"

# ---- independent Hanoi verifier --------------------------------------------
def optimal_moves(n, src, aux, dst):
    if n == 0: return []
    return optimal_moves(n-1, src, dst, aux) + [(src, dst)] + optimal_moves(n-1, aux, src, dst)

def verify(moves, d, pegs, src, dst):
    """Simulate a list of (from,to) peg moves; return True iff it legally solves the puzzle."""
    state = {p: [] for p in pegs}
    state[src] = list(range(d, 0, -1))          # largest (d) at bottom ... 1 at top
    for (a, b) in moves:
        if a not in state or b not in state or a == b: return False
        if not state[a]: return False
        disk = state[a][-1]
        if state[b] and state[b][-1] < disk: return False
        state[b].append(state[a].pop())
    return state[dst] == list(range(d, 0, -1))

def parse_moves(text, pegs, cot=False):
    """Extract ordered (from,to) moves. A move mentions exactly two peg labels in order.
    In CoT mode we only parse text AFTER the final 'MOVES:' marker, so a reply truncated
    before it produces the answer yields no moves (a genuine budget-driven failure)."""
    if cot:
        m = list(re.finditer(r"MOVES\s*:", text, re.IGNORECASE))
        if not m:
            return []            # never reached the answer (e.g. truncated CoT)
        text = text[m[-1].end():]
    moves = []
    labs = sorted(pegs, key=len, reverse=True)      # longest labels first
    pat = re.compile("|".join(re.escape(p) for p in labs))
    # split on common move separators so a single answer line parses
    units = re.split(r"[;\n]", text) if cot else text.splitlines()
    for unit in units:
        found = pat.findall(unit)
        if len(found) >= 2:
            moves.append((found[0], found[1]))
    return moves

# ---- OpenAI call via proxy --------------------------------------------------
def call(messages, max_tokens, temperature=0.7, retries=4):
    """messages = [system_msg, user_msg] in OpenAI shape; adapted per provider.
    Returns (text, finish_reason) where finish_reason == 'length'/'max_tokens' on truncation."""
    if PROVIDER == "anthropic":
        sysm = next((m["content"] for m in messages if m["role"] == "system"), "")
        usr  = [{"role": "user", "content": m["content"]} for m in messages if m["role"] == "user"]
        body = json.dumps({"model": MODEL, "system": sysm, "messages": usr,
                           "max_tokens": max_tokens, "temperature": temperature}).encode()
        headers = {"Content-Type": "application/json", "anthropic-version": "2023-06-01",
                   "x-api-key": os.environ.get("ANTHROPIC_API_KEY", "")}
    else:
        body = json.dumps({"model": MODEL, "messages": messages,
                           "max_tokens": max_tokens, "temperature": temperature}).encode()
        headers = {"Content-Type": "application/json",
                   "Authorization": "Bearer proxy-injected"}   # proxy overwrites with real key
    req = urllib.request.Request(ENDPOINT, data=body, method="POST", headers=headers)
    ctx = __import__("ssl").create_default_context(cafile=CA)
    last = None
    for k in range(retries):
        try:
            with urllib.request.urlopen(req, timeout=120, context=ctx) as r:
                j = json.load(r)
            if PROVIDER == "anthropic":
                txt = "".join(b.get("text", "") for b in j.get("content", []))
                return txt, j.get("stop_reason", "")
            ch = j["choices"][0]
            return ch["message"]["content"] or "", ch.get("finish_reason", "")
        except Exception as e:
            last = e; time.sleep(2*(k+1))
    raise RuntimeError(f"API call failed: {last}")

def make_messages(d, pegs, src, dst, reworded=False, cot=False):
    A, B, C = pegs
    extra = (" A curious apprentice is watching, but ignore them. "
             if reworded else "")
    if cot:
        sys_m = ("You are an expert at the Tower of Hanoi puzzle. Think step by step to work out "
                 "the moves. Then, on the final line, write 'MOVES:' followed by the full move "
                 "sequence separated by semicolons, each move as 'FROM -> TO' using the given peg "
                 "names.")
    else:
        sys_m = ("You are an expert at solving the Tower of Hanoi puzzle. Output ONLY the sequence "
                 "of moves, one per line, each written exactly as 'FROM -> TO' using the given peg "
                 "names. Do not number them, do not explain.")
    usr = (f"Tower of Hanoi with {d} disks on three pegs named {A}, {B}, and {C}.{extra} "
           f"All {d} disks start stacked on {src} (largest on the bottom, smallest on top). "
           f"Move the whole stack to {dst}, one disk at a time, and never put a larger disk on "
           f"a smaller one. Give every move.")
    return [{"role": "system", "content": sys_m}, {"role": "user", "content": usr}]

def trial(d, pegs, max_tokens, reworded, temperature=0.7, cot=False):
    src, dst = pegs[0], pegs[2]
    txt, fr = call(make_messages(d, pegs, src, dst, reworded, cot), max_tokens, temperature)
    mv = parse_moves(txt, pegs, cot)
    ok = verify(mv, d, pegs, src, dst)
    return {"solved": bool(ok), "n_moves_emitted": len(mv), "optimal_moves": 2**d - 1,
            "finish": fr, "truncated": fr in ("length", "max_tokens")}

STD = ["A", "B", "C"]
ALT = ["Zeph", "Qux", "Mir"]      # unusual peg labels for the perturbation axis

if __name__ == "__main__":
    COT = os.environ.get("HANOI_COT", "0") == "1"
    OUTFILE = os.path.join(OUT, "HANOI_LLM_COT.json" if COT else "HANOI_LLM.json")
    if "--smoke" in sys.argv:
        print("smoke test: 1 call, d=3, budget=600, cot=%s ..." % COT)
        print(trial(3, STD, 600, False, cot=COT)); sys.exit(0)

    REPS = int(os.environ.get("REPS", "5"))
    D_GRID = [3, 4, 5] if COT else [3, 4, 5, 6, 7]
    BUDGETS = [128, 256, 512, 1024, 2048]
    PERT_D = [3, 4] if COT else [3, 4, 5]
    AMPLE = 3072
    results = {"model": MODEL, "reps": REPS, "cot": COT, "budget_sweep": [], "perturb": []}

    # ---- budget x complexity sweep (the core test) ----
    print("=== budget x complexity sweep (cot=%s) ===" % COT)
    for d in D_GRID:
        for mt in BUDGETS:
            soln, trunc, emit = [], [], []
            for r in range(REPS):
                try:
                    t = trial(d, STD, mt, False, cot=COT)
                except Exception as e:
                    print("  err", d, mt, r, e); continue
                soln.append(t["solved"]); trunc.append(t["truncated"]); emit.append(t["n_moves_emitted"])
            acc = sum(soln)/len(soln) if soln else float("nan")
            results["budget_sweep"].append({"d": d, "max_tokens": mt, "acc": acc,
                "trunc_rate": (sum(trunc)/len(trunc) if trunc else None),
                "mean_moves_emitted": (sum(emit)/len(emit) if emit else None),
                "optimal_moves": 2**d-1, "n": len(soln)})
            print(f"  d={d} budget={mt:5d}  acc={acc:.2f}  trunc={sum(trunc)}/{len(trunc)}  moves~{(sum(emit)/len(emit) if emit else 0):.0f}/{2**d-1}")
            json.dump(results, open(OUTFILE,"w"), indent=2)

    # ---- perturbation axis (ample budget so tokens never bind) ----
    print("=== perturbation axis (ample budget) ===")
    for d in PERT_D:
        for label, pegs in (("standard A/B/C", STD), ("relabeled+reworded", ALT)):
            soln = []
            for r in range(REPS):
                try:
                    t = trial(d, pegs, AMPLE, reworded=(pegs is ALT), cot=COT)
                    soln.append(t["solved"])
                except Exception as e:
                    print("  err", d, label, r, e); continue
            acc = sum(soln)/len(soln) if soln else float("nan")
            results["perturb"].append({"d": d, "condition": label, "acc": acc, "n": len(soln)})
            print(f"  d={d}  {label:22s}  acc={acc:.2f}")
            json.dump(results, open(OUTFILE,"w"), indent=2)

    print("\nwrote", OUTFILE)
