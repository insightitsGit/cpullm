"""Evaluation-only stage isolation. No product code changes, no answer label in
oracle annotations, no oracle supplied to Appliance.ask or to persistent stores.
The direct verifier test measures entailment *given human-supplied structures*,
not truth, native admission, source completeness or benchmark answer accuracy.
"""
import argparse
import importlib.util
import json
import os
import re
import subprocess
from collections import Counter
from hashlib import sha256
from pathlib import Path

HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('frozen_inputs',HERE/'probe-foundation-24.py')
frozen=importlib.util.module_from_spec(spec);spec.loader.exec_module(frozen)


def load_inputs(out, subset=None):
    if subset:
        # Only for local development with connector-verified archived inputs.
        qs=json.loads((subset/'questions-subset.json').read_text())
        docs=[json.loads(p.read_text()) for p in sorted(subset.glob('doc-*.json'))]
        return qs,{d['url']:d for d in docs}
    ids=re.findall(r'^### A\d+\. (dev-\d+)$',frozen.ARTICLE.read_text(),re.M)
    ref=json.loads(frozen.FROZEN.read_text())
    assert ids==[c['id'] for c in ref['cases']] and len(ids)==len(set(ids))==24
    qs={q['id']:q for q in frozen.fetch('dev.json',frozen.FILES['dev.json'],out)}
    docs={d['url']:d for d in frozen.fetch('documents.json',frozen.FILES['documents.json'],out)}
    return [qs[i] for i in ids],docs


def exact_source(doc, index, anchor):
    raw=doc['contents'][index]
    body=frozen.clean(raw)
    if anchor not in body:
        raise ValueError(f'Annotation anchor mismatch [{index}]: {anchor!r} in {body!r}')
    return dict(document_id=f'archived-source-p{index:04d}', source_index=index,
        quote=body, start=0, end=len(body), source_sha256=sha256(body.encode()).hexdigest(),
        html_tag=(re.match(r'<([a-z0-9]+)',raw,re.I) or [None,'unknown'])[1],
        anchor=anchor)


def headings(doc, gold):
    """Record actual ancestor headings that are discarded as markup by clean()."""
    stack=[]; hit=[]
    for i,raw in enumerate(doc['contents']):
        h=re.match(r'<h([1-6])(?:\s[^>]*)?>',raw,re.I)
        if h:
            level=int(h[1]);stack=[x for x in stack if x['level']<level]
            stack.append(dict(level=level,index=i,text=frozen.clean(raw)))
        if frozen.clean(raw) in gold:
            hit.append(dict(index=i,text=frozen.clean(raw),headings=list(stack)))
    return hit


