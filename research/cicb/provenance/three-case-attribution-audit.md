# CICB Phase 1 — three-case attribution audit

**Audit date:** 2026-12-29  
**Research source ref:** claude/discovery-method-spec-17977756104102  
**Scope:** Grokking × Muon, epidemic behavioral synergy, emergent abilities

## Executive conclusion

The repository provides direct CPU-LLM receipts for the Grokking case, a mixed and narrower attribution for epidemic behavioral synergy, and a documented negative case for emergent abilities.

It does not contain the matched LLM-only counterfactual needed to prove that an LLM could not have generated the same leads. The strongest defensible conclusion is:

1. CPU-LLM generated a specific, source-grounded optimizer × misalignment interaction candidate for Grokking. The candidate joins two separately evidenced relations. This is strong evidence of CPU-LLM contribution, not proof of exclusive origin or necessity.
2. In the epidemic case, CPU-LLM surfaced a broad corpus-level split between compounding and overlapping/offset interaction leads. The available raw receipt does not establish that it generated the exact final awareness × adaptive-rewiring hypothesis. The final pair appears in the article, but the inspected scan receipt's surfaced interaction examples use other combinations. Attribution for the exact final pair is partial/unknown.
3. In the emergent-abilities case, CPU-LLM did not produce a usable lead. The article explicitly says the question came from primary literature and the engine grounded the terrain only. This is a useful negative case.

No contemporaneous external-LLM prompt/response record or human edit log was located in the inspected artifacts for these three cases. This means not found in the audited artifacts, not proof that no such calls or edits occurred elsewhere.

## Evidence table

| Case | CPU-LLM receipt | Exact final-lead match | External LLM prompt/response | Human edit record | Simulation artifacts | Attribution |
|---|---|---|---|---|---|---|
| Grokking × Muon | Frontier + Deepen | Yes: candidate #6 matches the optimizer × misalignment interaction | Not found in inspected artifacts | Not found as dated edit log | Yes: experiment code and raw run outputs referenced by README | Partially verified; strong CPU-LLM contribution |
| Epidemic behavioral synergy | 100-abstract scan; Frontier receipt with 40 leads | Partial: broad interaction-sign tension is evidenced; exact awareness × rewiring pair is not established by surfaced examples | Not found in inspected artifacts | Not found as dated edit log | Yes: EPI, robustness, threshold outputs and simulation code | Partially verified; exact lead origin unknown |
| Emergent abilities | Frontier receipt; no surviving hypothesis | No: article says question was taken from primary literature | Not found in inspected artifacts | Not found as dated edit log | Yes: minimal-model simulation artifacts referenced | Verified negative CPU-LLM lead-generation case |

## 1. Grokking × Muon

### Direct artifacts

- output/open_problems/frontier_grokking/frontier_raw.json — blob SHA 99d4d4a6467e697fbdd3e52b0e8a26bc59339501
- output/open_problems/frontier_grokking/DEEPEN.json — blob SHA 1451b9b724b20470775902b81cba82742d931320
- experiments/grokking-muon-misalignment/README.md — blob SHA 0c168ebf2e9699f59e8df5a5a4ce9d52cf842a90
- experiments/grokking-muon-misalignment/grok_article.html — blob SHA 1f4ea0bc6c4cd50f6a10a6b189f432795869d624

### What the receipt establishes

The Frontier receipt reports 107 candidates generated, 94 passing the abductive and deductive checks, 51 passing pre-thinker validation, and 15 deepened candidates. Candidate #6 is:

> Misalignment of Low Loss Regions and Muon Optimizer may jointly drive Grokking, and their effects may compound.

It cites two distinct source premises: misalignment of low-loss regions causes grokking, and the Muon optimizer accelerates grokking.

The Deepen receipt preserves the same candidate and records both links as supported, with lead_status=testable, while retaining UNVERIFIED_HYPOTHESIS, promotion=blocked, and index_write=false.

This is the strongest of the three cases for CPU-LLM's specific role: the engine did more than retrieve two papers. Its receipt records a composed, falsifiable interaction candidate that matches the article's central question.

### What it does not establish

- The source papers already contained the two component relations. CPU-LLM's evidenced contribution is the cross-source composition, not discovery of either component fact.
- The receipt does not prove that a capable LLM given the same corpus could not independently compose the same interaction.
- The inspected repository artifacts do not include the full contemporaneous LLM reasoning prompt/response chain or dated human decision log.
- The later six-seed revision strengthens the experimental result; it does not by itself strengthen historical attribution.

**Assessment:** CPU-LLM contribution is verified for producing the candidate in the committed receipt. Exclusive origin/necessity is unknown. Full downstream LLM/human lineage is partially verified.

## 2. Epidemic behavioral synergy

### Direct artifacts

- output/open_problems/frontier_epidemic_threshold_scan_net/frontier_raw.json — blob SHA c91592a68d2fa098fe52203b00c662f7e380abb3
- output/open_problems/frontier_epidemic_threshold_scan_net/gate.json — blob SHA 9a42563c6cb5757ad3710e266a5cd24f4c3ce634
- output/open_problems/epidemic_interaction/SCAN.md — blob SHA 329c4ec7d7c0f9f1d00fa4bc50c92651351eacd9
- output/open_problems/epidemic_interaction/FINDING.md — blob SHA 23a1abdcfbbdc6087b320286a687ff433c80ce7f
- experiments/epidemic-behavioral-synergy/epidemic-behavioral-synergy.html — blob SHA 9c93625849ee2ee4bc4b05f6fd38addff920b882

