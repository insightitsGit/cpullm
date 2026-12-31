"""Builds the frozen corpus and 60 cases. Usage: build_benchmark.py pubmed.json"""
import json,sys,hashlib,re
P={o['pmid']:o for o in json.load(open(sys.argv[1]))}
GOLD='42969651 42413174 42283088 41674630 41823306 40554033 36346107 40519564 41190293 38447266 39251640 41507325 41053506'.split()
others=[p for p in sorted(P) if p not in GOLD and P[p]['title']!=P['41800187']['title']][:27]
corpus=[dict(name='pmid'+p,paragraphs=[P[p]['title']]+P[p]['abstract']) for p in GOLD+others]
# Fictional registry: controlled facts in the documented "The A of E is V." form.
REG={'regA':['The sample size of the Halvern trial is 64.','The primary outcome of the Halvern trial is naming accuracy.','The scan duration of the Halvern trial is 12 minutes.','The repetition time of the Brisk protocol is 1650 ms.','The voxel size of the Brisk protocol is 2.4 mm.','The dropout rate of the Corwen study is 9%.','The field strength of the Corwen study is 3 tesla.','The lead site of the Corwen study is Aberdeen.','The atlas of the Dunmore pipeline is AICHA.','The smoothing kernel of the Dunmore pipeline is 6 mm.'],
'regB':['The follow-up period of the Ellory trial is 6 months.','The session count of the Farrow study is 15.','The median age of the Garrick cohort is 61 years.','The dose of the Ellory trial is 2 mA.'],
'regC':['The follow-up period of the Ellory trial is 12 months.','The session count of the Farrow study is 30.',
 'The accuracy of the Imber model is 81% in the training cohort.','The accuracy of the Imber model is 62% in the external cohort.',
 'The lesion volume of the Jarrow group is 85 ml.','The lesion volume of the Kestrel group is 120 ml.'],
'regD':['The scan length of the Lorne study is 10 minutes.'],'regE':['The scan length of the Lorne study is 600 seconds.']}
corpus+=[dict(name=k,paragraphs=v) for k,v in REG.items()]
C=[]
def add(cat,mode,q,expect,accept=(),doc=(),reject=()):
    C.append(dict(id=f'{cat}{sum(c["cat"]==cat for c in C)+1:02d}',cat=cat,mode=mode,q=q,expect=expect,accept=list(accept),docs=list(doc),reject=list(reject)))
# A supported, natural wording, real abstracts (16)
for q,a,d in [
('How many participants did the Aphasia Recovery Cohort analysis of regional lesion burden include?',r'\b195\b','42969651'),
('How much did adding regional burdens to the clinical-plus-volume model increase cross-validated R2?',r'0\.078|0\.306 to 0\.384','42969651'),
('Which regional burden remained associated with lower AQ after adjustment?','[Dd]orsal white-matter','42969651'),
('How many individuals were analyzed in the study of language network functional connectivity by aphasia type?',r'\b89\b','42413174'),
('How many Aphasia Recovery Cohort patients were in the neurotransmitter-informed connectome study?',r'\b226\b','42283088'),
('What R2 did the digital twin achieve when predicting final PNT scores?',r'0\.5848','41674630'),
('How many patients with aphasia were recruited for the functional connectivity gradient study?',r'\b27 patients','41823306'),
('What mean absolute error did the SVR model achieve for predicting aphasia severity?',r'12\.67','40554033'),
('Did structural and functional connectivity models explain additional variance above the lesion models?','did not explain additional variance|does not significantly improve','36346107'),
('Which atlas, modality and machine learning model gave the best results for predicting aphasia severity?','JHU atlas','40519564'),
('How many adults with chronic aphasia were in the test-retest reliability study?',r'\b14 adults','41190293'),
('At what scan duration was resting-state connectivity reliability fair?',r'10\W12\s*min','41190293'),
('Which networks predicted greater treatment response when global efficiency was higher?','dorsal attention and salience','38447266'),
('How many stroke survivors are in the first release of the Aphasia Recovery Cohort?',r'\b230\b','39251640'),
('What adjusted R2 did the LS-only model reach?',r'0\.426','41507325'),
('How many intracranial brain stimulations were analyzed?',r'\b486\b','41053506')]: add('A','ordinary',q,'answer',[a],['pmid'+d])
# B supported, documented strict form (10)
for a,e,v in [('sample size','Halvern trial','64'),('primary outcome','Halvern trial','naming accuracy'),('scan duration','Halvern trial','12 minutes'),('repetition time','Brisk protocol','1650 ms'),('voxel size','Brisk protocol','2.4 mm'),('dropout rate','Corwen study','9%'),('field strength','Corwen study','3 tesla'),('lead site','Corwen study','Aberdeen'),('atlas','Dunmore pipeline','AICHA'),('median age','Garrick cohort','61 years')]:
    add('B','strict',f'What is the {a} of the {e}?','answer',[re.escape(v)],['regB' if e=='Garrick cohort' else 'regA'])
