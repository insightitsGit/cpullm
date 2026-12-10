"""Authoritative flag consumers and optional-agent routing constraints."""
from __future__ import annotations

from dataclasses import asdict, dataclass

SCHEMA = 'flag-routing-contract-v1'


@dataclass(frozen=True)
class FlagBinding:
    path: str
    origin: str
    consumers: tuple[str, ...]
    stage: str
    behavior: str
    example: str


_AGENTS = (
    ('deep', ('deep',), 'Deep search', 'Wider authorized search; not enabled by response length.'),
    ('creative', ('gather', 'imagine'), 'Imagine a story', 'Gather before imagination; no factual proof exemption.'),
    ('compare', ('compare',), 'Compare X and Y', 'Compare explicitly named sides.'),
    ('summarize', ('brief',), 'Summarize X', 'Produce source-backed summary units.'),
    ('explain', ('brief',), 'Why did X stop?', 'Prioritize supported causal explanation.'),
    ('list', ('brief',), 'List X facts', 'Produce verified list units.'),
    ('sources', ('brief', 'reply'), 'Cite the sources', 'Select and display source references.'),
    ('math', ('math',), 'Calculate 2 + 3', 'Independent arithmetic from prompt fields.'),
    ('finance', ('finance',), 'Check this refund', 'Check supplied finance fields.'),
    ('frame', ('frame',), 'What did John eat?', 'Resolve a source-backed event frame.'),
    ('draft', ('reply',), 'Draft a letter about X', 'Document catalog is rendered inside reply; no separate draft node.'),
    ('discover', ('discover',), 'API discover=True', 'API-only follow-up suggestions after reply; never inferred from layout.'),
)
_PRESENTATION = (
    ('long_response', ('retrieve', 'brief', 'document_snapshot', 'document_coverage'), 'budget', 'Long response about X', 'Derived depth/size indicator; consumers use validated numeric budgets.'),
    ('expand_retrieval', ('retrieve', 'document_snapshot'), 'budget', 'Explain X in 20 sentences', 'Must agree with long_response; use retrieval_budget, not the deep-search agent.'),
    ('extended_overview', ('brief', 'document_plan'), 'budget', 'Elaborate on X', 'Long response plus overview mode; direct factual slots are unchanged.'),
    ('table', ('render_response', 'document_render'), 'post_graph', 'as a table', 'Tabulate plus built-in Jinja layout after judgment.'),
    ('bullets', ('brief', 'render_response', 'document_render'), 'presentation', 'as bullet points', 'Overview uses list producer; a direct fact remains a fact.'),
    ('numbered', ('brief', 'render_response'), 'presentation', 'as a numbered list', 'Use verified item boundaries and numbered layout.'),
    ('report', ('render_response', 'document_render'), 'post_graph', 'as a report', 'Built-in task-response report; distinct from legacy draft report.'),
    ('html', ('render_response', 'document_render'), 'post_graph', 'as an HTML report', 'Escaped HTML output; does not choose a factual agent.'),
    ('markdown', ('render_response', 'document_render'), 'post_graph', 'as a Markdown table', 'Markdown representation; default does not force a template.'),
    ('template_requested', ('render_response', 'document_render'), 'post_graph', 'Please use a table', 'Explicit layout indicator; validated against format/media.'),
)
FLAG_BINDINGS = tuple(
    FlagBinding('state.' + name, 'API-only' if name == 'discover' else
                'prompt or explicit API override' if name in {'deep', 'creative', 'math', 'finance'} else
                'recognized prompt / internal interpretation', nodes, 'graph', behavior, example)
    for name, nodes, example, behavior in _AGENTS
) + tuple(
    FlagBinding('response_plan.flags.' + name, 'explicit prompt presentation or derived default', nodes, stage, behavior, example)
    for name, nodes, stage, example, behavior in _PRESENTATION
) + tuple(
    FlagBinding(f'prompt_intent.channels.{name}.active', 'recognized request form / channel evidence',
                ('retrieve', name), 'channel', 'All six channel nodes evaluate; active is a signal, not a graph skip or proof.', example)
    for name, example in [('dense', 'Any content query'), ('relational', 'What does X have?'),
                          ('disentangled', 'How do X and Y differ?'), ('hyperbolic', 'What type is X?'),
                          ('identity', 'Who is X?'), ('causal', 'Why did X stop?')]
)
FLAG_BINDINGS += (FlagBinding('request.strict_evidence', 'API, header, prompt marker, or operator floor',
    ('strict_evidence.answer', 'document_snapshot', 'document_render'), 'pre_graph',
    'Enable wins; bypass normal graph and learned generation; bounded evidence quotes, exact arithmetic or abstention.',
    '[strict-evidence] followed by a newline'),)
