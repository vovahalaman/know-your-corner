"""Offline tests for know_your_corner.tools (MongoDB is mocked via monkeypatch)."""

from know_your_corner import db, tools
from know_your_corner.schemas import Clause, Contract


def _sample_contract(clauses: list[Clause] | None = None) -> Contract:
    return Contract(
        is_rental_contract=True,
        monthly_rent=600,
        deposit=1200,
        advance_rent_months=1,
        start_date="2027-02-01",
        end_date="2028-01-31",
        tenant_notice_days=120,
        late_fee_percent=20,
        late_fee_grace_days=8,
        tenant_min_stay_months=None,
        tenant_nonrenewal_notice_days=90,
        landlord_nonrenewal_notice_days=120,
        rent_increase_percent_per_year=None,
        landlord_is_owner=True,
        sublet_written_authorization=None,
        bills_included=False,
        states_temporary_reason=False,
        has_both_parties=True,
        has_address=True,
        has_licence=True,
        has_rent_due_day=True,
        mentions_receipts=True,
        has_inventory=True,
        red_flags=[],
        two_language_versions=False,
        version_differences=[],
        clauses=clauses if clauses is not None else [Clause(number="4", title="Pets", summary="No pets allowed.")],
    )


def test_list_neighborhoods_and_budget_check():
    # Campus without budget must be blocked by check() unless no_budget=True
    blocked = tools.run_tool("list_neighborhoods", {"campus": "NOVA IMS"})
    assert "error" in blocked

    ok = tools.run_tool("list_neighborhoods", {"campus": "NOVA IMS", "max_room_rent": 700})
    assert "neighborhoods" in ok and len(ok["neighborhoods"]) > 0
    assert all("budget_fit" in n for n in ok["neighborhoods"])
    times = [n["commute_minutes"] for n in ok["neighborhoods"] if n["commute_minutes"] is not None]
    assert times == sorted(times)

    no_budget = tools.run_tool("list_neighborhoods", {"campus": "NOVA IMS", "no_budget": True})
    assert "neighborhoods" in no_budget and len(no_budget["neighborhoods"]) > 0


def test_read_only_location_and_info_tools():
    hood = tools.run_tool("get_neighborhood", {"name": "Alvalade"})
    assert hood["name"] == "Alvalade"
    assert "error" in tools.run_tool("get_neighborhood", {"name": "Nowhere"})

    campus = tools.run_tool("find_campus", {"query": "NOVA IMS"})
    assert len(campus["campuses"]) == 1
    assert "error" in tools.run_tool("find_campus", {"query": "Unknown School"})

    route = tools.run_tool("direct_routes", {"neighborhood": "Arroios", "campus": "NOVA IMS"})
    assert route["neighborhood"] == "Arroios"
    assert "error" in tools.run_tool("direct_routes", {"neighborhood": "Arroios", "campus": "IST"})

    residences = tools.run_tool("list_residences", {"max_price": 800})
    assert "residences" in residences

    costs = tools.run_tool("get_living_costs", {})
    assert isinstance(costs, dict) and costs

    safety = tools.run_tool("get_safety_info", {"neighborhood": "Alvalade"})
    assert safety["neighborhood"] == "Alvalade"
    assert "why_no_neighborhood_ranking" in safety


def test_search_tenant_law_tool():
    res = tools.run_tool("search_tenant_law", {"query": "maximum deposit"})
    assert res["passages"][0]["article"].startswith("Art. 1076")
    assert "disclaimer" in res

    blank = tools.run_tool("search_tenant_law", {"query": "   "})
    assert "error" in blank

    none_found = tools.run_tool("search_tenant_law", {"query": "xyznonexistent"})
    assert none_found["passages"] == []
    assert "note" in none_found


def test_validation_and_bounds_checks():
    assert "error" in tools.run_tool("not_a_real_tool", {})
    assert "error" in tools.run_tool("search_tenant_law", {"query": "deposit", "limit": 99})
    assert "error" in tools.run_tool("list_neighborhoods", {"max_room_rent": 0})
    assert "error" in tools.run_tool("list_neighborhoods", {"max_room_rent": 99999})
    assert "error" in tools.run_tool("list_residences", {"max_price": -5})
    assert "error" in tools.run_tool("update_profile", {}, user_id="u1")


