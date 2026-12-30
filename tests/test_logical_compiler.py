"""Mechanism and adversarial tests, plus real-parser coverage when configured."""
import copy
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from cpu_llm.logical_compiler import compile_atom,compile_prompt,compile_rule,source_compilation,ACTOR,VAR
from cpu_llm.logical_binding import bind_compiled
from cpu_llm.knowledge_graph import KnowledgeGraph
from cpu_llm.foundation_store import bundled_foundation

RULE="If an applicant supports the project, that applicant is permitted to enable the transfer."
QUESTION="Am I permitted to enable the transfer?"
SCENARIO="I am an applicant. I support the project."


def solve(text,question=QUESTION,scenario=SCENARIO,*,nlp=None,allowed=None,mutate=None):
    compiled=source_compilation(text,nlp)
    rows=[dict(document_id="lab-p0001",chunk_text=text)]
    stored=[dict(document_id="lab-p0001",source_sha256=compiled["source_sha256"],logical_compilation=compiled)]
    if mutate:mutate(stored)
    return bind_compiled(rows,stored,question,scenario,release="test",scope=allowed,nlp=nlp)


class LogicalCompilerTest(unittest.TestCase):
    def test_explicit_actor_quantifier_and_permission(self):
        r=compile_rule(RULE)
        self.assertTrue(r["variable"])
        self.assertEqual(r["premises"][0],[VAR,"is_a","applicant",False,"asserted"])
        request=compile_prompt(QUESTION,SCENARIO)
        self.assertEqual(request["goal"][0],ACTOR)
        self.assertEqual(len(request["assumptions"]),2)
        r=solve(RULE)
        self.assertEqual(r["decision"],"yes",r)
        self.assertTrue(r["proof_verified"])
        self.assertEqual(r["evidence"][0]["quote"],RULE)
        self.assertFalse(r["index_write"])
        self.assertEqual(r["goal"][4],"permission")

    def test_explicit_variable_uses_class_not_parser_placeholder(self):
        from cpu_llm.logical_compiler import compile_rule
        import cpu_llm.logical_compiler as compiler
        original=compiler.compile_atom
        seen=[]
        def checked(text,*args,**kwargs):
            seen.append(text)
            return original(text,*args,**kwargs)
        with patch.object(compiler,"compile_atom",side_effect=checked):
            r=compile_rule(RULE)
        self.assertIsNotNone(r)
        self.assertTrue(any("the applicant supports" in s for s in seen))
        self.assertFalse(any("semantic bound individual" in s for s in seen))
        self.assertIsNone(compile_rule("If an applicant supports the applicant, that applicant is permitted to enable the transfer."))
        self.assertIsNone(compile_rule("Every applicant who supports the applicant is permitted to enable the transfer."))

    def test_conditional_never_claims_missing_premise(self):
        r=solve(RULE,scenario="I am an applicant. The casing is intact.")
        self.assertEqual(r["decision"],"conditional",r)
        self.assertTrue(r["conditional_implication_only"])
        self.assertEqual(r["branches"][0]["sufficient_conditions"],[(ACTOR,"supports","project",False,"asserted")])
        self.assertFalse(any(a["atom"]==(ACTOR,"supports","project",False,"asserted") for a in r["assumptions"]))
        self.assertIsNone(solve(RULE,scenario="I am an applicant. I do not support the project.")["decision"])

    def test_negative_permission_not_capability(self):
        negative=RULE.replace("is permitted","is not permitted")
        self.assertEqual(solve(negative)["decision"],"no")
        self.assertIsNone(solve(RULE,question="Can I enable the transfer?")["decision"])
        self.assertEqual(solve(RULE,question="Am I allowed to enable the transfer?")["decision"],"yes")
        self.assertIsNone(solve(RULE,question="Am we permitted to enable the transfer?")["decision"])

    def test_quantifier_type_and_unknown_clauses(self):
        relative="Every applicant who supports the project is permitted to enable the transfer."
        self.assertEqual(solve(relative)["decision"],"yes")
        r=solve(RULE,scenario="I am a technician. I support the project.")
        # An alternative class membership is not explicit negation. At most
        # an additional sufficient condition is proved, not the actual answer.
        self.assertNotEqual(r["decision"],"yes")
        self.assertIsNone(solve(RULE,scenario="I am an applicant. I support the project or the proposal.")["decision"])
        self.assertIsNone(solve(RULE,scenario=SCENARIO+" I might withdraw.")["decision"])
        self.assertNotEqual(solve(RULE,scenario="We are applicants. We support the project.")["decision"],"yes")
        self.assertIsNone(compile_rule("If you support the project, you are permitted to enable the transfer."))
        self.assertIsNone(solve("An applicant supports the project.")["decision"])

    def test_replay_conflict_scope_and_tamper(self):
        self.assertEqual(solve(RULE+" "+RULE.replace("is permitted","is not permitted"))["status"],"conflicting")
        self.assertEqual(solve(RULE,scenario=SCENARIO+" I do not support the project.")["status"],"conflicting_assumptions")
        self.assertEqual(solve(RULE+" This might not apply to everyone.")["status"],"unresolved_source_language")
        self.assertIsNone(solve(RULE,allowed={"secret-p"})["decision"])
        def tamper(stored):stored[0]["logical_compilation"]["rules"][0]["rule"]["premises"]=[]
        self.assertEqual(solve(RULE,mutate=tamper)["status"],"unresolved_source_language")
        def omit(stored):stored[0]["logical_compilation"]["rules"]=[]
        self.assertEqual(solve(RULE,mutate=omit)["status"],"unresolved_source_language")

    def test_ingest_scope_replace_and_no_query_write(self):
        with patch.dict(os.environ,{"CPU_LLM_LOGICAL_COMPILER":"1","CPU_LLM_SEMANTIC_QUERY_GRAPH":"1","RESEARCH_SPACY_MODEL":""}):
            with tempfile.TemporaryDirectory() as tmp:
                path=Path(tmp)/"kg.db"
                graph=KnowledgeGraph(path,foundation=bundled_foundation(),model_version="compiler-test")
                rows=[dict(document_id="lab-p0001",chunk_text=RULE),dict(document_id="secret-p0001",chunk_text=RULE.replace("is permitted","is not permitted"))]
                graph.replace([(r["document_id"],r["chunk_text"]) for r in rows])
                prior=path.read_bytes()
                stored=graph.semantic_for_documents(rows,allowed={"lab-p"})
                self.assertEqual(len(stored),1)
                result=bind_compiled(rows,stored,QUESTION,SCENARIO,release=graph.foundation.release,scope={"lab-p"})
                self.assertEqual(result["decision"],"yes",result)
                self.assertEqual(path.read_bytes(),prior)
                self.assertFalse(graph.semantic_for_documents([dict(rows[0],chunk_text=RULE+" changed")]))
                graph.delete_prefix("lab-p")
                self.assertFalse(graph.semantic_for_documents(rows,allowed={"lab-p"}))

    def test_nominal_predicate_disambiguation_keeps_original_grammar(self):
        from cpu_llm.semantic_atoms import entity,parse_atom
        # The legacy route lacks syntactic roles and stays unchanged.
        for noun in ("permit","support","cause"):
            with self.subTest(noun=noun):
                self.assertIsNone(entity("the "+noun))
                self.assertEqual(entity("the "+noun,noun_lexemes={noun}),noun)
                self.assertIsNone(parse_atom("The technician supports the "+noun))
        self.assertIsNone(entity("the if",noun_lexemes={"if"}))
        self.assertIsNone(entity("the it",noun_lexemes={"it"}))
        self.assertIsNone(entity("the permit",noun_lexemes={"support"}))
        blocked=compile_prompt("Can I enable the transfer?","I am an applicant. I support the project or the proposal.")
        self.assertEqual(blocked["scenario_rejection_counts"],{"scope_or_coordination_marker":1})
        r=source_compilation("If you support the project, you are permitted to enable the transfer.")
        self.assertEqual(sum(r["blocked_reasons"].values()),r["blocked"])
        # Authorization applies to rejection summaries, too.
        self.assertEqual(solve(RULE,allowed={"secret-p"})["logical_compiler"]["stored_rule_candidates"],0)

    def test_real_dependency_parser(self):
        model=os.getenv("RESEARCH_SPACY_MODEL")
        if not model:self.skipTest("real configured parser available in native CI")
        import spacy
        nlp=spacy.load(model)
        direct="The technician repaired the antenna."
        passive="The antenna was repaired by the technician."
        q="Did the technician repair the antenna?"
        context="The casing is intact. The relay is active."
        for source in (direct,passive):
            self.assertEqual(solve(source,q,context,nlp=nlp)["decision"],"yes")
        self.assertIsNone(solve(passive,"Does the technician repair the antenna?",context,nlp=nlp)["decision"])
        self.assertIsNone(solve(passive,"Did the antenna repair the technician?",context,nlp=nlp)["decision"])
        self.assertIsNone(solve("The technician repaired the antenna yesterday.",q,context,nlp=nlp)["decision"])
        open_rule="If an applicant holds the permit, that applicant is permitted to appeal the decision."
        scenario="I am an applicant. I hold the permit."
        # The regression must preserve noun-vs-verb discrimination for
        # multiple ordinary role collisions, not a benchmark-specific word.
        examples=[("I hold the permit.",ACTOR,"hold","permit"),
                  ("The engineer inspects the support.","engineer","inspect","support"),
                  ("The analyst identifies the cause.","analyst","identify","cause")]
        for sentence,actor,verb,noun in examples:
            detail={}
            atom=compile_atom(sentence,nlp,request=True,detail=detail)
            self.assertEqual(atom,(actor,"event:"+verb+":present",noun,False,"asserted"),(sentence,detail))
            self.assertTrue(detail.get("object_nominal_collision_recovered"),detail)
        result=solve(open_rule,"Am I permitted to appeal the decision?",scenario,nlp=nlp)
        self.assertEqual(result["decision"],"yes",result)
        candidate=compile_prompt("Can I appeal the decision?",scenario,nlp)
        self.assertIsNone(candidate["goal"])
        self.assertEqual(candidate["goal_status"],"ambiguous_modality")
        self.assertEqual(candidate["goal_candidate"][0],ACTOR)
        self.assertEqual(candidate["goal_candidate"][4],"unresolved:can")
        self.assertIsNone(solve(open_rule,"Am I permitted to appeal the decision?",scenario+" It might expire.",nlp=nlp)["decision"])


if __name__=="__main__":
    unittest.main()
