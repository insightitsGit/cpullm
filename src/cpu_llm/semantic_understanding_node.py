"""Opt-in post-engine semantic understanding specialist (shadow mode).

The original reply is authoritative. Reuse the experimental scenario provider
only after the ordinary request is unresolved. The provider may return a
replayed proof, but this boundary never promotes it or writes knowledge.
"""
from copy import deepcopy
from hashlib import sha256
import os
import re

from cpu_llm.access import source_allowed

SCHEMA = 'semantic-understanding-node-v1'
FLAG = 'CPU_LLM_SEMANTIC_NODE'
_UNRESOLVED = frozenset({'partial', 'insufficient_evidence', 'unsupported'})
_SPECIAL = ('discover', 'imagine', 'deep', 'math', 'finance', 'payment',
            'authority', 'objective', 'hypothesis', 'causal_graph', 'session_id',
            'account', 'grade', 'child_safety', '_retrieval_hint', '_retained_hits',
            '_response_budget', 'as_of')
_PROTECTED = frozenset({'blocked', 'unavailable', 'conflicting', 'contradicted',
                        'needs_clarification', 'cancelled', 'answered', 'evidence_quote',
                        'derived_inference', 'computed', 'computed_approximate'})


def enabled():
    return os.getenv(FLAG) == '1'


def legacy_scenario_enabled():
    """The research interceptor is never the primary path in node mode."""
    return not enabled() and os.getenv('CPU_LLM_SCENARIO_EVIDENCE') == '1'


def _status(result):
    reply = result.get('reply') or {}
    return result.get('answer_status') or reply.get('answer_status') or result.get('status')


def eligibility_rejection(result, options):
    """First stable post-engine eligibility rejection; no retrieval or mutation.

    Useful for paired research diagnostics. Never relax a gate based on this
    code and never expose the original request or source data in a rejection.
    """
    if not isinstance(result, dict) or _status(result) not in _UNRESOLVED:
        return 'protected_or_complete_status'
    if result.get('semantic_understanding') is not None or result.get('task_results') is not None:
        return 'existing_receipt_or_compound'
    if result.get('needs_clarification'):
        return 'clarification'
    if result.get('answer_evidence'):
        return 'existing_answer_evidence'
    if result.get('access_error'):
        return 'access_error'
    if result.get('guard_decision') not in (None, 'allow') or result.get('proof_verified'):
        return 'guard_or_existing_proof'
    if any((result.get(k) or {}).get('proof_verified') for k in ('condition_binding', 'logical_compilation')):
        return 'existing_verified_binding'
    if any(s in _PROTECTED for s in (result.get('status'), (result.get('reply') or {}).get('answer_status'),
                                     (result.get('judgment') or {}).get('outcome'))):
        return 'protected_secondary_status'
    if (result.get('request_plan') or {}).get('status') in {'multi', 'limit_exceeded'}:
        return 'compound_or_plan_limit'
    if re.search(r'budget|limit|timeout|deadline|cancel', str(result.get('stop_reason') or ''), re.I):
        return 'budget_or_cancel'
    if options.get('realization', 'deterministic') != 'deterministic':
        return 'non_deterministic_realization'
    if options.get('strict_evidence'):
        return 'strict_evidence'
    if options.get('as_of') is not None or any(options.get(k) for k in _SPECIAL):
        return 'specialist_or_stateful_option'
    return None


def _eligible(result, options):
    return eligibility_rejection(result, options) is None


def _receipt(status, baseline, **fields):
    return dict(schema=SCHEMA, status=status, baseline_status=_status(baseline),
                mode='shadow', promotion='blocked', index_write=False, **fields)


def _scope_ok(value, rows, scope):
    """Every explicit source reference must be from this same scoped retrieval."""
    if isinstance(value, dict):
        if 'document_id' in value:
            doc = value['document_id']
            if not isinstance(doc, str) or doc not in rows or not source_allowed(doc, scope):
                return False
        return all(_scope_ok(v, rows, scope) for v in value.values())
    if isinstance(value, (tuple, list)):
        return all(_scope_ok(v, rows, scope) for v in value)
    return True


