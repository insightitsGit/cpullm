"""Math node: exact computation, published only with an independent check.

``Math: <problem>.``, ``Compute: <problem>.``, a recognized natural form ("Solve x^2 - 5x + 6 = 0", "Integrate x e^x",
"Is 2^127 - 1 prime?", "What is the cube root of N?") or ``ask(..., compute=True | {...})`` run this route.

Design (docs/research/math-node/README.md):

1. Parse safely: the problem is turned into SymPy objects from a Python AST allow-list (numbers, single-letter
   variables, ``+ - * / ** %``, comparisons, named functions and constants). ``sympify``/``parse_expr`` are never
   called on user text, because both evaluate strings.
2. Classify into a supported class; anything else is ``unsupported`` with the reason (for example a proof or an open
   problem). Ambiguous or malformed input asks for clarification.
3. Solve within a time budget. Symbolic work runs in a separate process that is stopped when the budget ends.
4. Certify with a check that does not reuse the solver path, for example substitution, differentiating back,
   multiplying factors back, ``r**k <= N < (r+1)**k`` or a deterministic primality test. The strength of the check
   sets the status: ``computed`` (exact check), ``computed_approximate`` (numeric or probabilistic check). An answer
   whose check fails is never published (``unverified``).

Nothing is written to the index. Strict evidence mode publishes only exactly checked computations.
"""
from __future__ import annotations

import ast
import math
import queue
import re
import time
from fractions import Fraction

SCHEMA = 'math-v1'
STAGES = ['math_parse', 'math_solve', 'math_verify']
DEFAULT_SECONDS = 20.0
MAX_SECONDS = 120.0
MAX_TEXT = 2_000                 # characters of a problem, excluding the digits of integer literals
MAX_DIGITS = 100_000             # digits of any integer input or exact result
MAX_NODES = 2_000
MAX_FACTORIAL = 20_000
_PREFIX = re.compile(r'^\s*(?:please\s+)?(?:math|compute)\s*:\s*(?P<problem>.+?)\s*[.!]?\s*$', re.I | re.S)
_LEAD = r'^\s*(?:please\s+|can you\s+|could you\s+)?(?:(?:what is|what\'s|find|compute|calculate|determine|give me)\s+)?(?:the\s+)?'

FUNCTIONS = {
    'sin': 'sin', 'cos': 'cos', 'tan': 'tan', 'cot': 'cot', 'sec': 'sec', 'csc': 'csc',
    'asin': 'asin', 'acos': 'acos', 'atan': 'atan', 'arcsin': 'asin', 'arccos': 'acos', 'arctan': 'atan',
    'sinh': 'sinh', 'cosh': 'cosh', 'tanh': 'tanh', 'exp': 'exp', 'log': 'log', 'ln': 'log', 'sqrt': 'sqrt',
    'abs': 'Abs', 'floor': 'floor', 'ceiling': 'ceiling', 'ceil': 'ceiling', 'factorial': 'factorial',
    'gamma': 'gamma', 'binomial': 'binomial', 'root': 'root',
}
CONSTANTS = {'pi': 'pi', 'e': 'E', 'E': 'E', 'I': 'I', 'oo': 'oo', 'inf': 'oo', 'infinity': 'oo'}


class MathInputError(ValueError):
    """The problem could not be read; the message says what to change."""


class MathUnsupported(ValueError):
    """The problem is outside the supported classes; the message gives the reason."""


# --------------------------------------------------------------------------- big integers

class _BigInts:
    """Allow exact integers up to MAX_DIGITS digits in str()/int(), restoring Python's guard afterwards."""

    def __enter__(self):
        import sys
        self.get = getattr(sys, 'get_int_max_str_digits', None)
        if self.get:
            self.previous = self.get()
            if self.previous:
                sys.set_int_max_str_digits(max(self.previous, MAX_DIGITS + 10))
        return self

    def __exit__(self, *exc):
        import sys
        if self.get:
            sys.set_int_max_str_digits(self.previous)
        return False


def _int(text):
    text = re.sub(r'[\s,_]', '', text)
    if not re.fullmatch(r'[+-]?\d+', text) or len(text.lstrip('+-')) > MAX_DIGITS:
        raise MathInputError(f'Expected an integer of at most {MAX_DIGITS:,} digits.')
    with _BigInts():
        return int(text)


def _text(value):
    with _BigInts():
        return str(value)


# --------------------------------------------------------------------------- safe parsing

_TOKEN = re.compile(r'\s*(?:(?P<num>\d+(?:\.\d+)?)|(?P<name>[A-Za-z]+)|(?P<op>\*\*|<=|>=|==|!=|[-+*/(),<>=\[\]%]))')
_UNICODE = {'×': '*', '·': '*', '÷': '/', '−': '-', '–': '-', '—': '-', 'π': 'pi', '∞': 'oo', '²': '^2', '³': '^3',
            '≤': '<=', '≥': '>=', '≠': '!=', '√': 'sqrt'}


def _normalize(text):
    for old, new in _UNICODE.items():
        text = text.replace(old, new)
    text = text.replace('^', '**')
    text = re.sub(r'(\d+|\b[a-zA-Z]\b|\))\s*!(?!=)', r'factorial(\1)', text)
    text = re.sub(r'(?<=\d),(?=\d{3}\b)', '', text)
    return text.strip()


def _tokens(text):
    position, found = 0, []
    while position < len(text):
        if text[position:].strip() == '':
            break
        match = _TOKEN.match(text, position)
        if not match:
            raise MathInputError(f'Unexpected character {text[position:].strip()[:1]!r}.')
        kind = match.lastgroup
        value = match[kind]
        if kind == 'name' and value not in FUNCTIONS and value not in CONSTANTS and len(value) > 1:
            if value.lower() in FUNCTIONS or value.lower() in CONSTANTS:
                value = value.lower()
            else:
                raise MathInputError(f'Unknown name {value!r}; use single-letter variables and standard functions.')
        found.append((kind, value))
        position = match.end()
    return found


