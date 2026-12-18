"""600 generated controlled cases plus explicit adversarial/sidecar cases.

This matrix measures exact compositional logic, not natural-language accuracy.
All fixture facts are synthetic. Frozen external QA is evaluated separately.
"""
import copy
import tempfile
import unittest
from pathlib import Path
from cpu_llm.condition_binding import bind_conditions
from cpu_llm.foundation_store import bundled_foundation
from cpu_llm.qualified_relations import extract_qualified
from cpu_llm.semantic_foundation import relation_context,interpret
from cpu_llm.knowledge_graph import KnowledgeGraph
from cpu_llm.semantic_atoms import parse_atom,parse_goal

# Twenty relation/goal forms, two distinct symbol sets. Explicit surface
# forms rather than a derived expected answer from the parser under test.
FORMS=[
    ("causes","cause"),("enables","enable"),("prevents","prevent"),("requires","require"),
    ("depends on","depend on"),("reduces","reduce"),("increases","increase"),
    ("constrains","constrain"),("permits","permit"),("prohibits","prohibit"),
    ("precedes","precede"),("follows","follow"),("supports","support"),
    ("contradicts","contradict"),("excludes","exclude"),
    ("is a","is_a"),("is part of","part_of"),("is inside","located_in"),
    ("is greater than","greater_than"),("may cause","modal_may"),
]
DOMAINS=[("hydraulic pump","fluid stream","valve","sensor","relay"),("backup controller","data stream","switch","terminal","gateway")]


def surfaces(form,domain):
    v,base=form
    s,o,*_=domain
    noun="the "+s
    if v.startswith("is "):
        return f"{noun} {v} {o}",f"{noun} is not {v[3:]} {o}",f"Is {noun} {v[3:]} {o}?"
    if v=="may cause":
        return f"{noun} may cause {o}",f"{noun} may not cause {o}",f"May {noun} cause {o}?"
    return f"{noun} {v} {o}",f"{noun} does not {base} {o}",f"Does {noun} {base} {o}?"


def rows_for(docs,store):
    return [dict(document_id=doc,chunk_text=text,qualified_evidence=extract_qualified(doc,text,store))
            for doc,text in docs]


def solve(docs,q,scenario,scope=None):
    store=bundled_foundation()
    rows=rows_for(docs,store)
    packet=relation_context(rows,interpret(q+" "+scenario,store),scope)
    return bind_conditions(rows,packet,q,scenario,scope=scope)


