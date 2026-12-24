"""Bounded request separation, independent retrieval, and ordered continuations.

Quoted text is data. Only explicit question/command boundaries create tasks.
Background can name a shared entity, but is never silently ingested as evidence.
"""
from __future__ import annotations

from collections import OrderedDict
import re
import threading
import time
import uuid

from cpu_llm.document_workflow import DOCUMENT_START
from cpu_llm.invention import INVENTION_START

MAX_TASKS = 8
MAX_PROMPT_CHARS = 32000
MAX_TASK_CHARS = 1000
_START = (r'(?:what|where|when|why|how|who|which|can|could|would|will|shall|should|may|might|must|'
          r'does|do|did|is|are|was|were|am|has|have|had|'
          r'i(?:\s+am)?\s+wanting\s+to\s+know|i\s+(?:want|need)\s+to\s+know|'
          r'summari[sz]e|explain|describe|list|enumerate|compare|calculate|tell me)\b|'
          + DOCUMENT_START + '|' + INVENTION_START)
_START = f'(?:{_START})'
_BOUNDARY = re.compile(rf'(?:[?;]\s*|[.!]\s+|\n+\s*(?:\d+[.)]\s*)?|,\s*(?:(?:and|also|then)\s+)?|\s+(?:and then|and|also|then)\s+)(?=(?:please\s+)?{_START})', re.I)
_LEADING = re.compile(rf'^(?:please\s+)?{_START}', re.I)
_REF = re.compile(r'\b(?:it|its|he|she|him|her|his|hers|himself|herself|they|them|their|this|that|these|those)\b', re.I)
_FORMAT = re.compile(r'(?:[?.;]\s*|\n+)(?P<text>(?:please\s+)?(?:(?:answer|respond|present (?:it|the answers)|use)\s+(?:briefly|concisely|in detail|in depth|in\s+(?:\d+|one|two|three|four|five|six|seven|eight|nine|ten)\s+(?:bullets?(?: points?)?|sentences?|words?))|(?:give(?: me)?|provide(?: me)?|write)\s+(?:an?\s+)?(?:long|longer|extended|full|detailed|comprehensive|thorough)\s+(?:answer|response|summary|overview|explanation|account)|include more details?|add more details?|be thorough)\s*[.!]?)\s*$', re.I)


def _mask(text):
    pattern = r'''```[\s\S]*?```|"[^"\n]*"|“[^”\n]*”|(?<!\w)'[^'\n]*'(?!\w)|‘[^’\n]*’|(?m:^\s*>[^\n]*)'''
    return re.sub(pattern, lambda m: re.sub(r'[^\n]', ' ', m[0]), text)


def _entity(query):
    from cpu_llm.response_policy import classify_response_request
    from cpu_llm.document_workflow import plan_document
    from cpu_llm.prompt_intent import route_prompt, _name
    document = plan_document(query)
    if document:
        topic = document['topic']
        if not _REF.search(topic) and not re.search(r'\b(?:and|or)\b', topic, re.I):
            return _name(topic)
        return None
    query = classify_response_request(query)['content_query']
    from cpu_llm.answerability import parse_query
    request = route_prompt(query).get('requested') or {}
    if request.get('relation') == 'causes':
        return None  # An event/effect is not an established entity antecedent.
    value = request.get('entity')
    if not value:
        parsed = parse_query(query) or {}
        value = parsed.get('subject') or parsed.get('entity')
    if not value:
        match = re.match(r'^(?:please\s+)?(?:summari[sz]e|describe|explain|list|enumerate|tell me about)\s+(?:the\s+)?(.+?)\s*[.!?]*$', query, re.I)
        value = match[1] if match else None
    if value and not _REF.search(value) and not re.search(r'\b(?:and|or)\b|[?;\n]', value, re.I):
        return _name(value)
    return None


