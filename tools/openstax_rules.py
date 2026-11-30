"""Extract candidate rules (identities and definitions) from OpenStax CNXML modules into the Derive knowledge base.

usage: python tools/openstax_rules.py <bundle-checkout> <book-key> <module-id>... > candidates.json

Only first editions released under CC BY 4.0 are used (the 2e editions are CC BY-NC-SA). Each candidate keeps the
module id, section title, the nearest heading or table title, the surrounding sentence, and the formula converted
from MathML to linear text. Verification and selection happen in cpu_llm.derive_kb.build, not here.
"""
from __future__ import annotations

import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

M = '{http://www.w3.org/1998/Math/MathML}'
C = '{http://cnx.rice.edu/cnxml}'
GREEK = {'θ': 'x', 'α': 'a', 'β': 'b', 'φ': 'p', 'ϕ': 'p', 'π': 'pi', 'Σ': 'SUM', '∑': 'SUM'}
OPS = {'−': '-', '–': '-', '⋅': '*', '·': '*', '×': '*', '÷': '/', '=': '=', '+': '+', '±': '±', '∓': '∓',
       '(': '(', ')': ')', '[': '(', ']': ')', '≤': '<=', '≥': '>=', '<': '<', '>': '>', ',': ',', '|': '|',
       '⁡': '', '⁢': '*', '…': '...', '⋯': '...'}
FUNCTION_WORDS = {'sin', 'cos', 'tan', 'cot', 'sec', 'csc', 'log', 'ln', 'exp'}


def mathml_text(node):
    """Linear infix text for a MathML subtree; raises ValueError on constructs it cannot read."""
    tag = node.tag.replace(M, '')
    kids = list(node)
    if tag in ('maligngroup', 'malignmark', 'none'):
        return ''
    if tag in ('math', 'mrow', 'mstyle', 'semantics', 'mpadded', 'mphantom', 'mtd', 'menclose'):
        return ''.join(mathml_text(k) for k in kids if k.tag.replace(M, '') != 'annotation')
    if tag == 'mi':
        text = (node.text or '').strip()
        return ' ' + GREEK.get(text, text) + ' '
    if tag == 'mn':
        return (node.text or '').strip().replace(',', '')
    if tag == 'mo':
        text = (node.text or '').strip()
        return OPS.get(text, text)
    if tag == 'mtext':
        return ' ' + (node.text or '').strip() + ' '
    if tag == 'mspace':                                      # OpenStax sometimes nests content inside mspace
        return ' ' + ''.join(mathml_text(k) for k in kids) + ' '
    if tag == 'msup':
        base, power = mathml_text(kids[0]).strip(), mathml_text(kids[1]).strip()
        if base in FUNCTION_WORDS:
            return f' {base}^({power}) '                     # sin^2 x, resolved later
        return f'({base})^({power})'
    if tag == 'msub':
        return mathml_text(kids[0]).strip() + '_' + re.sub(r'\W', '', mathml_text(kids[1]))
    if tag == 'mfrac':
        return f'(({mathml_text(kids[0])})/({mathml_text(kids[1])}))'
    if tag == 'msqrt':
        return f'sqrt({"".join(mathml_text(k) for k in kids)})'
    if tag == 'mroot':
        return f'(({mathml_text(kids[0])})^(1/({mathml_text(kids[1])})))'
    if tag == 'mfenced':
        open_, close = node.get('open', '('), node.get('close', ')')
        return ('abs(' if open_ == '|' else '(') + ','.join(mathml_text(k) for k in kids) + ')'
    if tag in ('munderover', 'msubsup'):
        base = mathml_text(kids[0]).strip()
        if base == 'SUM':
            return f' SUM[{mathml_text(kids[1])}][{mathml_text(kids[2])}] '
        return f'({base})^({mathml_text(kids[2])})'
    if tag == 'munder':
        return mathml_text(kids[0])
    if tag == 'mtable':
        rows = []
        for row in kids:
            cells = [mathml_text(cell) for cell in row]
            rows.append(' '.join(' '.join(cells).split()))
        return ' ;; '.join(rows)
    raise ValueError(tag)


def chain(text):
    """Split a multi-line derivation (rows joined by ';;', continuation rows starting with '=') into formulas
    'first left side = each right side', numbered as derivation steps; a single formula is step 0."""
    rows = [row.strip() for row in text.split(';;') if row.strip()]
    if len(rows) == 1:
        return [(rows[0], 0)] if rows else []
    out, base, step = [], None, 0
    for row in rows:
        if row.startswith('=') and base is not None:
            step += 1
            out.append((base + ' ' + row, step))
        elif '=' in row:
            base, step = row.split('=', 1)[0].strip(), 0
            out.append((row, step))
    return out


def text_of(node):
    return ' '.join(''.join(node.itertext()).split())


def candidates(path, book, module):
    tree = ET.parse(path)
    root = tree.getroot()
    title = text_of(root.find(f'{C}title')) if root.find(f'{C}title') is not None else module
    parents = {child: parent for parent in root.iter() for child in parent}
    found = []

    def context(node):
        """Nearest enclosing section/table/note title and the enclosing paragraph text."""
        heading, para = None, None
        current = node
        while current is not None:
            local = current.tag.replace(C, '')
            if para is None and local in ('para', 'entry', 'item'):
                para = text_of(current)
            if heading is None and local in ('section', 'table', 'note', 'definition', 'example', 'exercise'):
                t = current.find(f'{C}title')
                heading = (text_of(t) if t is not None and text_of(t) else current.get('summary') or local)
            current = parents.get(current)
        return heading, para

    def kind(node):
        current = node
        while current is not None:
            local = current.tag.replace(C, '')
            if local in ('example', 'exercise', 'problem', 'solution'):
                return local
            current = parents.get(current)
        return 'exposition'

    for math in root.iter(f'{M}math'):
        try:
            text = ' '.join(mathml_text(math).split())
        except (ValueError, IndexError):
            continue
        heading, para = context(math)
        for formula, step in chain(text):
            if '=' in formula and len(formula) <= 300:
                found.append(dict(book=book, module=module, section=title, heading=heading, role=kind(math),
                                  formula=formula, sentence=(para or '')[:600], derivation_step=step))
    for para in root.iter(f'{C}para'):           # prose, for definitions stated in a sentence (filtered by the builder)
        text = text_of(para)
        if 20 <= len(text) <= 600 and kind(para) == 'exposition':
            found.append(dict(book=book, module=module, section=title, heading='paragraph', role='paragraph',
                              sentence=text))
    for definition in root.iter(f'{C}definition'):
        term = definition.find(f'{C}term')
        meaning = definition.find(f'{C}meaning')
        if term is not None and meaning is not None:
            found.append(dict(book=book, module=module, section=title, heading='definition', role='definition',
                              term=text_of(term), sentence=text_of(meaning)[:600]))
    return found


def main():
    checkout, book, modules = Path(sys.argv[1]), sys.argv[2], sys.argv[3:]
    out = []
    for module in modules:
        out += candidates(checkout / 'modules' / module / 'index.cnxml', book, module)
    json.dump(out, sys.stdout, indent=1, ensure_ascii=False)


if __name__ == '__main__':
    main()
