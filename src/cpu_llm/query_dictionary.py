"""Bounded sense-labeled query expansion; never rewrite source evidence."""
import json
import os
import re
from functools import lru_cache
from pathlib import Path

_GUARD = re.compile(r"\b(?:not|no|never|without|except|unless|cannot|if)\b|n't", re.I)


@lru_cache(maxsize=1)
def load_dictionary():
    return json.loads((Path(__file__).parent / 'data' / 'query-lexicon.json').read_text(encoding='utf-8'))


def _phrase_masks(message, phrases):
    matches = []
    for phrase in phrases:
        pattern = rf"(?<![\w-])(?:{phrase['pattern']})(?![\w-])"
        for match in re.finditer(pattern, message, re.I):
            matches.append((match.start(), match.end(), phrase))
    masks = []
    end = 0
    for start, stop, phrase in sorted(matches, key=lambda item: (item[0], item[0] - item[1], item[2]['id'])):
        if start < end:
            continue
        masks.append(dict(id=phrase['id'], kind=phrase.get('kind', 'action'), sense=phrase['sense'],
                          text=message[start:stop], start=start, end=stop))
        end = stop
    return masks


def _retrieval_hint(message, masks, hints):
    """Add action vocabulary without changing the canonical question or its facts."""
    for mask in masks:
        for hint in hints:
            if hint['phrase'] != mask['id'] or re.search(hint['suppress_pattern'], message, re.I):
                continue
            subject = re.match(hint['object_pattern'], message[mask['end']:], re.I)
            if subject:
                end = mask['end'] + subject.end()
                return (message[:end] + hint['append'] + message[end:],
                        dict(id=hint['id'], relation='retrieval_hint', sense=hint['sense']))
    return None


def lexical_binding_enabled():
    return os.getenv("CPU_LLM_LEXICAL_BINDING")=="1"


def interpret_prompt(message, *, extended=False):
    lexicon = load_dictionary()
    text = ' '.join(message.strip().split())
    terms = [dict(term) for term in lexicon['terms']
             if re.search(rf"\b{re.escape(term['word'])}\b", text, re.I)]
    masks = _phrase_masks(message, [p for p in lexicon.get('phrases', []) if extended or not p.get('candidate_only')])
    result = dict(version=lexicon['version'] if extended else 'query-lexicon-v3', original=message, canonical=message,
                  variants=[], terms=terms, phrase_masks=masks, applied=None, status='unchanged')
    if _GUARD.search(text):
        return dict(result, status='guarded')
    if any(term['relation'] == 'ambiguous' for term in terms):
        return dict(result, status='ambiguous_sense')
    for expression in lexicon['expressions']:
        match = re.fullmatch(expression['pattern'], text.rstrip('?.!'), re.I)
        if match:
            entity = match['entity'].strip()
            # Do not guess an antecedent or collapse a compound request.
            if re.search(r'\b(?:it|that|those|them|and|or)\b', entity, re.I):
                return dict(result, status='unresolved_entity')
            canonical = expression['canonical'].format(entity=entity)
            if canonical.casefold().rstrip('?') != text.casefold().rstrip('?'):
                return dict(result, canonical=canonical, variants=[canonical],
                            applied={key: expression[key] for key in ('id', 'relation', 'sense')}, status='expanded')
    if hint := _retrieval_hint(message, masks, lexicon.get('retrieval_hints', [])):
        return dict(result, variants=[hint[0]], applied=hint[1], status='retrieval_hint')
    return result



def action_senses(lemma,particles,object_head=None):
    """Lookup a parser-observed action; no automatic inference of sense/roles."""
    choices=[]
    for entry in load_dictionary().get('action_senses',[]):
        if entry['lemma']!=lemma or entry['particles']!=list(particles):continue
        reviewed=entry['mode']=='reviewed_exact_action' and object_head in entry.get('object_heads',[])
        choices.append(dict(id=entry['id'],phrase=entry['phrase'],sense=entry.get('sense'),
                            candidate_predicates=entry.get('candidates',([entry['canonical_predicate']] if entry.get('canonical_predicate') else [])) if not reviewed else [entry['canonical_predicate']],
                            canonical_predicate=entry['canonical_predicate'] if reviewed else None,
                            status='reviewed_lexical_mapping' if reviewed else 'unresolved_sense',reasoning_admission=False))
    return choices


def resolve_particle_action(lemma,particles,object_head):
    """Only a uniquely reviewed, direct-object constrained lexical mapping."""
    choices=action_senses(lemma,particles,object_head)
    if len(choices)==1:return choices[0].get('canonical_predicate')
    return None


def frame_action_senses(text,frames):
    """Preserve exact separate verb/particle spans, including split verbs."""
    notes=[]
    for f in frames:
        if f.get('representation')!='dependency_candidate':continue
        a,b=f.get('predicate_start'),f.get('predicate_end')
        if type(a) is not int or type(b) is not int or not 0<=a<b<=len(text):continue
        roles=f.get('roles',[]);parts=[]
        for r in roles:
            if r.get('role')!='prt':continue
            x,y=r.get('start'),r.get('end')
            if type(x) is int and type(y) is int and 0<=x<y<=len(text) and text[x:y]==r.get('text'):
                parts.append(dict(text=r['text'],start=x,end=y))
        if not parts:continue
        parts.sort(key=lambda r:r['start'])
        choices=action_senses(f.get('predicate'),[r['text'].casefold() for r in parts])
        if choices:
            notes.append(dict(predicate_span=[a,b],predicate=text[a:b],particles=parts,senses=choices,reasoning_admission=False))
        if len(notes)>=16:break
    return notes