def separate_request(message, *, interpreter=None):
    """Return a plan with source offsets; never silently discard an extra task."""
    from cpu_llm.response_policy import classify_response_request
    from cpu_llm.prompt_ingestion import normalize_question, expand_explicit_fields
    raw = message or ''
    from cpu_llm.output_rendering import extract_layout
    layout = extract_layout(raw)
    base = dict(schema='request-plan-v1', original_message=raw, tasks=[], background='',
                presentation=None, max_tasks=MAX_TASKS, status='single')
    if len(raw) > MAX_PROMPT_CHARS:
        return dict(base, status='limit_exceeded', reason=f'Please send at most {MAX_PROMPT_CHARS} characters per request.')
    masked = _mask(raw)
    begin, end = 0, layout['source_end']
    padding = re.search(r'(?<=\?)\s+([A-Za-z])(?:\s*\1){63,}\s*$', masked[:end], re.I)
    if padding:
        end = padding.start()
    # Explicit background is isolated from executable instructions. The boundary
    # marker must be a real line, not a quoted/fenced example.
    background = ''
    marker = re.search(r'(?im)^\s*(?:questions|requests|tasks)\s*:\s*', masked)
    if marker and re.match(r'\s*(?:background|context)\s*:', masked, re.I):
        background = raw[:marker.start()].strip()
        begin = marker.end()
    elif trailing := re.search(r'(?im)(?<=\?)\s*\n[ \t]*(?:background|context)[ \t]*:', masked):
        background = raw[trailing.start():end].strip()
        end = trailing.start()
    style = _FORMAT.search(masked[begin:end])
    presentation = classify_response_request(raw) if layout['format'] else None
    if style:
        end = begin + style.start()
        presentation = classify_response_request(raw[begin + style.start('text'):begin + style.end('text')])
        if layout['format']:
            presentation['format'] = layout['format']
            presentation['output_media'] = layout['output_media']
            layout_flags = classify_response_request(raw)['flags']
            presentation['flags'].update({key: layout_flags[key] for key in
                ('table', 'bullets', 'numbered', 'report', 'html', 'markdown', 'template_requested')})
    begin += len(re.match(r'\s*(?:\d+[.)]\s*)?', raw[begin:end])[0])
    work = masked[begin:end]
    prefix = re.match(r'^(?:please\s+)?(?:answer\s+)?(?:in|using|with|as)\s+(?:\d+|one|two|three|four|five|six|seven|eight|nine|ten)\s+(?:sentences?|bullets?(?: points?)?|words?)\s*[:,]\s*', work, re.I)
    ranges = []
    cursor = 0
    for match in _BOUNDARY.finditer(work):
        if prefix and match.start() < prefix.end():
            continue
        ranges.append((cursor, match.start()))
        cursor = match.end()
    ranges.append((cursor, len(work)))
    pieces = []
    for left, right in ranges:
        fragment = raw[begin + left:begin + right]
        # Strip numbering, but keep exact original span for provenance.
        leading = re.match(r'\s*(?:\d+[.)]\s*)?', fragment)[0]
        left += len(leading)
        fragment = raw[begin + left:begin + right].strip(' \t\r\n,;')
        if fragment:
            pieces.append((fragment, begin + left, begin + right))
    if padding and len(pieces) > 1 and layout['source_end'] - pieces[-1][1] > MAX_TASK_CHARS:
        return dict(base, status='limit_exceeded', reason=f'Please keep each individual question under {MAX_TASK_CHARS} characters; put longer source material in Context:.')
    compiled = []
    expanded = []
    if len(pieces) > MAX_TASKS:
        return dict(base, status='limit_exceeded', reason=f'Please ask at most {MAX_TASKS} questions or commands at a time.')
    for fragment, left, right in pieces:
        interpretation = interpreter.interpret(fragment) if interpreter else normalize_question(fragment)
        if interpretation['status'] == 'needs_clarification':
            return dict(base, status='needs_clarification', reason=interpretation['reason'])
        fields = None if len(interpretation.get('queries', [])) > 1 else expand_explicit_fields(interpretation['query'])
        if fields and fields['status'] == 'needs_clarification':
            return dict(base, status='needs_clarification', reason=fields['reason'])
        queries = fields['queries'] if fields else interpretation.get('queries', [interpretation['query']])
        pair = re.fullmatch(
            r'(what colou?r is) (the [\w-]+) and (the [\w-]+)\??',
            interpretation['query'], re.I,
        )
        if pair:
            queries = [f'{pair[1]} {entity}?' for entity in pair.groups()[1:]]
        for query in queries:
            expanded.append((fragment, left, right))
            compiled.append(dict(interpretation, query=query,
                                 derivation='explicit_fields' if fields or len(queries) > 1 else 'question_syntax'))
    pieces = expanded
    if len(pieces) <= 1 and not background and presentation is None:
        return dict(base, content_query=compiled[0]['query']) if padding and compiled else base
    if not pieces:
        return dict(base, status='needs_clarification', reason='Please add a question after Questions:.')
    if len(pieces) > MAX_TASKS:
        return dict(base, status='limit_exceeded', reason=f'Please ask at most {MAX_TASKS} questions or commands at a time.')
    from cpu_llm.document_workflow import plan_document
    if any(not plan_document(item['query']) and
           not _LEADING.match(_mask(classify_response_request(item['query'])['content_query']))
           for item in compiled):
        return dict(base, status='needs_clarification', reason='Please put each question or command on its own line. Label background as Context: and the requests as Questions:.')
    entities = []
    if background:
        from cpu_llm.knowledge_graph import extract_facts
        from cpu_llm.prompt_intent import _name
        entities = list(dict.fromkeys(_name(f.subject) for f in extract_facts('user-context', background.split(':', 1)[-1])))
    tasks = []
    for index, (fragment, left, right) in enumerate(pieces):
        query = compiled[index]['query'].rstrip('?.!').strip()
        bindings = []
        ambiguous = False
        refs = list(_REF.finditer(_mask(query)))
        if refs:
            # Bind a singular reference only when exactly one antecedent is
            # available. A later task cannot retroactively resolve an earlier
            # pronoun, and plural references remain ambiguous.
            singular = {'it', 'its', 'he', 'she', 'him', 'her', 'his', 'hers', 'himself', 'herself'}
            if len(entities) == 1 and all(m[0].casefold() in singular for m in refs):
                for match in reversed(refs):
                    token = match[0].casefold()
                    possessive = token in {'its', 'his', 'hers'} or (
                        token == 'her' and bool(re.match(r'\s+\w', query[match.end():])))
                    replacement = entities[0] + ("'s" if possessive else '')
                    query = query[:match.start()] + replacement + query[match.end():]
                    bindings.append(dict(start=match.start(), end=match.end(), antecedent=entities[0], replacement=replacement))
            else:
                ambiguous = True
        entity = _entity(query) if not ambiguous else None
        if entity and not bindings and entity not in entities:
            entities.append(entity)
        task_id = f'q{index + 1}'
        tasks.append(dict(id=task_id, text=fragment, query=query, interpretation=compiled[index], source_start=left, source_end=right,
                          bindings=list(reversed(bindings)), depends_on=[tasks[-1]['id']] if bindings and tasks else [],
                          reference_unresolved=ambiguous, candidates=list(entities),
                          overlong=len(query) > MAX_TASK_CHARS))
    if any(task['overlong'] for task in tasks):
        return dict(base, status='limit_exceeded', reason=f'Please keep each individual question under {MAX_TASK_CHARS} characters; put longer source material in Context:.')
    return dict(base, status='multi', tasks=tasks, background=background, presentation=presentation,
                background_role='reference context, not verified evidence')


