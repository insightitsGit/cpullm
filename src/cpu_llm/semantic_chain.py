"""Request-local adapter to the existing Compound executor and Synthesis operators.

Source relations, candidate compositions and node readings remain distinct.
There is no general dispatcher, shared registry, snapshot reload or promotion.
"""
from hashlib import sha256
from time import monotonic
from types import SimpleNamespace

from cpu_llm.access import source_allowed

SCHEMA = 'sun-dynamic-chain-v2'
MAX_CANDIDATES = 6
MAX_PATH_EDGES = 4
MAX_FRONTIER = 24
MAX_PROPOSALS = 96
MAX_MAPPINGS = 2


def _key(value):
    return ' '.join(str(value).casefold().split())


def _focus(value):
    words=_key(value).split()
    return ' '.join(words[1:] if words and words[0] in {'the','a','an'} else words)


def _goal(root,rejections=None):
    def reject(reason):
        if rejections is not None:
            rejections[reason]=rejections.get(reason,0)+1
    for frame in root.get('query_frames', []):
        if frame.get('origin') != 'query_goal':
            continue
        if frame.get('modal_candidates') or frame.get('scope_candidates'):
            reject('unresolved_modality_or_scope');continue
        predicates = frame.get('root_predicate_candidates', [])
        if len(predicates) != 1:
            reject('missing_or_ambiguous_root_predicate');continue
        roles = {r['role']:r for r in frame.get('roles', [])}
        subject = roles.get('nsubj')
        obj = roles.get('dobj') or roles.get('obj')
        if subject and obj and all(r.get('text') and r.get('reference_status') != 'unresolved_reference_or_possessive' for r in (subject,obj)):
            return subject['text'], predicates[0], obj['text']
        reject('missing_or_unresolved_argument_roles')
    if rejections is not None and not rejections:
        reject('no_query_goal_frame')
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


def _source_index(statements, rows):
    from cpu_llm.compound.discovery.candidates import key
    from cpu_llm.compound.discovery.synthesis import RelationIndex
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
    edges.sort(key=lambda e:(_key(e.subject),e.kind,_key(e.object),e.proofs[0]['document_id'],e.proofs[0]['start']))
    index=RelationIndex(edges=edges)
    for e in edges:
        index.out[e.subject_key].append(e);index.into[e.object_key].append(e)
    return index


def _path(c):
    return (*c.subjects,*c.via,c.object)


def _path_namespace(c):
    names={_namespace(p.evidence.document_id) for p in c.premises}
    return next(iter(names)) if len(names)==1 else None


def _valid_path(c):
    path=_path(c)
    return (len(c.subjects)==1 and 2<=len(path)<=MAX_PATH_EDGES+1
            and len(set(map(_key,path)))==len(path)
            and len(c.premises)==len(path)-1
            and (len(c.premises)==1 or _path_namespace(c) is not None)
            and all(_key(p.subject)==_key(a) and _key(p.object)==_key(b)
                    for p,a,b in zip(c.premises,path,path[1:])))


def _signature(c):
    return tuple((_key(p.subject),p.predicate,_key(p.object)) for p in c.premises)