def _proof_evidence_ok(evidence, rows):
    if not isinstance(evidence, list) or not evidence:
        return False
    for e in evidence:
        if not isinstance(e, dict) or e.get('document_id') not in rows:
            return False
        text = rows[e['document_id']]
        start, end = e.get('start'), e.get('end')
        if type(start) is not int or type(end) is not int or not 0 <= start < end <= len(text):
            return False
        if text[start:end] != e.get('quote') or sha256(text.encode()).hexdigest() != e.get('source_sha256'):
            return False
        if 'structural_group' in e:
            from cpu_llm.semantic_blueprint_composition import checked_source
            if not checked_source(e,rows):return False
    return True


def _candidate_receipt(candidate, baseline, app, context):
    scope = None if context is None else context.allowed_sources
    if not isinstance(candidate, dict) or candidate.get('tenant_id') != app.tenant_id:
        return _receipt('invalid_candidate', baseline)
    if context is not None and (candidate.get('caller_id') != context.caller_id or candidate.get('request_id') != context.request_id):
        return _receipt('invalid_candidate', baseline)
    rows = {}
    for r in candidate.get('passages') or []:
        doc, text = r.get('document_id'), r.get('chunk_text')
        if not isinstance(doc, str) or not isinstance(text, str) or not source_allowed(doc, scope):
            return _receipt('invalid_candidate', baseline)
        if doc in rows and rows[doc] != text:
            return _receipt('invalid_candidate', baseline)
        rows[doc] = text
    if _status(candidate) in {'blocked', 'unavailable'}:
        return _receipt('provider_unavailable', baseline)
    selected = {k: candidate[k] for k in ('semantic_query_graph', 'relation_context', 'condition_binding',
                                         'logical_compilation', 'scenario_retrieval', 'semantic_root_profile', 'semantic_hops', 'semantic_diagnostics', 'semantic_language_plan', 'semantic_contract') if k in candidate}
    evidence = candidate.get('answer_evidence') or []
    base_ids = (selected.get('scenario_retrieval') or {}).get('base_ids') or []
    if any(doc not in rows or not source_allowed(doc, scope) for doc in base_ids):
        return _receipt('invalid_candidate', baseline)
    if not _scope_ok([selected, evidence], rows, scope):
        return _receipt('invalid_candidate', baseline)
    contract=selected.get("semantic_contract")
    if contract is not None:
        from cpu_llm.semantic_contract import validate
        plan=candidate.get("scenario_context") or {}
        q,sc=plan.get("question"),plan.get("scenario")
        if not isinstance(q,str) or not isinstance(sc,str) or not validate(contract,q,sc,candidate.get("passages",[]),scope):
            return _receipt("invalid_candidate",baseline)
    recall = (selected.get('scenario_retrieval') or {}).get('resonance') or {}
    if recall and (recall.get('promotion') != 'blocked' or recall.get('index_write') is not False):
        return _receipt('invalid_candidate', baseline)
    for ref in recall.get('sources', []):
        doc=ref.get('document_id')
        if doc not in rows or sha256(rows[doc].encode()).hexdigest()!=ref.get('source_sha256'):
            return _receipt('invalid_candidate', baseline)
    language = selected.get('semantic_language_plan') or {}
    if language and (language.get('promotion') != 'blocked' or language.get('reasoning_admission') is not False or language.get('index_write') is not False):
        return _receipt('invalid_candidate', baseline)
    for note in language.get('source_annotations', []):
        doc=note.get('document_id')
        if doc not in rows or sha256(rows[doc].encode()).hexdigest()!=note.get('source_sha256'):
            return _receipt('invalid_candidate', baseline)
        for mask in note.get('phrase_masks',[]):
            start,end=mask.get('start'),mask.get('end')
            if type(start) is not int or type(end) is not int or not 0<=start<end<=len(rows[doc]) or rows[doc][start:end]!=mask.get('text'):
                return _receipt('invalid_candidate', baseline)
    for note in [*language.get('source_ir_summary',[]),*language.get('source_lexical_sense_summary',[])]:
        doc=note.get('document_id')
        if doc not in rows or sha256(rows[doc].encode()).hexdigest()!=note.get('source_sha256'):
            return _receipt('invalid_candidate', baseline)
    kb_lexicon=language.get('kb_lexicon') or {}
    if kb_lexicon and (kb_lexicon.get('promotion')!='blocked' or kb_lexicon.get('index_write') is not False or kb_lexicon.get('reasoning_admission') is not False):
        return _receipt('invalid_candidate', baseline)
    for note in kb_lexicon.get('sources',[]):
        doc=note.get('document_id')
        if doc not in rows or sha256(rows[doc].encode()).hexdigest()!=note.get('source_sha256') or note.get('reasoning_admission') is not False:
            return _receipt('invalid_candidate', baseline)
    section=(selected.get('scenario_retrieval') or {}).get('section_scope') or {}
    if section and (section.get('promotion')!='blocked' or section.get('index_write') is not False):
        return _receipt('invalid_candidate', baseline)
    for ref in section.get('sources',[]):
        doc=ref.get('document_id');anchor=ref.get('anchor_id')
        if (doc not in rows or anchor not in rows or not source_allowed(anchor,scope)
                or sha256(rows[doc].encode()).hexdigest()!=ref.get('source_sha256')):
            return _receipt('invalid_candidate', baseline)
    diagnostic = selected.get('semantic_diagnostics') or {}
    if diagnostic:
        if diagnostic.get('promotion') != 'blocked' or diagnostic.get('index_write') is not False:
            return _receipt('invalid_candidate', baseline)
        deep=diagnostic.get('deep_trace') or {}
        if deep and (deep.get('promotion')!='blocked' or deep.get('index_write') is not False):
            return _receipt('invalid_candidate', baseline)
        for event in diagnostic.get('events', []):
            for key in ('sources','base','expanded','graphs'):
                for ref in event.get(key, []):
                    doc=ref.get('document_id')
                    if doc not in rows or sha256(rows[doc].encode()).hexdigest()!=ref.get('source_sha256'):
                        return _receipt('invalid_candidate', baseline)
    hop = selected.get('semantic_hops') or {}
    if hop.get('promotion') not in (None, 'blocked') or hop.get('index_write') not in (None, False):
        return _receipt('invalid_candidate', baseline)
    for ref in hop.get('new_sources', []):
        doc = ref.get('document_id')
        if doc not in rows or sha256(rows[doc].encode()).hexdigest() != ref.get('source_sha256'):
            return _receipt('invalid_candidate', baseline)
    for round_receipt in hop.get('rounds', []):
        recall = round_receipt.get('resonance') or {}
        if recall and (recall.get('promotion') != 'blocked' or recall.get('index_write') is not False):
            return _receipt('invalid_candidate', baseline)
        for ref in recall.get('sources', []):
            doc=ref.get('document_id')
            if doc not in rows or sha256(rows[doc].encode()).hexdigest()!=ref.get('source_sha256'):
                return _receipt('invalid_candidate', baseline)
    for grounding in [language.get('relation_grounding'),*hop.get('relation_rebindings',[])]:
        if grounding is None:continue
        if grounding.get('promotion')!='blocked' or grounding.get('index_write') is not False or grounding.get('reasoning_admission') is not False:
            return _receipt('invalid_candidate', baseline)
        for ref in grounding.get('candidates',[]):
            if ref.get('reasoning_admission') is not False or not _proof_evidence_ok([ref],rows):
                return _receipt('invalid_candidate', baseline)
        if any(t.get('reasoning_admission') is not False for t in grounding.get('search_targets',[])):
            return _receipt('invalid_candidate', baseline)
    for chain in hop.get('dynamic_chains', []):
        if chain.get('promotion') != 'blocked' or chain.get('index_write') is not False:
            return _receipt('invalid_candidate', baseline)
        for item in [*chain.get('candidates', []), *chain.get('domain_mappings', [])]:
            if item.get('promotion') != 'blocked' or item.get('claim_status') != 'UNVERIFIED_HYPOTHESIS':
                return _receipt('invalid_candidate', baseline)
            if 'mapping_id' in item and (item.get('reasoning_admission') is not False or item.get('index_write') is not False):
                return _receipt('invalid_candidate', baseline)
            spans = [dict(p['evidence'], source_sha256=p['evidence'].get('chunk_sha256'))
                     for p in item.get('premises', [])]
            if not _proof_evidence_ok(spans, rows):
                return _receipt('invalid_candidate', baseline)
    if hop.get('verified_candidate'):
        hp = hop.get('proof') or {}
        if hp.get('proof_verified') is not True or not _proof_evidence_ok(hp.get('evidence'), rows):
            return _receipt('invalid_candidate', baseline)
    for bound in [selected.get('logical_compilation') or {},selected.get('condition_binding') or {},
                  (selected.get('semantic_hops') or {}).get('proof') or {}]:
        role=(bound.get('logical_compiler') or {}).get('contextual_role_binding')
        if role is None:continue
        matches=role.get('matches',[])
        if (role.get('reasoning_admission') is not False or len(matches)>8 or
                any(m.get('reasoning_admission') is not False for m in matches) or
                (matches and not _proof_evidence_ok([m.get('source') for m in matches],rows))):
            return _receipt('invalid_candidate', baseline)
    binding = selected.get('condition_binding') or {}
    replayed = binding.get('proof_verified') is True
    if replayed:
        status, decision = binding.get('status'), binding.get('decision')
        shaped = (status == 'verified_under_assumptions' and decision in {'yes', 'no'} and bool(binding.get('proof'))
                  or status == 'verified_conditional' and decision == 'conditional'
                  and binding.get('conditional_implication_only') is True and bool(binding.get('branches')))
        if not shaped or _status(candidate) != 'derived_inference' or not _proof_evidence_ok(evidence, rows):
            return _receipt('invalid_candidate', baseline)
    return _receipt('candidate_ready' if rows else 'no_evidence', baseline,
                    source_ids=list(rows), foundation_release=app.foundation.release,
                    candidate_status=_status(candidate),
                    verifier_replayed_candidate=replayed,
                    candidate_decision=binding.get('decision') if replayed else None,
                    candidate_evidence=deepcopy(evidence) if replayed else [],
                    trace=deepcopy(selected))