class RequestSessions:
    def __init__(self, ttl=1800, limit=256, clock=time.monotonic):
        self.ttl, self.limit, self.clock = ttl, limit, clock
        self.states = OrderedDict()
        self.lock = threading.RLock()

    def pop(self, key):
        with self.lock:
            for expired in [k for k, value in self.states.items() if self.clock() - value['touched'] >= self.ttl]:
                del self.states[expired]
            return self.states.pop(key, None) if key is not None else None

    def save(self, key, state):
        if key is None:
            return
        with self.lock:
            self.states[key] = dict(state, touched=self.clock())
            self.states.move_to_end(key)
            while len(self.states) > self.limit:
                self.states.popitem(last=False)


def combined_response_budget(plan):
    """Allocate optional material before generation; never clip judged proofs."""
    from cpu_llm.response_policy import classify_response_request
    presentation = plan.get('presentation') or {}
    count = len(plan['tasks'])
    detail = presentation.get('detail', 'standard')
    limits = presentation.get('requested_limits') or {}
    requested = min((limits[key] for key in ('sentences', 'items') if key in limits), default=None)
    target = requested if requested is not None else {'brief': count, 'standard': 6, 'detailed': 16}[detail]
    total = max(count, min(160, target))
    allocations = [1] * count
    ceilings = []
    for task in plan['tasks']:
        local = classify_response_request(task['query'])
        ceiling = local['item_budget'] if local['format'] == 'bullets' else local['sentence_budget']
        ceilings.append(ceiling if local['explicit'] else total)
    remaining = total - count
    while remaining:
        changed = False
        for index, ceiling in enumerate(ceilings):
            if remaining and allocations[index] < ceiling:
                allocations[index] += 1
                remaining -= 1
                changed = True
        if not changed:
            break
    return dict(schema='combined-response-budget-v1', optional_unit_budget=total,
                requested_unit_budget=requested, task_allocations=dict(zip(
                    (task['id'] for task in plan['tasks']), allocations)),
                budget_overridden_for_coverage=requested is not None and requested < count,
                scope='optional sentences/items; outcomes, required proof and citations preserved',
                hard_limit=False, word_limit_enforced=False)


