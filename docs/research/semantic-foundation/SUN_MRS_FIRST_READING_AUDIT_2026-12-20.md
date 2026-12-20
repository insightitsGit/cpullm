# First-reading review of the frozen raw cohort

Exploratory review of the downloaded receipt from run 50635591501, not blind independent
gold annotation. No expected answer labels were used. A parse with correct-looking
predicates is not a validated executable goal. Readings below need scope/role adjudication.

| ID | Query structure to preserve | First-reading review / unresolved requirement |
| --- | --- | --- |
| dev-70 | permission/possibility of removal, passive affected person, register | modal and strike/out-of present, resolve idiom as removal, bind he |
| dev-132 | continued use of annual investment allowance under scenario | still/use present; allowance identity and scenario scope |
| dev-224 | need to apply for either permit or licence, owning referent | need/apply/or/own present, disjunction and it reference |
| dev-118 | VAT reclaim at airport on another person's behalf | claim/back/airport/behalf present; beneficiary vs actor, idiom |
| dev-136 | necessity of two distinct returns for two periods | have-to/file/card/and present; associate each return with correct period |
| dev-78 | qualification for redundancy pay | qualify/pay present; bind eligibility requirements from B |
| dev-50 | should change/put names on land register | should/and present; action coordination and shared object unresolved |
| dev-163 | permission to appeal refused application | appeal/passive refusal relationship present; resolve our/we |
| dev-4 | future tax payment conditional on selling current home to move into inherited property | if/pay/sell/purpose/move present; preserve conditional and future features |
| dev-95 | future account closure | closed adjective present; future tense, possessive and closing agent require review |
| dev-28 | intended transfer of deputy responsibility; permission question referring to event | separate want/pass and allow readings; event anaphora across sentences |
| dev-119 | mother's ability/permission to reclaim VAT on mobility vehicle | claim/back and possessive present; correct beneficiary, pay-event attachment |
| dev-162 | registration as a specified club category | register/as present; category identity and group reference |
| dev-33 | need to update existing land registration reflecting purchase | need/make/change/register/buy present; event reference and purpose scope |
| dev-104 | boat classification as passenger ship with associated requirements | qualify/as/with present; classification vs obligations, quantifier scope |
| dev-113 | necessity of permit for domestic sewage tank use | need/permit/use/purpose present; permit not action predicate, possessive and purpose |
| dev-204 | permission to opt out of VAT | opt-out particle verb present; existing query dictionary sense and modal |
| dev-17 | future eligibility for paid leave during training | eligible/paid/during present; temporal and payer roles |
| dev-205 | whether prior scenario makes speaker exempt | make/exempt present; this requires discourse event binding and exemption domain |
| dev-71 | possibility/eligibility of compensation to referenced person | can/compensate present; actor implicit, resolve he |
| dev-216 | necessity of paying customs duty on gift | need/pay present; customs compound sense and direction/source country |
| dev-168 | permission to appeal mathematics result | appeal and result present; named level phrase and speaker identity |
| dev-131 | permission to claim pool rate of 18 percent | claim/rate/card/percent present; preserve numeric binding and domain sense |
| dev-86 | employment allegations followed by permission to use email as evidence and obtain compensation | first sentence failed; second has can/use/and/obtain; two goals and contextual events |

## Group B failure and ambiguity review

| ID | Key semantic constraints across annotated passages |
| --- | --- |
| dev-4 | distinguish not-paying on home sale vs paying on profitable non-main-home sale; nominate one of two homes, deadline scope. |
| dev-28 | appointment vs permission to manage; explicit restriction on handing over and exclusive authority. The first reading of the stop-being-a-deputy-or-die sentence has _die_n_1 rather than a death event, a concrete POS/sense risk. Separate imperative, condition, and account ownership. |
| dev-119 | VAT exception scope, conjunction/disjunction, restricted goods, reduced rate vs exemption, list introducer not standalone conclusion. |
| dev-33 | land registration prerequisite and exclusive/necessary conditions; list header and subordinate fragment must retain sibling/source provenance. |
| dev-216 | sole annotated passage failed at the original 512 MB cap. Preserve restrictions, customs process and duty applicability separately if retry succeeds. |
| dev-86 | contract existence on acceptance, no requirement to be written, list alternatives for evidence. Standalone prepositional fragments parsed as unknown; cannot infer eligibility for compensation from contract existence alone. |

## Existing capabilities to reuse

- Query dictionary action_senses and KB vocabulary observations: candidate word
  senses, not a way to turn an unconfirmed candidate into a fact.
- FoundationStore and semantic root schema: root aliases and relational priors,
  not proof of argument orientation or source identity.
- Existing semantic section scope/hydrate_section_candidates: bounded sibling
  discovery for list introducers; adjacency is not list membership.
- Existing dynamic semantic chain, relation grounding, PrismResonance and
  knowledge graph: source candidate discovery, then existing proof verification.
- Existing modal, deductive, nonmonotonic, temporal, causal, spatial and
  compositional nodes: dispatch only after type/domain/premise validity; no
  invented possible worlds, missing conditions remain unknown.

Next: blinded semantic role/scope annotation with a reviewer, score against each
candidate reading (including wrong readings), validate discourse/list alternatives
and establish a narrow exact executable adapter. This exploratory review does
not constitute a validated 24-question score or authorize raw admission.

## Typed candidate audit over existing receipt

Local replay of the refined candidate projector over the 289 original A/B readings
(no new parses): 259 readings with at least one unmapped event predicate; 263 with
unbound references; 251 with an implicit argument; 41 with ambiguous root candidates;
129 with unresolved coordination; 115 with modality/negation scope; 30 with
directional attachment; 15 with conditional scope; 15 with fragment/list context;
5 structurally ill formed. All 289 have quantifier scope requiring review and
zero admitted proofs. Counts overlap; the denominator is readings, not questions.
Noun concepts are separate from action roots (e.g. impact noun cannot trigger causal
execution simply because the same surface has a verb relation). These are heuristic
diagnostics, not gold semantic accuracy or evidence retrieval results.
