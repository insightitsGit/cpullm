import os
import unittest
from unittest.mock import patch,Mock
from types import SimpleNamespace
from cpu_llm.compositional_semantics import parse_modal_surface,inspect_composition,atom_mode,node_plan
from cpu_llm.logical_compiler import compile_atom,source_compilation
from cpu_llm.qualified_relations import extract_qualified
from cpu_llm.foundation_store import bundled_foundation
from cpu_llm.semantic_section_scope import hydrate_section_candidates


class CompositionTests(unittest.TestCase):
    def setUp(self):
        self.env=patch.dict(os.environ,{"CPU_LLM_COMPOSITIONAL_COMPILER":"1"})
        self.env.start();self.addCleanup(self.env.stop)

    def test_operator_order_and_negation(self):
        examples=[
            ("The applicant will not have to support the proposal.",["future","not","necessity"]),
            ("The applicant may have to support the proposal.",["possible","necessity"]),
            ("The applicant does not have to support the proposal.",["not","necessity"]),
            ("The applicant must not support the proposal.",["necessity","not"]),
        ]
        for text,ops in examples:
            self.assertEqual(parse_modal_surface(text)["operators"],ops)
            self.assertEqual(inspect_composition(text)["modals"][0]["operators"],ops)
        self.assertNotEqual(atom_mode(examples[2][1]),atom_mode(examples[3][1]))
        self.assertFalse(atom_mode(examples[0][1])[1])
        self.assertTrue(atom_mode(examples[2][1])[1])

    def test_question_source_parity(self):
        q="Will the applicant need to support the proposal?"
        s="The applicant will have to support the proposal."
        goal=compile_atom(q,question=True,request=True)
        self.assertIsNotNone(goal)
        self.assertEqual(goal,compile_atom(s))
        self.assertEqual(goal[4],"compositional:v1:future:necessity")
        self.assertEqual(source_compilation(s)["rules"][0]["rule"]["head"],list(goal))
        self.assertNotEqual(goal,compile_atom("The applicant may have to support the proposal."))
        self.assertIsNone(compile_atom("Will she need to support the proposal?",question=True,request=True))

    def test_parser_rejection_is_not_overridden_by_string_fallback(self):
        detail={}
        with patch("cpu_llm.logical_compiler._event",return_value=None) as event:
            self.assertIsNone(compile_atom("Will the applicant need to support the proposal?",nlp=object(),question=True,request=True,detail=detail))
        self.assertEqual(detail["reason"],"compositional_modal_unbound_action")
        self.assertTrue(event.call_args.kwargs["modal_roles"])
        self.assertEqual(event.call_args.args[0],"the applicant must support the proposal.")

    def test_no_parser_rejects_embedded_action_negation(self):
        self.assertIsNone(compile_atom("The applicant will have to not support the proposal."))
        detail={}
        self.assertIsNone(compile_atom("Will she need to support the proposal?",question=True,request=True,detail=detail))
        self.assertEqual(detail["argument"]["reason"],"subject:unresolved_reference")

    def test_direction_bundle_with_explicit_dependency_roles(self):
        from cpu_llm.logical_compiler import _event
        class Token:
            def __init__(self,i,text,pos,dep,tag="",lemma=None):
                self.i,self.text,self.pos_,self.dep_,self.tag_,self.lemma_=i,text,pos,dep,tag,lemma or text
                self.children=[]
            @property
            def subtree(self):
                return [self]+[v for c in self.children for v in c.subtree]
        spec=[("The","DET","det"),("sender","NOUN","nsubj"),("must","AUX","aux"),
              ("send","VERB","ROOT","VB"),("the","DET","det"),("parcel","NOUN","dobj"),
              ("from","ADP","prep"),("France","PROPN","pobj"),("to","ADP","prep"),("Spain","PROPN","pobj"),(".","PUNCT","punct")]
        tokens=[Token(i,*x) for i,x in enumerate(spec)]
        for head,children in [(1,[0]),(3,[1,2,5,6,8,10]),(5,[4]),(6,[7]),(8,[9])]:
            tokens[head].children=[tokens[j] for j in children]
        class Sent(list):pass
        sent=Sent(tokens);sent.root=tokens[3];sent.end=len(sent)
        nlp=lambda _:SimpleNamespace(sents=[sent])
        a=_event("The sender must send the parcel from France to Spain.",nlp,action=True,modal_roles=True)
        self.assertEqual(a[0],"sender")
        self.assertEqual(a[2],'@roles:v1:{"from":"@name:france","object":"parcel","to":"@name:spain"}')
        tokens[7].text,tokens[9].text=tokens[9].text,tokens[7].text
        b=_event("The sender must send the parcel from Spain to France.",nlp,action=True,modal_roles=True)
        self.assertNotEqual(a,b)
        tokens[8].text="via"
        self.assertIsNone(_event("The sender must send the parcel from Spain via France.",nlp,action=True,modal_roles=True))

    def test_default_off_and_unresolved_scope(self):
        self.assertIsNone(compile_atom("Will the applicant need to support the proposal if the office closes?",question=True,request=True))
        self.assertIsNone(compile_atom("Can the applicant support the proposal?",question=True,request=True))
        with patch.dict(os.environ,{"CPU_LLM_COMPOSITIONAL_COMPILER":"0"}):
            self.assertIsNone(compile_atom("Will the applicant need to support the proposal?",question=True,request=True))

    def test_source_qualified_negation_exact_span(self):
        for text,ops in [
            ("You will not have to support the proposal.",["future","not","necessity"]),
            ("You may have to support the proposal.",["possible","necessity"])]:
            records=extract_qualified("public-p0001",text,bundled_foundation())
            self.assertEqual(records[0]["subject"],"You")
            self.assertEqual(records[0]["predicate"],"obligation")
            self.assertEqual(records[0]["modal_operators"],ops)
            self.assertFalse(records[0]["reasoning_admission"])
            self.assertNotIn("binding",records[0])
            self.assertEqual(records[0]["quote"],text)

    def test_stated_direction_not_inferred(self):
        text="Send the parcel from France to Spain."
        frame=dict(representation="dependency_candidate",predicate_start=0,predicate_end=4,
                   roles=[dict(role="prep:from",text="France",start=21,end=27),
                          dict(role="prep:to",text="Spain",start=31,end=36)])
        # Use exact computed spans to avoid synthetic identity.
        for r in frame["roles"]:
            r["start"]=text.index(r["text"]);r["end"]=r["start"]+len(r["text"])
        result=inspect_composition(text,[frame])
        self.assertEqual([x["role"] for x in result["directions"][0]["endpoints"]],["prep:from","prep:to"])
        self.assertFalse(result["directions"][0]["reasoning_admission"])

    def test_existing_registry_routing(self):
        node=Mock();node.decide.return_value.public.return_value={"value":0}
        get=Mock(return_value=node)
        report=node_plan({},{"leaves":[{"atom":None}]},get_node=get)
        self.assertEqual(len(report["registry"]),18)
        get.assert_called_once_with("compositional")
        self.assertIn("modal",{r["node"] for r in report["deferred"]})
        self.assertFalse(report["reasoning_admission"])

    def test_section_scope_exact_acl_current_and_budget(self):
        base=dict(document_id="public-p0008",chunk_text="The eligible locations are:")
        def load(ids):
            self.assertEqual(ids,["public-p0009"])
            return [dict(document_id="private-p0009",chunk_text="secret"),dict(document_id="public-p0009",chunk_text="France")]
        app=SimpleNamespace(index=SimpleNamespace(current_chunks_by_ids=load))
        rows,receipt=hydrate_section_candidates(app,[base],allowed={"public-p"},limit=1)
        self.assertEqual([r["document_id"] for r in rows],["public-p0008","public-p0009"])
        self.assertEqual(receipt["sources"][0]["anchor_id"],"public-p0008")
        self.assertEqual(receipt["sources"][0]["relation"],"adjacent_candidate_not_asserted_list_membership")
        self.assertFalse(receipt["index_write"])
        rows,receipt=hydrate_section_candidates(app,[base],allowed={"public-p0008"},limit=1)
        self.assertEqual(rows,[base]);self.assertEqual(receipt["status"],"no_targets")