def _execute_receipt(app, raw_message, message, baseline, *, context, options,
                     provider=None, standalone=False):
    """Single execution implementation for both trusted entry points."""
    try:
        guard = getattr(app, 'guard', None)
        if guard is None or any(guard.check(s).decision != 'allow' for s in dict.fromkeys((raw_message, message))):
            return _receipt('guard_blocked', baseline) if standalone else None
        from cpu_llm.scenario_context import parse_scenario, execute_scenario, parse_standalone
        # The public pipeline may rewrite its retrieval query before this
        # post-engine hook. Scenario structure must be recovered from the
        # authenticated original prompt, never from that lossy rewrite.
        parse_input = message if standalone else raw_message
        plan = (parse_standalone if standalone else parse_scenario)(parse_input)
        if plan is None:
            return _receipt('unsupported_request', baseline) if standalone else None
        foundation = getattr(app, 'foundation', None)
        graph = getattr(app, 'knowledge_graph', None)
        index_store = getattr(getattr(app, 'index', None), 'foundation', None)
        graph_store = getattr(graph, 'foundation', None)
        release = getattr(foundation, 'release', None)
        if (not release or getattr(index_store, 'release', None) != release
                or getattr(graph_store, 'release', None) != release
                or os.getenv('CPU_LLM_SEMANTIC_QUERY_GRAPH') != '1'):
            return _receipt('not_configured', baseline)
        candidate = (provider or execute_scenario)(app, raw_message, plan, context, options)
        receipt = _candidate_receipt(candidate, baseline, app, context)
        if os.getenv("CPU_LLM_PRISM_WISDOM") == "1":
            # Failures in the optional D layer must not erase a valid SUN
            # receipt. No new retrieval or node call is made here.
            try:
                from cpu_llm.prism_wisdom import assess
                receipt["prism_wisdom"]=assess(candidate,receipt,question=plan["question"],scenario=plan["scenario"],
                    scope=None if context is None else context.allowed_sources,
                    request_id=None if context is None else context.request_id,release=release,
                    nlp=graph.semantic_parser() if hasattr(graph,"semantic_parser") else None)
            except Exception as error:
                from cpu_llm.prism_wisdom import _receipt as wisdom_receipt
                receipt["prism_wisdom"]=wisdom_receipt("incomplete",stop_reason="wisdom_error",error_kind=type(error).__name__)
        if os.getenv("CPU_LLM_SUN_RELATION_TRACE")=="1" and os.getenv("CPU_LLM_SUN_DEEP_TRACE")=="1":
            # Candidate boundary and Wisdom run after the request-local deep
            # trace context has closed. Separate, explicitly non-authoritative.
            wisdom=receipt.get("prism_wisdom") or {}
            receipt["decision_trace"]=dict(schema="sun-post-gate-trace-v1",promotion="blocked",index_write=False,
                events=[dict(stage="candidate_boundary",status=receipt["status"],
                    verifier_replayed=receipt.get("verifier_replayed_candidate",False)),
                    dict(stage="wisdom",status=wisdom.get("status","not_invoked"),stop_reason=wisdom.get("stop_reason"),
                        research_tasks=[dict(kind=t.get("kind"),status=t.get("status"),authority=t.get("authority")) for t in wisdom.get("research_tasks",[])],
                        outcomes=len(wisdom.get("outcomes",[])),rendered=bool(wisdom.get("rendered_text")))])
        return receipt
    except Exception as error:
        return _receipt('provider_error', baseline, error_kind=type(error).__name__)


