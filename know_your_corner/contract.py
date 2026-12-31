"""Rental contracts: Gemini reads the facts, this code checks them against the law and writes the report.

Flow:  read(pdf) -> Contract  ->  the analyse_contract tool  ->  report(c)
Only read() uses AI. Everything below it is deterministic and covered by tests.

Legal limits live in data/contract_rules.json: today's law only, because students
check a contract before signing it. A missing fact is always "couldn't check", never "OK".
"""

import calendar
import logging
import re
from datetime import date, timedelta

from know_your_corner import llm, prompts, store, tracing
from know_your_corner.schemas import Contract

log = logging.getLogger(__name__)

# ======================================================================
# Fixed texts
# ======================================================================

MISSING = {
    "has_both_parties": "The names and tax numbers (NIF) of you and the landlord aren't both stated.",
    "has_address": "The full address of the property isn't stated.",
    "has_licence": "There's no licença de utilização (habitation licence) number.",
    "has_rent_due_day": "It doesn't say on which day the rent is due.",
    "mentions_receipts": "It doesn't mention rent receipts or registering the contract with Finanças.",
    "has_inventory": "No inventory or condition report of the room is attached.",
}
MISSING_LABELS = {
    "has_both_parties": "names and tax numbers of both parties",
    "has_address": "property address",
    "has_licence": "habitation licence",
    "has_rent_due_day": "rent due day",
    "mentions_receipts": "receipts / registration with Finanças",
    "has_inventory": "inventory",
}
RED_FLAGS = {
    "undefined_fees": "asks for a payment without saying what it's for or how much it is",
    "entry_without_notice": "seems to let the landlord enter without notice",
    "short_deadline_loses_rights": "makes you lose a right if you don't act within a short deadline",
    "rules_changeable_by_landlord": "lets the landlord change the house rules at any time",
    "belongings_abandoned": "lets your belongings be treated as abandoned",
    "missing_annex": "refers to an annex that isn't attached",
}

CENT_TOLERANCE_EUR = 0.05  # €666.67 deposit on €333.33 rent still counts as 2 months
DEFAULT_TOLERANCE = 1e-9
SEVERITY_ORDER = ["over_limit", "ask", "unchecked", "ok"]


# ======================================================================
# Reading (the only AI step)
# ======================================================================

def read(pdf: bytes, session_id: str | None = None) -> Contract | None:
    """session_id: puts the trace in the chat's Langfuse session."""
    try:
        with tracing.propagate_attributes(session_id=session_id, trace_name="read-contract"):
            answer = llm.read_pdf(pdf, prompts.CONTRACT, Contract.model_json_schema())
        return Contract.model_validate_json(answer)
    except Exception as e:
        log.error("could not read the contract: %s", type(e).__name__)
        return None


# ======================================================================
# Small helpers
# ======================================================================

def to_date(value) -> date | None:
    if value is None or isinstance(value, date):
        return value
    try:
        return date.fromisoformat(str(value)[:10])
    except ValueError:
        return None


def _eur(amount: float) -> str:
    return f"€{amount:,.0f}" if amount == int(amount) else f"€{amount:,.2f}"


def _clause(clause: str | None) -> str:
    # it comes from the PDF: show it only if it looks like a clause number
    return f"Clause {clause}" if clause and re.fullmatch(r"[\w.ºª-]{1,12}", clause) else "A clause"


def _fmt(n):
    if isinstance(n, float):
        return f"{n:.2f}".rstrip("0").rstrip(".")
    return n


def add_months(d: date, months: int) -> date:
    """31 Jan + 1 month = 28/29 Feb; 29 Feb + 12 months = 28 Feb."""
    m = d.month - 1 + months
    year, month = d.year + m // 12, m % 12 + 1
    return date(year, month, min(d.day, calendar.monthrange(year, month)[1]))


def whole_months(start: date, end_inclusive: date) -> int:
    """Full months covered by a lease. 1 Sep 2026 -> 31 Aug 2027 is 12."""
    after_end = end_inclusive + timedelta(days=1)

    def month_ends(n: int) -> date:
        d = add_months(start, n)
        # 29 Feb + 12 months: there's no 29 Feb, so that month runs to the end of 28 Feb
        return d + timedelta(days=1) if d.day < start.day else d

    n = (after_end.year - start.year) * 12 + (after_end.month - start.month)
    while n > 0 and month_ends(n) > after_end:
        n -= 1
    return max(n, 0)


# ======================================================================
# Rule engine (pure functions: dict in, results out)
# ======================================================================

def derive(facts: dict) -> dict:
    """Numbers we compute ourselves instead of trusting the model's arithmetic."""
    f = dict(facts)
    rent = f.get("rent_eur")
    if rent and rent > 0 and f.get("deposit_eur") is not None:
        f["deposit_months"] = f["deposit_eur"] / rent
        f["_tolerance"] = {"deposit_months": CENT_TOLERANCE_EUR / rent}

    start, end = to_date(f.get("start_date")), to_date(f.get("end_date"))
    if start and end and end >= start:
        f["term_months"] = whole_months(start, end)
        f["term_days"] = (end - start).days + 1
    elif f.get("term_months") is not None:
        f["term_days"] = round(f["term_months"] * 365 / 12)
    return f