def _candidates(index, goal, deadline):
    """Bounded multi-generation reuse of Synthesis, followed by diverse selection."""
    from cpu_llm.compound.discovery.candidates import Candidate
    from cpu_llm.compound.discovery.synthesis import alternatives, competing, recombine
    start,predicate,target=goal
    def seed(e):
        return Candidate(subjects=(e.subject,),predicate=e.kind,object=e.object,pattern='direct',
                         text=f'{e.subject} {e.kind} {e.object}',producer='sun_source_seed',premises=(index.premise(e),))
    def complete(c):
        return _focus(c.subjects[0])==_focus(start) and _focus(c.object)==_focus(target)
    def priority(c):
        return (not complete(c),not all(p.predicate==predicate for p in c.premises),-len(c.premises),_signature(c),c.candidate_id)
    seeds=[seed(e) for e in index.edges if _focus(e.subject)==_focus(start) or _focus(e.object)==_focus(target)]
    base=Candidate(subjects=(start,),predicate=predicate,object=target,text=f'{start} {predicate} {target}',producer='sun_goal',pattern='direct')
    proposals={}
    def add(c):
        if c is None or not _valid_path(c) or len(proposals)>=MAX_PROPOSALS:
            return False
        sig=_signature(c)
        if sig in proposals:
            return False
        if len(c.premises)>1:
            # Never transfer Discovery's speculative sign algebra to a physical law.
            pred='causes' if all(p.predicate=='causes' for p in c.premises) else 'affects'
            c=c.with_(predicate=pred,text=f'{c.subjects[0]} may {"cause" if pred=="causes" else "affect"} {c.object} through {", ".join(c.via)}',
                      predictions=(),falsification='',assumptions=('Requires compatible entity identity, context and conditions at every link.',))
        proposals[sig]=c
        return True
    for c in seeds:
        add(c)
    frontier=sorted(seeds,key=priority)[:MAX_FRONTIER]
    for generation in range(1,MAX_PATH_EDGES):
        next_frontier=[]
        for c in frontier:
            if monotonic()>=deadline or len(proposals)>=MAX_PROPOSALS:
                break
            if len(c.premises)>=MAX_PATH_EDGES or complete(c):
                continue
            # Exact directional joins; expand forward from the source and
            # backward from the target without reversing any relation.
            for e in index.edges:
                if monotonic()>=deadline or len(proposals)>=MAX_PROPOSALS:
                    break
                joined=None
                if _key(c.object)==_key(e.subject):
                    joined=recombine(c,seed(e),generation)
                elif _key(e.object)==_key(c.subjects[0]):
                    joined=recombine(seed(e),c,generation)
                if add(joined):
                    next_frontier.append(proposals[_signature(joined)])
        frontier=sorted(next_frontier,key=priority)[:MAX_FRONTIER]
        if not frontier:
            break
    # Synthesis's alternate and competing operators use the same local index.
    # Exclude already observed mediators from the competing-driver category.
    full=sorted((c for c in proposals.values() if complete(c)),key=priority)
    primary=full[0] if full else base
    for c in alternatives(primary,index,1,limit=MAX_FRONTIER):
        add(c)
    full=sorted((c for c in proposals.values() if complete(c)),key=priority)
    primary_namespace=_path_namespace(full[0]) if full else None
    mediators={_focus(v) for c in full if _path_namespace(c)==primary_namespace for v in c.via}
    rivals=[]
    for c in competing(primary,index,1,limit=MAX_FRONTIER):
        if not _valid_path(c) or (primary_namespace is not None and _path_namespace(c)!=primary_namespace) or _focus(c.subjects[0]) in mediators or _focus(c.subjects[0])==_focus(start):
            continue
        # Preserve the source's actual root predicate, not a sign-derived claim.
        rivals.append(c.with_(predicate=c.premises[0].predicate,predictions=(),falsification=''))
    selected=[];selected_signatures=set();families={}
    def choose(c,family):
        sig=_signature(c)
        if len(selected)>=MAX_CANDIDATES or sig in selected_signatures or c.candidate_id in families:
            return
        selected.append(c);selected_signatures.add(sig);families[c.candidate_id]=family
    ranked=sorted(proposals.values(),key=priority)
    if full:
        choose(full[0],'vertical')
        for c in full[1:]:
            if c.via!=full[0].via and _path_namespace(c)==primary_namespace:
                choose(c,'horizontal_alternative');break
    elif ranked:
        choose(ranked[0],'vertical')
    if rivals:
        choose(sorted(rivals,key=priority)[0],'horizontal_competing')
    for c in ranked:
        if _focus(c.subjects[0])==_focus(start) and not complete(c):
            choose(c,'vertical');break
    for c in ranked:
        if _focus(c.object)==_focus(target) and not complete(c):
            choose(c,'vertical');break
    for c in [*full,*rivals,*ranked]:
        family='horizontal_competing' if c.operator=='competing_explanation' else 'horizontal_alternative' if complete(c) and full and c.via!=full[0].via and _path_namespace(c)==primary_namespace else 'vertical'
        choose(c,family)
    return selected,families


def _namespace(document_id):
    # Match the existing CrossDomain KB-prefix convention; these are hints,
    # not independently verified domain classifications or authorization.
    from cpu_llm.source_ids import prefix_of
    try:
        name=prefix_of(document_id).split('-',1)[0].casefold()
    except ValueError:
        return None
    return 'mathematics' if name=='math' else name


def _mappings(index, goal, store):
    """Role-aligned source pairs across named KB namespaces, no identity join."""
    start,predicate,target=goal
    spec=store.predicate(predicate)
    if not spec or not spec.get('subject') or not spec.get('object'):
        return []
    anchors=sorted((e for e in index.edges if e.kind==predicate and (_focus(e.subject)==_focus(start) or _focus(e.object)==_focus(target))),
                   key=lambda e:(not _focus(e.subject)==_focus(start),_key(e.subject),_key(e.object)))
    result=[];seen=set();peer_seen=set()
    for a in anchors:
        left=index.premise(a);ld=_namespace(left.evidence.document_id)
        for b in index.edges:
            if b.kind!=predicate or {_focus(a.subject),_focus(a.object)} & {_focus(b.subject),_focus(b.object)}:
                continue
            right=index.premise(b);rd=_namespace(right.evidence.document_id)
            signature=(ld,rd,_key(a.subject),_key(a.object),_key(b.subject),_key(b.object))
            if not ld or not rd or ld==rd or signature in seen or (rd,_key(b.subject),_key(b.object)) in peer_seen:
                continue
            seen.add(signature);peer_seen.add((rd,_key(b.subject),_key(b.object)))
            result.append(dict(mapping_id=f'sun-map-{len(result)}',predicate=predicate,
                namespaces=[ld,rd],namespace_status='kb_prefix_hint',roles=[spec['subject'],spec['object']],
                premises=[left.public(),right.public()],claim_status='UNVERIFIED_HYPOTHESIS',promotion='blocked',index_write=False,
                reasoning_admission=False))
            if len(result)>=MAX_MAPPINGS:
                return result
    return result


