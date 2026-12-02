"""Financial Intelligence Assistant: read-only, exact and traceable (Design 07).

Input is a structured record set (JSON inside the message, or ``typed_input``):

    {"currency": "USD", "rounding": "ROUND_HALF_EVEN",
     "period": {"start": "2026-01-01", "end": "2026-01-31"},
     "opening_balance": "1000.00", "closing_balance": "1225.50",
     "transactions": [{"id": "t1", "date": "2026-01-03", "amount": "250.00", "category": "sales"}, ...],
     "bank_statement": [{"id": "b1", "date": "2026-01-03", "amount": "250.00"}, ...],
     "journal_entries": [{"id": "j1", "lines": [{"account": "cash", "debit": "250.00"},
                                                {"account": "revenue", "credit": "250.00"}]}],
     "exchange_rates": [{"from": "EUR", "to": "USD", "rate": "1.0850", "source": "ECB", "as_of": "2026-01-31"}],
     "rules": [{"kind": "max_transaction", "amount": "10000.00"}, {"kind": "required_fields",
                "fields": ["id", "date", "amount"]}],
     "action": {"kind": "post_adjustment", "amount": "-24.50", "account": "suspense"}}

Arithmetic is integer minor units of an explicit currency (``Decimal`` only for
parsing and conversion with an explicit rounding policy). Binary floats are
refused; currencies are never mixed without an explicit, sourced rate. Every
number in the reply is rendered from a traced computation. Missing or conflicting
records produce abstention or review, never a guess. Requested actions (payments,
postings, filings) create a payload-bound approval request; nothing is executed:
no write adapter exists in this release.
"""

from __future__ import annotations

import datetime as dt
import json
import re
from collections import defaultdict
from decimal import ROUND_DOWN, ROUND_HALF_EVEN, ROUND_HALF_UP, Decimal, InvalidOperation
from typing import Any, Mapping

from cpu_llm.compound.schemas import digest

FINANCE_SCHEMA = "finance-assistant-v1"
MINOR_UNITS = {"USD": 2, "EUR": 2, "GBP": 2, "CHF": 2, "CAD": 2, "AUD": 2, "INR": 2, "CNY": 2, "JPY": 0, "KRW": 0,
               "KWD": 3, "BHD": 3, "OMR": 3, "TND": 3}
ROUNDING = {"ROUND_HALF_UP": ROUND_HALF_UP, "ROUND_HALF_EVEN": ROUND_HALF_EVEN, "ROUND_DOWN": ROUND_DOWN}
ACTIONS = frozenset({"post_adjustment", "payment", "transfer", "filing", "ledger_change", "trade"})
_CURRENCY = re.compile(r"^[A-Z]{3}$")


class FinanceRecordError(ValueError):
    """The record set cannot be used as given (the reply abstains and says why)."""


