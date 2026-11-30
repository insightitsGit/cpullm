"""Evaluate the arithmetic a prompt actually writes.

The result is a calculation. It is not a stored proposition, and it is not
spoken as one. An expression the parser does not recognize is reported as
missing. It is not guessed.
"""

from __future__ import annotations

import ast
import math
import re
import sys
from contextlib import contextmanager
from decimal import Decimal, DivisionByZero, InvalidOperation, localcontext
from fractions import Fraction

MAX_RESULT_DIGITS = 100_000     # exact integer results up to this many digits
_SHOWN_DIGITS = 50             # significant digits shown for a non-terminating quotient
_EQUATION = re.compile(r"=|\bsolve\b|\d\s*[a-z]\b|\b[a-z]\s*(?:\^|\*\*)\s*\d|\b[a-z]\s*[+\-*/]\s*\d", re.IGNORECASE)


@contextmanager
def big_int_text():
    """Allow str()/int() on exact integers beyond Python's default 4,300-digit guard, up to our own cap."""
    get = getattr(sys, "get_int_max_str_digits", None)
    if get is None:
        yield
        return
    previous = get()
    sys.set_int_max_str_digits(max(previous, MAX_RESULT_DIGITS + 10) if previous else 0)
    try:
        yield
    finally:
        sys.set_int_max_str_digits(previous)
_LIST = re.compile(
    r"\b(sum|product|average|mean)\s+of\s+"
    r"((?:\d+(?:\.\d+)?)(?:\s*(?:,\s*(?:and\s+)?|and\s+)\d+(?:\.\d+)?)+)",
    re.IGNORECASE,
)
_PERCENT = re.compile(
    r"(\d+(?:\.\d+)?)\s*(?:%|percent)\s+of\s+(\d+(?:\.\d+)?)",
    re.IGNORECASE,
)
_SQRT = re.compile(
    r"(?:square\s+root\s+of|sqrt)\s*\(?\s*(\d+(?:\.\d+)?)\s*\)?",
    re.IGNORECASE,
)
_NUMBER = re.compile(r"\d+(?:\.\d+)?")


def solve_math(message: str) -> dict[str, str | bool]:
    """The first arithmetic reading of ``message``.

    ``ok`` is false when the prompt names an operation that cannot be
    completed, including division by zero. The value is a decimal string.
    """
    from cpu_llm.numeric_comparison import compare_prompt
    comparison = compare_prompt(message or '')
    if comparison is not None:
        return comparison
    if _EQUATION.search(re.sub(r"\b(?:what|is|the|of|and|to|by|a|an)\b", " ", message or "", flags=re.I)):
        return {
            "ok": False,
            "expression": "",
            "value": "",
            "text": "This is an equation or uses variables; arithmetic does not solve it (use \"Math: ...\").",
        }
    text = _normalize(message or "")
    with big_int_text():
        return _solve(text)


def _solve(text: str) -> dict[str, str | bool]:
    special = _special(text)
    if special is not None:
        return special
    expression = _expression(text)
    if expression is None:
        return {
            "ok": False,
            "expression": "",
            "value": "",
            "text": "No arithmetic expression was found.",
        }
    try:
        value = _evaluate(expression)
    except (ValueError, DivisionByZero, InvalidOperation, OverflowError, ZeroDivisionError):
        return {
            "ok": False,
            "expression": expression,
            "value": "",
            "text": f"Cannot evaluate {expression}.",
        }
    shown = _format(value)
    exact = is_exact(value)
    return {
        "ok": True,
        "expression": expression,
        "value": shown,
        "text": f"{expression} = {shown}." if exact else
                f"{expression} ≈ {shown} (rounded to {_SHOWN_DIGITS} significant digits).",
    }


def _normalize(message: str) -> str:
    text = message.replace("×", "*").replace("÷", "/").replace("−", "-").replace("^", "**")
    text = re.sub(r"(?<=\d),(?=\d{3}\b)", "", text)
    text = re.sub(r"\b(?:to\s+the\s+power\s+of|raised\s+to(?:\s+the\s+power\s+of)?)\b", "**", text, flags=re.IGNORECASE)
    text = re.sub(r"(?<=\d)\s+squared\b", " ** 2", text, flags=re.IGNORECASE)
    text = re.sub(r"(?<=\d)\s+cubed\b", " ** 3", text, flags=re.IGNORECASE)
    text = re.sub(r"\bmultiplied by\b", "*", text, flags=re.IGNORECASE)
    text = re.sub(r"\bdivided by\b", "/", text, flags=re.IGNORECASE)
    text = re.sub(r"\bplus\b", "+", text, flags=re.IGNORECASE)
    text = re.sub(r"\bminus\b", "-", text, flags=re.IGNORECASE)
    text = re.sub(r"\btimes\b", "*", text, flags=re.IGNORECASE)
    text = re.sub(r"(?<=\d)\s+over\s+(?=\d)", " / ", text, flags=re.IGNORECASE)
    return text


