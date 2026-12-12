"""VectorPrism channel-based predicate nomination; never entailment."""
import math
from cpu_llm.connection_channels import CHANNEL_SLICES, channel_similarity, _vector

def nominate(expression, vocabulary, encode_texts, *, channel="dense", threshold, margin=0.0):
    if channel not in CHANNEL_SLICES or not math.isfinite(threshold) or not math.isfinite(margin) or margin<0:
        raise ValueError("calibration")
    labels=sorted(vocabulary)
    if not labels or len(labels)>1000: raise ValueError("vocabulary")
    vectors=list(encode_texts([expression]+[vocabulary[k] for k in labels]))
    if len(vectors)!=len(labels)+1: raise ValueError("encoder output")
    vectors=[_vector(v) for v in vectors]
    if any(v is None for v in vectors): raise ValueError("tensor contract")
    scores=[]
    for label,vector in zip(labels,vectors[1:]):
        score=channel_similarity(channel,vectors[0],vector)
        if score is not None and math.isfinite(score): scores.append((score,label))
    scores.sort(key=lambda x:(-x[0],x[1]))
    if not scores or scores[0][0]<threshold or len(scores)>1 and scores[0][0]-scores[1][0]<=margin:
        return None
    return dict(relation=scores[0][1],score=scores[0][0],channel=channel,status="unverified_candidate")