class Money:
    """Integer minor units of one currency. Never constructed from a float."""

    __slots__ = ("units", "currency", "exponent")

    def __init__(self, units: int, currency: str, exponent: int) -> None:
        if type(units) is not int:
            raise TypeError("Money holds integer minor units")
        self.units, self.currency, self.exponent = units, currency, exponent

    @staticmethod
    def parse(raw: Any, currency: str, exponent: int, *, field: str) -> "Money":
        if isinstance(raw, bool) or raw is None:
            raise FinanceRecordError(f"{field}: missing amount")
        if isinstance(raw, float):
            raise FinanceRecordError(f"{field}: binary floats are refused; send a decimal string")
        if isinstance(raw, int):
            value = Decimal(raw)
        elif isinstance(raw, str):
            text = raw.strip().replace(",", "").replace(" ", "")
            if text.startswith("(") and text.endswith(")"):
                text = "-" + text[1:-1]
            try:
                value = Decimal(text)
            except InvalidOperation:
                raise FinanceRecordError(f"{field}: {raw!r} is not a decimal amount") from None
        else:
            raise FinanceRecordError(f"{field}: unsupported amount type {type(raw).__name__}")
        if not value.is_finite():
            raise FinanceRecordError(f"{field}: amount must be finite")
        shifted = value.scaleb(exponent)
        if shifted != shifted.to_integral_value():
            raise FinanceRecordError(f"{field}: {raw!r} has more precision than {currency} minor units allow")
        return Money(int(shifted), currency, exponent)

    def __add__(self, other: "Money") -> "Money":
        self._same(other)
        return Money(self.units + other.units, self.currency, self.exponent)

    def __sub__(self, other: "Money") -> "Money":
        self._same(other)
        return Money(self.units - other.units, self.currency, self.exponent)

    def __neg__(self) -> "Money":
        return Money(-self.units, self.currency, self.exponent)

    def _same(self, other: "Money") -> None:
        if not isinstance(other, Money) or other.currency != self.currency:
            raise FinanceRecordError("currencies are never mixed without an explicit conversion")

    def __eq__(self, other: Any) -> bool:
        return isinstance(other, Money) and (self.units, self.currency) == (other.units, other.currency)

    def __hash__(self) -> int:
        return hash((self.units, self.currency))

    def text(self) -> str:
        value = Decimal(self.units).scaleb(-self.exponent)
        return f"{self.currency} {value:,.{self.exponent}f}"

    def plain(self) -> str:
        return f"{Decimal(self.units).scaleb(-self.exponent):.{self.exponent}f}"


def zero(currency: str, exponent: int) -> Money:
    return Money(0, currency, exponent)


def extract_records(message: str) -> dict[str, Any] | None:
    """The first balanced JSON object in the message (fenced or inline), parsed without floats."""
    start = message.find("{")
    while start != -1:
        depth, in_string, escape = 0, False, False
        for index in range(start, len(message)):
            char = message[index]
            if in_string:
                if escape:
                    escape = False
                elif char == "\\":
                    escape = True
                elif char == '"':
                    in_string = False
                continue
            if char == '"':
                in_string = True
            elif char == "{":
                depth += 1
            elif char == "}":
                depth -= 1
                if depth == 0:
                    try:
                        # parse_float keeps fractional JSON numbers exact, then Money refuses non-strings anyway
                        data = json.loads(message[start:index + 1], parse_float=lambda s: ("__float__", s))
                    except json.JSONDecodeError:
                        break
                    return data if isinstance(data, dict) else None
        start = message.find("{", start + 1)
    return None


def _unfloat(value: Any, field: str) -> Any:
    if isinstance(value, tuple) and value and value[0] == "__float__":
        raise FinanceRecordError(f"{field}: JSON fractional numbers are binary floats; send the amount as a string")
    return value


def _date(raw: Any, field: str) -> dt.date:
    try:
        return dt.date.fromisoformat(str(raw))
    except ValueError:
        raise FinanceRecordError(f"{field}: dates must be ISO YYYY-MM-DD") from None


class Trace:
    """Numerical provenance: every reported number names its operation and inputs."""

    def __init__(self) -> None:
        self.steps: list[dict[str, Any]] = []

    def add(self, name: str, operation: str, inputs: list[str], result: Money | str, **extra: Any) -> str:
        step_id = f"s{len(self.steps) + 1}"
        self.steps.append(dict(step_id=step_id, name=name, operation=operation, inputs=inputs,
                               result=result.plain() if isinstance(result, Money) else result,
                               currency=result.currency if isinstance(result, Money) else None, **extra))
        return step_id