def _aggregate(plan, results, tenant):
    """Render only already judged child output. Every planned item is accounted for."""
    by_id = {item['id']: item for item in results}
    entries, lines, evidence, supporting = [], [], [], []
    for task in plan['tasks']:
        entry = by_id.get(task['id'])
        if entry is None:
            entries.append(dict(id=task['id'], query=task['query'], status='pending'))
            prefix = '- ' if (plan.get('presentation') or {}).get('format') == 'bullets' else f"{len(lines) + 1}. "
            lines.append(f"{prefix}{task['id']}: Pending; an earlier question needs attention.")
            continue
        entries.append(entry)
        text = str((entry['result'].get('reply') or {}).get('text') or '')
        prefix = '- ' if (plan.get('presentation') or {}).get('format') == 'bullets' else f"{len(lines) + 1}. "
        lines.append(f"{prefix}{text}")
        evidence.extend(entry['result'].get('answer_evidence') or [])
        supporting.extend(entry['result'].get('supporting_evidence') or [])
    waiting = any(item['status'] == 'needs_clarification' for item in entries)
    incomplete = any(item['status'] not in {'answered', 'evidence_quote', 'hypotheses'} for item in entries)
    status = 'needs_clarification' if waiting else 'partial' if incomplete else 'answered'
    text = '\n\n'.join(lines)
    presentation = dict(plan.get('presentation') or {})
    presentation['combined_budget'] = plan.get('combined_budget') or combined_response_budget(plan)
    requested_items = (presentation.get('requested_limits') or {}).get('items')
    if requested_items is not None and requested_items < len(entries):
        presentation['budget_overridden_for_coverage'] = True
    response = dict(message=plan['original_message'], original_message=plan['original_message'], tenant_id=tenant,
                request_plan=plan, task_results=entries, answer=None, answer_status=status, status=status,
                needs_clarification=waiting, audit_passed=False,
                answer_evidence=evidence, supporting_evidence=supporting,
                reply=dict(text=text, body=text, answer_status=status, answer_evidence=evidence),
                judgment=dict(schema='request-judgment-v1', outcome=status,
                              verification='per_task', task_ids=[item['id'] for item in entries],
                              complete=not incomplete),
                response_plan=presentation or None)
    invention_tasks = [item['id'] for item in results if item['result'].get('invention', {}).get('triggered')]
    if invention_tasks:
        response['invention'] = dict(triggered=True, potentially_nondeterministic=True, task_ids=invention_tasks)
    return response


