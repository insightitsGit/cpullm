"""Bounded sense-labeled query expansion; never rewrite source evidence."""
import json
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


def interpret_prompt(message):
    lexicon = load_dictionary()
    text = ' '.join(message.strip().split())
    terms = [dict(term) for term in lexicon['terms']
             if re.search(rf"\b{re.escape(term['word'])}\b", text, re.I)]
    masks = _phrase_masks(message, lexicon.get('phrases', []))
    result = dict(version=lexicon['version'], original=message, canonical=message,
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
