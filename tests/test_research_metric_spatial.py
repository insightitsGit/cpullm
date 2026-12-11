from cpu_llm.research_metric_spatial import metric_deduce, verify_metric

def fact(i,a,b,d,axis="x",frame="room",unit="m"):
    return dict(id=str(i),subject=a,object=b,delta=d,axis=axis,frame=frame,unit=unit)

def test_metric():
    facts=[fact(1,"B","A","1/3"),fact(2,"C","B","2/3"),fact(3,"D","C",5,frame="other"),fact(4,"D","C",5,axis="y"),fact(5,"D","C",5,unit="cm")]
    def query(a,b): return metric_deduce(facts,a,b,"x","room","m")
    result=query("C","A")
    assert result["delta"]=="1"
    assert query("A","C")["delta"]=="-1"
    assert query("D","A")["verdict"]=="INSUFFICIENT_SUPPORT"
    assert verify_metric(result,facts)
    assert result==metric_deduce(list(reversed(facts)),"C","A","x","room","m")
    facts.append(fact(6,"C","A",2))
    assert query("C","A")["verdict"]=="CONFLICT"
    assert not verify_metric(result,facts)