def run_request_plan(app, plan, propositions, options, *, pending=None):
    """Execute one task at a time and suspend on the first clarification."""
    from cpu_llm.document_workflow import execute_document, plan_document
    from cpu_llm.invention import execute_invention, invention_seed
    from cpu_llm.stylistic.profiles import extract_style_request
    state = pending or dict(plan=plan, results=[], cursor=0, propositions=propositions,
                            options=dict(options), batch_id=uuid.uuid4().hex)
    if 'combined_budget' not in state['plan']:
        state['plan']['combined_budget'] = combined_response_budget(state['plan'])
    results = state['results']
    tasks = state['plan']['tasks']
    for index in range(state['cursor'], len(tasks)):
        task = tasks[index]
        child_options = dict(state['options'])
        child_options['_response_budget'] = state['plan']['combined_budget']['task_allocations'][task['id']]
        child_options['caller'] = options.get('caller')
        parent_session = options.get('session_id')
        child_options['session_id'] = f"request:{state['batch_id']}:{task['id']}" if parent_session is not None else None
        query = state.pop('followup') if 'followup' in state else task['query']
        # Scenario text is unverified user context. Keep it out of the question
        # and pass it only as a second retrieval variant; _retrieve searches the
        # question normally, then adds scoped candidates from this contextual
        # query. No scenario statement is admitted as evidence or written to
        # the index.
        background = str(state['plan'].get('background') or '')
        if background and query == task['query']:
            scenario = background.split(':', 1)[-1].strip()
            if scenario:
                contextual_query = f"{query} {scenario}"
                hint = child_options.get('_retrieval_hint')
                if hint is None:
                    child_options['_retrieval_hint'] = (contextual_query,)
                elif isinstance(hint, tuple):
                    child_options['_retrieval_hint'] = (*hint, contextual_query)
                elif isinstance(hint, str):
                    child_options['_retrieval_hint'] = (hint, contextual_query)
        seed = invention_seed(query)
        if seed is None and query == task['query'] and state['plan'].get('presentation'):
            from cpu_llm.response_policy import classify_response_request
            if not classify_response_request(query)['explicit']:
                depth = state['plan']['presentation']['detail']
                query = 'Briefly ' + query if depth == 'brief' else query + ' in detail' if depth == 'detailed' else query
        presentation = state['plan'].get('presentation') or {}
        if presentation.get('format') in {'bullets', 'numbered'}:
            from cpu_llm.response_policy import classify_response_request
            child_plan = classify_response_request(query)
            overview = child_plan['mode'] == 'overview' or re.match(r'^(?:briefly\s+)?(?:explain|describe|tell me about|summari[sz]e)\b', query, re.I)
            if child_plan['format'] == 'prose' and overview:
                query += ' as bullet points' if presentation['format'] == 'bullets' else ' as a numbered list'
        document = plan_document(query) if seed is None else None
        if seed is not None:
            if any(child_options.get(key) is not None for key in
                   ('payment', 'authority', 'objective', 'hypothesis', 'causal_graph')):
                raise ValueError('Submit invention and other specialist requests separately.')
            result = execute_invention(app, query, seed, caller=child_options['caller'], as_of=child_options.get('as_of'))
        elif document is None:
            result = app._ask_single(query, state['propositions'], **child_options)
        else:
            if any(child_options.get(key) is not None for key in
                   ('payment', 'authority', 'objective', 'hypothesis', 'causal_graph')):
                raise ValueError('Submit specialist proposals as a separate request, not a document request.')
            result = execute_document(app, query, document, caller=child_options['caller'],
                                      as_of=child_options.get('as_of'),
                                      style=extract_style_request(query)['tone'])
        status = (result.get('answer_status') or (result.get('reply') or {}).get('answer_status')
                  or result.get('status') or (result.get('judgment') or {}).get('outcome') or 'insufficient_evidence')
        if result.get('needs_clarification'):
            status = 'needs_clarification'
        entry = dict(id=task['id'], query=task['query'], status=status, result=result)
        if index < len(results):
            results[index] = entry
        else:
            results.append(entry)
        state['cursor'] = index
        if status == 'needs_clarification':
            state['child_session_id'] = child_options['session_id']
            return _aggregate(state['plan'], results, app.tenant_id), state
        _clear_child(app, child_options)
        state['cursor'] = index + 1
        if status == 'blocked':
            break
    return _aggregate(state['plan'], results, app.tenant_id), None