class FinanceAnalysis:
    def __init__(self, records: Mapping[str, Any]) -> None:
        if not isinstance(records, Mapping):
            raise FinanceRecordError("records must be an object")
        self.records = records
        currency = str(records.get("currency") or "").upper()
        if not _CURRENCY.match(currency):
            raise FinanceRecordError("currency: name an ISO 4217 currency code, such as USD")
        self.currency = currency
        scale = records.get("minor_units")
        if scale is None:
            if currency not in MINOR_UNITS:
                raise FinanceRecordError(f"minor_units: {currency} is not in the built-in table; state its minor units")
            scale = MINOR_UNITS[currency]
        if type(scale) is not int or not 0 <= scale <= 4:
            raise FinanceRecordError("minor_units must be an integer from 0 to 4")
        self.exponent = scale
        rounding = str(records.get("rounding") or "ROUND_HALF_EVEN")
        if rounding not in ROUNDING:
            raise FinanceRecordError("rounding must be one of " + ", ".join(sorted(ROUNDING)))
        self.rounding = rounding
        self.trace = Trace()
        self.findings: list[dict[str, Any]] = []
        self.missing: list[str] = []
        self.results: dict[str, Any] = {}
        self.rates = self._rates(records.get("exchange_rates") or [])

    # -- inputs -------------------------------------------------------------------------------------
    def _rates(self, items: Any) -> dict[str, dict[str, Any]]:
        if not isinstance(items, list):
            raise FinanceRecordError("exchange_rates must be a list")
        rates = {}
        for i, item in enumerate(items):
            if not isinstance(item, Mapping):
                raise FinanceRecordError(f"exchange_rates[{i}] must be an object")
            source, to = str(item.get("from") or "").upper(), str(item.get("to") or "").upper()
            rate = _unfloat(item.get("rate"), f"exchange_rates[{i}].rate")
            if to != self.currency or not _CURRENCY.match(source):
                raise FinanceRecordError(f"exchange_rates[{i}]: rates must convert into {self.currency}")
            if not item.get("source") or not item.get("as_of"):
                raise FinanceRecordError(f"exchange_rates[{i}]: a rate needs its source and as_of time")
            try:
                value = Decimal(str(rate))
            except InvalidOperation:
                raise FinanceRecordError(f"exchange_rates[{i}].rate is not a decimal") from None
            if not value.is_finite() or value <= 0:
                raise FinanceRecordError(f"exchange_rates[{i}].rate must be positive")
            if source in rates and rates[source]["rate"] != value:
                raise FinanceRecordError(f"conflicting exchange rates for {source}")
            rates[source] = dict(rate=value, source=str(item["source"]), as_of=str(item["as_of"]))
        return rates

    def money(self, raw: Any, field: str, currency: str | None = None) -> tuple[Money, str | None]:
        raw = _unfloat(raw, field)
        currency = (currency or self.currency).upper()
        if currency == self.currency:
            return Money.parse(raw, currency, self.exponent, field=field), None
        rate = self.rates.get(currency)
        if rate is None:
            raise FinanceRecordError(f"{field}: {currency} amount without an explicit {currency}->{self.currency} rate")
        foreign = Money.parse(raw, currency, MINOR_UNITS.get(currency, 2), field=field)
        converted = (Decimal(foreign.units).scaleb(-foreign.exponent) * rate["rate"]).quantize(
            Decimal(1).scaleb(-self.exponent), rounding=ROUNDING[self.rounding])
        money = Money(int(converted.scaleb(self.exponent)), self.currency, self.exponent)
        step = self.trace.add(f"{field} converted", "fx_convert", [f"{foreign.plain()} {currency}"], money,
                              rate=str(rate["rate"]), rate_source=rate["source"], rate_as_of=rate["as_of"],
                              rounding=self.rounding)
        return money, step

    def _transactions(self, key: str) -> list[dict[str, Any]]:
        items = self.records.get(key)
        if items is None:
            return []
        if not isinstance(items, list):
            raise FinanceRecordError(f"{key} must be a list")
        out, seen = [], set()
        for i, item in enumerate(items):
            if not isinstance(item, Mapping):
                raise FinanceRecordError(f"{key}[{i}] must be an object")
            tid = item.get("id")
            if not isinstance(tid, (str, int)) or str(tid) == "":
                raise FinanceRecordError(f"{key}[{i}]: every record needs an id")
            if str(tid) in seen:
                raise FinanceRecordError(f"{key}: duplicate id {tid}")
            seen.add(str(tid))
            amount, step = self.money(item.get("amount"), f"{key}[{tid}].amount", item.get("currency"))
            out.append(dict(id=str(tid), date=_date(item.get("date"), f"{key}[{tid}].date"), amount=amount,
                            category=str(item.get("category") or "uncategorized"), fx_step=step, raw=item))
        return out

    # -- checks -------------------------------------------------------------------------------------
    def run(self) -> dict[str, Any]:
        txns = self._transactions("transactions")
        period = self.records.get("period")
        if period is not None:
            start, end = _date(period.get("start"), "period.start"), _date(period.get("end"), "period.end")
            if end < start:
                raise FinanceRecordError("period.end is before period.start")
            outside = [t["id"] for t in txns if not start <= t["date"] <= end]
            if outside:
                self.findings.append(dict(check="period", severity="review",
                                          detail="transactions outside the stated period are excluded",
                                          ids=outside))
            txns = [t for t in txns if start <= t["date"] <= end]
        self._rules(txns)
        if txns:
            self._cash_flow(txns)
        if "opening_balance" in self.records or "closing_balance" in self.records:
            self._balance(txns)
        if "bank_statement" in self.records:
            self._reconcile(txns, self._transactions("bank_statement"))
        if "journal_entries" in self.records:
            self._journal()
        if not self.results:
            self.missing.append("No checkable records: send transactions, balances, a bank statement or journal entries.")
        return self.results

    def _cash_flow(self, txns) -> None:
        inflow = sum((t["amount"] for t in txns if t["amount"].units > 0), zero(self.currency, self.exponent))
        outflow = sum((t["amount"] for t in txns if t["amount"].units < 0), zero(self.currency, self.exponent))
        net = inflow + outflow
        ids = [t["id"] for t in txns]
        by_category: dict[str, Money] = defaultdict(lambda: zero(self.currency, self.exponent))
        for t in txns:
            by_category[t["category"]] = by_category[t["category"]] + t["amount"]
        self.results["cash_flow"] = dict(
            inflow=inflow.plain(), outflow=outflow.plain(), net=net.plain(),
            by_category={k: v.plain() for k, v in sorted(by_category.items())},
            steps=[self.trace.add("inflow", "sum_positive", ids, inflow),
                   self.trace.add("outflow", "sum_negative", ids, outflow),
                   self.trace.add("net cash flow", "inflow+outflow", ["inflow", "outflow"], net)])

    def _balance(self, txns) -> None:
        if "opening_balance" not in self.records or "closing_balance" not in self.records:
            self.missing.append("Balance verification needs both opening_balance and closing_balance.")
            return
        opening, _ = self.money(self.records["opening_balance"], "opening_balance")
        stated, _ = self.money(self.records["closing_balance"], "closing_balance")
        movement = sum((t["amount"] for t in txns), zero(self.currency, self.exponent))
        expected = opening + movement
        difference = stated - expected
        step = self.trace.add("expected closing balance", "opening+sum(transactions)",
                              ["opening_balance", *[t["id"] for t in txns]], expected)
        diff_step = self.trace.add("closing balance difference", "stated-expected", ["closing_balance", step],
                                   difference)
        verified = difference.units == 0
        self.results["balance"] = dict(opening=opening.plain(), movement=movement.plain(), expected=expected.plain(),
                                       stated=stated.plain(), difference=difference.plain(), verified=verified,
                                       steps=[step, diff_step])
        if not verified:
            self.findings.append(dict(check="balance", severity="review",
                                      detail=f"stated closing balance differs from the computed one by "
                                             f"{difference.text()}", step=diff_step))

    def _reconcile(self, ledger, bank) -> None:
        matched, ledger_left = [], {t["id"]: t for t in ledger}
        bank_left = {t["id"]: t for t in bank}
        for tid in sorted(set(ledger_left) & set(bank_left)):            # 1. same id
            a, b = ledger_left[tid], bank_left[tid]
            if a["amount"] == b["amount"]:
                matched.append(dict(ledger_id=tid, bank_id=tid, rule="id_and_amount"))
                del ledger_left[tid], bank_left[tid]
        for lid, a in sorted(ledger_left.items()):                       # 2. exact amount within 3 days, unique
            options = [bid for bid, b in bank_left.items() if b["amount"] == a["amount"]
                       and abs((b["date"] - a["date"]).days) <= 3]
            if len(options) == 1:
                matched.append(dict(ledger_id=lid, bank_id=options[0], rule="amount_and_date_window"))
                del bank_left[options[0]]
                ledger_left[lid] = None
        ledger_left = {k: v for k, v in ledger_left.items() if v is not None}
        total = lambda items: sum((t["amount"] for t in items), zero(self.currency, self.exponent))  # noqa: E731
        ledger_total, bank_total = total(ledger), total(bank)
        difference = ledger_total - bank_total
        step = self.trace.add("reconciliation difference", "sum(ledger)-sum(bank)",
                              [t["id"] for t in ledger] + [t["id"] for t in bank], difference)
        self.results["reconciliation"] = dict(
            matched=matched, unmatched_ledger=[dict(id=t["id"], amount=t["amount"].plain()) for t in ledger_left.values()],
            unmatched_bank=[dict(id=t["id"], amount=t["amount"].plain()) for t in bank_left.values()],
            ledger_total=ledger_total.plain(), bank_total=bank_total.plain(), difference=difference.plain(),
            reconciled=not ledger_left and not bank_left and difference.units == 0, steps=[step])
        if ledger_left or bank_left:
            self.findings.append(dict(check="reconciliation", severity="review",
                                      detail=f"{len(ledger_left)} ledger and {len(bank_left)} bank records unmatched",
                                      step=step))

    def _journal(self) -> None:
        entries = self.records.get("journal_entries")
        if not isinstance(entries, list):
            raise FinanceRecordError("journal_entries must be a list")
        totals: dict[str, Money] = defaultdict(lambda: zero(self.currency, self.exponent))
        unbalanced, debit_all, credit_all = [], zero(self.currency, self.exponent), zero(self.currency, self.exponent)
        for i, entry in enumerate(entries):
            if not isinstance(entry, Mapping) or not entry.get("id") or not isinstance(entry.get("lines"), list):
                raise FinanceRecordError(f"journal_entries[{i}] needs an id and a list of lines")
            debit, credit = zero(self.currency, self.exponent), zero(self.currency, self.exponent)
            for j, line in enumerate(entry["lines"]):
                field = f"journal_entries[{entry['id']}].lines[{j}]"
                if not isinstance(line, Mapping) or not line.get("account"):
                    raise FinanceRecordError(f"{field}: every line needs an account")
                if ("debit" in line) == ("credit" in line):
                    raise FinanceRecordError(f"{field}: a line has exactly one of debit or credit")
                side = "debit" if "debit" in line else "credit"
                amount, _ = self.money(line[side], f"{field}.{side}", line.get("currency"))
                if amount.units < 0:
                    raise FinanceRecordError(f"{field}: debit and credit amounts are non-negative")
                if side == "debit":
                    debit = debit + amount
                    totals[str(line["account"])] = totals[str(line["account"])] + amount
                else:
                    credit = credit + amount
                    totals[str(line["account"])] = totals[str(line["account"])] - amount
            debit_all, credit_all = debit_all + debit, credit_all + credit
            if debit != credit:
                unbalanced.append(dict(id=str(entry["id"]), debit=debit.plain(), credit=credit.plain(),
                                       difference=(debit - credit).plain()))
        step = self.trace.add("trial balance", "sum(debits)-sum(credits)", [str(e.get("id")) for e in entries],
                              debit_all - credit_all)
        self.results["journal"] = dict(entries=len(entries), unbalanced=unbalanced, total_debits=debit_all.plain(),
                                       total_credits=credit_all.plain(), balanced=not unbalanced,
                                       account_balances={k: v.plain() for k, v in sorted(totals.items())},
                                       steps=[step])
        if unbalanced:
            self.findings.append(dict(check="journal", severity="review",
                                      detail=f"{len(unbalanced)} journal entries do not balance", step=step))

    def _rules(self, txns) -> None:
        rules = self.records.get("rules") or []
        if not isinstance(rules, list):
            raise FinanceRecordError("rules must be a list")
        outcomes = []
        for i, rule in enumerate(rules):
            kind = rule.get("kind") if isinstance(rule, Mapping) else None
            if kind == "max_transaction":
                limit, _ = self.money(rule.get("amount"), f"rules[{i}].amount")
                bad = [t["id"] for t in txns if abs(t["amount"].units) > limit.units]
            elif kind == "required_fields":
                fields = rule.get("fields") or []
                bad = [t["id"] for t in txns if any(t["raw"].get(f) in (None, "") for f in fields)]
            elif kind == "no_weekend":
                bad = [t["id"] for t in txns if t["date"].weekday() >= 5]
            elif kind == "allowed_categories":
                allowed = set(rule.get("categories") or [])
                bad = [t["id"] for t in txns if t["category"] not in allowed]
            else:
                raise FinanceRecordError(f"rules[{i}]: unknown rule kind {kind!r}")
            outcomes.append(dict(rule=kind, passed=not bad, violations=bad, rule_version=str(rule.get("version", "1"))))
            if bad:
                self.findings.append(dict(check="rule", severity="review", detail=f"rule {kind} violated", ids=bad))
        if outcomes:
            self.results["rules"] = outcomes