class BindingMatrix(unittest.TestCase):
    def test_controlled_matrix_600(self):
        count=0
        for form in FORMS:
            for domain in DOMAINS:
                positive,negative,q=surfaces(form,domain)
                _,_,a,b,c=domain
                fact=f"the {a} is ready"
                neg=f"the {a} is not ready"
                second=f"the {b} is active"
                bridge=f"the {c} is stable"
                sentinel="The enclosure is intact."
                # Explicit expected labels independent of implementation.
                cases=[
                    ("direct",positive+".",sentinel,"yes"),
                    ("negative",negative+".",sentinel,"no"),
                    ("if_satisfied",f"{positive} if {fact}.",fact+". "+sentinel,"yes"),
                    ("if_contradicted",f"{positive} if {fact}.",neg+". "+sentinel,None),
                    ("if_unknown",f"{positive} if {fact}.",sentinel,None),
                    ("negative_conditional",f"{negative} if {fact}.",fact+". "+sentinel,"no"),
                    ("leading_if",f"If {fact}, {positive}.",fact+". "+sentinel,"yes"),
                    ("only_if_not_converse",f"{positive} only if {fact}.",fact+". "+sentinel,None),
                    ("unless_explicit_opposite",f"{positive} unless {fact}.",neg+". "+sentinel,"yes"),
                    ("unless_defeated",f"{positive} unless {fact}.",fact+". "+sentinel,None),
                    ("unless_unknown",f"{positive} unless {fact}.",sentinel,None),
                    ("and_satisfied",f"{positive} if {fact} and {second}.",fact+". "+second+".","yes"),
                    ("and_missing",f"{positive} if {fact} and {second}.",fact+". "+sentinel,None),
                    ("two_rule_chain",f"{positive} if {fact}. {fact} if {bridge}.",bridge+". "+sentinel,"yes"),
                    ("contradiction",positive+". "+negative+".",sentinel,None),
                ]
                for name,doc,scenario,expected in cases:
                    with self.subTest(form=form,domain=domain[0],pattern=name):
                        if form[1]=="modal_may":
                            expected=None  # modality scope cannot use classical negation
                        r=solve([("lab-p0001",doc)],q,scenario)
                        self.assertEqual(r["decision"],expected,r)
                        self.assertEqual(r["proof_verified"],expected is not None,r)
                        self.assertFalse(r["index_write"])
                        if name=="contradiction" and form[1]!="modal_may":
                            self.assertEqual(r["status"],"conflicting")
                        if form[1]=="modal_may":
                            self.assertEqual(r["status"],"unsupported_modality")
                        if expected is not None:
                            self.assertTrue(r["evidence"])
                            self.assertTrue(r["conditional_on_user_scenario"])
                    count+=1
        self.assertEqual(count,600)

    def test_directed_modality_modifier_and_unparsed_scenario(self):
        doc=[("lab-p0001","The pump may cause flow. The high pressure causes vibration.")]
        for q in ["Does the pump cause flow?","Can the pump cause flow?","Does flow cause the pump?","Does pressure cause vibration?"]:
            self.assertIsNone(solve(doc,q,"The enclosure is intact.")["decision"])
        self.assertEqual(solve(doc,"May the pump cause flow?","The enclosure is intact.")["status"],"unsupported_modality")
        self.assertEqual(solve(doc,"May the pump cause flow?","The enclosure is intact. It might not be intact.")["status"],"unsupported_grammar")
        self.assertIsNone(parse_goal("Does it cause flow?"))
        self.assertIsNone(parse_atom("All pumps cause flow"))
        self.assertIsNone(solve([("lab-p0001","The pump causes flow if the valve is open.")],
            "Does the pump cause flow?","The valve is open. The valve is not open.")["decision"])

    def test_necessary_direction_and_no_cross_source_join(self):
        docs=[("lab-p0001","The pump causes flow only if the valve is open.")]
        r=solve(docs,"Is the valve open?","The pump causes flow. The enclosure is intact.")
        self.assertEqual(r["decision"],"yes")
        docs=[("lab-p0001","The pump causes flow if the valve is open."),("other-p0001","The valve is open.")]
        self.assertIsNone(solve(docs,"Does the pump cause flow?","The enclosure is intact.")["decision"])
        self.assertIsNone(solve(docs,"Does the pump cause flow?","The enclosure is intact.",scope={"lab-p"})["decision"])
        docs[1]=("lab-p0002","The valve is open.")
        self.assertEqual(solve(docs,"Does the pump cause flow?","The enclosure is intact.",scope={"lab-p"})["decision"],"yes")

    def test_stale_tampered_and_out_of_scope_records(self):
        store=bundled_foundation()
        text="The pump causes flow if the valve is open."
        q="Does the pump cause flow?"
        scenario="The valve is open. The enclosure is intact."
        rows=rows_for([("lab-p0001",text)],store)
        packet=relation_context(rows,interpret(q,store))
        bad=copy.deepcopy(packet)
        bad["qualified_statements"][0]["binding"]["premises"]=[]
        self.assertIsNone(bind_conditions(rows,bad,q,scenario)["decision"])
        self.assertIsNone(bind_conditions(rows,packet,q,scenario,scope={"other-p"})["decision"])
        self.assertIsNone(bind_conditions([dict(document_id="lab-p0001",chunk_text=text+" changed")],packet,q,scenario)["decision"])

    def test_ingest_and_reuse_indexed_binding(self):
        store=bundled_foundation()
        text="The pump causes flow if the valve is open."
        q="Does the pump cause flow?"
        scenario="The valve is open. The enclosure is intact."
        with tempfile.TemporaryDirectory() as tmp:
            graph=KnowledgeGraph(Path(tmp)/"kg.db",foundation=store)
            graph.replace([("lab-p0001",text),("secret-p0001","The pump does not cause flow.")])
            profile=interpret(q+" "+scenario,store)
            candidates=graph.qualified_neighborhood(profile["qualified"],allowed={"lab-p"})
            self.assertTrue(candidates)
            self.assertTrue(all(c["document_id"]=="lab-p0001" for c in candidates))
            rows=[dict(document_id="lab-p0001",chunk_text=text,qualified_evidence=candidates)]
            packet=relation_context(rows,profile,{"lab-p"})
            r=bind_conditions(rows,packet,q,scenario,scope={"lab-p"})
            self.assertEqual(r["decision"],"yes")
            self.assertTrue(any(n["node"]=="causal" for n in r["advisory_nodes"]))
            graph.delete_prefix("lab-p")
            self.assertFalse(graph.qualified_neighborhood(profile["qualified"],allowed={"lab-p"}))

    def test_node_failure_never_decides(self):
        store=bundled_foundation()
        q="Does the pump cause flow?"
        rows=rows_for([("lab-p0001","The pump causes flow.")],store)
        packet=relation_context(rows,interpret(q,store))
        def broken(_):
            raise RuntimeError("simulated failure")
        r=bind_conditions(rows,packet,q,"The enclosure is intact.",node_get=broken)
        self.assertFalse(r["proof_verified"])
        self.assertIsNone(r["decision"])
