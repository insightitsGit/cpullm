# Conceptual Mathematics Node — Goals and Scope Specification

**Status:** Initial goals specification; design decisions intentionally open  
**Project:** CPULLM  
**Working branch:** `research/mathematical-problems-engine-design`  
**Date:** 2026-12-30

## 1. Purpose

This document records the two project goals and explains why the new mathematical node is being developed first. It is a goals-and-scope specification, not a completed architecture design. The detailed node design will be supplied and reviewed in the next design discussion.

## 2. Two project goals

### Goal A — Develop and verify an improved ECDSA solution or algorithm

The larger research objective is to refine a mathematically sound solution or algorithm related to ECDSA.

The work must distinguish:
- established cryptographic facts and assumptions;
- candidate ideas, hypotheses, and proposed algorithmic changes;
- mathematical derivations and proofs;
- computational experiments and benchmark observations;
- conclusions that have actually been verified.

The assistant and CPULLM are intended to collaborate: propose candidate approaches, make assumptions explicit, and use the available deterministic CPU-LLM mathematical capabilities to check derivations and claims. A proposal must not be described as proven merely because an LLM or a test produces a plausible result.

### Goal B — Design and implement a combined mathematical reasoning node

The immediate engineering goal is a new mathematical node that combines the strengths of the two existing mathematical capabilities:
- **Conceptual reasoning:** understanding mathematical objects, definitions, assumptions, relationships, and the structure of a problem.
- **Operational reasoning:** carrying out concrete mathematical operations, derivations, calculations, and verification.

The intended result is a unified or meta-level mathematical node that can coordinate both kinds of work as one coherent problem-solving capability. It should reuse the existing nodes and components wherever practical rather than duplicate or silently replace them.

The exact mapping between the project's current node names and these conceptual/operational roles must be confirmed during the design audit. This document does not assume that a particular existing node fully owns either role.

## 3. Dependency between the goals

Goal B is the immediate workstream. The combined mathematical node is expected to become a useful research instrument for Goal A.

The intended collaboration loop is:

1. The assistant and/or research process formulate a candidate ECDSA question, explanation, or solution.
2. The combined mathematical node decomposes the problem and identifies the concepts, premises, and mathematical operations required.
3. Its conceptual capability checks definitions, assumptions, relationships, and whether the proposed reasoning is well-formed.
4. Its operational capability performs the applicable symbolic or numerical work and checks intermediate results.
5. Independent checks, counterexamples, and explicit uncertainty are used where appropriate.
6. The result is classified as verified, conditionally supported, unresolved, or rejected.
7. Only sufficiently supported results are carried forward into the ECDSA research.

The new node is therefore not itself the ECDSA solution. It is intended to improve the quality, rigor, and repeatability of the process used to discover and verify one.

## 4. Design objectives for Goal B

The design should address the following objectives:

1. **Complementary capabilities:** combine conceptual understanding with operational mathematical execution.
2. **Explicit decomposition:** turn a mathematical problem into concepts, premises, subproblems, operations, and proof obligations.
3. **Verification-first behavior:** check assumptions and intermediate results, not only final answers.
4. **Traceability:** preserve the source or origin of supplied facts, definitions, and knowledge-base material.
5. **Uncertainty discipline:** distinguish proof, computation, heuristic reasoning, and conjecture.
6. **Reusable components:** reuse the existing Math, Derive, knowledge, graph, and verification infrastructure where the audit confirms they fit.
7. **CPU-first operation:** preserve CPULLM's deterministic CPU-first design and use optional LLM assistance only as a contributor, not as an unchecked authority.
8. **Non-disruptive integration:** develop and evaluate the combined node without changing default production routing or replacing existing nodes prematurely.
9. **Benchmarkability:** demonstrate improvement over the existing nodes on a frozen, representative test set.

These are design requirements to investigate and refine, not claims that the current implementation already satisfies them.

## 5. Initial scope

### In scope

- Audit the existing conceptual and operational mathematical nodes and their branch history.
- Map capabilities, interfaces, dependencies, and overlaps.
- Define the combined node's responsibilities and boundaries.
- Design its orchestration and verification flow.
- Reuse the validated mathematical/ECDSA knowledge ingestion and retrieval foundation where relevant.
- Implement the node on an isolated research branch.
- Build comparative tests against the existing nodes.
- Evaluate conceptual understanding, derivation quality, operational correctness, verification discipline, and end-to-end problem solving.

### Out of scope for this phase

- Claiming that a new ECDSA attack, mitigation, or algorithm has been discovered.
- Treating generated hypotheses as proven mathematics.
- Replacing the existing nodes before comparative evidence supports that decision.
- Changing the default CPULLM routing or merging to `main` as part of the initial design.
- Expanding the knowledge base indiscriminately before identifying specific coverage gaps.

## 6. Evidence and acceptance expectations

The combined node should not be considered successful based only on unit tests, successful ingestion, or correct answers to routine calculations.

The evaluation should include:
- conceptual questions that require correct definitions and assumptions;
- multi-step derivations with checkable intermediate steps;
- operational problems with independently verifiable results;
- problems where an assumption is missing or false;
- counterexamples and invalid-claim rejection;
- provenance and retrieval checks for knowledge-backed claims;
- repeatability and regression tests;
- direct comparisons with each existing node and with an appropriate combined baseline.

Results should report correctness, justified refusals or uncertainty, unsupported claims, and failure categories. Benchmark design and thresholds remain to be specified during the design phase.

## 7. Proposed sequence

1. **Existing-node audit:** inspect the two mathematical nodes, their implementations, interfaces, tests, and branch history.
2. **Capability map:** document what each node does well, where it fails, and where capabilities overlap.
3. **Architecture design:** define the combined node's stages, contracts, control flow, and verification boundaries.
4. **Design review:** review the proposed design before implementation.
5. **Isolated implementation:** implement on the research branch without changing default routing.
6. **Comparative evaluation:** run a frozen benchmark against the existing nodes.
7. **Decision gate:** decide whether to iterate, integrate, or propose promotion based on evidence.

## 8. Decisions intentionally reserved for the design discussion

The following are not decided by this specification:
- the final node name;
- the exact mapping of existing node names to conceptual and operational roles;
- whether the combined node is a coordinator, a new reasoning pipeline, or a layered composition;
- the exact interfaces and data contracts between stages;
- how proof obligations and verification receipts are represented;
- which components execute deterministically and where optional LLM assistance is permitted;
- benchmark composition, scoring, and promotion thresholds.

## 9. Working agreement

The immediate priority is Goal B: design and implement the combined mathematical node. Goal A remains the larger research objective that the new node is meant to support.

No existing node should be discarded, no default route should be changed, and no ECDSA claim should be promoted without explicit evidence and a review of the relevant design and benchmark results.
