"""Offline tests for know_your_corner.contract (rule engine, dates, and report)."""

from datetime import date

from know_your_corner import contract, store
from know_your_corner.schemas import Contract

BASE_CONTRACT = {
    "is_rental_contract": True,
    "monthly_rent": 500,
    "deposit": 1000,
    "advance_rent_months": 1,
    "start_date": "2027-02-01",
    "end_date": "2028-01-31",
    "tenant_notice_days": 120,
    "late_fee_percent": 20,
    "late_fee_grace_days": 8,
    "tenant_min_stay_months": 6,
    "tenant_nonrenewal_notice_days": 90,
    "landlord_nonrenewal_notice_days": 120,
    "rent_increase_percent_per_year": None,
    "landlord_is_owner": True,
    "sublet_written_authorization": None,
    "bills_included": False,
    "states_temporary_reason": False,
    "has_both_parties": True,
    "has_address": True,
    "has_licence": True,
    "has_rent_due_day": True,
    "mentions_receipts": True,
    "has_inventory": True,
    "red_flags": [],
    "two_language_versions": False,
    "version_differences": [],
    "clauses": [],
}


def _contract(**overrides) -> Contract:
    return Contract.model_validate({**BASE_CONTRACT, **overrides})


def test_add_months_and_whole_months():
    assert contract.add_months(date(2027, 1, 31), 1) == date(2027, 2, 28)
    assert contract.add_months(date(2028, 2, 29), 12) == date(2029, 2, 28)
    assert contract.whole_months(date(2026, 9, 1), date(2027, 8, 31)) == 12
    assert contract.whole_months(date(2027, 2, 1), date(2027, 6, 30)) == 5


def test_derive_computes_deposit_months_and_term():
    derived = contract.derive({
        "rent_eur": 500,
        "deposit_eur": 1500,
        "start_date": "2027-02-01",
        "end_date": "2028-01-31",
    })
    assert derived["deposit_months"] == 3.0
    assert derived["term_months"] == 12
    assert derived["term_days"] == 365


def test_facts_from_drops_negative_numbers_and_keeps_booleans():
    c = _contract(deposit=-100, late_fee_percent=-5, states_temporary_reason=False, landlord_is_owner=False)
    facts = contract.facts_from(c)
    assert facts["deposit_eur"] is None
    assert facts["late_fee_percent"] is None
    assert facts["transitory_purpose_stated"] is False
    assert facts["landlord_is_owner"] is False


def test_check_rules_and_by_term_outside_range():
    # Normal over-limit deposit (3 months > 2-month legal cap)
    results = contract.check_rules({"rent_eur": 500, "deposit_eur": 1500}, store.contract_rules())
    by_id = {r["rule_id"]: r for r in results}
    assert by_id["deposit_cap"]["status"] == "over_limit"

    # Edge case fixed in Step 2B: by_term with no matching min_months row must return (None, reason)
    limit, reason = contract._resolve_limit({"by_term": [{"min_months": 12, "days": 120}]}, {"term_months": 6}, {})
    assert limit is None
    assert "outside rule range" in reason


def test_report_clean_contract():
    text = contract.report(_contract())
    assert "€500 a month" in text
    assert "Nothing over the legal limits" in text
    assert "not legal advice" in text


def test_report_over_limit_ask_ai_spotted_and_unchecked():
    c = _contract(
        deposit=1500,  # 3 months -> over_limit
        advance_rent_months=3,  # -> over_limit
        late_fee_percent=30,  # -> ask
        end_date="2027-06-30",  # 5 months without temporary reason -> ask
        has_licence=False,  # missing -> ask
        tenant_notice_days=None,  # missing -> unchecked
        red_flags=[{"kind": "entry_without_notice", "clause": "7"}],
        two_language_versions=True,
        version_differences=[{"topic": "deposit", "clause": "3"}],
    )
    found = contract.check(c)
    assert len(found["over_limit"]) == 2
    assert any("30%" in msg for msg in found["ask"])
    assert any("temporary purpose" in msg for msg in found["ask"])
    assert any("licença de utilização" in msg for msg in found["ask"])
    assert any("Clause 7" in msg for msg in found["ai_spotted"])
    assert any("Clause 3" in msg for msg in found["ai_spotted"])
    assert "notice to leave early" in found["unchecked"]

    text = contract.report(c)
    assert "Goes over a legal limit" in text
    assert "Ask your landlord" in text
    assert "Spotted by AI" in text
    assert "Couldn't check" in text
