"""Experimental goal-directed ordering only; other families use existing closure."""
from collections import defaultdict, deque
from cpu_llm.inference import PreparedInference, _new_step, _triple, _deduce_prepared, _family

class GoalPrepared(PreparedInference):
    def closure(self, request):
        if request.relation not in {"bigger_than","subclass_of","member_of","has","requires","physical_part_of","physically_contains","located_in"}:
            return super().closure(request)
        facts=[f for f in self.facts if f["relation"] in _family(request.relation)]
        relation=request.relation
        # Mixed taxonomy rules require the complete existing closure.
        if request.relation in {"physical_part_of","physically_contains","located_in"}:
            allowed={"physical_part_of","physically_contains","located_in"}
        else:
            allowed=({"member_of","subclass_of","has","requires","every_member_has","every_member_requires"} if relation in {"member_of","has","requires"} else {relation})
        if any(f["relation"] not in allowed for f in facts):
            return super().closure(request)
        rule="bigger_than.transitive.v1" if relation=="bigger_than" else "physical_part.transitive.v1" if relation in {"physical_part_of","physically_contains","located_in"} else "taxonomy.transitive.v1"
        steps,predicates={},{}
        capped=len(facts)>request.max_predicates
        adjacency=defaultdict(list)
        operations=0
        def add(step):
            nonlocal capped
            key=_triple(step)
            if key in predicates: return predicates[key]
            if len(steps)>=request.max_states:
                capped=True
                return None
            steps[step["id"]]=step
            predicates[key]=step
            return step
        for f in facts[:request.max_predicates]:
            step=add(_new_step((f["subject"],f["relation"],f["object"],f["negative"]),"SOURCE",[],f["source"],0))
            if step and not f["negative"]: adjacency[(f["relation"],f["subject"])].append((f["object"],step))
        for edges in adjacency.values(): edges.sort(key=lambda x:(x[0],x[1]["id"]))
        def path(start,end,edge_relation):
            nonlocal operations,capped
            queue=deque([(start,[])])
            seen={start}
            while queue and not capped:
                node,chain=queue.popleft()
                if len(chain)>=2**request.max_hops: continue
                for target,step in adjacency[(edge_relation,node)]:
                    operations+=1
                    if operations>request.max_operations:
                        capped=True
                        return None
                    if target==end: return chain+[step]
                    if target not in seen:
                        seen.add(target)
                        queue.append((target,chain+[step]))
            return None
        def build(chain,edge_relation):
            if len(chain)==1: return chain[0]
            mid=len(chain)//2
            left,right=build(chain[:mid],edge_relation),build(chain[mid:],edge_relation)
            if left is None or right is None: return None
            a,_,_,_=_triple(left)
            _,_,b,_=_triple(right)
            depth=max(left["depth"],right["depth"])+1
            if depth>request.max_hops: return None
            return add(_new_step((a,edge_relation,b,False),rule,[left["id"],right["id"]],None,depth))
        def prove(a,b,rel=relation):
            nonlocal operations,capped
            direct=predicates.get((a,rel,b,False))
            if direct: return direct
            if rel=="physically_contains":
                part=prove(b,a,"physical_part_of")
                if part and part["depth"]<request.max_hops:
                    return add(_new_step((a,rel,b,False),"physical_part.inverse.v1",[part["id"]],None,part["depth"]+1))
                return None
            if rel=="located_in":
                for (kind,whole),edges in sorted(list(adjacency.items())):
                    if kind!=rel: continue
                    for obj,last in edges:
                        operations+=1
                        if operations>request.max_operations:
                            capped=True
                            return None
                        if obj!=b: continue
                        first=prove(a,whole,"physical_part_of")
                        if first and max(first["depth"],last["depth"])<request.max_hops:
                            return add(_new_step((a,rel,b,False),"physical_part.location.v1",[first["id"],last["id"]],None,max(first["depth"],last["depth"])+1))
                return None
            if rel in {"has","requires"}:
                universal="every_member_has" if rel=="has" else "every_member_requires"
                rule_id="membership.possession.v1" if rel=="has" else "membership.requirement.v1"
                for (kind,cls),edges in sorted(list(adjacency.items())):
                    if kind!=universal: continue
                    for obj,last in edges:
                        operations+=1
                        if operations>request.max_operations:
                            capped=True
                            return None
                        if obj!=b: continue
                        first=prove(a,cls,"member_of")
                        if first is None: continue
                        depth=max(first["depth"],last["depth"])+1
                        if depth<=request.max_hops:
                            return add(_new_step((a,rel,b,False),rule_id,[first["id"],last["id"]],None,depth))
                return None
            if rel=="member_of":
                for cls,first in adjacency[("member_of",a)]:
                    operations+=1
                    if operations>request.max_operations:
                        capped=True
                        return None
                    chain=path(cls,b,"subclass_of")
                    if chain:
                        last=build(chain,"subclass_of")
                        if last is None: return None
                        depth=last["depth"]+1
                        if depth<=request.max_hops:
                            return add(_new_step((a,rel,b,False),"taxonomy.membership.v1",[first["id"],last["id"]],None,depth))
                return None
            chain=path(a,b,rel)
            return build(chain,rel) if chain else None
        target=prove(request.subject,request.object)
        reverse=prove(request.object,request.subject) if relation in {"bigger_than","physical_part_of"} else None
        # Match existing selected-proof conflict policy, including negative
        # source predicates and reverse reachability of every proof premise.
        needed=set()
        def collect(step):
            if step is None or step["id"] in needed: return
            needed.add(step["id"])
            for p in step["inputs"]: collect(steps[p])
        collect(target)
        collect(reverse)
        collect(predicates.get((request.subject,relation,request.object,True)))
        for identifier in sorted(needed):
            a,rel,b,negative=_triple(steps[identifier])
            if not negative and rel in {"bigger_than","physical_part_of"}: prove(b,a,rel)
            elif negative: prove(a,b,rel)
        return steps,predicates,capped,len(facts)


def goal_deduce(rows, request, *, scope=None, snapshot=None):
    from cpu_llm.inference import digest
    receipt=GoalPrepared(rows,scope=scope,snapshot=snapshot).deduce(request)
    receipt["strategy"]="goal-physical-v5"
    receipt.pop("audit_hash")
    receipt["audit_hash"]=digest(receipt)
    return receipt

def verify_goal_receipt(receipt, rows):
    from cpu_llm.inference import InferenceRequest
    try:
        if receipt.get("strategy")!="goal-physical-v5": return False
        return goal_deduce(rows,InferenceRequest(**receipt["request"]),scope=receipt["scope"],snapshot=receipt["snapshot"])==receipt
    except (KeyError,TypeError,ValueError):
        return False