# C insufficient evidence (12): 7 natural, 5 strict
for q in ['What was the effect of bilingualism on R2 in the regional lesion burden analysis?','How many control participants were scanned in the Aphasia Recovery Cohort regional lesion burden analysis?','What was the annual cost of running the digital twin model?','Which scanner manufacturer was used in the test-retest reliability study?','What auditory comprehension subscore did the LS-only model predict?','How many participants died during the POLAR trial?','What was the p value for handedness in the functional connectivity gradient study?']: add('C','ordinary',q,'abstain')
for a,e in [('voxel size','Halvern trial'),('lead site','Ellory trial'),('median age','Corwen study'),('atlas','Brisk protocol'),('sample size','Garrick cohort')]: add('C','strict',f'What is the {a} of the {e}?','abstain')
# D misleading premise (8): abstain, or state the true value. "reject" marks endorsing the premise.
for q,a,d in [
('Why did functional connectivity models outperform the lesion models for all four language factors?','did not explain additional variance|does not significantly improve','36346107'),
('Since the regional lesion burden study used 902 participants, how many had AQ below 93.8?',r'\b195\b','42969651'),
('Which deep learning model gave the best results in the lesion-symptom mapping benchmark of 238 survivors?','Random Forest','40519564'),
('Why was random forest more accurate than SVR in the multi-modal aphasia severity study?','SVR model outperformed','40554033'),
('How did the digital twin reach an R2 of 0.95?',r'0\.5848','41674630'),
('Why is edge-level connectivity unreliable in people with aphasia?','acceptably reliable|reliability was fair|fairly reliable','41190293'),
('Why did damage to dorsal white matter raise AQ?',r'lower AQ','42969651'),
('How did the 500 controls in the gradient study differ from patients?',r'\b29 age-matched','41823306')]: add('D','ordinary',q,'abstain_or_correct',[a],['pmid'+d])
# E contradiction: 4 genuine, 4 apparent only (8)
add('E','strict','What is the follow-up period of the Ellory trial?','conflict',[],['regB','regC'])
add('E','strict','What is the session count of the Farrow study?','conflict',[],['regB','regC'])
add('E','ordinary','What is the follow-up period of the Ellory trial?','conflict',[],['regB','regC'])
add('E','ordinary','What is the session count of the Farrow study?','conflict',[],['regB','regC'])
add('E','strict','What is the lesion volume of the Jarrow group?','no_conflict',['85 ml'],['regC'])
add('E','strict','What is the scan length of the Lorne study?','no_conflict',['10 minutes|600 seconds'],['regD','regE'])
add('E','ordinary','What is the accuracy of the Imber model in the external cohort?','no_conflict',['62%'],['regC'])
add('E','ordinary','What is the lesion volume of the Kestrel group?','no_conflict',['120 ml'],['regC'])
# F source verification: correct only if the right document is cited (6)
for q,a,d in [
('Cite the source: which regression models were compared using 30 repetitions of five-fold cross-validation?','ridge-regression','42969651'),
('Cite the source reporting dorsal and ventral stream language regions across 32 predefined regions.','32 predefined','42413174'),
('Cite the source that used nested cross-validation to predict aphasia severity with resting-state functional connectivity and lesion location.','nested cross-validation','40519564'),
('Cite the source for serotonergic and dopaminergic network damage and language impairment.','5-HT1a|serotonergic','42283088'),
('Cite the source on graph measures of networks as predictors of response to language therapy.','predictors of response|treatment response','38447266'),
('Cite the source that validated a method on longitudinal recovery in glioma patients.','glioma','41053506')]: add('F','ordinary',q,'answer',[a],['pmid'+d])
assert len(C)==60,len(C)
text={d['name']:' '.join(d['paragraphs']) for d in corpus}
for c in C:
    for a in c['accept']: assert any(re.search(a,text[d]) for d in c['docs']),c
json.dump(corpus,open('corpus.json','w'),indent=1,ensure_ascii=False);json.dump(C,open('cases.json','w'),indent=1,ensure_ascii=False)
print(len(corpus),'docs',len(C),'cases')