def annotated_replay(question, doc, annotation, store):
    from cpu_llm.condition_binding import evaluate_bound_groups,_closure,_relevant
    from cpu_llm.semantic_atoms import negate
    from cpu_llm.reasoning.registry import get
    from cpu_llm.qualified_relations import extract_qualified
    assert annotation['id']==question['id']
    assumed=[]
    for a in annotation['assumptions']:
        origin=a.get('origin','scenario')
        text=question['question'] if origin=='question_hypothesis' else question['scenario']
        assert a['span'] in text,(question['id'],a['span'])
        assumed.append(dict(atom=tuple(a['atom']),text=a['span'],status=origin))
    rules=[]
    for r in annotation['rules']:
        src=[exact_source(doc,x['index'],x['anchor']) for x in r['source']]
        # Multiple spans are annotation provenance, not native compiler receipts.
        rules.append(dict(head=tuple(r['head']),premises=tuple(map(tuple,r['premises'])),exceptions=(),
            source=dict(src[-1],annotation_sources=src),note=r['note']))
    goal=tuple(annotation['goal']);groups={'same_archived_source':rules}
    calls=[]
    class Recorder:
        def __init__(self,name): self.name=name;self.node=get(name)
        def decide(self,**kwargs):
            result=self.node.decide(**kwargs);calls.append(dict(node=self.name,detail=result.detail));return result
    def node(name):return Recorder(name)
    direct=evaluate_bound_groups(groups,goal,assumed,node,{'annotation_only':True})
    branches=[]
    known,_,exhausted=_closure({a['atom'] for a in assumed},_relevant(rules,goal))
    assert not exhausted
    if direct['status']=='unresolved':
        for r in _relevant(rules,goal):
            if r['head'] not in (goal,negate(goal)):continue
            missing=[p for p in r['premises'] if p not in known]
            if not missing or any(negate(p) in known for p in missing):continue
            hypothetical=assumed+[dict(atom=p,status='hypothetical_only') for p in missing]
            checked=evaluate_bound_groups(groups,goal,hypothetical,node,{'annotation_only':True})
            branches.append(dict(sufficient_if=missing,result=checked))
    # Contrast exact lexical nomination with actual seed alias/sense lookup.
    # This is deliberately not semantic acceptance and not a production ablation.
    cues=[]
    for c in annotation['cues']:
        text=question['question'] if c['where']=='question' else frozen.clean(doc['contents'][c['index']])
        assert re.search(r'(?<!\w)'+re.escape(c['surface'])+r'(?!\w)',text,re.I),(question['id'],c)
        raw={c['surface'].casefold()}
        enriched=raw|{v['id'] for v in store.predicate_types(c['surface'])}|{v['id'] for v in store.senses(c['surface'])}
        candidates=extract_qualified("archived-source",text,store) if c["where"]=="source" else []
        cues.append(dict(c,raw_candidates=sorted(raw),foundation_candidates=sorted(enriched),
            raw_match=c['candidate'] in raw,foundation_match=c['candidate'] in enriched,
            existing_qualified_candidates=[dict(predicate=x["predicate"],modality=x["modality"],subject=x["subject"],object=x["object"]) for x in candidates]))
    return dict(id=question['id'],scope=annotation['scope'],limitations=annotation['limitations'],
        goal=goal,assumptions=assumed,rules=rules,oracle_direct=direct,oracle_hypothetical=branches,
        node_calls=calls,cue_nominations=cues,production_verified=False,source_completeness_certified=False)


def compact_oracle(r):
    return dict(id=r['id'],direct=r['oracle_direct']['status'],direct_entailment=bool(r['oracle_direct'].get('proof_verified')),
        hypothetical_entailments=sum(x['result'].get('proof_verified',False) for x in r['oracle_hypothetical']),
        node_calls=Counter(x['node'] for x in r['node_calls']),
        cue_raw_matches=sum(x['raw_match'] for x in r['cue_nominations']),cue_foundation_matches=sum(x['foundation_match'] for x in r['cue_nominations']),
        cues=len(r['cue_nominations']),production_verified=False)