def test_shortlist_and_profile_tools_with_confirmation(monkeypatch):
    # Fake in-memory MongoDB state
    shortlists: dict[str, dict[str, dict[str, str]]] = {}
    profiles: dict[str, dict[str, object]] = {}

    monkeypatch.setattr(db, "save_to_shortlist", lambda uid, nid, name, note: shortlists.setdefault(uid, {}).__setitem__(
        nid, {"name": name, **({"note": note} if note else {})}
    ))
    monkeypatch.setattr(db, "get_shortlist", lambda uid: shortlists.get(uid, {}))
    monkeypatch.setattr(db, "remove_from_shortlist", lambda uid, nid: shortlists.get(uid, {}).pop(nid, None) is not None)
    monkeypatch.setattr(db, "update_profile", lambda uid, fields: profiles.setdefault(uid, {}).update(fields))
    monkeypatch.setattr(db, "forget_profile", lambda uid, fields: [profiles.get(uid, {}).pop(f, None) for f in fields])

    # Guests cannot call user tools
    assert "error" in tools.run_tool("save_to_shortlist", {"neighborhood": "Alvalade"}, user_id=None)

    # Save and read shortlist
    assert tools.run_tool("save_to_shortlist", {"neighborhood": "Alvalade", "note": "quiet"}, user_id="u1") == {"saved": "Alvalade"}
    got = tools.run_tool("get_shortlist", {}, user_id="u1")
    assert len(got["shortlist"]) == 1 and got["shortlist"][0]["note"] == "quiet"

    # Remove requires confirmation first
    ask = tools.run_tool("remove_from_shortlist", {"neighborhood": "Alvalade"}, user_id="u1", confirmed=False)
    assert "needs_confirmation" in ask
    assert "alvalade" in shortlists["u1"]

    removed = tools.run_tool("remove_from_shortlist", {"neighborhood": "Alvalade"}, user_id="u1", confirmed=True)
    assert removed == {"removed": "Alvalade"}

    # Update and forget profile
    updated = tools.run_tool("update_profile", {"campus": "NOVA IMS", "budget": 650}, user_id="u1")
    assert updated["remembered"]["budget"] == 650

    ask_forget = tools.run_tool("forget_profile", {"fields": ["budget"]}, user_id="u1", confirmed=False)
    assert "needs_confirmation" in ask_forget

    forgotten = tools.run_tool("forget_profile", {"fields": ["budget"]}, user_id="u1", confirmed=True)
    assert forgotten == {"forgotten": ["budget"]}


def test_contract_tools():
    assert "error" in tools.run_tool("analyse_contract", {}, contract=None)
    assert "error" in tools.run_tool("get_contract_clauses", {}, contract=None)

    c = _sample_contract()
    report = tools.run_tool("analyse_contract", {}, contract=c)
    assert "report" in report and "€600" in report["report"]

    clauses = tools.run_tool("get_contract_clauses", {}, contract=c)
    assert clauses["clauses"][0]["title"] == "Pets"

    empty = tools.run_tool("get_contract_clauses", {}, contract=_sample_contract(clauses=[]))
    assert "error" in empty


def test_declarations_guest_vs_logged_in_and_verified_filter():
    guest_names = {d["name"] for d in tools.declarations(None)}
    user_names = {d["name"] for d in tools.declarations("u1")}
    assert "update_profile" not in guest_names and "forget_profile" not in guest_names
    assert "search_tenant_law" in guest_names
    assert user_names == set(tools.TOOLS)

    raw = {
        "keep": {"text": "ok", "verified": True},
        "drop": {"text": "unverified", "verified": False},
        "items": [{"id": 1, "verified": True}, {"id": 2, "verified": False}],
    }
    cleaned = tools._verified(raw)
    assert "keep" in cleaned and "drop" not in cleaned
    assert cleaned["items"] == [{"id": 1, "verified": True}]