FLAG_BINDINGS += (FlagBinding('request.inference', 'supported direct question, explicit inference command, or validated API request',
    ('inference',), 'service',
    'Explicit requests use an authorized snapshot; implicit receipts use only retrieved evidence after ordinary answering. Research shares prepared deduction. Strict mode refuses explicit derived output.',
    'Infer whether the elephant is bigger than the cat.'),)
FLAG_BINDINGS += (FlagBinding('request.small_talk', 'built-in default, API boolean, or operator disable',
    ('conversation.reply',), 'pre_graph',
    'Guarded whole-turn social replies; mixed greetings preserve substantive requests; operator disable wins.',
    'Who are you?'),)
FLAG_BINDINGS += (FlagBinding('request.style', 'explicit Python API or prompt tone directive; per-request',
    ('stylistic', 'style_verify'), 'post_graph',
    'After accepted facts or document evidence; inverse verification before final rendering; strict bypasses; API overrides prompt tone; source proofs preserved.',
    'ask(message, style="friendly")'),)
FLAG_BINDINGS += (FlagBinding('request.document', 'explicit genre prompt or supported long topic overview',
    ('document_plan', 'document_snapshot', 'document_coverage', 'document_render'), 'document_workflow',
    'Scoped bounded snapshot; sectioned exact quotations, coverage and continuation; shared Markdown/HTML layouts; strict forbids learned generation.',
    'Write a detailed design document about Helios.'),)
