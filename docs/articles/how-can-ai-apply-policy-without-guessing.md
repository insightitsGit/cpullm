# How Can an LLM Apply the Right Policy After the Rules Change?

**Amin Parva**

[CPU-LLM source code on GitHub](https://github.com/insightitsGit/cpullm) · [Methods](#methods-and-cpu-llm-pipeline) · [Conclusion](#conclusion) · [Sources](#sources-and-reproducibility) · [Recorded replies](#appendix-a-all-24-frozen-questions-and-recorded-replies)

## Abstract

Policy assistants need to select the applicable rule, preserve uncertainty about the case, and ask for facts that can change the outcome. We evaluated runtime decision-making for already-reviewed policies using scoped retrieval, deterministic evaluation, and targeted clarification. A synthetic amendment test verified that the decision changed at the effective date while case facts stayed fixed. On 24 frozen ConditionalQA development cases, CPU-LLM matched 18 exact labels. Gemini matched 15, GPT-6.2 Sol matched 12, and Claude matched 10 of its 23 returned cases under a separate full-document protocol. Two simulated user confirmations resolved both reviewed claims in one case. Three additional probes remained incomplete when the supplied sources lacked a governing rule. The results establish a working runtime mechanism and leave scalable rule authoring and amendment detection open.

## The policy reasoning bottleneck

A deputy asks whether they can pass responsibility for managing an account to their brother. The policy excerpt supports an immediate answer about direct handover. It also describes a separate route through court appointment and an application to manage the account. The question leaves open whether either step has happened. A useful assistant can explain both routes, then ask about the appointment if the user wants to know whether the brother can take over now.

This is the bottleneck we investigated with CPU-LLM. Can an AI system turn policy text into a decision about a concrete case while keeping track of what the text establishes, what the user actually said, and what still needs to be confirmed? A relevant quotation can come from the wrong policy version, govern the opposite direction of a shipment, or describe an exemption when the user asked for a refund. A single yes/no answer can hide those differences.

ConditionalQA studies questions whose answers depend on conditions in long source documents. OR-ShARC studies retrieval and follow-up questions in rule-based conversations. This case study measures exact decision labels on a small frozen subset and tests the follow-up mechanism separately. [ConditionalQA paper](https://aclanthology.org/2022.acl-long.253/) · [OR-ShARC paper](https://arxiv.org/abs/2102.08633)

## Methods and CPU-LLM pipeline

We began with versioned policies, exceptions and deadlines. In an early controlled pilot, direct FLAN-T5 Small answering matched 6 of 24 labels. Model extraction into fields followed by deterministic rule execution reached 17 of 24. A parser fitted to the synthetic sentence structures reached 24 of 24 on those same cases. That result showed what a clean representation could enable. The parser depended on the pilot’s wording, so we moved to archived government policy documents and questions with more varied phrasing. This article reports the later frozen 24-case ConditionalQA development replay, a different set from the synthetic pilot.

A separate transfer experiment gave Qwen3-4B the full numbered policy and scenario in both arms. Across 48 development cases from 34 documents, direct answering matched **17/48**, compared with **15/48** for unreviewed LLM extraction followed by deterministic evaluation. The paired difference was **−4.2 percentage points** with a policy-cluster bootstrap 95% interval of **−21.3 to +11.6**. That interval leaves the direction of the effect uncertain. The experiment shows why a workflow that executes extracted rules needs to check what was extracted. Review offers a way to check those rules before execution and adds curator work. We did not measure that labor or isolate the effect of review.

CPU-LLM is the evidence and decision engine. An optional language model can help draft rules at ingestion or propose an interpretation during fallback. Approved rules and verified case facts govern the final decision. The frozen CPU-LLM replay ran without the generative fallback.

~~~mermaid
flowchart TD
    A["Policy text"] --> B["Draft rules and verify source spans"]
    L["Optional LLM drafting"] -.-> B
    B --> C["Review and publish versioned rules"]
    D["User question and scenario"] --> E["Scoped retrieval and Grammar Logic"]
    E --> F["Match claims and evaluate approved rules"]
    C --> F
    F --> G{"What can the rule resolve?"}
    G -->|"Supported claims"| H["Return the answer with citations"]
    G -->|"Decision-relevant fact is missing"| I["Return supported claims and ask one question"]
    G -->|"Applicable rule is missing"| J["Report the policy evidence gap"]
    I --> K["User confirms the fact"]
    K --> F
~~~

1. **Review the governing rules at ingestion.** VectorPrism indexes the original text. An optional LLM can draft structured rules from a selected source. A reviewer checks the scope, conditions, overrides and exact source spans before approving publication. The evaluator reads the approved rule set for the effective date. Retrieval weights can surface a neighboring exception or procedure without changing which rule takes precedence. [Approved policy ingestion](../approved-policy-ingestion-spec.md)
2. **Recover evidence without changing the original question.** ChorusGraph runs the recovery stages. Dictionary phrase masks keep expressions such as “claim back” together. Optional YAKE keyphrases and independent keyword queries can find material missed by the original search. Grammar Logic extracts the actor, action and object. Prompt expansion carries the original request, the scoped excerpts and any verified partial claim into a second recursive pass. [Recovery spec](../verified-partial-policy-recovery-spec.md)
3. **Verify each claim.** The policy path matches reviewed claim plans to the requested action and scope, then evaluates the approved Boolean conditions. PrismShine checks the cited passage, and staged recovery checks that the expanded request retrieved the governing quotation. A compound question can receive a supported answer for one claim while another remains open. [Policy execution profile](../policy-rule-node-spec.md)
4. **Ask one question that can change the result.** The evaluator compares branches that differ in one unknown fact. A question is useful if the fact changes the decision or determines whether the rule can settle the case. Some cases require more than one turn, as deputyship did. The caller sends the confirmed Boolean fact to `resume_policy_gap` along with earlier confirmations. CPU-LLM reevaluates the same reviewed rules. A missing applicable rule triggers an evidence gap. [Follow-up interface](../../README.md#follow-up-questions-for-reviewed-policies)

We also tested the 18-node conceptual reasoning panel as an advisory pass on the six original misses. Fourteen nodes ran on each question frame. Analogy, case-based, spatial and temporal reasoning lacked suitable inputs and skipped. The frames had zero verified premise coverage, and the panel changed no policy decisions. Conceptual Frontier proposed no candidate on those six. An optional generative fallback exists, but the policy replay ran with it disabled.

## Worked amendment example

We tested a synthetic version change separately from the frozen ConditionalQA cases. Both requests described the same unused, non-final-sale purchase. For **July 31, 2026**, the approved v1 rule allowed the return. On **August 1, 2026**, v2 took effect and superseded v1. CPU-LLM denied the return and cited the new sentence, “Unused purchases cannot be returned.” The test checks the selected approval ID on both sides of the cutover and the citation on the revised decision. A curator supplied the replacement rule, effective date, and supersession relationship. Automatically finding which clauses an amendment invalidates remains an ingestion problem. The ConditionalQA replay uses static archived documents and evaluates whether those rules apply to the supplied case facts. [Executable amendment test](../../tests/test_policy_ingestion.py)

## What the frozen comparison showed

We froze 24 development questions across 17 archived policy documents. Each CPU-LLM replay used the original scenario, its assigned source scope and the same snapshot. The first-turn workflow matched **18 of 24 exact labels** with zero regressions against its frozen baseline. Among the six misses, it returned three partial answers and three insufficient results. Separately, one insufficient result matched its frozen label. The replay used an adapter and a reviewed scorer, so several recorded replies are decision tokens or diagnostic strings. Appendix A reproduces those strings as recorded.

We saved responses from three generative models given the complete numbered policy documents and scenarios in a common packet. The packet excluded expected labels and prior replies. Each returned decision was checked for exact agreement with the frozen label.

- **CPU-LLM** matched **18/24** using retrieved passages and reviewed logic.
- **Gemini** matched **15/24** and gave 154 source-line references that resolved to lines in the assigned documents.
- **GPT-6.2 Sol** matched **12/24** and gave 114 resolving source-line references. It ran in a fresh Codex CLI session.
- **Claude** matched **10/23** returned cases and gave 115 resolving source-line references. Its batch omitted `dev-17`.

On the 23 shared cases the scores were **CPU-LLM 17/23, Gemini 14/23, GPT 12/23, and Claude 10/23**. Gemini and Claude’s model variants and settings were unrecorded. Input access and rule review differed between the CPU and model workflows, and this case set informed development. The comparison measures these workflows on these cases. It cannot isolate a model effect or estimate performance on unseen policies. [Model comparison and protocol](../policy-model-comparison.md) · [Saved model replies and scores](policy-workflow-model-evaluations.json)

The generative replies surfaced useful distinctions even when the exact label disagreed. All three explained the UK import versus outbound shipment mismatch that CPU-LLM’s generic customs refusal omitted. GPT separated potential own-use VAT relief from the unresolved post-purchase refund. All three returned a partial answer on the employment question. A citation line that exists still needs to support the claim and apply to the scenario.

Only three of the six misses had explicit recovery plans. The VAT and employment plans each recovered a supported sub-claim and left the refund or compensation question open because no approved rule covered it. The three cases without recovery plans received generic refusals.

In deputyship, the frozen `yes` reflects the possibility of succession via court appointment. The engine distinguished that route from direct handover, which the cited passage prohibits. The exact-label score counted the response as a miss and leaves the quality of that distinction and the usefulness of the follow-up unmeasured.

## Open problem: scaling rule ingestion

The runtime workflow depends on approved rules that cover the relevant actions, entities, dates, exceptions, and overrides. A mechanically valid citation only shows that the words exist in the source. A curator still has to check that the structured rule means what those words say and that important clauses were included. Our experiments did not measure how much review a large policy collection would require, or how often amendments would force reviewers to revisit earlier approvals.

A next ingestion experiment could compare manual authoring, LLM drafting followed by full review, and LLM drafting with counterexamples to prioritize review. A counterexample check could vary the date, direction, actor, or exception while holding other facts fixed, then flag draft decisions that disagree with an independently adjudicated source reading. The evaluation would measure review time, omitted rules and exceptions, incorrect decisions that survive review, and coverage on held-out policies and amendments. Counterexamples would help direct reviewers’ attention. How much review they can safely save is an empirical question. [Draft witness checks and approval](../approved-policy-ingestion-spec.md#draft-a-policy)

## Conclusion

CPU-LLM demonstrated interactive policy adjudication once the governing rules were reviewed. It gave the supported part of the answer, asked for a fact that could change the outcome, and evaluated the rule again with the confirmed fact. In the deputyship replay, confirming court appointment led to a second question about the application to manage the account. Confirming both facts resolved both reviewed claims with citations. Denying appointment left the replacement route unresolved and ended that line of questioning.

The **18/24** result measures the original first turn. The deputyship follow-up used structured Boolean replies and a reviewed claim plan. Three further probes replayed VAT, customs and employment with a simulated user detail and the same frozen evidence. VAT and employment remained partial. Customs remained insufficient. The probes tested whether extra facts would improperly close an evidence gap. Capital gains tax and land registration still have proposed exchanges only. A broader evaluation should test unfamiliar policies, give each system the same sources, and score supported partial answers, justified abstentions, decision-relevant follow-ups, and cited decisions after the user replies. [Independent evidence review](../verified-partial-policy-answers-review.md)

## Sources and reproducibility

- **Implementation.** CPU-LLM’s Git repository is `github.com/insightitsGit/cpullm`. The reviewed policy workflow and its tests are available in the repository. [CPU-LLM on GitHub](https://github.com/insightitsGit/cpullm) · [Reviewed claim evaluation](../../src/cpu_llm/blueprint_claims.py) · [ChorusGraph recovery stages](../../src/cpu_llm/staged_policy_recovery.py)
- Sun, Cohen and Salakhutdinov (2022). ConditionalQA formalizes question answering with applicable conditions in complex documents. [ACL paper](https://aclanthology.org/2022.acl-long.253/) · [Dataset release](https://github.com/haitian-sun/ConditionalQA)
- Gao et al. (2021). OR-ShARC evaluates conversational rule reading when the system must retrieve the relevant evidence and ask follow-up questions. [Research paper](https://arxiv.org/abs/2102.08633)
- **Policy evidence.** The replay used the archived ConditionalQA text. The live GOV.UK pages below identify the source documents for the six misses and may have changed since the dataset was collected. [Inheritance tax guidance](https://www.gov.uk/tax-property-money-shares-you-inherit) · [Court Funds Office procedures](https://www.gov.uk/court-funds-office-processes) · [VAT on shopping](https://www.gov.uk/tax-on-shopping) · [Rural Land Register](https://www.gov.uk/register-land-rural-land-register) · [Goods sent from abroad](https://www.gov.uk/goods-sent-from-abroad) · [Employment contracts](https://www.gov.uk/employment-contracts-and-conditions)
- **Evaluation records.** Appendix A preserves the original inputs and logged replies, including short scorer tokens and diagnostic strings. Appendix B identifies the executed deputyship exchange, three evidence-gap probes, and two proposed dialogues. The companion JSON contains the saved Gemini, GPT and Claude replies, source-line references and exact-label scores. [Model comparison protocol](../policy-model-comparison.md) · [Scored model replies](policy-workflow-model-evaluations.json)

## Appendix A. All 24 frozen questions and recorded replies

Each entry preserves the original question, scenario and recorded CPU-LLM reply. The expected label is the frozen benchmark target. The runtime status describes what the replay returned.

In the VAT and employment entries and their Appendix B follow-ups, “There is no single approved policy for that date” means the replay could not load an approved rule set for the refund or compensation sub-claim. In these cases, the gap was rule coverage.

### A1. dev-70
dev-70
**Question**

Can he be struck out of the ADI register?

**Scenario**

My work colleague is an approved driving instructor and has been convicted of rape and physical assault . This case has destroyed his reputation.

Expected label **yes**. CPU-LLM runtime status **answered**.
Model labels from the separate comparison packet were Gemini **yes**, GPT **partial**, and Claude **partial**.

**Recorded CPU-LLM reply**

~~~text
yes
~~~

### A2. dev-132
dev-132
**Question**

Can I still use annual investment allowance in this case?

**Scenario**

A few months ago I bought expensive table saw for my personal use but I want to use it in my business from now. I took a loan to buy it and there are still 10 monthly payments outstanding.

Expected label **no**. CPU-LLM runtime status **answered**.
Model labels from the separate comparison packet were Gemini **no**, GPT **no**, and Claude **no**.

**Recorded CPU-LLM reply**

~~~text
no
~~~

### A3. dev-224
dev-224
**Question**

Do i need to apply for a permit or a licence to own it?

**Scenario**

I own a newly built house and I have set up a septic tank since the property is not connected to the main public sewer.It is mainly for domestic purposes from a toilet and kitchen.

Expected label **conditional**. CPU-LLM runtime status **answered**.
Model labels from the separate comparison packet were Gemini **conditional**, GPT **conditional**, and Claude **conditional**.

**Recorded CPU-LLM reply**

~~~text
conditional
~~~

### A4. dev-118
dev-118
**Question**

Can I claim the VAT back at the airport on her behalf?

**Scenario**

I live in Northern Ireland. I met my cousin who is resident in Chile but has Spanish citizenship for a brief trip to Northern Ireland.  She bought a number of goods from shops and kept the receipts as she was told that she could claim the VAT at the airport.  She did not do so, however, and I have them in my possession.

Expected label **insufficient**. CPU-LLM runtime status **insufficient_evidence**.
Model labels from the separate comparison packet were Gemini **no**, GPT **no**, and Claude **no**.

**Recorded CPU-LLM reply**

~~~text
source_or_case_does_not_settle_question
~~~

### A5. dev-136
dev-136
**Question**

Do I have to file two separate tax returns for the dormant period and for the period of trading?

**Scenario**

This is the first limited company I am operating and I have been doing so for less than a year. It is almost time for me to file for Company Tax Returns. I realized that we registered the company for Corporation Tax after our accounting reference date. When we were first established we remained dormant for about 2 months before we began trading.

Expected label **yes**. CPU-LLM runtime status **answered**.
Model labels from the separate comparison packet were Gemini **yes**, GPT **yes**, and Claude **yes**.

**Recorded CPU-LLM reply**

~~~text
yes
~~~

### A6. dev-78
dev-78
**Question**

Do I qualify for redundancy pay ?

**Scenario**

I am employee working under a contract of employment and have 3 years of continuous service. Recently decided for a early retirement

Expected label **no**. CPU-LLM runtime status **answered**.
Model labels from the separate comparison packet were Gemini **no**, GPT **no**, and Claude **no**.

**Recorded CPU-LLM reply**

~~~text
no
~~~

### A7. dev-50
dev-50
**Question**

Should i change and put  my names on the rural land register?

**Scenario**

I live in England and i have bought a big chunk of land from my neighbour in the countryside. I would like to use it for wheat farming and other developments.

Expected label **conditional**. CPU-LLM runtime status **answered**.
Model labels from the separate comparison packet were Gemini **conditional**, GPT **conditional**, and Claude **conditional**.

**Recorded CPU-LLM reply**

~~~text
conditional
~~~

### A8. dev-163
dev-163
**Question**

can we appeal our refused application ?

**Scenario**

we applied to have our sports club become a community amateur sports club but our application was refused by the HMRC.

Expected label **yes**. CPU-LLM runtime status **answered**.
Model labels from the separate comparison packet were Gemini **yes**, GPT **conditional**, and Claude **conditional**.

**Recorded CPU-LLM reply**

~~~text
yes
~~~

### A9. dev-4
dev-4
**Question**

Will I pay capital gains tax if I sell my current home in order to move into an inherited property?

**Scenario**

I recently inherited my childhood home in Sussex following the death of my father. For sentimental reasons, and because it is bigger than my current home, I would like to move into it with my family. This would mean either selling or renting out my current home. I know that you don't have to pay capital gains tax when you sell your own home, but I'm not clear whether my current home would be classed as my main home if I move into the other property.

Expected label **no**. CPU-LLM runtime status **insufficient_evidence**.
Model labels from the separate comparison packet were Gemini **conditional**, GPT **conditional**, and Claude **conditional**.

**Recorded CPU-LLM reply**

~~~text
source_or_case_does_not_settle_question
~~~

### A10. dev-95
dev-95
**Question**

Will our account be closed ?

**Scenario**

I started a limited company and employed 5 employees. I registered for PAYE scheme. We were very busy and could not pay HMRC

Expected label **conditional**. CPU-LLM runtime status **answered**.
Model labels from the separate comparison packet were Gemini **conditional**, GPT **conditional**, and Claude **conditional**.

**Recorded CPU-LLM reply**

~~~text
conditional
~~~

### A11. dev-28
dev-28
**Question**

I am wanting to pass the responsibility of being property and affairs deputy to my brother. Is this allowed?

**Scenario**

My grandfather was injured in a serious road traffic accident 2 years ago. Following this he has lost some of his mental capacity and therefore I am now his property and affairs deputy. He has just received a large lump sum of money via court order due to the accident.

Expected label **yes**. CPU-LLM runtime status **partial**.
Model labels from the separate comparison packet were Gemini **no**, GPT **no**, and Claude **no**.

**Recorded CPU-LLM reply**

~~~text
Direct account handover: The policy denies this. “You cannot hand over management of the account - only the Court of Protection can appoint a new deputy. The new deputy will then need to apply to manage the account.”
Court-appointed replacement: The decision depends on: application to manage the account submitted, court appointment confirmed.
source_or_case_does_not_settle_question
Has the Court of Protection appointed your brother as the replacement deputy?
~~~

### A12. dev-119
dev-119
**Question**

Can my mother claim back the VAT paid on the mobility vehicle?

**Scenario**

I am the carer for my mother who is disabled and has mobility issues.  I shop on her behalf due to he disability.  I pay for the items with my debit card and she pays me back.  I have recently purchased on her behalf a mobility vehicle for which she paid me back the money.  I was charged VAT for it.

Expected label **no**. CPU-LLM runtime status **partial**.
Model labels from the separate comparison packet were Gemini **insufficient**, GPT **partial**, and Claude **insufficient**.

**Recorded CPU-LLM reply**

~~~text
If the vehicle is an eligible good for her own use: Conditional own-use VAT relief: The policy allows this. “You do not have to pay VAT on certain goods and services if they’re just for your own use and you’re disabled or have a long-term illness.”
post purchase vat refund: There is no single approved policy for that date.
reviewed_source_span_missing
~~~

### A13. dev-162
dev-162
**Question**

can we register as a community amateur sports club ?

**Scenario**

we have a community sports club that targets the youth in our community. we charge a small weekly fee for upkeep.

Expected label **conditional**. CPU-LLM runtime status **answered**.
Model labels from the separate comparison packet were Gemini **conditional**, GPT **conditional**, and Claude **conditional**.

**Recorded CPU-LLM reply**

~~~text
conditional
~~~

### A14. dev-33
dev-33
**Question**

Do I need to make changes to the existing registration of the land to reflect that I have bought it?

**Scenario**

I have recently bought a farm from another and plan to rent this out. Im in England and an older adult who has struggled with understanding all the rules so far.

Expected label **yes**. CPU-LLM runtime status **insufficient_evidence**.
Model labels from the separate comparison packet were Gemini **conditional**, GPT **conditional**, and Claude **conditional**.

**Recorded CPU-LLM reply**

~~~text
source_or_case_does_not_settle_question
~~~

### A15. dev-104
dev-104
**Question**

Does my boat also qualify as a "passenger ship", with all the attendant safety requirements?

**Scenario**

I own and operate a 10-seat foot passenger ferry which crosses the mouth of a river estuary in Devon, England. I have been advised that, legally, this makes my boat a "seagoing vessel" under current maritime law.

Expected label **no**. CPU-LLM runtime status **answered**.
Model labels from the separate comparison packet were Gemini **no**, GPT **no**, and Claude **conditional**.

**Recorded CPU-LLM reply**

~~~text
no
~~~

### A16. dev-113
dev-113
**Question**

Do I need a permit to use this tank for the house's domestic sewage disposal?

**Scenario**

I have acquired and am currently renovating a very old residential property in Hertfordshire, England, which appears to have a septic tank which outflows directly into the ground in the back garden. The house does not appear to be in a Groundwater Protection Zone.

Expected label **conditional**. CPU-LLM runtime status **answered**.
Model labels from the separate comparison packet were Gemini **conditional**, GPT **conditional**, and Claude **conditional**.

**Recorded CPU-LLM reply**

~~~text
conditional
~~~

### A17. dev-204
dev-204
**Question**

Can I opt out of VAT?

**Scenario**

I am a 54 year old who owns a company in Newcastle, my taxable turnover is around £76,000 each year down from £120,000 5 years ago.

Expected label **yes**. CPU-LLM runtime status **answered**.
Model labels from the separate comparison packet were Gemini **yes**, GPT **yes**, and Claude **conditional**.

**Recorded CPU-LLM reply**

~~~text
yes
~~~

### A18. dev-17
dev-17
**Question**

Will we be eligible for a paid leave  from work during foster care training?

**Scenario**

My partner and i are foster parents to our lovely 6 years  old girl who lost her parents during iraq war. We have taken a personal intiative to acqure more skills on how to give our girl the best foster care through training .

Expected label **no**. CPU-LLM runtime status **answered**.
Model labels from the separate comparison packet were Gemini **no**, GPT **insufficient**, and Claude **omitted**.

**Recorded CPU-LLM reply**

~~~text
no
~~~

### A19. dev-205
dev-205
**Question**

Does this make me exempt?

**Scenario**

I am a 53 year old from Essex, I have recently liquidised a lot of my business which takes me above the VAT threshold for this tax year. I expect a VAT turnover of £50,000 per annum.

Expected label **conditional**. CPU-LLM runtime status **answered**.
Model labels from the separate comparison packet were Gemini **conditional**, GPT **conditional**, and Claude **conditional**.

**Recorded CPU-LLM reply**

~~~text
conditional
~~~

### A20. dev-71
dev-71
**Question**

Can he be compensated?

**Scenario**

My father was unfairly suspended but was still in the  ADI register and won the case through an appeal . He suffered loss of income and depression during the trial.

Expected label **yes**. CPU-LLM runtime status **answered**.
Model labels from the separate comparison packet were Gemini **partial**, GPT **partial**, and Claude **partial**.

**Recorded CPU-LLM reply**

~~~text
yes
~~~

### A21. dev-216
dev-216
**Question**

Will i need to pay custom duty for the gift ?

**Scenario**

My friend Annita has a wedding Anniversary next month and lives  abroad in South Africa. I would like to send her a gift percel from UK.

Expected label **no**. CPU-LLM runtime status **insufficient_evidence**.
Model labels from the separate comparison packet were Gemini **insufficient**, GPT **insufficient**, and Claude **insufficient**.

**Recorded CPU-LLM reply**

~~~text
source_or_case_does_not_settle_question
~~~

### A22. dev-168
dev-168
**Question**

can i appeal my A levels mathematics result ?

**Scenario**

i have always been very good at mathematics and thought that i'd do very well in the subject on my A levels. i was shocked to learn that i'd scored an A instead of the A* i was expecting.

Expected label **yes**. CPU-LLM runtime status **answered**.
Model labels from the separate comparison packet were Gemini **conditional**, GPT **conditional**, and Claude **conditional**.

**Recorded CPU-LLM reply**

~~~text
yes
~~~

### A23. dev-131
dev-131
**Question**

Can we claim the main pool rate of 18%?

**Scenario**

We bought a new lift for our office last year. We sell horticultural machinery and made £30,000 last year. We hope to make more this time.

Expected label **no**. CPU-LLM runtime status **answered**.
Model labels from the separate comparison packet were Gemini **no**, GPT **no**, and Claude **no**.

**Recorded CPU-LLM reply**

~~~text
no
~~~

### A24. dev-86
dev-86
**Question**

I was never allowed to take leave when I wanted it, paid too little even when I work overtime, and they terminated my employment two months early in February.  Can I use the email as evidence and obtain compensation?

**Scenario**

I took a job at a local coffee bar.  The owners sent me an email stating that I could work until April the following year, and also my working hours; pay; leave entitlement; and responsibilities.  They said that was sufficient for a contract.

Expected label **yes**. CPU-LLM runtime status **partial**.
Model labels from the separate comparison packet were Gemini **partial**, GPT **partial**, and Claude **partial**.

**Recorded CPU-LLM reply**

~~~text
If the email records terms offered by the employer: Email as evidence of terms: The policy allows this. “in an offer letter from the employer”
compensation for termination and underpayment: There is no single approved policy for that date.
source_or_case_does_not_settle_question
~~~

## Appendix B. Six conversations after incomplete answers

B2 records the executed structured follow-up. Its user messages paraphrase the simulated Boolean inputs. B3, B5 and B6 are separate evidence-gap probes. Each appended one simulated user detail to the original request and reran staged recovery with the same source snapshot, reviewed scorer and plans. These three probes measure whether added facts improperly close a gap in the rules. B1 and B4 remain proposed. Appendix A records the original first turns.

### B1. Capital gains tax · dev-4 · proposed

**Assistant:** The frozen excerpt treats the sale of your main home differently from a profitable sale of another property. Which property do you expect to be your main home when you sell, and will the sale be before or after the move?

**User, illustrative:** I’ll move into the inherited home before selling, and I haven’t nominated either property.

**Assistant, proposed:** The excerpt says HMRC decides which property was your main home if you sell without telling it. The planned move alone leaves the tax outcome open.

### B2. Deputyship · dev-28 · executed

The recorded first answer in A11 denied direct handover and asked whether the Court of Protection had appointed the brother.

**Simulated user:** Yes, the Court of Protection appointed my brother.

**Recorded CPU-LLM reply**

~~~text
Direct account handover: The policy denies this. “You cannot hand over management of the account - only the Court of Protection can appoint a new deputy. The new deputy will then need to apply to manage the account.”
Court-appointed replacement: The decision depends on: application to manage the account submitted.
source_or_case_does_not_settle_question
Has your brother applied to the Court Funds Office to manage the account?
~~~

**Simulated user:** Yes, he has also applied to manage the account.

**Recorded CPU-LLM reply**

~~~text
Direct account handover: The policy denies this. “You cannot hand over management of the account - only the Court of Protection can appoint a new deputy. The new deputy will then need to apply to manage the account.”
Court-appointed replacement: The policy allows this. “You cannot hand over management of the account - only the Court of Protection can appoint a new deputy. The new deputy will then need to apply to manage the account.”
~~~

**Alternative branch from the first question**

**Simulated user:** No, the Court of Protection has not appointed him.

**Recorded CPU-LLM reply**

~~~text
Direct account handover: The policy denies this. “You cannot hand over management of the account - only the Court of Protection can appoint a new deputy. The new deputy will then need to apply to manage the account.”
Court-appointed replacement: The policy leaves at least one possible case undecided.
source_or_case_does_not_settle_question
~~~

### B3. Mobility-vehicle VAT · dev-119 · executed evidence-gap probe

**Simulated user detail:** I have the purchase receipt. It lists the vehicle and the VAT charged.

**Recorded CPU-LLM reply**

~~~text
If the vehicle is an eligible good for her own use: Conditional own-use VAT relief: The policy allows this. “You do not have to pay VAT on certain goods and services if they’re just for your own use and you’re disabled or have a long-term illness.”
post purchase vat refund: There is no single approved policy for that date.
reviewed_source_span_missing
~~~

The receipt did not supply a post-purchase refund rule. The engine retained the partial relief statement and recorded an evidence gap.

### B4. Land registration · dev-33 · proposed

**Assistant:** The excerpt explains how to update an existing Rural Land Register record and links registration to payment claims. Do you or your tenant intend to claim payments on the farm?

**User, illustrative:** Neither of us currently plans to claim payments.

**Assistant, proposed:** The supplied guidance says registration is required for land you want to claim payments on. It also describes a procedure for changing a record after a sale. The excerpt leaves open whether an update to the existing record is compulsory in your circumstances.

### B5. Customs duty · dev-216 · executed evidence-gap probe

**Simulated user detail:** The gift is worth £40. It is still being sent from the UK to South Africa.

**Recorded CPU-LLM reply**

~~~text
source_or_case_does_not_settle_question
~~~

The gift value did not supply the missing destination-country rule. The replay stayed insufficient and still failed to explain the direction mismatch in its own words.

### B6. Employment email and compensation · dev-86 · executed evidence-gap probe

**Simulated user detail:** I want to start with the unpaid overtime. I have records of the hours I worked.

**Recorded CPU-LLM reply**

~~~text
If the email records terms offered by the employer: Email as evidence of terms: The policy allows this. “in an offer letter from the employer”
compensation for termination and underpayment: There is no single approved policy for that date.
source_or_case_does_not_settle_question
~~~

Choosing overtime and reporting that records exist did not supply a governing compensation rule. The engine retained the partial email answer and recorded an evidence gap.