def _resolve_limit(value, f: dict, facts: dict):
    """Return (limit, extra_format_vars), or (None, reason) if it can't be computed."""
    if not isinstance(value, dict):
        return value, {}
    if "rent_coefficient" in value:
        coefs = facts.get("rent_update_coefficients", {})
        if not coefs:
            return None, "no official coefficient recorded"
        year = max(coefs)
        return round((coefs[year]["value"] - 1) * 100, 2), {"year": year}
    if f.get("term_months") is None:
        return None, "contract length unknown"
    if "by_term" in value:
        for row in value["by_term"]:
            if f["term_months"] >= row["min_months"]:
                if "days" in row:
                    return row["days"], {}
                num, den = row["term_fraction"]
                return round(f["term_days"] * num / den), {}
    if "term_fraction" in value:
        num, den = value["term_fraction"]
        months = f["term_months"] * num / den
        if "plus_notice" in value:  # e.g. leaving after a third of the term, plus the notice period
            days, _ = _resolve_limit(value["plus_notice"], f, facts)
            months += days / (365 / 12)
        return round(months, 1), {}
    raise ValueError(f"Unknown limit spec: {value}")


def _compare(actual, op: str, limit, tol: float = DEFAULT_TOLERANCE) -> bool:
    if op == "<=":
        return actual <= limit + tol
    if op == ">=":
        return actual >= limit - tol
    if op == "<":
        return actual < limit
    if op == "==":
        return actual == limit
    raise ValueError(f"Unknown operator {op}")


def _condition_holds(cond: dict, f: dict):
    """True / False, or None when the field needed to decide is missing."""
    if cond["op"] == "exists":
        return f.get(cond["field"]) is not None
    actual = f.get(cond["field"])
    if actual is None:
        return None
    return _compare(actual, cond["op"], cond["value"])


def _result(rule, status, lang, actual=None, limit=None, note=None, extra=None):
    text = rule["text"][lang]
    vars_ = {"actual": _fmt(actual), "limit": _fmt(limit), "year": "", **(extra or {})}
    failed = status in ("over_limit", "ask")
    return {
        "rule_id": rule["id"],
        "label": rule.get("label", rule["id"]),
        "status": status,
        "actual": actual,
        "limit": limit,
        "problem": text["problem"].format(**vars_) if failed else None,
        "why": text["why"],
        "what_to_do": text["what_to_do"] if failed else None,
        "source": rule.get("source"),
        "note": note,
    }


def _evaluate(rule: dict, f: dict, facts: dict, lang: str):
    for cond in rule.get("when", []):
        holds = _condition_holds(cond, f)
        if holds is None:
            return _result(rule, "unchecked", lang, note=f"missing {cond['field']}")
        if not holds:
            return None  # rule doesn't apply to this contract

    actual = f.get(rule["field"])
    if actual is None:
        return _result(rule, "unchecked", lang, note=f"missing {rule['field']}")

    limit, extra = _resolve_limit(rule["value"], f, facts)
    if limit is None:
        return _result(rule, "unchecked", lang, note=extra)

    tol = f.get("_tolerance", {}).get(rule["field"], DEFAULT_TOLERANCE)
    status = "ok" if _compare(actual, rule["op"], limit, tol) else rule["severity_if_failed"]
    if isinstance(actual, float):
        actual = round(actual, 2)
    return _result(rule, status, lang, actual, limit, extra=extra)


def check_rules(facts: dict, rules_doc: dict, lang: str = "en") -> list[dict]:
    """Check plain facts against the rules file. Results sorted 🔴, 🟡, ⚪, ok."""
    f = derive(facts)
    results = [_evaluate(r, f, rules_doc.get("facts", {}), lang)
               for r in rules_doc["rules"] if r.get("status") == "in_force"]
    return sorted((r for r in results if r), key=lambda r: SEVERITY_ORDER.index(r["status"]))


# ======================================================================
# Contract model -> engine facts
# ======================================================================

def facts_from(c: Contract) -> dict:
    """Map the Pydantic model to the engine's field names. A negative number is a misreading: not stated."""
    facts = {
        "start_date": c.start_date,
        "end_date": c.end_date,
        "rent_eur": c.monthly_rent if c.monthly_rent and c.monthly_rent > 0 else None,
        "deposit_eur": c.deposit,
        "advance_rent_months": c.advance_rent_months,
        "late_fee_percent": c.late_fee_percent,
        "late_fee_grace_days": c.late_fee_grace_days,
        "transitory_purpose_stated": c.states_temporary_reason,
        "tenant_min_stay_months": c.tenant_min_stay_months,
        "tenant_exit_notice_days": c.tenant_notice_days,
        "tenant_nonrenewal_notice_days": c.tenant_nonrenewal_notice_days,
        "landlord_nonrenewal_notice_days": c.landlord_nonrenewal_notice_days,
        "renews": c.renews is not False,  # by law a lease renews unless it says otherwise
        "rent_increase_percent_per_year": c.rent_increase_percent_per_year,
        "landlord_is_owner": c.landlord_is_owner,
        "sublet_written_authorization": c.sublet_written_authorization,
    }
    return {k: None if type(v) in (int, float) and v < 0 else v for k, v in facts.items()}


