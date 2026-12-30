# SUN semantic request compiler v1

Status: isolated deterministic prototype; not integrated into `app.ask` or live routing.

## Boundary

This component is separate from `semantic_understanding_node.py`, which remains
the post-engine, evidence-verification specialist. The request compiler runs on
text only and has no retrieval, database, model, or index dependency. It does
not alter the public answer, planner, specialist classifier, graph, or flags.

## Components

- `semantic_request_ir.py`: immutable, versioned `semantic-request-ir-v1`
  data model and strict mapping validator.
- `semantic_request_compiler.py`: deterministic lexical compiler. It masks
  quoted and fenced text, preserves original source offsets, records task
  operations, polarity, modality, conditions, exceptions, temporal constraints,
  capability mentions, entity mentions, relation cues, and dependencies.
  Ambiguous references and resource-limit violations abstain.
- `semantic_capability_mapping.py`: versioned mapping from interpreted
  operations to exact registered flag paths from `FLAG_BINDINGS`. Every result explicitly sets
  `execution_authorized=false`.

## Safety contract

A capability mention is not an execution request. For example, “Explain how
Frontier works” maps to the registered explanation flag. “Do not run
Frontier” is retained as a negated proposal for audit and is not eligible for
consideration. Quoted
or fenced instructions are masked before interpretation.

Conditional proposals are retained for audit but are not eligible for
consideration by the mapping layer. Negated requests never produce eligible
proposals. No mapping bypasses PrismGuard, ACL/source scope, strict-evidence
policy, caller options, holds, or `FLAG_BINDINGS`. This v1 does not invoke any
node and is not connected to the production request path.

## Limitations and next acceptance steps

The compiler is intentionally conservative and lexical. It is not a general
natural-language parser; it must abstain rather than guess at unresolved
references. Its current corpus and labels are pilot-only. Before a shadow hook
is considered, add adversarial coverage for scope, quantifiers, passive roles,
temporal nesting, negation, compound dependencies, and capability mentions;
audit every case against the existing planner and triggers; expand and
independently annotate the held-out corpus; and run deterministic repeat,
latency, memory, and existing regression checks.

No production routing claim or accuracy claim is made by this prototype.
