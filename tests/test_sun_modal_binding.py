"""Modal/action coverage and evidence-boundary controls."""
import os
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from cpu_llm.logical_compiler import ACTOR, compile_atom, compile_prompt
from cpu_llm.logical_binding import bind_compiled
from cpu_llm.modal_binding import candidate_handoff

FLAGS = dict(CPU_LLM_SUN_MODAL_BINDING="1", CPU_LLM_SUN_RELATION_COMPILER="1",
             CPU_LLM_LOGICAL_COMPILER="1", CPU_LLM_COMPOSITIONAL_COMPILER="1",
             CPU_LLM_LEXICAL_BINDING="1")


class Token:
    def __init__(self, i, text, pos, dep, tag="", lemma=None):
        self.i, self.text, self.pos_, self.dep_, self.tag_ = i, text, pos, dep, tag
        self.lemma_ = lemma or text.casefold()
        self.children = []

    @property
    def subtree(self):
        return [self] + [part for child in self.children for part in child.subtree]


def parser(spec, links, root):
    tokens = [Token(i, *values) for i, values in enumerate(spec)]
    for head, children in links:
        tokens[head].children = [tokens[i] for i in children]

    class Sent(list):
        pass

    sent = Sent(tokens)
    sent.root, sent.end = tokens[root], len(tokens)
    def parse(text):
        sent.text, sent.start_char, sent.end_char = text, 0, len(text)
        cursor=0
        for token in tokens:
            token.idx=text.casefold().find(token.text.casefold(),cursor)
            cursor=max(cursor,token.idx+len(token.text))
        return SimpleNamespace(sents=[sent])
    return parse


class ModalBindingTests(unittest.TestCase):
    def setUp(self):
        env = patch.dict(os.environ, FLAGS)
        env.start()
        self.addCleanup(env.stop)

    def test_future_state_exact_mode_and_no_implicit_assertion(self):
        nlp = parser([("I","PRON","nsubj"),("must","AUX","aux"),
                      ("be","AUX","ROOT","VB"),("eligible","ADJ","acomp"),(".","PUNCT","punct")],
                     [(2,[0,1,3,4])],2)
        goal = compile_atom("Will I be eligible?", nlp, question=True, request=True)
        self.assertEqual(goal, (ACTOR,"has_state","eligible",False,"compositional:v1:future"))
        self.assertNotEqual(goal, compile_atom("I am eligible.", request=True))
        self.assertEqual(compile_atom("I will not be eligible.",nlp,request=True)[4],
                         "compositional:v1:future:not")
        with patch.dict(os.environ,{"CPU_LLM_SUN_MODAL_BINDING":"0"}):
            self.assertIsNone(compile_atom("Will I be eligible?",nlp,question=True,request=True))

    def test_copula_unconsumed_dependents_rejected(self):
        nlp = parser([("I","PRON","nsubj"),("must","AUX","aux"),
                      ("be","AUX","ROOT","VB"),("eligible","ADJ","acomp"),
                      ("soon","ADV","advmod"),(".","PUNCT","punct")],
                     [(2,[0,1,3,4,5])],2)
        self.assertIsNone(compile_atom("Will I be eligible soon?",nlp,question=True,request=True))


    def test_ambiguous_modal_action_is_retained_but_never_admitted(self):
        nlp=parser([("Can","AUX","aux"),("I","PRON","nsubj"),
                    ("opt","VERB","ROOT","VB"),("out","ADP","prt"),
                    ("of","ADP","prep"),("the","DET","det"),("scheme","NOUN","pobj","NN"),
                    ("?","PUNCT","punct")],[(2,[0,1,3,4,7]),(4,[6]),(6,[5])],2)
        q="Can I opt out of the scheme?"
        result=compile_prompt(q,"",nlp)
        self.assertIsNone(result["goal"])
        self.assertEqual(result["goal_candidate"],(ACTOR,"event:opt-out:action",
                         '@roles:v1:{"object":"@intransitive","of":"scheme"}',False,"unresolved:can"))
        self.assertEqual(result["goal_status"],"ambiguous_modality")
        receipt=result["modal_candidate_handoff"]
        self.assertIn("permission",receipt["sense_candidates"])
        self.assertIn("ability",receipt["sense_candidates"])
        self.assertFalse(receipt["reasoning_admission"])
        with patch("cpu_llm.logical_binding.source_compilation",side_effect=AssertionError("unresolved proof invoked")):
            bound=bind_compiled([],[],q,"",nlp=nlp,release="test",scope={"public-p"})
        self.assertFalse(bound["proof_verified"])
        self.assertIsNone(bound["decision"])
        self.assertEqual(bound["modal_search_targets"],[receipt["search_target"]])
        with patch.dict(os.environ,{"CPU_LLM_SUN_MODAL_BINDING":"0"}):
            self.assertNotIn("modal_candidate_handoff",compile_prompt(q,"",nlp))

    def test_explicit_permission_preserves_action_roles(self):
        nlp=parser([("I","PRON","nsubj"),("must","AUX","aux"),
                    ("pay","VERB","ROOT","VB"),("a","DET","det"),("fee","NOUN","dobj","NN"),
                    (".","PUNCT","punct")],[(2,[0,1,4,5]),(4,[3])],2)
        self.assertEqual(compile_atom("Am I permitted to pay a fee?",nlp,question=True,request=True),
                         (ACTOR,"event:pay:action","@target:v1:indefinite:fee",False,"permission"))
        with patch("cpu_llm.logical_compiler._event",return_value=None):
            self.assertIsNone(compile_atom("Am I permitted to support the proposal?",nlp,question=True,request=True))
            self.assertIsNone(compile_atom("Is the applicant permitted to pay a fee?",nlp,question=True,request=True))

    def test_no_ambiguity_receipt_for_proof_or_mismatched_operator(self):
        self.assertIsNone(candidate_handoff("Can I apply?",(ACTOR,"event:apply:action","@intransitive",False,"permission")))
        self.assertIsNone(candidate_handoff("Should I apply?",(ACTOR,"event:apply:action","@intransitive",False,"unresolved:can")))

    @unittest.skipUnless(os.getenv("RESEARCH_SPACY_MODEL"),"native parser unavailable")
    def test_native_copula_source_and_question_parity(self):
        import spacy
        from cpu_llm.logical_compiler import source_compilation
        nlp=spacy.load(os.environ["RESEARCH_SPACY_MODEL"])
        q="Will I be eligible?"
        self.assertEqual(compile_atom(q,nlp,question=True,request=True),
                         (ACTOR,"has_state","eligible",False,"compositional:v1:future"))
        source="The applicant will be eligible."
        compiled=source_compilation(source,nlp)
        self.assertEqual(compiled["rules"][0]["rule"]["head"],
                         ["applicant","has_state","eligible",False,"compositional:v1:future"])
        self.assertIsNone(compile_atom("Will I be eligible soon?",nlp,question=True,request=True))
        explicit=compile_atom("Is the applicant permitted to pay a fee?",nlp,question=True,request=True)
        self.assertEqual(explicit,("applicant","event:pay:action","@target:v1:indefinite:fee",False,"permission"))
        self.assertEqual(explicit,compile_atom("The applicant is permitted to pay a fee.",nlp))