# ======================================================================
# Check + report
# ======================================================================

def _finding(text: str, action: str | None = None, source: str | None = None) -> dict:
    return {"text": text, "action": action, "source": source}


def findings(c: Contract, lang: str = "en") -> dict[str, list]:
    """What the check found, by group. unchecked holds plain names, the others hold _finding()s:
    over_limit  breaks a mandatory legal limit (code)
    ask         worth asking the landlord (code)
    ai_spotted  clauses Gemini thinks are risky; the student should verify
    unchecked   facts missing, so not checked
    """
    out = {"over_limit": [], "ask": [], "ai_spotted": [], "unchecked": []}

    for r in check_rules(facts_from(c), store.contract_rules(), lang):
        if r["status"] in ("over_limit", "ask"):
            out[r["status"]].append(_finding(r["problem"], r["what_to_do"], r["source"]))
        elif r["status"] == "unchecked":
            out["unchecked"].append(r["label"])

    for field, text in MISSING.items():
        value = getattr(c, field, None)
        if value is False:
            out["ask"].append(_finding(text))
        elif value is None:
            out["unchecked"].append(MISSING_LABELS[field])
    # Gemini missed real differences and reported false ones, so the report doesn't claim to have compared them.
    if c.two_language_versions:
        out["ask"].append(_finding("The contract is in two languages, and I can't check that both say the same.",
                                   "Compare them, and ask which version counts."))

    for clause in c.clauses:
        name = _clause(clause.number)
        out["ai_spotted"] += [_finding(f"{name} {RED_FLAGS[kind]}.") for kind in dict.fromkeys(clause.risks)]
    return out


def check(c: Contract, lang: str = "en") -> dict[str, list[str]]:
    """findings() as plain sentences."""
    def line(f: dict) -> str:
        return " ".join(filter(None, (f["text"], f["action"], f["source"] and f"({f['source']})")))

    return {group: items if group == "unchecked" else [line(f) for f in items]
            for group, items in findings(c, lang).items()}


def main_facts(c: Contract) -> dict[str, str]:
    """Rent, dates and so on, as the student reads them. Leaves out what the contract doesn't state."""
    facts = {}
    if c.monthly_rent:
        facts["Rent"] = f"{_eur(c.monthly_rent)} a month"
    if c.deposit is not None:
        facts["Deposit"] = _eur(c.deposit)
    if c.bills_included is not None:
        limit = f" up to {_eur(c.bills_limit)} a month" if c.bills_limit and c.bills_limit > 0 else ""
        facts["Bills"] = f"Included{limit}" if c.bills_included else "Not included"
    for label, value in (("Start", to_date(c.start_date)), ("End", to_date(c.end_date))):
        if value:
            facts[label] = f"{value.day} {value:%b %Y}"
    if c.tenant_notice_days is not None:
        facts["Notice to leave early"] = f"{c.tenant_notice_days} days"
    return facts


def card(c: Contract) -> dict:
    """The report in parts, for the web page. report() is the same as text."""
    checked = to_date(store.contract_rules()["_meta"]["checked_on"])
    return {"facts": main_facts(c), **findings(c), "checked_on": f"{checked.day} {checked:%B %Y}"}


def report(c: Contract, lang: str = "en") -> str:
    found = check(c, lang)
    meta = store.contract_rules()["_meta"]
    facts = " · ".join(f"{label}: {value}" for label, value in main_facts(c).items())
    lines = [f"**Your contract:** {facts or 'the main facts are not stated'}", ""]
    sections = [
        ("over_limit", "**🔴 Goes over a legal limit**"),
        ("ask", "**🟡 Ask your landlord**"),
        ("ai_spotted", "**🔎 Spotted by AI: read these clauses yourself**"),
    ]
    for key, title in sections:
        if found[key]:
            lines += [title, *(f"- {x}" for x in found[key]), ""]

    if not found["over_limit"] and not found["ask"] and not found["ai_spotted"]:
        if found["unchecked"]:
            lines += ["Nothing found in the parts I could check.", ""]
        else:
            lines += ["✅ Nothing over the legal limits I check, and nothing to ask about.", ""]
    if found["unchecked"]:
        lines += [f"**⚪ Couldn't check:** {'; '.join(found['unchecked'])}", ""]

    lines.append(f"Limits checked on {meta['checked_on']}. {meta.get('reform_note', '')} "
                 "This covers only the checks above and may contain reading mistakes, so compare it with "
                 "your contract. It's general information, not legal advice: for advice, ask your "
                 "university's housing office or a lawyer.")
    return "\n".join(lines)
