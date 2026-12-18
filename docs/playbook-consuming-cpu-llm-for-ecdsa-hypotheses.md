# Playbook — consuming CPU-LLM to generate ECDSA hypotheses (Object B)

Living record of the method, updated as we go. **Object A** = use CPU-LLM to generate novel
ECDSA hypotheses. **Object B** (this file) = capture the best-practice path for *consuming*
the engine to achieve A, so it is repeatable.

Guiding truth (do not drift from it): CPU-LLM is an **evidence engine, not a generator**. It
proposes cited, clearly-UNVERIFIED hypotheses and verifies what is deterministically checkable.
It will not invent new mathematics. "Novel" here means *valid, less-trodden, and testable* —
screened and verified — not "unprecedented cryptanalysis."

---

## 0. Environment (every fresh container)

```bash
# Postgres + pgvector on 5433
su postgres -c "/usr/lib/postgresql/16/bin/pg_ctl -D /tmp/pgdata/db -l /tmp/pgdata/log -o '-p 5433' -w -t 60 start"
export PGPORT=5433 VECTORPRISM_PG_DSN=postgresql://vectorprism:vectorprism@localhost:5433/vectorprism
```
- Appliance needs: Postgres+pgvector, the all-mpnet-base-v2 encoder cache, ~3 GB RAM.
- **Always build the Appliance in a real `.py` file under `if __name__ == "__main__":`** — the
  spawn-based evaluator pool re-imports the script; a heredoc crashes the pool. DB-free helper
  calls (`concept_candidates`, `source_claims`) are fine in a heredoc.

## 1. Type & disambiguate first (the junk-lead fix)

Feed the domain taxonomy into the semantic foundation **before** generating, so terms are typed
and the polysemous-hub collisions (`protocols/security/curves/count`) stop producing noise.

```bash
python tools/research/ecdlp/build_crypto_foundation.py   # idempotent; now covers ECDLP + ECDSA
```
- Shapes enforced by `FoundationStore`: concept `{id,aliases[],definition}`; predicate
  `{id,subject,object,inverse,aliases[],family}`; edge `{subject,predicate,object,...}` whose
  endpoints+predicate must already exist; rule `{id,concepts[]⊆known, formula, status:"draft_rule"}`.
- Everything stays research-seed: edges `candidate_template`, rules `draft_rule`.
- Verify typing with `concept_candidates(term, store)` — a real crypto term returns its concept id;
  a hub token must return `[]`.

## 2. Generate — one specialist route per call (AGENTS.md rule 4)

| intent | call | returns |
|---|---|---|
| broad cross-KB connections | `ask("Frontier: <topic>.", session_id=s, frontier={"screen": True})` | shortlist, novelty-reviewed |
| all-math + all-KB claims | `app.hypothesize(topic)` | ranked UNVERIFIED claims w/ `lead_status` |
| check one hypothesis | `ask("Check this hypothesis: ...")` or `deepen=<entry>` | citations + test plan |
| typed relation verdict | `app.reason_about(s, r, o, context=True)` | panel + foundation grounding |

Run generation with the foundation engaged: `CPU_LLM_FOUNDATION_MODE=query` (or `both` to also
type at ingest). Prefer `frontier={"screen": True}` — it drops generic entries and novelty-checks
the rest.

## 3. Triage honestly (the discipline that makes it worth anything)

Act on `lead_status` (AGENTS.md rule 3):
- `testable` → has a ready experiment design. **Run it** and verify (step 4).
- `contested_tension` / `needs_semantic_resolution` → present the `resolve_first` plan, not an experiment.
- `coverage_gap` → the KB barely covers the terms; add sources, don't overclaim.
- `incomplete` → a budget stopped it.

Then label each surviving claim on two honest axes:
1. **Novel vs known-recombination** (does the literature already state it?).
2. **Verifiable vs not** (can we check it with `verify_math` / the HNP harness, ending in `d·G==Q`?).
Keep only *novel ∧ testable*; everything else is reported as a candidate, never a result.

## 4. Verify what is checkable

Reuse the existing verified harness rather than trusting the claim:
- `tools/research/ecdsa/hnp_lattice.py`, `hnp_bootstrap.py`, `hnp_floor.py`, `dfa.py`,
  `verify_math.py`. A lead is only "real" when a deterministic check passes.

---

## Path log (what we actually did)

- **2026-12-18** Fed ECDLP taxonomy into the foundation; verified disambiguation (hub tokens → `[]`),
  grounded the ECDLP foothold chain with citations (`output/ecdlp/FOUNDATION-LEAD.md`).
- **2026-12-18** Extended the foundation with the **ECDSA layer** (30 crypto concepts total: ECDSA,
  nonce, biased/reused/partial-leak nonce, HNP, lattice reduction, DFA, fault, invalid-curve,
  RFC 6979; predicates `enables`/`leaks`; edges wiring biased/leaky/reused nonce → HNP →
  lattice → private key, and `deterministic_nonce resists biased_nonce`; draft rules
  `ecdsa.hnp_lattice_bound`, `ecdsa.nonce_reuse_linear`). All 35 foundation tests pass.
  Baseline to beat: pre-foundation `hypothesize-ecdsafacts.json` = 8 known-attack recombinations.
- **2026-12-18** Ran `hypothesize` (4 topics) + screened `Frontier` on `ecdsafacts`, foundation in
  query mode (`generate_hypotheses.py` → `output/ecdsa/hypothesize/foundation-run.json`). Triage in
  `TRIAGE.md`: typing is clean and the HNP correctly unifies the leak routes, but **every claim is a
  known-attack recombination** (novelty ≈0.5–0.7 is *lexical*, cites=0, Frontier `shortage`). The
  engine re-derived our own verified attacks — a good sanity check, not discovery.
  **Lesson for consuming the engine:** recombining a known-attack KB cannot yield novelty; and
  typing without *grounding* (sources ingested with the foundation) leaves claims uncited. Next
  push must either (1) ground a focused ECDSA corpus with the foundation, or (2) aim generation at
  an *open* sub-problem (e.g. the unclosed 3-bit HNP floor) where a testable, less-trodden angle
  can be verified with the HNP harness.
- **2026-12-18** Merged `research/semantic-condition-binding` (condition binding, qualified
  relations, scenario context; sfg-pilot-0.3 foundation unioned with the crypto layer). 45 tests pass.
- **2026-12-18** Designed + built the **consumption data flow**
  (`docs/consumption-dataflow-design.md`, `tools/research/orchestrate_discovery.py`): 6 stages
  composing existing routes in the driver (no engine edits) — frame → breadth retrieve (incl. TYPED
  foundation-edge seeds) → multi-generator → panel (condition binding on) → novelty-aware re-rank →
  **verification loopback** → report. Result on ecdsafacts
  (`output/ecdsa/hypothesize/orchestrated-run.json`): the top 5 leads are now the specific, typed,
  *verifiable* attacks (nonce-reuse→key, biased→key via HNP, partial-leak→HNP, HNP→lattice,
  DFA→key), each pointing at its deterministic verifier; 5 generic recombinations dropped; the
  "jointly-drive" speculation ranks below. **Consumption lesson:** down-weight the stock consensus
  score, reward novelty + mechanism-specificity + *verifier availability*, and seed candidates from
  typed edges — that is what surfaces actionable leads over generic ones. The flow is
  domain-agnostic; the verifier registry is the only domain-specific binding.