def _clear_child(app, options):
    """Finished internal tasks must not evict pending user conversations."""
    from cpu_llm.clarification import scoped_session
    from contextlib import nullcontext
    caller = options.get('caller')
    key = scoped_session(app.tenant_id, None if caller is None else caller.caller_id,
                         None if caller is None else caller.allowed_sources,
                         options.get('session_id'), options.get('as_of'))
    if key is None:
        return
    for name, field in [('clarifications', 'pending'), ('references', 'states')]:
        store = getattr(app, name, None)
        if store is not None:
            with getattr(store, 'lock', nullcontext()):
                getattr(store, field).pop(key, None)


def dispatch_request(app, message, propositions, options, *, allow_context_handoff=False):
    """Public ask boundary: single requests retain their existing pipeline."""
    from cpu_llm.pipeline import _caller_for, empty_scope_result
    from cpu_llm.clarification import scoped_session, clarification_result
    from prismguard.runtime.factory import create_checker_rules_only

    context = _caller_for(app, options.get('caller'))
    refused = empty_scope_result(app.tenant_id, message, context)
    if refused is not None:
        return refused
    checker = getattr(app, 'guard', None) or create_checker_rules_only()
    if checker.check(message).decision != 'allow':
        return app._ask_single(message, propositions, **options)
    from cpu_llm.numeric_comparison import compare_prompt
    if compare_prompt(message) is not None:
        return app._ask_single(message, propositions, **options)
    # Do not intercept explicit specialists, policy/proposed transactions,
    # recovery overrides or established conversational continuations.
    from cpu_llm.semantic_understanding_node import legacy_scenario_enabled
    if legacy_scenario_enabled() and propositions is None and not any(options.get(k) for k in ("discover","imagine","deep","math","finance",
            "payment","authority","objective","hypothesis","causal_graph","session_id","account","grade",
            "child_safety","_retrieval_hint","_retained_hits","_response_budget")) and options.get("realization","deterministic")=="deterministic":
        from cpu_llm.scenario_context import parse_scenario, execute_scenario
        scenario=parse_scenario(message)
        if scenario is not None:
            return execute_scenario(app,message,scenario,context,options)
    planned = separate_request(message, interpreter=getattr(app, 'prompt_interpreter', None))
    if allow_context_handoff:
        from cpu_llm.request_context_handoff import enabled, single_context
        handoff = single_context(message, planned, propositions, options) if enabled() else None
        if handoff is not None:
            query, receipt = handoff
            model = getattr(getattr(getattr(getattr(app, 'index', None), 'pipeline', None), 'encoder', None), '_model', None)
            tokenizer = getattr(model, 'tokenizer', None)
            fits = tokenizer is None or len(tokenizer.encode(
                query, add_special_tokens=True, truncation=False, verbose=False)) <= model.max_seq_length
            if fits:
                result = app._ask_single(query, propositions, **options)
                return dict(result, original_message=message, request_context_handoff=receipt)
    message = planned.get('content_query', message)
    sessions = getattr(app, 'request_sessions', None)
    if planned['status'] == 'single' and sessions is None:
        return app._ask_single(message, propositions, **options)
    key = scoped_session(app.tenant_id, None if context is None else context.caller_id,
                         None if context is None else context.allowed_sources,
                         options.get('session_id'), options.get('as_of'))
    with app._session_turn(key):
        # Different parent sessions have different turn locks. Initialize the
        # shared registry under the appliance guard so neither can lose the
        # other's first pending plan.
        with getattr(app, '_session_guard', None) or threading.Lock():
            sessions = getattr(app, 'request_sessions', None)
            if sessions is None:
                clock = getattr(getattr(app, 'clarifications', None), 'clock', time.monotonic)
                sessions = app.request_sessions = RequestSessions(clock=clock)
        state = sessions.pop(key)
        if state and message.strip().casefold() in {'cancel', 'start over'}:
            child_options = dict(state['options'], caller=options.get('caller'), session_id=state.get('child_session_id'))
            app._ask_single('cancel', state['propositions'], **child_options)
            _clear_child(app, child_options)
            response = clarification_result(dict(status='cancelled', text='Cancelled the remaining questions.'), message, app.tenant_id)
            response['request_plan'] = state['plan']
            return response
        fresh_question = bool(_LEADING.match(message.strip()) and not re.match(r'^(?:how|what)\s+(?:it|its|they|their)\b', message.strip(), re.I))
        if state:
            current = state['results'][state['cursor']]['result']
            choices = (current.get('clarification') or {}).get('options') or []
            if any(message.casefold().strip(' .?!') == option.get('query', '').casefold().strip(' .?!') for option in choices):
                fresh_question = False  # An explicitly offered question is a confirmed choice.
        if state and planned['status'] == 'single' and not fresh_question:
            state['followup'] = message
            result, remaining = run_request_plan(app, state['plan'], state['propositions'], options, pending=state)
        else:
            if state:
                _clear_child(app, dict(state['options'], caller=options.get('caller'), session_id=state.get('child_session_id')))
            if planned['status'] == 'single':
                return app._ask_single(message, propositions, **options)
            if planned['status'] != 'multi':
                result = clarification_result(dict(status='needs_clarification', slot='request_structure',
                    text=planned['reason']), message, app.tenant_id)
                result['request_plan'] = planned
                return result
            model = getattr(getattr(getattr(getattr(app, 'index', None), 'pipeline', None), 'encoder', None), '_model', None)
            if model is not None and getattr(model, 'tokenizer', None) is not None:
                for task in planned['tasks']:
                    tokens = model.tokenizer.encode(task['query'], add_special_tokens=True, truncation=False, verbose=False)
                    if len(tokens) > model.max_seq_length:
                        result = clarification_result(dict(status='needs_clarification', slot='request_structure',
                            text=f"Please shorten question {task['id']} or move its background to Context:; it exceeds the encoder's {model.max_seq_length}-token window."), message, app.tenant_id)
                        result['request_plan'] = dict(planned, status='limit_exceeded')
                        return result
            if options.get('payment') is not None or options.get('authority') is not None:
                raise ValueError('Submit a payment proposal as a separate single request.')
            loop = getattr(app, 'clarifications', None)
            if key is not None and loop is not None:
                with loop.lock:
                    loop.pending.pop(key, None)
            result, remaining = run_request_plan(app, planned, propositions, options)
        if remaining:
            sessions.save(key, remaining)
            current = remaining['results'][remaining['cursor']]
            result['clarification'] = dict(current['result'].get('clarification') or {}, task_id=current['id'])
            if key is None:
                result['clarification']['continuation'] = 'Restate the unresolved question with its entity or criterion; no session state is stored.'
        elif key is not None and result.get('task_results') and getattr(app, 'references', None) is not None:
            # Retain user/resolved prompt context, never an answer or private
            # retrieved text, for an ordinary follow-up after the batch.
            last = result['task_results'][-1]
            child = last.get('result') or {}
            query = (child.get('reference_resolution') or {}).get('query') or last['query']
            app.references.prepare(query, key=key)
        if allow_context_handoff:
            from cpu_llm.request_context_handoff import enabled, candidate_receipt
            if enabled() and result.get('task_results') is not None:
                result['request_candidate_receipt'] = candidate_receipt(
                    result['task_results'], None if context is None else context.allowed_sources)
        if context is not None:
            result.update(caller_id=context.caller_id, request_id=context.request_id)
        return result

