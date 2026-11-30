"""Build src/cpu_llm/data/derive_kb_openstax_1e.json from OpenStax first-edition sources (CC BY 4.0).

usage: python tools/build_derive_kb.py <college-algebra-bundle@1e checkout> <prealgebra-bundle@1e checkout>

Checkouts (text only):
  git clone --depth 1 --branch 1e --filter=blob:none --sparse https://github.com/openstax/osbooks-college-algebra-bundle
  git clone --depth 1 --branch 1e --filter=blob:none --sparse https://github.com/openstax/osbooks-prealgebra-bundle
  (then: git sparse-checkout set --no-cone '/collections/' '/modules/' '/LICENSE')
The 2e editions on the main branches are CC BY-NC-SA and are not used.
"""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
sys.path.insert(0, str(ROOT / 'tools'))
from openstax_rules import candidates  # noqa: E402
from cpu_llm.derive_kb import KB_PATH, build  # noqa: E402

MODULES = {
    'algebra-and-trigonometry-1e': (0, ['m51285', 'm51288', 'm51289', 'm51290']),   # unit circle, identities
    'precalculus-1e': (0, ['m49445', 'm49446', 'm49447']),                          # sequences and series
    'prealgebra-1e': (1, ['m52998', 'm53009', 'm53011', 'm53099', 'm53163']),       # meaning of operations, factors
}


def main():
    checkouts = [Path(sys.argv[1]), Path(sys.argv[2])]
    for checkout in checkouts:
        licence = (checkout / 'LICENSE').read_text().splitlines()[0]
        if 'NonCommercial' in licence or 'Attribution 4.0' not in licence:
            raise SystemExit(f'{checkout}: not CC BY 4.0 ({licence})')
    found = []
    for book, (which, modules) in MODULES.items():
        for module in modules:
            found += candidates(checkouts[which] / 'modules' / module / 'index.cnxml', book, module)
    kb = build(found)
    kb['provenance'] = dict(
        repositories={subprocess.run(['git', '-C', str(c), 'remote', 'get-url', 'origin'], capture_output=True,
                                     text=True).stdout.strip(): subprocess.run(['git', '-C', str(c), 'rev-parse', 'HEAD'],
                                                                               capture_output=True, text=True).stdout.strip()
                      for c in checkouts},
        branch='1e', modules={book: modules for book, (_, modules) in MODULES.items()},
        candidates=len(found), extractor='tools/openstax_rules.py', builder='cpu_llm.derive_kb.build')
    KB_PATH.write_text(json.dumps(kb, indent=1, ensure_ascii=False) + '\n', encoding='utf-8')
    print(KB_PATH, len(kb['entries']), 'entries')


if __name__ == '__main__':
    main()
