import urllib.request,urllib.parse,json,re,time,html
def get(p,**q):
    for i in range(4):
        try:return urllib.request.urlopen('https://eutils.ncbi.nlm.nih.gov/entrez/eutils/'+p+'?'+urllib.parse.urlencode(q),timeout=60).read().decode()
        except Exception as e:time.sleep(3);err=e
    raise err
Q={'rsfc':'aphasia[tiab] AND stroke[tiab] AND ("resting-state"[tiab] OR "resting state"[tiab]) AND connectivity[tiab]',
'lesion':'aphasia[tiab] AND "lesion volume"[tiab] AND (predict*[tiab])',
'arc':'"Aphasia Recovery Cohort"[tiab]',
'novel':'aphasia[tiab] AND (connectivity[tiab] OR connectome[tiab]) AND (lesion[tiab]) AND (predict*[tiab] OR "cross-validation"[tiab] OR "machine learning"[tiab])'}
allp={}
for n,q in Q.items():
    r=json.loads(get('esearch.fcgi',db='pubmed',term=q,retmax=200,retmode='json',sort='pub_date'))['esearchresult']
    print(n,r['count']);[allp.setdefault(i,set()).add(n) for i in r['idlist']];time.sleep(.5)
ids=list(allp);out=[]
cl=lambda s:html.unescape(re.sub(r'<[^>]+>','',s)).strip()
for i in range(0,len(ids),100):
    x=get('efetch.fcgi',db='pubmed',id=','.join(ids[i:i+100]),retmode='xml');time.sleep(.5)
    for a in re.findall(r'<PubmedArticle>.*?</PubmedArticle>',x,re.S):
        pid=re.search(r'<PMID[^>]*>(\d+)',a)[1];ab=re.findall(r'<AbstractText[^>]*>(.*?)</AbstractText>',a,re.S)
        out.append(dict(pmid=pid,year=(re.search(r'<PubDate>.*?<Year>(\d+)',a,re.S) or [0,''])[1],title=cl(re.search(r'<ArticleTitle[^>]*>(.*?)</ArticleTitle>',a,re.S)[1]),journal=cl(re.search(r'<ISOAbbreviation>(.*?)<',a)[1]),abstract=[cl(t) for t in ab],sets=sorted(allp[pid])))
json.dump(out,open('pubmed.json','w'),indent=1);print(len(out),sum(bool(o['abstract']) for o in out))