FLAG_BINDINGS += (
    FlagBinding('graph.core', 'ordinary graph entry after request dispatch',
        ('guard', 'retrieve', 'resonate', 'catalog', 'detail', 'spans', 'think', 'cognize',
         'grammar', 'shine', 'model01', 'reply'), 'core_graph',
        'The guard controls retrieval. The ordinary path evaluates the channel nodes before catalog and delivery.',
        'What color is the Aster?'),
    FlagBinding('request.cross_domain', 'CrossDomain command or research verb with an explicit KB list',
        ('crossdomin', 'constraint_check'), 'pre_graph',
        'Join scoped premises across selected KBs. Structured numeric claims delegate to Constraint Check.',
        'Research Casas-Ibarra using KBs: physics, math.'),
    FlagBinding('request.constraint_check', 'explicit Constraint Check command with structured claims',
        ('constraint_check',), 'pre_graph',
        'Compare compatible intervals after unit conversion. Strict evidence mode disables this route.',
        'Constraint Check: Leptogenesis using KBs: physics, math, experiment.'),
    FlagBinding('request.chunk_inventory', 'count or list chunks prompt, Python API, or HTTP endpoint',
        ('chunk_inventory',), 'pre_graph',
        'Count and list active chunks within caller scope, optionally filtered by source.',
        'List chunks for notes.pdf.'),
    FlagBinding('request.chunk_delete', 'exact chunk deletion prompt, Python API, or HTTP endpoint',
        ('chunk_delete',), 'pre_graph',
        'The prompt previews an exact ID. The API requires a valid confirmation to delete. Team callers need the admin role.',
        'Delete chunk notes-p0001.'),
    FlagBinding('request.invent', 'explicit concept-generation prompt or Python/HTTP flag',
        ('taxonomy_invention',), 'pre_graph',
        'Generate cited cross-chunk hypotheses; strict disables; append the variability disclosure after rendering.',
        'Create a new concept from Helios.'),
    FlagBinding('request.nammade', 'explicit Nammade command or Python/HTTP flag',
        ('nammade_equilibrium',), 'pre_graph',
        'Scan authorized spans on the orthogonal 4D channel. Ordinary paragraphs are admitted by the trained dense core; explicit records use the residual cap. Word relations use the span polarity, structure, scale, and density. Report volumetric labels and polarity bridges. Strict disables. Labels are not new facts.',
        'Nammade: light speed.'),
    FlagBinding('request.document.composition', 'ordinary document request; strict bypasses',
        ('document_compose', 'document_inverse_verify'), 'document_workflow',
        'Neutral supported predicate composition preserves proofs; explicit tone is a separate opt-in output stage.',
        'Write a detailed article about Helios.'),
    FlagBinding('request.document.research_plan', 'supported ordinary document request',
        ('research_plan', 'document_snapshot', 'document_coverage'), 'document_workflow',
        'Curated evidence-seeking questions and one explicit relation layer from the same authorized snapshot; strict bypasses.',
        'Write an article about Helios and PostgreSQL.'),
    FlagBinding('request.cycle_search', 'explicit loop prompt or Python/HTTP options; API overrides prompt seed',
        ('cycle_snapshot', 'cycle_explore', 'cycle_compose', 'cycle_verify'), 'pre_graph',
        'Bounded multiple lexical cycles; independently verified path sentences; document mode shares one authorized snapshot; strict disables; no shortcut inference.',
        'Show relationship loops for Alpha.'),
    FlagBinding('request.frontier', 'explicit Frontier: prompt, natural open-question prompt no other specialist claims, or Python/HTTP frontier flag',
        ('frontier_snapshot', 'frontier_generate', 'frontier_abductive', 'frontier_deductive',
         'frontier_pre_thinker', 'frontier_rank'), 'pre_graph',
        'Own route over one authorized snapshot; streamed exhaustive relation combinations under round, time, memory and candidate budgets; abductive, deductive and pre-thinker filters; 10 to 50 ranked UNVERIFIED_HYPOTHESIS entries, never promoted or indexed; strict disables.',
        'Frontier: AI bottlenecks.'),
    FlagBinding('request.deepen', 'explicit Deepen: prompt, natural check-this-hypothesis prompt, numbered session follow-up, or Python/HTTP deepen value',
        ('deepen_snapshot', 'deepen_links', 'deepen_evidence', 'deepen_plan'), 'pre_graph',
        'Own route over one authorized snapshot; evidence for and against each link of one hypothesis, source predictions naming two or more of its terms, existing setups, confounders, and a test plan; stays UNVERIFIED_HYPOTHESIS, never promoted or indexed; strict disables.',
        'Deepen: weight decay may constrain grokking through learning rate.'),
    FlagBinding('request.compute', 'explicit Math:/Compute: prompt, a recognized natural problem form (solve, differentiate, integrate, limit, factor, k-th root, primality, gcd, factorial, modular inverse, matrix, sum, simplify), or Python/HTTP compute flag',
        ('math_parse', 'math_solve', 'math_verify'), 'pre_graph',
        'Own route; allow-listed AST parsing (no eval), classification, budgeted solving in a worker process, and publication only after an independent check: computed (exact check) or computed_approximate (numeric or probabilistic check); failed checks are unverified and unpublished; strict publishes only computed; nothing is indexed.',
        'Solve x^2 - 5x + 6 = 0'),
    FlagBinding('request.derive', 'explicit Derive: prompt, a recognized natural proof form (show/prove/verify L = R, is even/odd/divisible by m, sum of E for k from a to b = R, quadratic residue mod m), or Python/HTTP derive flag',
        ('derive_unfold', 'derive_connect', 'derive_check'), 'pre_graph',
        'Own route (pure; no database); unfolds the problem into cited definitions and rules, runs bounded best-first rewriting, reframes into other representations, and checks every step and the result: computed (exact check) or computed_approximate (numeric check); refuted returns a counterexample as unsupported; incomplete budgets to partial; strict publishes only computed; nothing is indexed.',
        'Show n^2 - n is even'),
)
OPTIONAL_ORDER = ('deep', 'gather', 'compare', 'brief', 'math', 'finance', 'frame')
_AFTER = {'shine': -1, 'deep': 0, 'imagine': 1, 'compare': 2, 'brief': 3, 'math': 4, 'finance': 5, 'frame': 6}
_INDEPENDENT = frozenset({'math', 'finance'})


def mapping_records():
    return [asdict(binding) for binding in FLAG_BINDINGS]


def delivery_held(state):
    return bool(state.get('delivery_blocked') or state.get('shine_enforced') or state.get('shine_ok') is False)


def node_requested(node, state):
    return any(state.get(binding.path.removeprefix('state.')) is True
               for binding in FLAG_BINDINGS if binding.stage == 'graph' and node in binding.consumers)