def diagnostic_arms(questions,docs,out,nlp):
    from cpu_llm.documents import SourceDocument
    from cpu_llm.pipeline import Appliance
    from cpu_llm.access import CallerContext,source_allowed
    from cpu_llm.logical_compiler import compile_prompt,source_compilation,_sentences,compile_rule
    from cpu_llm.logical_binding import bind_compiled
    from cpu_llm.semantic_query_graph import prompt_graph
    from cpu_llm.semantic_foundation import interpret
    from cpu_llm.foundation_store import bundled_foundation
    from cpu_llm.retrieval import default_checkpoint
    from cpu_llm.reasoning.registry import get
    urls=list(dict.fromkeys(q['url'] for q in questions));assert len(urls)==17
    sources={url:f'conditional-policy-{i+1:02d}' for i,url in enumerate(urls)}
    source_docs=[SourceDocument(sources[url],tuple(filter(None,map(frozen.clean,docs[url]['contents'])))) for url in urls]
    cases=[];unique_rejections={};source_cache={}
    settings=dict(checkpoint_sha256=sha256(default_checkpoint().read_bytes()).hexdigest(),enabled_channels=None,
        git_commit=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),archived_input_blobs=frozen.FILES)
    with Appliance(namespace='relational-stage-isolation',state_dir=out/'state',small_talk=False) as app:
        app.ingest(source_docs,consolidate='end')
        settings['enabled_channels']=dict(app.knowledge_graph.enabled_channels)
        for q in questions:
            scope=frozenset({sources[q['url']]+'-p'})
            caller=CallerContext.make(app.tenant_id,'relational-stage-isolation',scope)
            result=app.ask(f'Context:\n{q["scenario"]}\nQuestions:\n{q["question"]}',caller=caller)
            assert result.get('answer_status')!='unavailable'
            normal=result.get('passages') or []
            rows,_=app.index.strict_source_rows(scope)
            gold=list(dict.fromkeys(filter(None,map(frozen.clean,q['evidences']))))
            gold_rows=[r for r in rows if any(g in frozen.clean(r['chunk_text']) for g in gold)]
            gold_recall=frozen.evidence_coverage([r['chunk_text'] for r in gold_rows],gold)
            assert gold_recall in (None,1.0),(q['id'],gold_recall)
            assert all(source_allowed(r['document_id'],scope) for r in [*normal,*gold_rows])
            # Keep original normal retrieval plus exact gold chunks; not a new KB, not complete source scope.
            aug=list({r['document_id']:r for r in [*gold_rows,*normal]}.values())
            stored=app.knowledge_graph.semantic_for_documents(aug,allowed=scope)
            calls=[]
            def recorded_get(name):
                calls.append(name);return get(name)
            b=bind_compiled(aug,stored,q['question'],q['scenario'],release=app.foundation.release,scope=scope,nlp=nlp,node_get=recorded_get)
            # Trace source admission independent of early query gate, preserve actual spans.
            traces=[]
            for row in aug:
                doc_id=row['document_id'];chunk=row['chunk_text'];key=(doc_id,sha256(chunk.encode()).hexdigest())
                if key not in source_cache:
                    comp=source_compilation(chunk,nlp);clauses=[]
                    for start,end,quote in _sentences(chunk,nlp):
                        diagnostic={};rule=compile_rule(quote,nlp,detail=diagnostic)
                        clauses.append(dict(start=start,end=end,quote=quote,diagnostic=diagnostic,compiled=bool(rule)))
                        if not rule:unique_rejections[(*key,start,end)]=diagnostic.get('reason','unclassified')
                    source_cache[key]=dict(document_id=doc_id,hash=key[1],rules=len(comp['rules']),blocked=comp['blocked'],budget=comp['budget_exhausted'],clauses=clauses)
                traces.append(dict(source_cache[key],contains_gold=any(g in frozen.clean(chunk) for g in gold)))
            graph=prompt_graph(q['question'],q['scenario'],nlp)
            profile=interpret(q['question']+' '+q['scenario'],bundled_foundation())
            parsed=compile_prompt(q['question'],q['scenario'],nlp)
            # The current executable compiler has no foundation or graph argument;
            # record existing candidates rather than silently pretending to consume them.
            item=dict(id=q['id'],baseline=dict(status=result.get('answer_status'),binding=result.get('condition_binding',{}).get('status'),
                verified=result.get('condition_binding',{}).get('proof_verified',False),evidence_recall=frozen.evidence_coverage([r['chunk_text'] for r in normal],gold)),
                gold_augmented=dict(recall=frozen.evidence_coverage([r['chunk_text'] for r in aug],gold),added_rows=len({r['document_id'] for r in gold_rows}-{r['document_id'] for r in normal}),
                    status=b['status'],verified=b.get('proof_verified',False),node_requests=calls,diagnostics=b['logical_compiler']),
                parsed=parsed,query_frames=graph['frames'],foundation_profile=profile,source_trace=traces,archived_headings=headings(docs[q['url']],gold))
            cases.append(item)
            print('RELATIONAL_ISOLATION_CASE='+json.dumps(dict(id=q['id'],baseline=item['baseline'],gold=item['gold_augmented']['recall'],
                added=item['gold_augmented']['added_rows'],status=b['status'],verified=b.get('proof_verified',False),goal=parsed['goal_status'],
                first_reason=parsed['goal_diagnostic'].get('reason'),gold_rules=sum(t['rules'] for t in traces if t['contains_gold']),
                gold_blocked=sum(t['blocked'] for t in traces if t['contains_gold']),node_requests=calls),default=str),flush=True)
            (out/'native-stage-receipt.json').write_text(json.dumps(dict(settings=settings,cases=cases),indent=2,default=str))
    summary=dict(questions=len(cases),baseline_verified=sum(x['baseline']['verified'] for x in cases),
        baseline_full_evidence=sum(x['baseline']['evidence_recall']==1 for x in cases),
        gold_augmented_full_evidence=sum(x['gold_augmented']['recall']==1 for x in cases),no_gold_annotation=sum(x['gold_augmented']['recall'] is None for x in cases),
        gold_augmented_verified=sum(x['gold_augmented']['verified'] for x in cases),
        compiled_goals=sum(x['parsed']['goal'] is not None for x in cases),admitted_scenarios=sum(not x['parsed']['blocked'] for x in cases),
        gold_augmented_statuses=Counter(x['gold_augmented']['status'] for x in cases),
        gold_augmented_node_requests=sum(len(x['gold_augmented']['node_requests']) for x in cases),
        gold_observations_with_rules=sum(t['rules'] for x in cases for t in x['source_trace'] if t['contains_gold']),
        gold_blocked_observations=sum(t['blocked'] for x in cases for t in x['source_trace'] if t['contains_gold']),
        unique_source_blocked_spans=len(unique_rejections),unique_first_rejections=Counter(unique_rejections.values()))
    (out/'native-stage-receipt.json').write_text(json.dumps(dict(settings=settings,cases=cases,summary=summary),indent=2,default=str))
    print('RELATIONAL_ISOLATION_SUMMARY='+json.dumps(summary),flush=True)
    assert len(cases)==24


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',type=Path,required=True)
    parser.add_argument('--local-verified-subset',type=Path,help='Development only: connector verified archive subset, no native run')
    parser.add_argument('--native',action='store_true')
    args=parser.parse_args();args.out.mkdir(parents=True,exist_ok=True)
    if args.native and args.local_verified_subset:parser.error('Native evaluation requires archive hash-checked full inputs')
    qs,docs=load_inputs(args.out,args.local_verified_subset)
    from cpu_llm.foundation_store import bundled_foundation
    store=bundled_foundation()
    annotations=json.loads((HERE/'relational-isolation-annotations.json').read_text())['cases']
    by_id={q['id']:q for q in qs};assert len(by_id)==24 and len(annotations)==7
    annotated=[]
    for ann in annotations:
        q=by_id[ann['id']];r=annotated_replay(q,docs[q['url']],ann,store)
        annotated.append(r);print('ANNOTATED_ORACLE_CASE='+json.dumps(compact_oracle(r)),flush=True)
    cs=[compact_oracle(r) for r in annotated]
    summary=dict(cases=len(cs),direct_entailments=sum(c['direct_entailment'] for c in cs),
        cases_with_hypothetical_entailment=sum(c['hypothetical_entailments']>0 for c in cs),
        hypothetical_entailments=sum(c['hypothetical_entailments'] for c in cs),
        direct_statuses=Counter(c['direct'] for c in cs),cue_raw_matches=sum(c['cue_raw_matches'] for c in cs),
        cue_foundation_matches=sum(c['cue_foundation_matches'] for c in cs),cues=sum(c['cues'] for c in cs),
        production_verified=0,foundation_release=store.release)
    (args.out/'annotated-oracle-receipt.json').write_text(json.dumps(dict(summary=summary,cases=annotated),indent=2,default=str))
    print('ANNOTATED_ORACLE_SUMMARY='+json.dumps(summary),flush=True)
    if args.native:
        import spacy
        nlp=spacy.load(os.environ['RESEARCH_SPACY_MODEL'])
        diagnostic_arms(qs,docs,args.out,nlp)

if __name__=='__main__':main()
