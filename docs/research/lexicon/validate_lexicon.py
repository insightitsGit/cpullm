"""Check a query lexicon: valid JSON, every pattern compiles, every example behaves, ids are unique and every
cross-reference (antonym, phrase, strength pair) resolves.

usage: validate_lexicon.py LEXICON.json
"""
import json, re, sys


def main():
    lexicon = json.load(open(sys.argv[1], encoding='utf-8'))
    slots = lexicon.get('slots', {})
    fill = lambda p: p.replace('{OBJ}', slots.get('OBJ', ''))      # noqa: E731
    errors, checked = [], 0
    sections = [('phrases', lexicon.get('phrases', [])),
                ('relation_phrases', lexicon.get('relation_phrases', {}).get('entries', [])),
                ('compounds', lexicon.get('compounds', {}).get('entries', [])),
                ('expressions', lexicon.get('expressions', []))]
    ids = {}
    for name, entries in sections:
        for entry in entries:
            if entry['id'] in ids:
                errors.append(f"duplicate id {entry['id']}")
            ids[entry['id']] = name
            try:
                pattern = re.compile(fill(entry['pattern']), re.I)
            except re.error as exc:
                errors.append(f"{entry['id']}: pattern does not compile: {exc}")
                continue
            for text in entry.get('examples', {}).get('match', []):
                checked += 1
                if not pattern.search(text):
                    errors.append(f"{entry['id']}: should match {text!r}")
            for text in entry.get('examples', {}).get('no_match', []):
                checked += 1
                if pattern.search(text):
                    errors.append(f"{entry['id']}: should not match {text!r}")
    for entry in lexicon.get('phrases', []):
        if entry.get('antonym') and entry['antonym'] not in ids:
            errors.append(f"{entry['id']}: antonym {entry['antonym']} is not an entry")
    for stronger, weaker in lexicon.get('strength_order', {}).get('pairs', []):
        for item in (stronger, weaker):
            if item not in ids:
                errors.append(f'strength pair names unknown id {item}')
    for hint in lexicon.get('retrieval_hints', []):
        if hint['phrase'] not in ids:
            errors.append(f"hint {hint['id']}: phrase {hint['phrase']} is not an entry")
        for key in ('object_pattern', 'suppress_pattern'):
            re.compile(hint[key], re.I)
    for expression in lexicon.get('expressions', []):
        if '(?P<entity>' not in expression['pattern']:
            errors.append(f"{expression['id']}: no entity group")
    print(f"{lexicon['version']}: {len(ids)} entries, {checked} examples checked, {len(errors)} errors")
    for error in errors:
        print(' -', error)
    sys.exit(1 if errors else 0)


if __name__ == '__main__':
    main()
