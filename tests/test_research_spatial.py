from cpu_llm.research_spatial import spatial_deduce, verify_spatial

def fact(i,a,r,b,frame="room"):
    return dict(id=str(i),subject=a,relation=r,object=b,frame=frame)

def test_directional_spatial():
    facts=[fact(1,"A","left_of","B"),fact(2,"B","left_of","C"),fact(3,"C","above","D"),fact(4,"C","left_of","D","other")]
    for a,r,b in [("A","left_of","C"),("C","right_of","A"),("D","below","C")]:
        result=spatial_deduce(facts,a,r,b,"room")
        assert result["verdict"]=="ENTAILED_BY_RULES"
        assert verify_spatial(result,facts)
        assert result==spatial_deduce(list(reversed(facts)),a,r,b,"room")
    for a,r,b in [("A","left_of","D"),("A","above","C")]:
        assert spatial_deduce(facts,a,r,b,"room")["verdict"]=="INSUFFICIENT_SUPPORT"
    facts.append(fact(5,"C","left_of","A"))
    assert spatial_deduce(facts,"A","left_of","C","room")["verdict"]=="CONFLICT"