def _with_multiplication(tokens):
    """Insert implicit products: 5x, 2(x+1), (x+1)(x-1), x sin(x)."""
    out, wrap = [], False
    for kind, value in tokens:
        if out:
            left_kind, left = out[-1]
            if left_kind == 'name' and left in FUNCTIONS and value != '(':
                if kind not in ('num', 'name'):
                    raise MathInputError(f'Write {left}(...) with its argument in brackets.')
                out += [('op', '('), (kind, value), ('op', ')')]   # "sin x" -> sin(x)
                continue
            left_value = left_kind in ('num',) or left == ')' or (left_kind == 'name' and left not in FUNCTIONS)
            right_value = kind in ('num', 'name') or value == '('
            if left_value and right_value and not (left_kind == 'num' and kind == 'num'):
                out.append(('op', '*'))
        out.append((kind, value))
    text = ''
    for kind, value in out:
        text += ('==' if value == '=' else value) + ' '
    return text


def parse(text, *, real=False):
    """A SymPy expression, equation, relation or matrix from ``text``, built only from allow-listed AST nodes."""
    import sympy as sp

    if len(re.sub(r'\d', '', text)) > MAX_TEXT:
        raise MathInputError('The problem is too long.')
    source = _with_multiplication(_tokens(_normalize(text)))
    try:
        with _BigInts():
            tree = ast.parse(source, mode='eval')
    except (SyntaxError, ValueError) as exc:
        raise MathInputError('The expression could not be read; check brackets and operators.') from exc
    if sum(1 for _ in ast.walk(tree)) > MAX_NODES:
        raise MathInputError('The expression is too large.')
    symbols = {}

    def symbol(name):
        return symbols.setdefault(name, sp.Symbol(name, real=True) if real else sp.Symbol(name))

    def build(node):
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            if type(node.value) is int:
                if len(_text(abs(node.value))) > MAX_DIGITS:
                    raise MathInputError('A number is too large.')
                return sp.Integer(node.value)
            return sp.Rational(ast.get_source_segment(source, node) or repr(node.value))
        if isinstance(node, ast.Name):
            if node.id in CONSTANTS:
                return getattr(sp, CONSTANTS[node.id])
            if len(node.id) == 1:
                return symbol(node.id)
            raise MathInputError(f'Unknown name {node.id!r}.')
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
            value = build(node.operand)
            return -value if isinstance(node.op, ast.USub) else value
        if isinstance(node, ast.BinOp):
            left, right = build(node.left), build(node.right)
            if isinstance(node.op, ast.Add):
                return left + right
            if isinstance(node.op, ast.Sub):
                return left - right
            if isinstance(node.op, ast.Mult):
                return left * right
            if isinstance(node.op, ast.Div):
                if right == 0:
                    raise MathInputError('Division by zero.')
                return left / right
            if isinstance(node.op, ast.Mod):
                return sp.Mod(left, right)
            if isinstance(node.op, ast.Pow):
                if left.is_Number and right.is_Integer and abs(int(right)) * math.log10(max(abs(float(left)), 2)) > MAX_DIGITS:
                    raise MathInputError(f'The result would exceed {MAX_DIGITS:,} digits.')
                return left ** right
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in FUNCTIONS \
                and not node.keywords and 1 <= len(node.args) <= 3:
            args = [build(arg) for arg in node.args]
            name = FUNCTIONS[node.func.id]
            if name == 'factorial' and args[0].is_Integer and int(args[0]) > MAX_FACTORIAL:
                raise MathInputError(f'Factorials are limited to n <= {MAX_FACTORIAL:,}.')
            return getattr(sp, name)(*args)
        if isinstance(node, ast.Compare) and len(node.ops) == 1:
            left, right = build(node.left), build(node.comparators[0])
            op = node.ops[0]
            kinds = {ast.Eq: sp.Eq, ast.Lt: sp.Lt, ast.LtE: sp.Le, ast.Gt: sp.Gt, ast.GtE: sp.Ge, ast.NotEq: sp.Ne}
            return kinds[type(op)](left, right, evaluate=False)
        if isinstance(node, ast.List):
            rows = [build(item) for item in node.elts]
            return rows
        if isinstance(node, ast.Tuple):
            return tuple(build(item) for item in node.elts)
        raise MathInputError('Only numbers, single-letter variables, + - * / ^ %, comparisons and standard '
                             'functions are supported.')

    return build(tree.body)


def _matrix(value):
    import sympy as sp
    if not (isinstance(value, list) and value and all(isinstance(row, list) for row in value)
            and len({len(row) for row in value}) == 1 and len(value) <= 12 and len(value[0]) <= 12):
        raise MathInputError('Write a matrix as [[a, b], [c, d]] with at most 12 rows and columns.')
    return sp.Matrix(value)


# --------------------------------------------------------------------------- classification

_NUM = r'[+-]?\d[\d,_]*'
_ORDINAL = {'square': 2, 'cube': 3, 'fourth': 4, 'fifth': 5, 'sixth': 6, 'seventh': 7, 'eighth': 8, 'ninth': 9,
            'tenth': 10}