def _special(text: str) -> dict[str, str | bool] | None:
    percent = _PERCENT.search(text)
    if percent:
        rate = Fraction(Decimal(percent.group(1))) / 100
        whole = Fraction(Decimal(percent.group(2)))
        value = rate * whole
        expression = f"{percent.group(1)}% of {percent.group(2)}"
        shown = _format(value)
        return {"ok": True, "expression": expression, "value": shown, "text": f"{expression} = {shown}."}
    root = _SQRT.search(text)
    if root:
        number = Decimal(root.group(1))
        if number < 0:
            return {
                "ok": False,
                "expression": f"sqrt({root.group(1)})",
                "value": "",
                "text": "Cannot take the square root of a negative number.",
            }
        expression = f"sqrt({root.group(1)})"
        exact = _exact_sqrt(root.group(1))
        if exact is not None:
            return {"ok": True, "expression": expression, "value": exact, "text": f"{expression} = {exact}."}
        with localcontext() as ctx:
            ctx.prec = _SHOWN_DIGITS
            shown = _format(number.sqrt())
        return {"ok": True, "expression": expression, "value": shown,
                "text": f"{expression} ≈ {shown} (rounded to {_SHOWN_DIGITS} significant digits)."}
    listed = _LIST.search(text)
    if listed:
        kind = listed.group(1).casefold()
        numbers = [Fraction(Decimal(item)) for item in _NUMBER.findall(listed.group(2))]
        if kind == "product":
            value = Fraction(1)
            for item in numbers:
                value *= item
        elif kind in {"average", "mean"}:
            value = sum(numbers, Fraction(0)) / len(numbers)
        else:
            value = sum(numbers, Fraction(0))
        expression = f"{kind} of {', '.join(_format(item) for item in numbers)}"
        shown = _format(value)
        return {"ok": True, "expression": expression, "value": shown,
                "text": f"{expression} = {shown}." if is_exact(value) else
                        f"{expression} ≈ {shown} (rounded to {_SHOWN_DIGITS} significant digits)."}
    return None


def _expression(text: str) -> str | None:
    pieces = list(re.finditer(r"\d+(?:\.\d+)?|\*\*|[()+*/%-]", text))
    groups: list[list[re.Match[str]]] = []
    current: list[re.Match[str]] = []
    for piece in pieces:
        if current and text[current[-1].end() : piece.start()].strip():
            groups.append(current)
            current = []
        current.append(piece)
    if current:
        groups.append(current)
    best: str | None = None
    for group in groups:
        tokens = [item.group(0) for item in group]
        for start in range(len(tokens)):
            for end in range(start + 1, len(tokens) + 1):
                candidate = "".join(tokens[start:end])
                if not re.search(r"\d", candidate) or not re.search(r"[+\-*/%]", candidate):
                    continue
                try:
                    ast.parse(candidate, mode="eval")
                except SyntaxError:
                    continue
                if best is None or len(candidate) > len(best):
                    best = candidate
    return best


def _exact_sqrt(literal: str) -> str | None:
    """The exact square root when the literal is a perfect square of an integer or of a terminating decimal."""
    value = Fraction(Decimal(literal))
    if value < 0:
        return None
    top, bottom = math.isqrt(value.numerator), math.isqrt(value.denominator)
    if top * top != value.numerator or bottom * bottom != value.denominator:
        return None
    return _format(Fraction(top, bottom))


def _evaluate(expression: str) -> Fraction:
    tree = ast.parse(expression, mode="eval")
    return _walk(tree.body)


def _walk(node: ast.AST) -> Fraction:
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
        return Fraction(Decimal(str(node.value)) if isinstance(node.value, float) else node.value)
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
        value = _walk(node.operand)
        return value if isinstance(node.op, ast.UAdd) else -value
    if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Add, ast.Sub, ast.Mult, ast.Div, ast.FloorDiv, ast.Mod, ast.Pow)):
        left = _walk(node.left)
        right = _walk(node.right)
        if isinstance(node.op, ast.Add):
            return left + right
        if isinstance(node.op, ast.Sub):
            return left - right
        if isinstance(node.op, ast.Mult):
            return left * right
        if isinstance(node.op, ast.Div):
            if right == 0:
                raise DivisionByZero
            return left / right
        if isinstance(node.op, ast.FloorDiv):
            if right == 0:
                raise DivisionByZero
            return Fraction(left // right)
        if isinstance(node.op, ast.Mod):
            if right == 0:
                raise DivisionByZero
            return left % right
        return _power(left, right)
    raise ValueError("unsupported expression")


def _power(left: Fraction, right: Fraction) -> Fraction:
    if right.denominator != 1:
        raise ValueError("fractional powers are limited to square root")
    exponent = int(right)
    if left == 0 and exponent < 0:
        raise DivisionByZero
    size = max(abs(left.numerator), abs(left.denominator), 2)
    if abs(exponent) * math.log10(size) > MAX_RESULT_DIGITS:
        raise ValueError("result is too large")
    return left ** exponent


def _format(value) -> str:
    """Exact text for integers and terminating decimals; 50 significant digits otherwise (marked by the caller)."""
    value = Fraction(value) if not isinstance(value, Fraction) else value
    if value == 0:
        return "0"
    if value.denominator == 1:
        return str(value.numerator)
    denominator = value.denominator
    for prime in (2, 5):
        while denominator % prime == 0:
            denominator //= prime
    if denominator == 1:
        with localcontext() as ctx:
            ctx.prec = len(str(abs(value.numerator))) + len(str(value.denominator)) + 5
            text = format(Decimal(value.numerator) / Decimal(value.denominator), "f")
    else:
        with localcontext() as ctx:
            ctx.prec = _SHOWN_DIGITS
            text = format(Decimal(value.numerator) / Decimal(value.denominator), "f")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return text or "0"


def is_exact(value: Fraction) -> bool:
    denominator = value.denominator
    for prime in (2, 5):
        while denominator % prime == 0:
            denominator //= prime
    return denominator == 1