def _review_mapping(mapping, encode):
    """Existing analogical node receives only observed, aligned endpoint vectors."""
    reading=dict(status='needs_input',node='analogical',reason='compatible dense encoder required')
    if encode is not None:
        try:
            import numpy as np
            from cpu_llm.reasoning.registry import get
            a,b=mapping['premises']
            vectors=np.asarray(encode([a['subject'],a['object'],b['subject'],b['object']]),dtype=float)
            if vectors.ndim!=2 or len(vectors)!=4 or not np.isfinite(vectors).all() or any(np.linalg.norm(vectors[i+1]-vectors[i])==0 for i in (0,2)):
                return dict(mapping_id=mapping['mapping_id'],node='analogical',status='needs_input',reason='invalid or degenerate vectors',promotion='blocked')
            reading=get('analogical').decide(a=vectors[0],b=vectors[1],c=vectors[2],d=vectors[3]).public()
            reading.update(status='applied',label='role-aligned vector parallelism; not evidence transfer')
        except Exception as error:
            reading=dict(node='analogical',status='error',reason=type(error).__name__)
    return dict(mapping_id=mapping['mapping_id'],promotion='blocked',**{k:v for k,v in reading.items() if k!='promotion'})


def run_dynamic_chain(rows, root, *, scope, store, deadline, encode=None):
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
                tasks=[],candidates=[],readings=[],domain_mappings=[],mapping_readings=[],search_targets=[])
    goal_rejections={}
    goal=_goal(root,goal_rejections)
    if goal is None:
        result["goal_rejections"]=goal_rejections
    if goal is None:
        return result
    if monotonic()>=deadline:
        return dict(result,status='time_budget')
    if any(not source_allowed(r['document_id'],scope) for r in rows):
        return dict(result,status='invalid_scope')
    if len({r['document_id'] for r in rows})!=len({(r['document_id'],r['chunk_text']) for r in rows}):
        return dict(result,status='conflicting_source_version')
    packet=_packet(rows,scope,store)
    context=ReasoningContext(rows=rows,scope=scope,relation_context=packet,max_calls=MAX_CANDIDATES+1)
    registry=CapabilityRegistry()
    budget=ExecutionBudget(dict(max_rounds=2,max_node_calls=MAX_CANDIDATES+MAX_MAPPINGS+2,max_parallel=1,
                                max_seconds=max(0,deadline-monotonic())))
    candidates={}
    families={}
    mappings={}
    def surface(value):
        # Unique observed spelling for advisory matching only; not identity proof.
        choices=sorted({_key(x) for r in context.relation_context['source_statements']
                        for x in (r['subject'],r['object']) if _focus(x)==_focus(value)})
        return choices[0] if len(choices)==1 else value
    def receipt(task,output):
        return NodeReceipt(task.task_id,task.capability_id,'1',ReceiptStatus.OK,typed_output=output)
    def compose(ctx,task,run):
        index=_source_index(context.relation_context['source_statements'],rows)
        selected,labels=_candidates(index,goal,deadline)
        families.update(labels)
        for c in selected:
            candidates[c.candidate_id]=c
        for m in _mappings(index,goal,store):
            mappings[m['mapping_id']]=m
        return receipt(task,{'candidate_ids':list(candidates),'mapping_ids':list(mappings)})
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
        if ident=='goal':
            # Matching spelling across KB namespaces is not evidence of shared
            # entity identity. Review the primary candidate's namespace only.
            primary=next(iter(candidates.values()),None)
            if primary is None:
                panel=context.advise(subject,predicate,obj)
            else:
                goal_packet=context.relation_context
                namespace=_path_namespace(primary)
                goal_packet['source_statements']=[r for r in goal_packet['source_statements'] if _namespace(r['document_id'])==namespace]
                panel=ReasoningContext(rows=rows,scope=scope,relation_context=goal_packet,max_calls=1).advise(subject,predicate,obj)
        else:
            # Do not let a different path in the full packet satisfy this
            # candidate's connectivity check. Preserve all qualified records.
            candidate_packet=context.relation_context
            keys={(p.evidence.document_id,p.evidence.start,p.predicate,_key(p.subject),_key(p.object)) for p in c.premises}
            candidate_packet['source_statements']=[r for r in candidate_packet['source_statements'] if
                (r['document_id'],r['start'],r['predicate'],_key(r['subject']),_key(r['object'])) in keys]
            panel=ReasoningContext(rows=rows,scope=scope,relation_context=candidate_packet,max_calls=1).advise(subject,predicate,obj)
        return receipt(task,dict(candidate_id=ident,subject=subject,predicate=predicate,object=obj,panel=panel))
    def analogy(ctx,task,run):
        return receipt(task,_review_mapping(mappings[task.typed_input['mapping_id']],encode))
    # Private, request-local registry only; no capability is registered globally.
    for name,fn in [('sun.compose',compose),('sun.review',review),('sun.analogy',analogy)]:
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
        reviews=[TaskEnvelope(task_id=f'sun.review.{n}',capability_id='sun.review',goal='review_relation',
                    typed_input={'candidate_id':ident},parent_id=parent.task_id,dependencies=(parent.task_id,),origin='follow_up')
                for n,ident in enumerate(ids)]
        return reviews+[TaskEnvelope(task_id=f'sun.analogy.{n}',capability_id='sun.analogy',goal='review_role_mapping',
                    typed_input={'mapping_id':ident},parent_id=parent.task_id,dependencies=(parent.task_id,),origin='follow_up',priority=200)
                    for n,ident in enumerate(receipts[parent.task_id].typed_output['mapping_ids'])]
    receipts,tasks,stop=execute([TaskEnvelope('sun.compose','sun.compose','compose_relations')],
                                SimpleNamespace(),run,follow_up=follow_up)
    result.update(status=stop,candidates=[dict(c.public(),expansion_axis=families[c.candidate_id]) for c in candidates.values()],
                  domain_mappings=list(mappings.values()),
                  tasks=[dict(task_id=t.task_id,capability_id=t.capability_id,parent_id=t.parent_id,
                              dependencies=list(t.dependencies),status=receipts[t.task_id].status.value) for t in tasks])
    for t in tasks:
        rec=receipts[t.task_id]
        if rec.status is not ReceiptStatus.OK:
            continue
        if t.capability_id=='sun.analogy':
            result['mapping_readings'].append(rec.typed_output)
            continue
        if t.capability_id!='sun.review':
            continue
        review_output=rec.typed_output
        result['readings'].append(review_output)
    goal_connected=any(r['candidate_id']!='goal' and _focus(r['subject'])==_focus(goal[0]) and _focus(r['object'])==_focus(goal[2]) and any(n['node']=='causal' and n['status']=='applied' and n['value']>0
           for n in r['panel']['nodes']) for r in result['readings'])
    vertical=[];horizontal=[];cross=[]
    for reading in result['readings']:
        ident=reading['candidate_id']
        if ident=='goal' or not any(n['node']=='causal' and n['status']=='applied' and n['value']>0 for n in reading['panel']['nodes']):
            continue
        c=candidates[ident]
        if reading['predicate']!=goal[1]:
            continue
        def hint(kind,query):
            return dict(kind=kind,query=query,parent_candidate=ident,reasoning_admission=False)
        if not goal_connected and _focus(reading['subject'])==_focus(goal[0]) and _focus(reading['object'])!=_focus(goal[2]):
            vertical.append(hint('node_missing_link',' '.join((reading['object'],goal[1],goal[2]))))
        elif families[ident]=='horizontal_competing':
            horizontal.append(hint('node_competing_link',' '.join((goal[0],goal[1],reading['subject']))))
        elif not goal_connected and _focus(reading['object'])==_focus(goal[2]) and _focus(reading['subject'])!=_focus(goal[0]):
            vertical.append(hint('node_missing_link',' '.join((goal[0],goal[1],reading['subject']))))
    # Peer-domain searches stay within the peer's own vocabulary and unchanged ACL.
    for reading in result['mapping_readings']:
        if reading['status']!='applied':
            continue
        m=mappings[reading['mapping_id']];peer=m['premises'][1]
        cross.append(dict(kind='node_domain_continuation',query=' '.join((peer['object'],m['predicate'])),
                 parent_mapping=m['mapping_id'],namespace_hint=m['namespaces'][1],reasoning_admission=False))
    # Reserve one next-hop slot for each axis before filling remaining slots.
    ordered=[*vertical[:1],*horizontal[:1],*cross[:1],*vertical[1:],*horizontal[1:],*cross[1:]]
    seen=set()
    for target in ordered:
        normalized=_key(target['query'])
        if normalized not in seen:
            seen.add(normalized);result['search_targets'].append(target)
    return result
