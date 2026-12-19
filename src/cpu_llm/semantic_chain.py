"""Request-local adapter to the existing Compound executor and Synthesis operators.

Source relations, candidate compositions and node readings remain distinct.
There is no general dispatcher, shared registry, snapshot reload or promotion.
"""
from hashlib import sha256
from time import monotonic
from types import SimpleNamespace

from cpu_llm.access import source_allowed

SCHEMA = 'sun-dynamic-chain-v1'
MAX_CANDIDATES = 3


def _key(value):
    return ' '.join(str(value).casefold().split())


def _focus(value):
    words=_key(value).split()
    return ' '.join(words[1:] if words and words[0] in {'the','a','an'} else words)


def _goal(root):
    for frame in root.get('query_frames', []):
        if frame.get('origin') != 'query_goal' or frame.get('modal_candidates') or frame.get('scope_candidates'):
            continue
        predicates = frame.get('root_predicate_candidates', [])
        if len(predicates) != 1:
            continue
        roles = {r['role']:r for r in frame.get('roles', [])}
        subject = roles.get('nsubj')
        obj = roles.get('dobj') or roles.get('obj')
        if subject and obj and all(r.get('text') and r.get('reference_status') != 'unresolved_reference_or_possessive' for r in (subject,obj)):
            return subject['text'], predicates[0], obj['text']
    return None


def _packet(rows, scope, store):
    from cpu_llm.knowledge_graph import extract_facts
    from cpu_llm.qualified_relations import extract_qualified
    from cpu_llm.semantic_foundation import relation_context
    hits=[]
    for row in rows:
        doc,text=row['document_id'],row['chunk_text']
        if not source_allowed(doc,scope):
            continue
        facts=extract_facts(doc,text,foundation=store)
        qualified=extract_qualified(doc,text,store)
        guarded={r['quote'] for r in qualified if r.get('qualifications') or r.get('polarity')!='positive' or r.get('modality')!='asserted'}
        facts=[f for f in facts if f.sentence not in guarded]
        hits.append(dict(row, graph_evidence=[dict(subject=f.subject,relation=f.relation,object=f.object,sentence=f.sentence) for f in facts],
                         qualified_evidence=qualified))
    return relation_context(hits,{'release':store.release},scope)


def _candidates(statements, rows, goal):
    """Use Synthesis's own chain/alternative/competition operators. Only exact
    observed spans enter the index; reject approximate joins for this layer."""
    from cpu_llm.compound.discovery.candidates import Candidate, key
    from cpu_llm.compound.discovery.synthesis import RelationIndex, extend, alternatives, competing, recombine
    texts={r['document_id']:r['chunk_text'] for r in rows}
    edges=[]
    for s in statements:
        text=texts.get(s['document_id'],'')
        a,b=s['start'],s['end']
        if not 0<=a<b<=len(text) or text[a:b]!=s['quote']:
            continue
        proof=dict(s,chunk_sha256=sha256(text.encode()).hexdigest())
        edges.append(SimpleNamespace(subject=s['subject'],object=s['object'],kind=s['predicate'],
                     subject_key=key(s['subject']),object_key=key(s['object']),proofs=[proof]))
    index=RelationIndex(edges=edges)
    for e in edges:
        index.out[e.subject_key].append(e);index.into[e.object_key].append(e)
    start,predicate,target=goal
    def seed(e):
        return Candidate(subjects=(e.subject,),predicate=e.kind,object=e.object,pattern='direct',
                         text=f'{e.subject} {e.kind} {e.object}',producer='sun_source_seed',premises=(index.premise(e),))
    seeds=[seed(e) for e in edges if _focus(e.subject)==_focus(start) or _focus(e.object)==_focus(target)]
    base=Candidate(subjects=(start,),predicate=predicate,object=target,text=f'{start} {predicate} {target}',producer='sun_goal',pattern='direct')
    proposals=list(seeds)
    for left in seeds:
        # Recombine only exact directional joins; not a new inference rule.
        for e in edges:
            if _key(left.object)==_key(e.subject):
                combined=recombine(left,seed(e),1)
                if combined is not None:
                    proposals.append(combined)
        proposals.extend(extend(left,index,1,limit=2))
    proposals.extend(alternatives(base,index,1,limit=2))
    proposals.extend(competing(base,index,1,limit=2))
    found={}
    for c in proposals:
        path=(*c.subjects,*c.via,c.object)
        if len(c.subjects)!=1 or len(set(map(_key,path)))!=len(path):
            continue
        if not all(any(_key(p.subject)==_key(a) and _key(p.object)==_key(b) for p in c.premises) for a,b in zip(path,path[1:])):
            continue
        if _focus(c.subjects[0])!=_focus(start) and _focus(c.object)!=_focus(target):
            continue
        # Keep original predicates and spans, even when Synthesis labels the
        # hypothesis 'affects'. No generic edge is a causal rule.
        if len(c.premises)>1:
            # Synthesis sign algebra is a hypothesis generator, not a lawful
            # causal or quantitative composition. Preserve causal type only
            # for homogeneous causal paths; all mixed paths stay generic.
            predicate='causes' if all(p.predicate=='causes' for p in c.premises) else 'affects'
            c=c.with_(predicate=predicate,text=f'{c.subjects[0]} may {"cause" if predicate=="causes" else "affect"} {c.object} through {", ".join(c.via)}',
                      predictions=(),falsification='')
        identity=tuple((_key(p.subject),p.predicate,_key(p.object),p.evidence.evidence_id) for p in c.premises)
        found.setdefault(identity,c)
    return sorted(found.values(),key=lambda c:(not (_focus(c.subjects[0])==_focus(start) and _focus(c.object)==_focus(target)),
                  -len(c.premises),c.candidate_id))[:MAX_CANDIDATES]