def run_semantic_understanding(app, message, *, context, provider=None):
    """Explicit trusted in-process specialist, never an app.ask retry.

    A real CallerContext from the host is mandatory. The caller cannot select
    source scope through prompt text. No process flag changes or promotion.
    """
    from cpu_llm.access import CallerContext
    from cpu_llm.strict_evidence import requested
    baseline = {'answer_status':'standalone'}
    def outcome(status):
        return dict(_receipt(status, baseline), execution_mode='standalone')
    if not enabled():
        return outcome('disabled')
    if not isinstance(context, CallerContext) or context.tenant_id != app.tenant_id or not context.allowed_sources:
        return outcome('access_denied')
    if not isinstance(message, str) or not message.strip() or len(message)>8000:
        return outcome('unsupported_request')
    if requested(message, bool(getattr(app,'strict_evidence',False)))[0]:
        return outcome('strict_evidence')
    receipt=_execute_receipt(app,message,message,baseline,context=context,
                             options={'realization':'deterministic'},provider=provider,standalone=True)
    return dict(receipt,execution_mode='standalone')


def attach_semantic_understanding(app, raw_message, message, baseline, *, context, options, provider=None):
    """Attach one shadow receipt after the authenticated original finalization."""
    if not enabled() or not _eligible(baseline, options):
        return baseline
    if context is not None and (context.tenant_id != app.tenant_id or not context.allowed_sources):
        return baseline
    receipt = _execute_receipt(app,raw_message,message,baseline,context=context,options=options,provider=provider)
    return dict(baseline, semantic_understanding=receipt) if receipt is not None else baseline