### What the receipt establishes

The gate records 100 retrieved abstracts, topic-document share 1.0, 64 relations, and a passing coverage gate. Frontier reports 248 candidates generated, 198 passing abductive and deductive checks, and 168 passing pre-thinker validation.

The scan notes report 40 surfaced leads and explicitly identify a split between compound/super-additive and saturate/offset/overlap lead families. This supports a real CPU-LLM contribution to identifying a broad interaction-sign tension in the corpus.

### Important attribution correction

The final article tests awareness × adaptive rewiring. The inspected raw Frontier receipt does not directly show that exact pair as its central surviving candidate. Its surfaced examples include awareness diffusion and a shared-node/network-layer factor; adaptive social contacts and shared nodes; memory versus non-local transport; and other interaction/offset candidates.

The article's narrative says the engine surfaced the contradiction between compound and overlap/offset leads, but the inspected receipt does not bridge that narrative to the exact final awareness × rewiring pair. The specific pair may have been selected or formulated during subsequent human/LLM reasoning, or may exist in another scan artifact not yet located. We must not attribute it to CPU-LLM as a verified exact candidate without that missing link.

Commit cf310408abf3cc254c603ed39d40b5cd27a58780 (2026-12-20 15:46:32Z) records the first epidemic study and describes the corpus split and simulation. Commit 54b46c9d3befe5f5ed2bf96cd53cad28ec2c5e36 (2026-12-20 16:01:41Z) records robustness and threshold hardening. The second commit classifies the outcome as a convergent/refinement result, not a wholly new discovery.

### What it does not establish

- That CPU-LLM generated the exact final awareness × rewiring pairing.
- That an LLM-only workflow could not have noticed the same broad tension or proposed the exact pairing.
- Which component selected the final model form, sharpened the prediction, or wrote the simulation, absent a dated prompt/response and human decision trail.

**Assessment:** CPU-LLM contribution is verified for broad interaction-sign lead mining; exact final-pair origin is unknown; downstream hybrid contribution is partially verified.

## 3. Emergent abilities: mirage versus real

### Direct artifacts

- output/open_problems/frontier_emergent_abilities_mirage/frontier_raw.json — blob SHA ca844332f01b8803fc079ab387ecded7cb6b039b
- experiments/emergent-abilities-mirage-vs-real/README.md — blob SHA 6eb31fd1359c6daa52ae042b3247d606f1e7323d
- experiments/emergent-abilities-mirage-vs-real/emergent-abilities-mirage-vs-real.html — blob SHA 9798ba55abb8866b0e9b9fffef1ed2c7df349e0a

### What the receipt establishes

The Frontier receipt records 476 chunks, 129 relation edges, 16 candidates generated, and zero hypotheses surviving the filters. The result is insufficient_evidence; no usable lead was returned.

The article explicitly states that the scan failed its coverage gate and returned no lead, that the sharp question was taken from the primary literature, and that CPU-LLM grounded the terrain only.

**Assessment:** CPU-LLM did not originate the research question in this case. This is a verified negative case for CPU-LLM lead generation and must remain in CICB rather than being excluded as an inconvenient failure.

## Cross-case interpretation

The three cases refute two simplistic narratives:

- “The articles were all generated by an LLM and CPU-LLM added nothing.” This is inconsistent with the Grokking Frontier/Deepen receipts and the epidemic corpus scan, which record specific CPU-LLM candidate-generation work before the reported simulations.
- “CPU-LLM generated all the research questions and the LLM only wrote them up.” This is contradicted by the emergent-abilities negative case and is not established for the exact final epidemic pair.

The evidence supports a more precise division of labor:
- CPU-LLM can surface source-grounded cross-paper candidates and broad literature tensions.
- An LLM can still plausibly perform the same composition if given the same corpus; that counterfactual has not been run.
- Humans and/or LLMs may select, sharpen, operationalize, and implement the final experiment. The combined-method document describes this division, but the three case-level prompt/decision logs are incomplete.
- Simulations determine whether a candidate survives; they do not prove which system originated it.

## What would prove the counterfactual

For Grokking and the exact epidemic case, freeze the same pre-article corpus and run blinded, budget-matched:
1. LLM-only over the frozen corpus, with no CPU-LLM output.
2. Conventional RAG + the same LLM.
3. CPU-LLM-only.
4. CPU-LLM candidate packet + the same LLM.

Score whether each arm independently produces the same specific lead, not merely a broadly similar topic. Preserve prompts, raw outputs, model/version, retrieval context, token/time budgets, and timestamps. Have blinded reviewers compare specificity, evidence support, falsifiability, and novelty. Historical receipts establish that CPU-LLM produced its candidate; only this prospective ablation can establish incremental advantage over an LLM-only baseline.

## Provenance status vocabulary

- Verified: direct contemporaneous receipt or artifact proves the specific stage output.
- Partially verified: some stage outputs are present, but lineage to the final article is incomplete.
- Unknown: audited artifacts do not establish the claim.
- Not found in audited ref: a prompt, response, or edit log was not located in inspected paths/commits; this is not proof of non-existence elsewhere.

## Source commit references

- Epidemic first run: https://github.com/insightitsGit/cpullm/commit/cf310408abf3cc254c603ed39d40b5cd27a58780
- Epidemic hardening: https://github.com/insightitsGit/cpullm/commit/54b46c9d3befe5f5ed2bf96cd53cad28ec2c5e36
- Grokking article catalog addition: https://github.com/insightitsGit/cpullm/commit/97fa82c9d64edaad0c3a2ce6f4b0ba8455c22a5b