def run_dynamic_chain(rows, root, *, scope, store, deadline):
    """Execute a typed composition -> candidate-specific reasoning DAG.

    Node receipts can nominate a *search target* for a subsequent hop. The
    existing compiler is still the exclusive verifier for proof candidates.
    """
    from cpu_llm.compound.budget import ExecutionBudget
    from cpu_llm.compound.executor import execute
    from cpu_llm.compound.ledger import ClaimLedger
    from cpu_llm.compound.registry import CapabilityRegistry, FunctionEngine, manifest
    from cpu_llm.compound.domains import IntelligenceDomain
    from cpu_llm.compound.schemas import NodeReceipt, ReceiptStatus, TaskEnvelope
    from cpu_llm.reasoning_context import ReasoningContext

    result=dict(schema=SCHEMA,status='unsupported_goal',promotion='blocked',index_write=False,
                tasks=[],candidates=[],readings=[],search_targets=[])
    goal=_goal(root)
    if goal is None:
        return result
    if monotonic()>=deadline:
        return dict(result,status='time_budget')
    if any(not source_allowed(r['document_id'],scope) for r in rows):
        return dict(result,status='invalid_scope')
    packet=_packet(rows,scope,store)
    context=ReasoningContext(rows=rows,scope=scope,relation_context=packet,max_calls=MAX_CANDIDATES+1)
    registry=CapabilityRegistry()
    budget=ExecutionBudget(dict(max_rounds=2,max_node_calls=MAX_CANDIDATES+2,max_parallel=1,
                                max_seconds=max(0,deadline-monotonic())))
    candidates={}
    def surface(value):
        # Unique observed spelling for advisory matching only; not identity proof.
        choices=sorted({_key(x) for r in context.relation_context['source_statements']
                        for x in (r['subject'],r['object']) if _focus(x)==_focus(value)})
        return choices[0] if len(choices)==1 else value
    def receipt(task,output):
        return NodeReceipt(task.task_id,task.capability_id,'1',ReceiptStatus.OK,typed_output=output)
    def compose(ctx,task,run):
        for c in _candidates(context.relation_context['source_statements'],rows,goal):
            candidates[c.candidate_id]=c
        return receipt(task,{'candidate_ids':list(candidates)})
    def review(ctx,task,run):
        ident=task.typed_input['candidate_id']
        if ident=='goal':
            subject,predicate,obj=goal
            subject,obj=surface(subject),surface(obj)
        else:
            c=candidates[ident]
            subject,predicate,obj=c.subjects[0],c.predicate,c.object
            if c.premises and all(p.predicate=='causes' for p in c.premises):
                predicate='causes'
        panel=context.advise(subject,predicate,obj)
        return receipt(task,dict(candidate_id=ident,subject=subject,predicate=predicate,object=obj,panel=panel))
    # Private, request-local registry only; no capability is registered globally.
    for name,fn in [('sun.compose',compose),('sun.review',review)]:
        registry.register(FunctionEngine(manifest(name,'1',IntelligenceDomain.DISCOVERY,['sun_shadow'],
                         'Request-local semantic shadow adapter',hypothesis=True,cacheable=False),fn))
    run=SimpleNamespace(registry=registry,budget=budget,ledger=ClaimLedger(),
                        services=SimpleNamespace(redactor=SimpleNamespace(scrub=lambda _: 'shadow node failed')),
                        event=lambda *a,**kw: None)
    def follow_up(ready,receipts,ctx,run):
        parent=ready[0]
        if parent.capability_id!='sun.compose' or receipts[parent.task_id].status is not ReceiptStatus.OK:
            return []
        ids=['goal',*receipts[parent.task_id].typed_output['candidate_ids']]
        return [TaskEnvelope(task_id=f'sun.review.{n}',capability_id='sun.review',goal='review_relation',
                    typed_input={'candidate_id':ident},parent_id=parent.task_id,dependencies=(parent.task_id,),origin='follow_up')
                for n,ident in enumerate(ids)]
    receipts,tasks,stop=execute([TaskEnvelope('sun.compose','sun.compose','compose_relations')],
                                SimpleNamespace(),run,follow_up=follow_up)
    result.update(status=stop,candidates=[c.public() for c in candidates.values()],
                  tasks=[dict(task_id=t.task_id,capability_id=t.capability_id,parent_id=t.parent_id,
                              dependencies=list(t.dependencies),status=receipts[t.task_id].status.value) for t in tasks])
    for t in tasks:
        rec=receipts[t.task_id]
        if t.capability_id!='sun.review' or rec.status is not ReceiptStatus.OK:
            continue
        review_output=rec.typed_output
        result['readings'].append(review_output)
        # A reviewed forward path reaching an intermediate endpoint can ask
        # for the missing link to the original goal; never assume that link.
        if review_output['candidate_id']=='goal':
            continue
        if (_focus(review_output['subject'])==_focus(goal[0]) and _focus(review_output['object'])!=_focus(goal[2])
                and review_output['predicate']==goal[1]
                and any(n['node']=='causal' and n['status']=='applied' and n['value']>0 for n in review_output['panel']['nodes'])):
            result['search_targets'].append(dict(kind='node_missing_link',query=' '.join((review_output['object'],goal[1],goal[2])),
                                  parent_candidate=review_output['candidate_id'],reasoning_admission=False))
    if any(r['candidate_id']=='goal' and any(n['node']=='causal' and n['status']=='applied' and n['value']>0
           for n in r['panel']['nodes']) for r in result['readings']):
        result['search_targets']=[]
    return result