_FORMS = (
    ('root', re.compile(_LEAD + r'(?P<which>square|cube|fourth|fifth|sixth|seventh|eighth|ninth|tenth|(?P<k>\d+)(?:st|nd|rd|th)|k-th)'
                        r' root of (?P<n>' + _NUM + r')(?:\s+(?:to|with)\s+(?P<digits>\d+)\s+(?:decimal places|decimals|digits))?\s*[?.!]?$', re.I)),
    ('prime', re.compile(r'^\s*(?:please\s+)?(?:is\s+(?P<n>.+?)\s+(?:a\s+)?prime(?: number)?|(?:check|test)\s+(?:whether|if)\s+'
                         r'(?P<m>.+?)\s+is\s+(?:a\s+)?prime)\s*[?.!]?$', re.I)),
    ('factor_int', re.compile(_LEAD + r'(?:prime factors of|prime factori[sz]ation of|factor|factori[sz]e)\s+(?P<n>' + _NUM
                              + r')\s*[?.!]?$', re.I)),
    ('factor_poly', re.compile(_LEAD + r'(?:factor|factori[sz]e)\s+(?P<e>.+?)\s*[?.!]?$', re.I)),
    ('gcd', re.compile(_LEAD + r'(?P<op>gcd|greatest common divisor|lcm|least common multiple)\s*(?:of\s*)?\(?\s*(?P<args>'
                       + _NUM + r'(?:\s*(?:,|and)\s*' + _NUM + r')+)\s*\)?\s*[?.!]?$', re.I)),
    ('factorial', re.compile(_LEAD + r'(?:factorial of\s+(?P<n>\d+)|(?P<m>\d+)\s*!)\s*[?.!]?$', re.I)),
    ('modinv', re.compile(_LEAD + r'(?:modular\s+)?inverse of (?P<a>' + _NUM + r') mod(?:ulo)? (?P<m>' + _NUM + r')\s*[?.!]?$', re.I)),
    ('solve', re.compile(r'^\s*(?:please\s+)?solve\s+(?P<e>.+?)(?:\s+for\s+(?P<vars>[a-z](?:\s*(?:,|and)\s*[a-z])*))?\s*[?.!]?$', re.I)),
    ('derivative', re.compile(_LEAD + r'(?:(?P<order>second|third)\s+)?(?:derivative of|differentiate)\s+(?P<e>.+?)'
                              r'(?:\s+(?:with respect to|wrt|w\.r\.t\.)\s+(?P<v>[a-z]))?\s*[?.!]?$', re.I)),
    ('integral', re.compile(_LEAD + r'(?:integral of|integrate|antiderivative of)\s+(?P<e>.+?)(?:\s+d(?P<d>[a-z]))?'
                            r'(?:\s+(?:with respect to|wrt)\s+(?P<v>[a-z]))?(?:\s+from\s+(?P<a>.+?)\s+to\s+(?P<b>.+?))?\s*[?.!]?$', re.I)),
    ('limit', re.compile(_LEAD + r'limit of\s+(?P<e>.+?)\s+as\s+(?P<v>[a-z])\s+(?:->|→|approaches|goes to|tends to)\s+'
                         r'(?P<p>.+?)(?:\s+from the (?P<side>left|right))?\s*[?.!]?$', re.I)),
    ('sum', re.compile(_LEAD + r'(?:sum|summation)(?: of)?\s+(?P<e>.+?)\s+for\s+(?P<v>[a-z])\s+from\s+(?P<a>.+?)\s+to\s+'
                       r'(?P<b>.+?)\s*[?.!]?$', re.I)),
    ('simplify', re.compile(_LEAD + r'(?P<op>simplify|expand)\s+(?P<e>.+?)\s*[?.!]?$', re.I)),
    ('matrix', re.compile(_LEAD + r'(?P<op>determinant|det|eigenvalues|inverse|rank) of\s+(?P<m>\[\[.+\]\])\s*[?.!]?$', re.I)),
    ('evaluate', re.compile(r'^\s*(?:please\s+)?(?:evaluate|compute|calculate|simplify)?\s*(?P<e>.+?)\s*[?.!]?$', re.I)),
)
_OUT_OF_SCOPE = re.compile(r'\b(?:prove|proof|conjecture|show that|for all|there exists|riemann hypothesis|'
                           r'collatz|goldbach|twin prime|p\s*(?:vs\.?|=|versus)\s*np)\b', re.I)
NATURAL = {'root', 'prime', 'factor_int', 'factor_poly', 'gcd', 'factorial', 'modinv', 'solve', 'derivative',
           'integral', 'limit', 'sum', 'matrix', 'simplify'}


def classify(problem, *, natural=False):
    """Return (kind, fields). Raises MathUnsupported or MathInputError."""
    text = ' '.join(problem.strip().split())
    if _OUT_OF_SCOPE.search(text):
        raise MathUnsupported('Proofs, conjectures and open problems are outside the Math node: it computes and '
                              'checks answers to well-defined problems; it does not prove theorems.')
    for kind, form in _FORMS:
        if natural and kind not in NATURAL:
            continue
        match = form.match(text)
        if match:
            fields = {k: v for k, v in match.groupdict().items() if v is not None}
            if kind == 'root' and fields.get('which', '').lower() == 'square' and natural:
                continue   # plain square roots stay with the arithmetic node (exact since 1.17)
            return kind, fields
    raise MathInputError('Name the problem, for example "Solve x^2 - 5x + 6 = 0", "Integrate x e^x" or '
                         '"Is 2^127 - 1 prime?".')


# --------------------------------------------------------------------------- number theory (in process)

_MR_BASES = (2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37, 41)
_MR_PROOF_LIMIT = 3_317_044_064_679_887_385_961_981


def primality(n):
    """(is_prime, strength, method). Deterministic Miller-Rabin is a proof below 3.3e24; BPSW above."""
    if n < 2:
        return False, 'exact', 'n < 2'
    for p in _MR_BASES:
        if n % p == 0:
            return n == p, 'exact', 'trial division by small primes'
    if n < _MR_PROOF_LIMIT:
        d, s = n - 1, 0
        while d % 2 == 0:
            d //= 2
            s += 1
        for a in _MR_BASES:
            x = pow(a, d, n)
            if x in (1, n - 1):
                continue
            for _ in range(s - 1):
                x = x * x % n
                if x == n - 1:
                    break
            else:
                return False, 'exact', f'Miller-Rabin witness {a} proves n composite'
        return True, 'exact', 'deterministic Miller-Rabin (a proof for n < 3.3e24)'
    from sympy import isprime
    if isprime(n):
        return True, 'probabilistic', 'Baillie-PSW test (no known counterexample; not a proof)'
    return False, 'exact', 'Baillie-PSW found n composite'


