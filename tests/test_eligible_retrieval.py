import unittest
import numpy as np
from cpu_llm.eligible_retrieval import rank_eligible


def vector(x, disabled=0):
    t = np.zeros(1024, dtype=np.float32)
    t[0:1] = np.array([17], dtype=np.uint32).view(np.float32)
    t[16:18] = x
    t[384:512] = disabled
    return t


class EligibleRankingTest(unittest.TestCase):
    def test_disabled_adversarial_channels_do_not_change_shortlist(self):
        q = vector([1, 0], 1000)
        hits = [dict(document_id="bad",tensor_1024d=vector([0,1],1000)),
                dict(document_id="good",tensor_1024d=vector([1,0],-1000))]
        args = dict(flags={"dense":True,"identity":True},weights=[.3,.1,.05,.05,.5],
                    causal_matrix=np.eye(128),top_k=1)
        self.assertEqual(rank_eligible(hits,q,**args)[0]["document_id"],"good")
        hits[1]["tensor_1024d"][896:] = float("nan")
        self.assertEqual(rank_eligible(hits,q,**args)[0]["document_id"],"good")

    def test_missing_header_disables_auxiliary_scores(self):
        q = vector([1,0],100)
        hits = [dict(document_id="bad",tensor_1024d=vector([0,1],100)),
                dict(document_id="good",tensor_1024d=vector([1,0],-100))]
        q[0]=0
        self.assertEqual(rank_eligible(hits,q,flags={"dense":True,"relational":True},
                       weights=[.1,.9,0,0,0],causal_matrix=None,top_k=1)[0]["document_id"],"good")


if __name__ == "__main__":
    unittest.main()
