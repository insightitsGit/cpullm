"""Plain semantic search: the most similar sentence, or abstain below cosine 0.60 (fixed in the protocol)."""
import json,re,numpy as np,pyarrow
from sentence_transformers import SentenceTransformer
m=SentenceTransformer('sentence-transformers/all-mpnet-base-v2',device='cpu')
S=[(d['name'],s) for d in json.load(open('corpus.json')) for p in d['paragraphs'] for s in re.split(r'(?<=[.?!])\s+(?=[A-Z0-9(])',p) if s.strip()]
X=m.encode([s for _,s in S],normalize_embeddings=True);C=json.load(open('cases.json'));Q=m.encode([c['q'] for c in C],normalize_embeddings=True)
with open('raw/baseline_0.jsonl','w') as f:
    for c,q in zip(C,Q):
        v=X@q;o=np.argsort(-v)[:3];i=o[0];a=v[i]>=.60
        f.write(json.dumps(dict(id=c['id'],s=0,status='answered' if a else 'insufficient_evidence',outcome=None,text=S[i][1] if a else '',evidence=[dict(document_id=S[i][0],quote=S[i][1])] if a else [],cos=float(v[i]),top3=[S[j] for j in o]),ensure_ascii=False)+'\n')