def analyze(records: Mapping[str, Any]) -> dict[str, Any]:
    """Pure entry point: returns the finance receipt or raises ``FinanceRecordError``."""
    analysis = FinanceAnalysis(records)
    results = analysis.run()
    action = records.get("action")
    receipt = dict(schema=FINANCE_SCHEMA, currency=analysis.currency, minor_units=analysis.exponent,
                   rounding=analysis.rounding, results=results, findings=analysis.findings,
                   missing=analysis.missing, trace=analysis.trace.steps,
                   exchange_rates={k: dict(v, rate=str(v["rate"])) for k, v in analysis.rates.items()},
                   records_digest=digest(json.loads(json.dumps(records, default=str))), read_only=True)
    if action is not None:
        if not isinstance(action, Mapping) or action.get("kind") not in ACTIONS:
            raise FinanceRecordError("action.kind must be one of " + ", ".join(sorted(ACTIONS)))
        receipt["requested_action"] = dict(action)
    return receipt


def render(receipt: Mapping[str, Any]) -> str:
    """Numbers come only from the computed receipt."""
    c = receipt["currency"]
    res = receipt["results"]
    lines = []
    if "balance" in res:
        b = res["balance"]
        lines.append(f"Balance: opening {c} {b['opening']} + movements {c} {b['movement']} = expected {c} "
                     f"{b['expected']}; stated {c} {b['stated']}; difference {c} {b['difference']} "
                     f"({'verified' if b['verified'] else 'does not agree'}).")
    if "reconciliation" in res:
        r = res["reconciliation"]
        lines.append(f"Reconciliation: {len(r['matched'])} matched, {len(r['unmatched_ledger'])} unmatched ledger, "
                     f"{len(r['unmatched_bank'])} unmatched bank; ledger {c} {r['ledger_total']} vs bank {c} "
                     f"{r['bank_total']}; difference {c} {r['difference']}.")
    if "journal" in res:
        j = res["journal"]
        lines.append(f"Journal: {j['entries']} entries; debits {c} {j['total_debits']}, credits {c} "
                     f"{j['total_credits']}; {'balanced' if j['balanced'] else str(len(j['unbalanced'])) + ' unbalanced'}.")
    if "cash_flow" in res:
        f = res["cash_flow"]
        lines.append(f"Cash flow: inflow {c} {f['inflow']}, outflow {c} {f['outflow']}, net {c} {f['net']}.")
    for rule in res.get("rules", []):
        lines.append(f"Rule {rule['rule']}: {'passed' if rule['passed'] else 'violated by ' + ', '.join(rule['violations'])}.")
    for item in receipt["missing"]:
        lines.append("Missing: " + item)
    if receipt["findings"]:
        lines.append(f"{len(receipt['findings'])} finding(s) need review.")
    lines.append(f"Exact integer arithmetic in {c} minor units ({receipt['minor_units']} decimals), rounding "
                 f"{receipt['rounding']}; {len(receipt['trace'])} traced steps. Read-only analysis; nothing was posted.")
    return "\n".join(lines)
