import json,re,sys,math
C={c['id']:c for c in json.load(open('cases.json'))};K={d['name']:d['paragraphs'] for d in json.load(open('corpus.json'))};L={k.lower():k for k in K}
full=re.sub(r'\s+',' ',' '.join(p for v in K.values() for p in v))
ABST=re.compile(r'not supported yet|do not settle|withheld because|No unambiguous supported|no answer selected|Can you provide|Which entity do you mean|What does .best. mean|Please put each question|^$')
def wil(k,n):
    if not n:return '-'
    z=1.96;p=k/n;d=1+z*z/n;c=p+z*z/2/n;h=z*math.sqrt(p*(1-p)/n+z*z/4/n/n);return f'{k}/{n} ({100*k/n:.0f}%, 95% CI {100*(c-h)/d:.0f}-{100*(c+h)/d:.0f})'
def doc(i):
    b=re.sub(r'-p\d+$','',i);return L.get(b.lower(),b)
def score(path):
    R=[json.loads(l) for l in open(path)];o=[]
    for r in R:
        c=C[r['id']];t=r['text'] or '';conf=r['status']=='conflicting' or 'Stored sentences conflict' in t
        ans=not conf and not ABST.search(t);hit=any(re.search(a,t) for a in c['accept']);docs=[doc(e['document_id']) for e in r['evidence']];good=[d in c['docs'] for d in docs]
        e=c['expect']
        ok={'answer':ans and hit and (c['cat']!='F' or any(good)),'abstain':not ans and not conf,'abstain_or_correct':(not ans) or hit,'conflict':conf,'no_conflict':ans and hit}[e]
        o.append(dict(id=r['id'],cat=c['cat'],mode=c['mode'],ok=bool(ok),ans=ans,conf=conf,hit=hit,docs=docs,good=good,exp=e,s=r['s'],text=t,status=r['status']))
    return R,o
if __name__=='__main__':
    for name in sys.argv[1:]:
        R,o=score(f'raw/{name}_0.jsonl');print('\n==',name);n=lambda f:sum(map(bool,map(f,o)))
        for cat in 'ABCDEF':
            s=[x for x in o if x['cat']==cat];print(cat,wil(sum(x['ok'] for x in s),len(s)))
        A=[x for x in o if x['ans']];print('overall pass',wil(n(lambda x:x['ok']),60));print('wrong among answered',wil(sum(not x['ok'] for x in A),len(A)),[x['id'] for x in A if not x['ok']])
        sup=[x for x in o if x['exp'] in('answer','no_conflict')];ab=[x for x in o if not x['ans'] and not x['conf']];need=[x for x in o if x['exp']=='abstain']
        print('answered supported questions',wil(sum(x['ok'] for x in sup),len(sup)));print('abstention precision',wil(sum(x['exp'] in('abstain','abstain_or_correct') for x in ab),len(ab)),'recall',wil(sum(x in ab for x in need),len(need)))
        g=[y for x in A if C[x['id']]['docs'] for y in x['good']];print('citation precision',wil(sum(g),len(g)));cr=[x for x in A if x['hit']];print('correct answers citing right doc',wil(sum(any(x['good']) for x in cr),len(cr)),'| answers with no citation',wil(sum(not x['docs'] for x in A),len(A)))
        E=[x for x in o if x['cat']=='E'];tp=sum(x['conf'] and x['exp']=='conflict' for x in E);fp=sum(x['conf'] and x['exp']!='conflict' for x in o);print('conflict TP',tp,'of 4; false alarms',fp)
        if not name.startswith('base'):
            bad=tot=nooff=0
            for r in R:
                for e in r['evidence']:
                    d=doc(e['document_id']);i=int(re.search(r'p(\d+)$',e['document_id'])[1])-1;tot+=1;p=K[d];src=p[i] if i<len(p) else ''
                    if 'start' not in e: nooff+=1;bad+=(e.get('span') or e.get('quote')) not in src;continue
                    bad+=not(src[e['start']:e['end']]==e['quote'])
            print('quote/offset mismatches',bad,'of',tot,'| cited spans without offsets',nooff)
            print('timing median/max s',sorted(x['s'] for x in o if x['mode']=='ordinary')[23],max(x['s'] for x in o))
            for x in A:
                for s in re.split(r'(?<=[.?!])\s+',re.sub(r'^Source quotations[^\n]*\n\[[^\]]*\] ','',x['text'])):
                    if re.sub(r'\s+',' ',s).strip() not in full: print('  not verbatim:',x['id'],s[:160])
    if 'r2' in sys.argv:
        a={r['id']:r for r in score('raw/r1_0.jsonl')[0]};b={r['id']:r for r in score('raw/r2_0.jsonl')[0]};print('\nrepeat identical',sum(a[i]['text']==b[i]['text'] and a[i]['status']==b[i]['status'] for i in a),'of 60')