if __name__=="__main__":
    unittest.main()

class LexicalBindingTests(unittest.TestCase):
    def test_dictionary_reviewed_mapping_and_ambiguous_senses(self):
        from cpu_llm.query_dictionary import resolve_particle_action,interpret_prompt,frame_action_senses
        self.assertEqual(resolve_particle_action('pay',['back'],'loan'),'repay')
        self.assertIsNone(resolve_particle_action('pay',['back'],'person'))
        self.assertIsNone(resolve_particle_action('take',['over'],'company'))
        q='I wanna pay the loan back.'
        self.assertNotIn('wanna',[m['id'] for m in interpret_prompt(q)['phrase_masks']])
        self.assertIn('wanna',[m['id'] for m in interpret_prompt(q,extended=True)['phrase_masks']])
        a=q.index('pay');b=q.index('back')
        frames=[dict(representation='dependency_candidate',predicate='pay',predicate_start=a,predicate_end=a+3,roles=[dict(role='prt',text='back',start=b,end=b+4)])]
        got=frame_action_senses(q,frames)
        self.assertEqual(got[0]['predicate'],'pay');self.assertEqual(got[0]['particles'][0]['text'],'back')
        self.assertFalse(got[0]['reasoning_admission'])

    def test_split_particle_exact_compiler_contract(self):
        from cpu_llm.logical_compiler import _event
        class Token:
            def __init__(self,i,text,pos,dep,tag='',lemma=None):
                self.i,self.text,self.pos_,self.dep_,self.tag_,self.lemma_=i,text,pos,dep,tag,lemma or text
                self.children=[]
            @property
            def subtree(self):return [self]+[v for c in self.children for v in c.subtree]
        spec=[('The','DET','det'),('applicant','NOUN','nsubj'),('must','AUX','aux'),('pay','VERB','ROOT','VB'),('the','DET','det'),('loan','NOUN','dobj'),('back','ADP','prt'),('.','PUNCT','punct')]
        tokens=[Token(i,*x) for i,x in enumerate(spec)]
        for head,children in [(1,[0]),(3,[1,2,5,6,7]),(5,[4])]:tokens[head].children=[tokens[j] for j in children]
        class Sent(list):pass
        sent=Sent(tokens);sent.root=tokens[3];sent.end=len(sent)
        nlp=lambda _:SimpleNamespace(sents=[sent])
        q='The applicant must pay the loan back.'
        with patch.dict(os.environ,{'CPU_LLM_LEXICAL_BINDING':'1'}):
            self.assertEqual(_event(q,nlp,action=True),('applicant','event:repay:action','loan',False,'asserted'))
            tokens[5].text=tokens[5].lemma_='person'
            self.assertIsNone(_event(q,nlp,action=True))
        with patch.dict(os.environ,{'CPU_LLM_LEXICAL_BINDING':'0'}):
            tokens[5].text=tokens[5].lemma_='loan'
            self.assertIsNone(_event(q,nlp,action=True))