def next_optional(state, after):
    if state.get('guard_decision') not in (None, 'allow'):
        return 'reply'
    for node in OPTIONAL_ORDER[_AFTER[after] + 1:]:
        if node_requested(node, state) and (node in _INDEPENDENT or not delivery_held(state)):
            return node
    return 'model01'


def enforce_node_request(node, state):
    optional = set(OPTIONAL_ORDER) | {'imagine', 'discover'}
    if node not in optional:
        return
    if state.get('guard_decision') not in (None, 'allow') or not node_requested(node, state):
        raise ValueError(f'Unrequested or guard-blocked optional node: {node}')
    if node not in _INDEPENDENT | {'discover'} and delivery_held(state):
        raise ValueError(f'Delivery-held node cannot consume retrieved claims: {node}')


def validate_graph_consumers(nodes):
    # These consumers execute outside the ordinary graph, before/after dispatch.
    external = {'render_response', 'strict_evidence.answer', 'conversation.reply', 'stylistic', 'style_verify',
                'document_plan', 'document_snapshot', 'document_coverage', 'document_render',
                'research_plan', 'cycle_snapshot', 'cycle_explore', 'cycle_compose', 'cycle_verify', 'taxonomy_invention',
                'document_compose', 'document_inverse_verify', 'crossdomin', 'constraint_check',
                'chunk_inventory', 'chunk_delete', 'nammade_equilibrium', 'inference',
                'frontier_snapshot', 'frontier_generate', 'frontier_abductive', 'frontier_deductive',
                'frontier_pre_thinker', 'frontier_rank',
                'deepen_snapshot', 'deepen_links', 'deepen_evidence', 'deepen_plan',
                'math_parse', 'math_solve', 'math_verify',
                'derive_unfold', 'derive_connect', 'derive_check'}
    expected = {node for binding in FLAG_BINDINGS for node in binding.consumers} - external
    if missing := expected - set(nodes):
        raise ValueError('Flag consumers missing from graph: ' + ', '.join(sorted(missing)))
    if unmapped := set(nodes) - expected:
        raise ValueError('Graph nodes missing from trigger map: ' + ', '.join(sorted(unmapped)))


def enforce_response_flags(plan):
    """Reject a drifted internal flag/format/media contract before using it."""
    if plan.get('schema') != 'response-plan-v1':
        return  # Legacy/internal producers may have no presentation contract.
    flags = plan.get('flags') or {}
    expected = {row[0] for row in _PRESENTATION}
    if set(flags) != expected or any(type(value) is not bool for value in flags.values()):
        raise ValueError('Unmapped or missing response flags')
    kind, media = plan['format'], plan['output_media']
    if kind not in {'prose', 'table', 'bullets', 'numbered', 'report'} or media not in {'text/html', 'text/markdown'}:
        raise ValueError('Unsupported format/media contract')
    for name in ('table', 'bullets', 'numbered', 'report'):
        if flags[name] != (kind == name):
            raise ValueError(f'Flag disagrees with response format: {name}')
    if flags['html'] != (media == 'text/html') or flags['markdown'] != (media == 'text/markdown'):
        raise ValueError('Media flags disagree with output_media')
    if flags['template_requested'] and kind == 'prose' or flags['html'] and not flags['template_requested']:
        raise ValueError('Explicit template flag disagrees with layout/media')
    if flags['expand_retrieval'] != flags['long_response']:
        raise ValueError('Retrieval expansion disagrees with response length')
    if flags['extended_overview'] != (flags['long_response'] and plan['mode'] == 'overview'):
        raise ValueError('Overview flag disagrees with request mode')
    if flags['expand_retrieval'] and plan['retrieval_budget'] < 12:
        raise ValueError('Long-response retrieval budget was not connected')
    if not flags['expand_retrieval'] and plan['retrieval_budget'] != 5:
        raise ValueError('Unexpected expanded retrieval without its flag')
    document_ceiling = 500 if plan.get('mode')=='document' else 20
    for key, ceiling in [('sentence_budget', document_ceiling), ('item_budget', document_ceiling), ('retrieval_budget', 40)]:
        if type(plan[key]) is not int or not 1 <= plan[key] <= ceiling:
            raise ValueError('Invalid bounded budget: ' + key)


def routing_snapshot(turn):
    return dict(schema=SCHEMA, requested_flags=dict(turn.get('routing_flags') or {}),
                executed_nodes=list(turn.get('executed_nodes') or []),
                observed=bool(turn.get('executed_nodes')), post_stages=[])