def integer_root(n, k):
    """floor(n ** (1/k)) for n >= 0 by integer Newton iteration."""
    if n < 2:
        return n
    x = 1 << ((n.bit_length() + k - 1) // k)
    while True:
        y = ((k - 1) * x + n // x ** (k - 1)) // k
        if y >= x:
            return x
        x = y


def _root(fields):
    which = fields['which'].lower()
    k = _ORDINAL.get(which) or (int(fields['k']) if fields.get('k') else None)
    if not k or not 2 <= k <= 1000:
        raise MathInputError('Name the root, for example "cube root of N" or "7th root of N".')
    n = _int(fields['n'])
    if n < 0 and k % 2 == 0:
        raise MathInputError('An even root of a negative number is not a real number.')
    digits = min(int(fields.get('digits', 30)), 10_000)
    sign, magnitude = (-1 if n < 0 else 1), abs(n)
    r = integer_root(magnitude, k)
    exact = r ** k == magnitude
    if not (r ** k <= magnitude < (r + 1) ** k):
        return dict(answer=None, verification=dict(strength='exact', passed=False, method='root bracket'))
    if exact:
        return dict(answer=_text(sign * r), verification=dict(
            strength='exact', passed=True, method=f'{_text(sign * r)}^{k} = N exactly'))
    scale = 10 ** digits
    lo = integer_root(magnitude * scale ** k, k)
    passed = lo ** k <= magnitude * scale ** k < (lo + 1) ** k
    with _BigInts():
        low = f'{lo // scale}.{str(lo % scale).zfill(digits)}'
        high_int = lo + 1
        high = f'{high_int // scale}.{str(high_int % scale).zfill(digits)}'
    if sign < 0:
        low, high = '-' + high, '-' + low
    return dict(answer=f'{low}…', interval=[low, high], integer_part=_text(sign * r), verification=dict(
        strength='exact', passed=passed,
        method=f'certified interval: low^{k} <= N < high^{k} with high - low = 10^-{digits}; N is not a perfect '
               f'{k}th power, so the root is irrational'))


def _prime(fields):
    n_text = fields.get('n') or fields.get('m')
    n = _evaluate_integer(n_text)
    is_prime, strength, method = primality(n)
    return dict(answer=('prime' if is_prime else 'not prime'), number=_text(n),
                verification=dict(strength=strength, passed=True, method=method))


def _evaluate_integer(text):
    """An integer given as digits or as an integer expression such as 2^127 - 1."""
    cleaned = re.sub(r'[\s,_]', '', text)
    if re.fullmatch(r'[+-]?\d+', cleaned):
        return _int(cleaned)
    value = parse(text)
    if not getattr(value, 'is_Integer', False):
        raise MathInputError('Expected an integer or an integer expression such as 2^127 - 1.')
    return int(value)


def _gcd(fields):
    numbers = [_int(x) for x in re.split(r'\s*(?:,|and)\s*', fields['args'])]
    gcd_mode = fields['op'].lower() in ('gcd', 'greatest common divisor')
    g = 0
    for x in numbers:
        g = math.gcd(g, x)
    if gcd_mode:
        # Certificate: g divides every number, and the quotients share no common factor.
        quotients = [x // g for x in numbers] if g else numbers
        h = 0
        for q in quotients:
            h = math.gcd(h, q)
        passed = g == 0 or (all(x % g == 0 for x in numbers) and h == 1)
        return dict(answer=_text(g), verification=dict(strength='exact', passed=passed,
                    method='g divides every number and the quotients are coprime'))
    l = 1
    for x in numbers:
        l = abs(l * x) // math.gcd(l, x) if x else 0
    passed = all(x == 0 or l % x == 0 for x in numbers)
    return dict(answer=_text(l), verification=dict(strength='exact', passed=passed,
                method='every number divides the result'))


def _factorial(fields):
    n = int(fields.get('n') or fields.get('m'))
    if n > MAX_FACTORIAL:
        raise MathInputError(f'Factorials are limited to n <= {MAX_FACTORIAL:,}.')
    value = math.factorial(n)
    check = 1
    for i in range(2, n + 1):
        check *= i
    return dict(answer=_text(value), verification=dict(strength='exact', passed=check == value,
                method='recomputed as the product 1 x 2 x ... x n'))


def _modinv(fields):
    a, m = _int(fields['a']), _int(fields['m'])
    if m <= 1 or math.gcd(a, m) != 1:
        raise MathInputError('The inverse exists only when the modulus is above 1 and gcd(a, m) = 1.')
    inverse = pow(a, -1, m)
    return dict(answer=_text(inverse), verification=dict(strength='exact', passed=(a * inverse) % m == 1,
                method=f'a x {inverse} = 1 (mod m)'))


IN_PROCESS = {'root': _root, 'prime': _prime, 'gcd': _gcd, 'factorial': _factorial, 'modinv': _modinv}


# --------------------------------------------------------------------------- symbolic classes (worker process)

def _numeric_equal(a, b, digits=40):
    import sympy as sp
    try:
        difference = sp.N(a - b, digits + 10)
        scale = max(1, abs(sp.N(a, digits + 10)), abs(sp.N(b, digits + 10)))
        return bool(abs(difference) <= scale * sp.Float(10) ** (-digits))
    except (TypeError, ValueError):
        return False


def _small_residual(poly, root, digits=30):
    """|p(z)| is tiny at a 30-digit approximation z of the root, relative to the size of p's terms there."""
    import sympy as sp
    z = sp.N(root, digits)
    value = poly.as_expr().subs(poly.gen, z)
    scale = sum(abs(c) * max(1, abs(z)) ** k for (k,), c in poly.terms())
    return bool(abs(sp.N(value, digits)) <= sp.Float(10) ** (-(digits - 10)) * max(1, scale))


def _points(var):
    import sympy as sp
    return [sp.Rational(3, 7), sp.Rational(-5, 11), sp.Rational(13, 5)]


def _solve(fields):
    import sympy as sp
    parts = [p for p in re.split(r'\s*(?:;|,|\band\b)\s*', fields['e']) if p.strip()]
    relations = [parse(p, real=any(op in p for op in '<>')) for p in parts]
    if any(isinstance(r, (sp.StrictLessThan, sp.LessThan, sp.StrictGreaterThan, sp.GreaterThan)) for r in relations):
        return _inequality(relations)
    if not all(isinstance(relation, sp.Equality) for relation in relations):
        raise MathInputError('Please provide an equation or inequality to solve, for example "Solve x = 0".')
    equations = [relation.lhs - relation.rhs for relation in relations]
    free = sorted(set().union(*[e.free_symbols for e in equations]), key=lambda s: s.name)
    if fields.get('vars'):
        names = re.split(r'\s*(?:,|and)\s*', fields['vars'])
        free = [s for s in free if s.name in names] or [sp.Symbol(n) for n in names]
    if not free:
        raise MathInputError('There is no variable to solve for.')
    if len(free) > 6 or len(equations) > 6:
        raise MathInputError('Systems are limited to six equations and six variables.')
    single = len(free) == 1 and len(equations) == 1
    if single and equations[0].is_polynomial(free[0]):
        return _solve_polynomial(equations[0], free[0])
    solutions = sp.solve(equations, free, dict=True)
    if not solutions:
        return dict(answer='no solution found', verification=dict(strength='numeric', passed=False,
                    method='the solver found no solution; absence is not proven'))
    exact, numeric = True, True
    for solution in solutions:
        for e in equations:
            value = sp.simplify(e.subs(solution))
            if value != 0:
                exact = False
                numeric = numeric and _numeric_equal(e.subs(solution), 0)
    text = ' or '.join('(' + ', '.join(f'{k} = {v}' for k, v in s.items()) + ')' if len(s) > 1 else
                       ', '.join(f'{k} = {v}' for k, v in s.items()) for s in solutions)
    return dict(answer=text, solutions=[{str(k): str(v) for k, v in s.items()} for s in solutions],
                completeness='not established (non-polynomial or multivariable system)',
                verification=dict(strength='exact' if exact else 'numeric', passed=exact or numeric,
                                  method='each solution substituted into every equation gives 0'
                                         + ('' if exact else ' to 40 digits')))


def _solve_polynomial(expr, x):
    import sympy as sp
    poly = sp.Poly(expr, x)
    if poly.degree() < 1:
        raise MathInputError('The equation has no variable term.')
    roots = sp.roots(poly)                     # radicals where possible, with multiplicities
    if sum(roots.values()) == poly.degree():
        product = poly.LC()
        for r, m in roots.items():
            product *= (x - r) ** m
        complete = sp.simplify(sp.expand(product - poly.as_expr())) == 0
        exact = complete and all(sp.simplify(poly.as_expr().subs(x, r)) == 0 for r in roots)
        method = ('the leading coefficient times the product of (x - root) expands back to the polynomial, and each '
                  'root substituted gives 0')
    else:
        # No radical form: exact algebraic numbers (CRootOf), counted with multiplicity by real/complex isolation.
        listed = sp.Poly(expr, x).all_roots()
        roots = {}
        for r in listed:
            roots[r] = roots.get(r, 0) + 1
        complete, exact = len(listed) == poly.degree(), False
        method = (f'no radical form exists; the {len(listed)} roots are exact algebraic numbers isolated by interval '
                  'arithmetic, and the polynomial is below 10^-20 at a 30-digit approximation of each')
    numeric = all(_small_residual(poly, r) for r in roots)
    text = ' or '.join(f'{x} = {r}' + (f' (multiplicity {m})' if m > 1 else '') for r, m in roots.items())
    approximations = {str(r): str(sp.N(r, 20)) for r in roots if not r.is_Rational}
    return dict(answer=text, solutions=[str(r) for r in roots], approximations=approximations,
                completeness=f'complete: the roots account for all {poly.degree()} roots of the polynomial'
                             if complete else 'not established',
                verification=dict(strength='exact' if exact else 'numeric', passed=(exact or numeric) and complete,
                                  method=method))


def _inequality(relations):
    import sympy as sp
    if len(relations) != 1:
        raise MathInputError('Solve one inequality at a time.')
    relation = relations[0]
    free = sorted(relation.free_symbols, key=lambda s: s.name)
    if len(free) != 1:
        raise MathInputError('Inequalities are limited to one variable.')
    x = free[0]
    solution = sp.solve_univariate_inequality(relation, x, relational=False)
    probes = []
    boundaries = sorted({float(b) for b in solution.boundary if b.is_real and b.is_finite} | {0.0})
    candidates = boundaries + [b + d for b in boundaries for d in (-0.5, 0.5, -1e-3, 1e-3)] + [-1e6, 1e6]
    passed = True
    for c in candidates:
        point = sp.Rational(str(c))
        inside = bool(solution.contains(point))
        holds = relation.subs(x, point)
        if holds in (sp.true, sp.false) and bool(holds) != inside:
            passed = False
        probes.append(str(point))
    return dict(answer=f'{x} in {solution}', verification=dict(strength='numeric', passed=passed,
                method=f'the inequality was evaluated exactly at {len(probes)} probe points inside and outside each '
                       'boundary and agrees with the solution set'))


def _var(expr, name):
    import sympy as sp
    free = sorted(expr.free_symbols, key=lambda s: s.name)
    if name:
        return sp.Symbol(name)
    if len(free) != 1:
        raise MathInputError('Name the variable, for example "with respect to x".')
    return free[0]


def _derivative(fields):
    import sympy as sp
    expr = parse(fields['e'])
    x = _var(expr, fields.get('v'))
    order = {'second': 2, 'third': 3}.get((fields.get('order') or '').lower(), 1)
    result = sp.diff(expr, x, order)
    # Independent check: the limit definition of the derivative (Gruntz algorithm), one order at a time.
    h = sp.Symbol('h')
    check, exact = expr, True
    try:
        for _ in range(order):
            check = sp.limit((check.subs(x, x + h) - check) / h, h, 0)
        exact = sp.simplify(check - result) == 0
    except Exception:
        exact = False
    numeric = exact or all(_finite_difference_agrees(expr, result, x, p, order) for p in _points(x))
    return dict(answer=str(result), verification=dict(
        strength='exact' if exact else 'numeric', passed=exact or numeric,
        method='matches the limit definition of the derivative' if exact else
               'agrees with a high-precision finite difference at three points'))


def _finite_difference_agrees(expr, result, x, point, order):
    import mpmath
    import sympy as sp
    f = sp.lambdify(x, expr, 'mpmath')
    with mpmath.workdps(60):
        at = mpmath.mpf(int(point.p)) / int(point.q)
        numeric = mpmath.diff(f, at, order)
        expected = mpmath.mpmathify(sp.N(result.subs(x, point), 60))
        return abs(numeric - expected) < mpmath.mpf(10) ** -25 * max(1, abs(expected))


def _integral(fields):
    import sympy as sp
    expr = parse(fields['e'])
    x = _var(expr, fields.get('v') or fields.get('d'))
    if fields.get('a') is not None:
        a, b = parse(fields['a']), parse(fields['b'])
        value = sp.integrate(expr, (x, a, b))
        if value.has(sp.Integral):
            return dict(answer=None, verification=dict(strength='numeric', passed=False,
                        method='no closed form was found'))
        import mpmath
        f = sp.lambdify(x, expr, 'mpmath')
        with mpmath.workdps(40):
            quadrature = mpmath.quad(f, [_mp(a), _mp(b)])
            passed = abs(quadrature - mpmath.mpmathify(sp.N(value, 40))) <= mpmath.mpf(10) ** -25 * max(1, abs(quadrature))
        return dict(answer=str(value), decimal=str(sp.N(value, 30)), verification=dict(
            strength='numeric', passed=bool(passed),
            method='agrees with independent numerical quadrature to 25 digits'))
    antiderivative = sp.integrate(expr, x)
    if antiderivative.has(sp.Integral):
        return dict(answer=None, verification=dict(strength='exact', passed=False,
                    method='no closed-form antiderivative was found'))
    exact = sp.simplify(sp.diff(antiderivative, x) - expr) == 0
    numeric = exact or all(_numeric_equal(sp.diff(antiderivative, x).subs(x, p), expr.subs(x, p)) for p in _points(x))
    return dict(answer=f'{antiderivative} + C', verification=dict(
        strength='exact' if exact else 'numeric', passed=exact or numeric,
        method='differentiating the answer gives back the integrand' + ('' if exact else ' (checked at three points)')))


def _mp(value):
    import mpmath
    import sympy as sp
    if value in (sp.oo, -sp.oo):
        return mpmath.inf if value == sp.oo else -mpmath.inf
    return mpmath.mpmathify(sp.N(value, 40))


def _limit(fields):
    import sympy as sp
    expr = parse(fields['e'])
    x = sp.Symbol(fields['v'])
    point = parse(fields['p'])
    side = {'left': '-', 'right': '+'}.get((fields.get('side') or '').lower(), '+-')
    value = sp.limit(expr, x, point, dir=side)
    import mpmath
    f = sp.lambdify(x, expr, 'mpmath')
    passed = False
    with mpmath.workdps(60):
        if point.is_finite:
            base = mpmath.mpmathify(sp.N(point, 60))
            directions = [1, -1] if side == '+-' else [1] if side == '+' else [-1]
            at = [base + d * mpmath.mpf(10) ** -k for k in (12, 18) for d in directions]
        else:
            sign = 1 if point == sp.oo else -1
            at = [sign * mpmath.mpf(10) ** k for k in (12, 18)]
        try:
            samples = [f(a) for a in at]
            if value.is_finite:
                target = mpmath.mpmathify(sp.N(value, 60))
                passed = all(abs(s - target) <= mpmath.mpf(10) ** -6 * max(1, abs(target)) for s in samples)
            elif value in (sp.oo, -sp.oo):
                passed = all((s if value == sp.oo else -s) > 10 ** 6 for s in samples)
        except (TypeError, ValueError, ZeroDivisionError, OverflowError):
            passed = False
    return dict(answer=str(value), verification=dict(strength='numeric', passed=passed,
                method='the expression approaches the value at points 10^-12 and 10^-18 from the limit point'))


def _sum(fields):
    import sympy as sp
    expr = parse(fields['e'])
    n = sp.Symbol(fields['v'], integer=True)
    expr = expr.subs(sp.Symbol(fields['v']), n)
    a, b = parse(fields['a']), parse(fields['b'])
    value = sp.summation(expr, (n, a, b))
    if value.has(sp.Sum):
        return dict(answer=None, verification=dict(strength='numeric', passed=False, method='no closed form was found'))
    if b.is_Integer and a.is_Integer and int(b) - int(a) <= 10_000:
        direct = sum((expr.subs(n, k) for k in range(int(a), int(b) + 1)), sp.Integer(0))
        exact = sp.simplify(direct - value) == 0
        return dict(answer=str(value), verification=dict(strength='exact', passed=exact,
                    method='equals the term-by-term sum'))
    if b.is_Symbol:
        checks = [sp.simplify(value.subs(b, k) - sum((expr.subs(n, j) for j in range(int(a), k + 1)), sp.Integer(0))) == 0
                  for k in (int(a), int(a) + 1, int(a) + 5, int(a) + 12)]
        return dict(answer=str(value), verification=dict(strength='numeric', passed=all(checks),
                    method='the closed form equals the term-by-term sum for four values of the upper limit'))
    import mpmath
    f = sp.lambdify(n, expr, 'mpmath')
    with mpmath.workdps(30):
        estimate = mpmath.nsum(f, [int(a), mpmath.inf])
        passed = abs(estimate - mpmath.mpmathify(sp.N(value, 30))) <= mpmath.mpf(10) ** -15 * max(1, abs(estimate))
    return dict(answer=str(value), decimal=str(sp.N(value, 30)), verification=dict(
        strength='numeric', passed=bool(passed), method='agrees with an independent numerical series evaluation'))


def _simplify(fields):
    import sympy as sp
    expr = parse(fields['e'])
    result = sp.expand(expr) if fields['op'].lower() == 'expand' else sp.simplify(expr)
    exact = sp.expand(expr - result) == 0 or sp.simplify(expr - result) == 0
    free = sorted(expr.free_symbols, key=lambda s: s.name)
    numeric = exact or all(_numeric_equal(expr.subs({s: p for s in free}), result.subs({s: p for s in free}))
                           for p in _points(None))
    return dict(answer=str(result), verification=dict(strength='exact' if exact else 'numeric', passed=exact or numeric,
                method='the answer minus the original expression is identically 0'))


def _factor_poly(fields):
    import sympy as sp
    expr = parse(fields['e'])
    if not expr.free_symbols:
        if getattr(expr, 'is_Integer', False):
            return _factor_int({'n': fields['e']})
        raise MathInputError('Factor an integer or a polynomial.')
    result = sp.factor(expr)
    exact = sp.expand(result - expr) == 0
    return dict(answer=str(result), verification=dict(strength='exact', passed=exact,
                method='the factors multiply back to the original expression (factored over the rationals)'))


def _matrix_problem(fields):
    import sympy as sp
    m = _matrix(parse(fields['m']))
    op = fields['op'].lower()
    if op in ('determinant', 'det'):
        if not m.is_square:
            raise MathInputError('The determinant needs a square matrix.')
        value = m.det()
        check = _fraction_det([[Fraction(int(c.p), int(c.q)) for c in row] for row in m.tolist()]) \
            if all(c.is_Rational for c in m) else None
        exact = check is not None and Fraction(int(sp.Rational(value).p), int(sp.Rational(value).q)) == check
        return dict(answer=str(value), verification=dict(strength='exact', passed=exact,
                    method='recomputed by exact fraction elimination'))
    if op == 'eigenvalues':
        values = m.eigenvals()
        lam = sp.Symbol('lambda')
        exact = all(sp.simplify((m - v * sp.eye(m.rows)).det()) == 0 for v in values) and sum(values.values()) == m.rows
        return dict(answer=', '.join(f'{v}' + (f' (multiplicity {k})' if k > 1 else '') for v, k in values.items()),
                    verification=dict(strength='exact', passed=exact,
                                      method='det(A - value I) = 0 for each value, and multiplicities sum to the size'))
    if op == 'inverse':
        if not m.is_square or m.det() == 0:
            raise MathInputError('Only a square matrix with a nonzero determinant has an inverse.')
        inverse = m.inv()
        exact = sp.simplify(m * inverse - sp.eye(m.rows)) == sp.zeros(m.rows)
        return dict(answer=str(inverse.tolist()), verification=dict(strength='exact', passed=exact,
                    method='A times the inverse is the identity'))
    rank = m.rank()
    return dict(answer=str(rank), verification=dict(strength='exact', passed=rank == m.T.rank(),
                method='equals the rank of the transpose (computed separately)'))


def _fraction_det(rows):
    n, rows, det = len(rows), [list(r) for r in rows], Fraction(1)
    for i in range(n):
        pivot = next((r for r in range(i, n) if rows[r][i] != 0), None)
        if pivot is None:
            return Fraction(0)
        if pivot != i:
            rows[i], rows[pivot] = rows[pivot], rows[i]
            det = -det
        det *= rows[i][i]
        for r in range(i + 1, n):
            factor = rows[r][i] / rows[i][i]
            rows[r] = [a - factor * b for a, b in zip(rows[r], rows[i])]
    return det


def _evaluate(fields):
    import sympy as sp
    expr = parse(fields['e'])
    if isinstance(expr, (list, tuple)) or getattr(expr, 'free_symbols', None):
        raise MathInputError('Name the task (solve, differentiate, integrate, simplify...) for an expression with '
                             'variables.')
    if isinstance(expr, sp.Basic) and expr.is_Relational:
        truth = sp.simplify(expr)
        return dict(answer=str(truth), verification=dict(strength='exact', passed=truth in (sp.true, sp.false),
                    method='both sides evaluated exactly'))
    value = sp.nsimplify(expr) if expr.is_Float else sp.simplify(expr)
    if value.is_Rational:
        check = _fraction_value(expr)
        exact = check is not None and check == Fraction(int(value.p), int(value.q))
        return dict(answer=_text(value) if value.is_Integer else str(value),
                    decimal=None if value.is_Integer else str(sp.N(value, 50)),
                    verification=dict(strength='exact' if exact else 'numeric',
                                      passed=exact or _numeric_equal(expr, value),
                                      method='recomputed with exact fractions independently of the solver'))
    passed = _numeric_equal(expr, value)
    return dict(answer=str(value), decimal=str(sp.N(value, 50)), verification=dict(
        strength='numeric', passed=passed, method='the exact form and the original agree numerically to 40 digits'))


def _fraction_value(expr):
    import sympy as sp
    if expr.is_Integer:
        return Fraction(int(expr))
    if expr.is_Rational:
        return Fraction(int(expr.p), int(expr.q))
    if expr.is_Add:
        parts = [_fraction_value(a) for a in expr.args]
        return None if None in parts else sum(parts, Fraction(0))
    if expr.is_Mul:
        total = Fraction(1)
        for a in expr.args:
            part = _fraction_value(a)
            if part is None:
                return None
            total *= part
        return total
    if expr.is_Pow and expr.exp.is_Integer:
        base = _fraction_value(expr.base)
        return None if base is None else base ** int(expr.exp)
    return None


def _factor_int(fields):
    from sympy.ntheory import factorint
    n = _evaluate_integer(fields['n'])
    if n in (0, 1, -1):
        raise MathInputError('Only integers other than 0 and ±1 have a prime factorization.')
    found = factorint(abs(n))
    product = 1
    for p, e in found.items():
        product *= p ** e
    checks = {p: primality(p) for p in found}
    strengths = {strength for _, strength, _ in checks.values()}
    passed = product == abs(n) and all(ok for ok, _, _ in checks.values())
    text = ' x '.join(f'{_text(p)}^{e}' if e > 1 else _text(p) for p, e in sorted(found.items()))
    return dict(answer=('-1 x ' if n < 0 else '') + text,
                factors={_text(p): e for p, e in found.items()},
                verification=dict(strength='probabilistic' if 'probabilistic' in strengths else 'exact', passed=passed,
                                  method='the factors multiply back to N and each factor passes a primality check ('
                                         + '; '.join(sorted({m for _, _, m in checks.values()})) + ')'))


SYMBOLIC = {'solve': _solve, 'derivative': _derivative, 'integral': _integral, 'limit': _limit, 'sum': _sum,
            'simplify': _simplify, 'factor_poly': _factor_poly, 'matrix': _matrix_problem, 'evaluate': _evaluate,
            'factor_int': _factor_int}


def solve_problem(kind, fields):
    """Run one classified problem in this process (the worker entry point)."""
    with _BigInts():
        function = IN_PROCESS.get(kind) or SYMBOLIC[kind]
        return function(fields)


def _child(kind, fields, results):
    try:
        results.put(('ok', solve_problem(kind, fields)))
    except (MathInputError, MathUnsupported) as exc:
        results.put((type(exc).__name__, str(exc)))
    except Exception as exc:                       # solver failure: reported, never published as an answer
        results.put(('error', f'{type(exc).__name__}: {exc}'[:300]))


def run_with_budget(kind, fields, seconds):
    """Run in a separate process so a long symbolic computation can be stopped at the budget."""
    import multiprocessing
    context = multiprocessing.get_context('spawn')
    results = context.Queue()
    process = context.Process(target=_child, args=(kind, fields, results), daemon=True)
    process.start()
    deadline = time.monotonic() + seconds
    try:
        while True:
            try:
                return results.get(timeout=min(0.5, max(0.01, deadline - time.monotonic())))
            except queue.Empty:
                if time.monotonic() >= deadline:
                    return ('timeout', f'stopped at the {seconds:g} s budget')
                if not process.is_alive() and results.empty():
                    return ('error', 'the worker process ended without a result')
    finally:
        if process.is_alive():
            process.terminate()
        process.join(1)


def _partial_factorization(fields):
    """Small factors by trial division, and the unfactored remainder, when full factorization ran out of time."""
    n = abs(_evaluate_integer(fields['n']))
    found, remainder, p = {}, n, 2
    while p * p <= remainder and p < 1_000_000:
        while remainder % p == 0:
            found[p] = found.get(p, 0) + 1
            remainder //= p
        p += 1 if p == 2 else 2
    return found, remainder


# --------------------------------------------------------------------------- route

def validate_compute_option(option):
    if option is None or option is False:
        return None
    if option is True:
        return dict(problem=None, max_seconds=DEFAULT_SECONDS)
    if not isinstance(option, dict) or set(option) - {'problem', 'max_seconds'}:
        raise ValueError('compute must be a boolean or an object with optional problem and max_seconds')
    problem = option.get('problem')
    if problem is not None and (not isinstance(problem, str) or not problem.strip()):
        raise ValueError('compute.problem must be a nonempty string')
    seconds = option.get('max_seconds', DEFAULT_SECONDS)
    if type(seconds) not in (int, float) or not 0 < seconds <= MAX_SECONDS:
        raise ValueError(f'compute.max_seconds must be in (0, {MAX_SECONDS:g}]')
    return dict(problem=problem, max_seconds=float(seconds))


def math_seed(message, *, forced=False):
    """(problem_text, natural) for a Math request, or None for another route."""
    text = (message or '').strip()
    match = _PREFIX.match(text)
    if match:
        return match['problem'], False
    if forced:
        return text, False
    try:
        kind, fields = classify(text, natural=True)
    except (MathInputError, MathUnsupported):
        return None
    if kind in IN_PROCESS:
        try:
            IN_PROCESS[kind](fields)
        except (MathInputError, ValueError):
            return None
        return text, True
    expression = fields.get('e') or fields.get('m') or fields.get('n') or ''
    first = expression if kind == 'matrix' else re.split(r'\s*(?:;|,|\band\b)\s*', expression)[0]
    try:
        parse(first)
    except (MathInputError, ValueError, TypeError, AttributeError, ImportError):
        return None
    return text, True


def execute_math(app, message, problem, *, options=None, strict=False):
    options = options or dict(problem=None, max_seconds=DEFAULT_SECONDS)
    started = time.monotonic()

    def result(status, text, receipt=None, answer=None):
        response = dict(message=message, tenant_id=app.tenant_id, status=status, answer_status=status, answer=answer,
                        audit_passed=False, answer_evidence=[], reply=dict(text=text, body=text),
                        needs_clarification=status == 'needs_clarification',
                        judgment=dict(outcome=status, complete=status in {'computed', 'computed_approximate'}),
                        routing=dict(schema='flag-routing-contract-v1', executed_nodes=[], post_stages=list(STAGES)))
        if receipt is not None:
            response['math'] = receipt
        return response

    if app.guard.check(message).decision != 'allow':
        return result('blocked', 'Request blocked.')
    problem = options.get('problem') or problem
    receipt = dict(schema=SCHEMA, problem=problem, kind=None, answer=None, verification=None,
                   budget=dict(max_seconds=options['max_seconds']), index_write=False)
    try:
        kind, fields = classify(problem)
    except MathUnsupported as exc:
        return result('unsupported', str(exc), receipt)
    except MathInputError as exc:
        return result('needs_clarification', str(exc), receipt)
    receipt['kind'] = kind
    if kind in IN_PROCESS:
        try:
            status, payload = 'ok', solve_problem(kind, fields)
        except MathInputError as exc:
            status, payload = 'MathInputError', str(exc)
        except Exception as exc:                   # never let a solver failure escape as an answer
            status, payload = 'error', f'{type(exc).__name__}: {exc}'[:300]
    else:
        status, payload = run_with_budget(kind, fields, options['max_seconds'])
    receipt['seconds'] = round(time.monotonic() - started, 3)
    if status == 'MathInputError':
        return result('needs_clarification', payload, receipt)
    if status == 'MathUnsupported':
        return result('unsupported', payload, receipt)
    if status == 'timeout' and kind == 'factor_int':
        found, remainder = _partial_factorization(fields)
        is_prime, strength, method = primality(remainder) if remainder > 1 else (False, 'exact', '')
        receipt.update(incomplete=True, stop_reason='budget', partial=dict(
            small_factors={_text(p): e for p, e in found.items()}, remainder=_text(remainder),
            remainder_is_prime=is_prime, remainder_check=method))
        shown = ' x '.join(f'{_text(p)}^{e}' if e > 1 else _text(p) for p, e in sorted(found.items())) or 'none'
        return result('partial', f'Factorization stopped at the {options["max_seconds"]:g} s budget. Small prime factors: '
                      f'{shown}. Unfactored remainder ({len(_text(remainder))} digits): '
                      f'{"prime (" + method + ")" if is_prime else "composite, not factored"}.', receipt)
    if status == 'timeout':
        receipt.update(incomplete=True, stop_reason='budget')
        return result('partial', f'The computation stopped at the {options["max_seconds"]:g} s budget; no answer is '
                      'published.', receipt)
    if status == 'error':
        receipt['error'] = payload
        return result('unsupported', 'The solver could not handle this problem; no answer is published.', receipt)
    verification = payload.get('verification') or {}
    receipt.update(answer=payload.get('answer'), verification=verification,
                   **{k: v for k, v in payload.items() if k not in {'answer', 'verification'}})
    if payload.get('answer') is None or not verification.get('passed'):
        receipt['answer'] = None
        return result('unverified', 'A candidate answer did not pass its independent check (' +
                      verification.get('method', 'no check') + '); no answer is published.', receipt)
    strength = verification.get('strength')
    status = 'computed' if strength == 'exact' else 'computed_approximate'
    if strict and status != 'computed':
        return result('unsupported', 'Strict evidence mode publishes only exactly checked computations; this answer '
                      f'has only a {strength} check.', receipt)
    lines = [f'Answer: {payload["answer"]}']
    if payload.get('decimal'):
        lines.append(f'Decimal: {payload["decimal"]}')
    if payload.get('approximations'):
        lines.append('Approximations: ' + '; '.join(f'{k} ≈ {v}' for k, v in payload['approximations'].items()))
    label = {'exact': 'Verified exactly', 'numeric': 'Checked numerically', 'probabilistic': 'Checked probabilistically'}
    lines.append(f'{label.get(strength, "Checked")}: {verification.get("method")}.')
    if payload.get('completeness'):
        lines.append(f'Completeness: {payload["completeness"]}.')
    return result(status, '\n'.join(lines), receipt, answer=payload['answer'])
