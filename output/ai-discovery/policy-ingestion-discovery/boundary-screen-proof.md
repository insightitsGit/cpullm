# Boundary-pool test

Hypothesis, from the Codex pilot note: build the screening pool around policy boundaries before choosing cases. For each exception, include one case just inside its scope and one just outside it. At the same four-case budget, this should catch more hidden errors than choosing four cases from the random eight-world pool.

This is a test of that claim on the eight frozen drafts. It is not a proof that the method works for other policies.

## Procedure, fixed before scoring

The pool uses the clause text and the fact names. It does not read the coded expected decision until a world is scored.

A clause is an exception clause when it contains one of: unless, even if, only when, only while, only for, regardless, must be denied, always, despite, does not, do not, outside, when. The exception fact is the fact named nearest that marker. The inside world sets that fact to the polarity written in the clause, and sets the other facts named in the same clause the same way. The outside world flips only the exception fact. Facts the clause does not name stay false. Worlds are kept in clause order, and the run stops at four.

The drafts are the ones already saved: the original draft when it compiled, and the format retry otherwise. A screen flags a draft when one of the chosen worlds disagrees with the coded reference. A hidden error is a disagreement on one of the twelve worlds that were not run.

## Result

All eight drafts are wrong on at least one world that this screen did not run.

| Screen | Flagged a draft that still had a hidden error | Let a hidden error through |
|---|---|---|
| Random, from the original pool | 7 | 1 (`replacement-supplement`) |
| Draft-only, from the original pool | 7 | 1 (`replacement-supplement`) |
| Source-first, from the original pool | 6 | 2 (`replacement-supplement`, `return-credit`) |
| Boundary pool | 6 | 2 (`equipment-loan`, `travel-grant`) |

The boundary pool caught the case that prompted the hypothesis. `replacement-supplement` denies a discontinued model whose damage is documented. The inside world was `1100` (discontinued, damage documented): the draft said deny and the reference said insufficient. Every original screen missed that draft because those worlds were outside their pool.

It also flagged `return-credit`, which source-first had cleared. The outside world `0011` makes the draft return `conflict` where the reference says deny.

It did not catch more hidden errors than the original screens. Random and draft-only each let one draft through. The boundary screen let two through.

`equipment-loan` ran three worlds, all of them a deny that the draft and the reference agree on. The suspended case was `0001`, with every other fact false, so it never placed the exception on top of a loan that otherwise qualifies. `travel-grant` ran no worlds. Its clause says "accessibility request" and the fact name is "accessible request", so the matcher found no fact and built no pair.

## What this shows

On these eight drafts, building the four cases from exception clauses catches the narrow-exclusion miss and does not raise the number of hidden errors caught. The hypothesis is not established.

Receipt: `boundary-screen-results.json`. Procedure: `boundary_screen.py`.
