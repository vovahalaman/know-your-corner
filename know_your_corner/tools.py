"""The functions the agent may call, and run_tool() (issues #10, #11).

Every tool returns a dict. Failures come back as {"error": ...} that say what
is allowed; run_tool() never raises.
"""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from pydantic import BaseModel, ValidationError

from know_your_corner import contract, db, store
from know_your_corner.schemas import (
    CompareNeighborhoodsArgs, Contract, DirectRoutesArgs, FindCampusArgs, ForgetProfileArgs, GetNeighborhoodArgs, ListNeighborhoodsArgs, ListResidencesArgs, Neighborhood, NoArgs,
    RemoveFromShortlistArgs, SafetyArgs, SaveToShortlistArgs, UpdateProfileArgs,
)

MAX_RENT = 5000
SIMILAR_MINUTES = 5  # commutes this close count as equally short


def _summary(n: Neighborhood) -> dict[str, Any]:
    return {"name": n.name, "rent_room": n.rent_room and n.rent_room.model_dump(), "rent_room_avg": n.rent_room_avg,
            "rent_sources": [store.sources()[s]["name"] for s in n.sources],
            "price_date": n.price_date, "metro_lines": n.metro_lines,
            "tags": n.lifestyle.tags if n.lifestyle else []}


def _names() -> list[str]:
    return [n.name for n in store.neighborhoods()]


def _budget_fit(n: Neighborhood, budget: int) -> str:
    """Compared here, because the model gets it wrong."""
    lowest = n.rent_room.min if n.rent_room else n.rent_room_avg
    if lowest is None:
        return "no rent data"
    if lowest > budget:
        return "above budget"
    if n.rent_room is None:
        return "average rent is within budget"
    return "all rooms fit" if n.rent_room.max <= budget else "only the cheaper rooms fit"


# lists all neighborhoods from data/neighborhoods.json
def list_neighborhoods(args: ListNeighborhoodsArgs) -> dict[str, Any]:
    rows = list(store.neighborhoods())
    if args.campus:
        found = store.find_campuses(args.campus)
        if len(found) != 1:
            options = ", ".join(f"{c.name} ({c.institution})" for c in (found or store.campuses()))
            return {"error": f"'{args.campus}' matches {len(found)} campuses; ask the user which one, unless they already said: {options}."}
    if args.metro_line:
        rows = [n for n in rows if args.metro_line in n.metro_lines]
    if args.tags:
        rows = [n for n in rows if n.lifestyle and set(args.tags) <= set(n.lifestyle.tags)]
    no_rent_data: list[str] = []
    if args.max_room_rent is not None:
        no_rent_data = [n.name for n in rows if n.rent_room is None and n.rent_room_avg is None]
        rows = [n for n in rows if (n.rent_room is not None and n.rent_room.min <= args.max_room_rent)
                or (n.rent_room_avg is not None and n.rent_room_avg <= args.max_room_rent)]
    result: dict[str, Any] = {"neighborhoods": [_summary(n) for n in rows]}
    if args.max_room_rent is not None:
        for row, n in zip(result["neighborhoods"], rows):
            row["budget_fit"] = _budget_fit(n, args.max_room_rent)
    if args.campus:
        times = [store.commute(n.id, found[0].id) for n in rows]
        for row, time in zip(result["neighborhoods"], times):
            row["commute_minutes"] = time and time["minutes"]
        result["neighborhoods"].sort(key=lambda r: (r["commute_minutes"] is None, r["commute_minutes"]))
        result["campus"] = found[0].name
        result["commute_source"] = next(({k: v for k, v in t.items() if k != "minutes"} for t in times if t), None)
    if args.tags:
        result["tags_note"] = "A missing tag means no data, not 'no'. Details and sources are in get_neighborhood."
    if no_rent_data:
        result["no_rent_data"] = no_rent_data
        ref = store.city_reference()
        result["city_average_room"] = {**ref, "source": store.sources()[ref["source"]]}
    return result

# returns a specific neighborhood data or error if the neighborhood wasn't found
def get_neighborhood(args: GetNeighborhoodArgs) -> dict[str, Any]:
    n = store.find_neighborhood(args.name)
    if n is None:
        return {"error": f"No data on '{args.name}'. Known neighborhoods: {', '.join(_names())}."}
    row = n.model_dump(mode="json")
    row["sources"] = [store.sources()[k] for k in n.sources]
    stations = set(n.nearest_stations + n.train_stations)
    row["campuses_nearby"] = [
        c.name for c in store.campuses()
        if stations & set(c.metro_stations + c.train_stations) or (n.parish_id and c.parish_id == n.parish_id)
    ]
    row["campuses_nearby_basis"] = "Campuses that share a station or the parish with this neighborhood."
    return row


def find_campus(args: FindCampusArgs) -> dict[str, Any]:
    found = store.find_campuses(args.query)
    if not found:
        institutions = sorted({c.institution for c in store.campuses()})
        return {"error": f"No campus matches '{args.query}'. Known institutions: {'; '.join(institutions)}."}
    return {"campuses": [c.model_dump(mode="json") for c in found]}


def direct_routes(args: DirectRoutesArgs) -> dict[str, Any]:
    n = store.find_neighborhood(args.neighborhood)
    if n is None:
        return {"error": f"No data on '{args.neighborhood}'. Known neighborhoods: {', '.join(_names())}."}
    found = store.find_campuses(args.campus)
    if len(found) != 1:
        options = ", ".join(f"{c.name} ({c.institution})" for c in (found or store.campuses()))
        return {"error": f"'{args.campus}' matches {len(found)} campuses; ask the user which one: {options}."}
    c = found[0]
    result: dict[str, Any] = {
        "neighborhood": n.name,
        "campus": c.name,
        "shared_metro_lines": sorted(set(n.metro_lines) & set(c.metro_lines)),
        "commute": store.commute(n.id, c.id),
    }
    if result["commute"] is None:
        result["commute_missing"] = "No computed commute time for this pair."
    return result


def _cheapest(places: list[Neighborhood]) -> str:
    """The place with both the lowest minimum and the lowest maximum room rent."""
    if not all(n.rent_room for n in places):
        return "unknown, not every place has a rent range"
    rents = {n.name: (n.rent_room.min, n.rent_room.max) for n in places}
    lowest = (min(r[0] for r in rents.values()), min(r[1] for r in rents.values()))
    best = [name for name, rent in rents.items() if rent == lowest]
    return best[0] if len(best) == 1 else "no clear winner, the rents overlap"


def _area_risks(n: Neighborhood) -> list[dict[str, Any]]:
    return [r for r in _verified(store.safety())["risks_by_area_type"] if n.parish_id in r.get("applies_to_parish_ids", [])]


def compare_neighborhoods(args: CompareNeighborhoodsArgs) -> dict[str, Any]:
    places = [store.find_neighborhood(name) for name in args.neighborhoods]
    if None in places:
        return {"error": f"No data on '{args.neighborhoods[places.index(None)]}'. Known neighborhoods: {', '.join(_names())}."}
    if len({n.id for n in places}) < len(places):
        return {"error": "Give two or three different neighborhoods."}

    rows = [{**_summary(n), "lifestyle_note": n.lifestyle and n.lifestyle.note, "area_risks": _area_risks(n)} for n in places]
    result: dict[str, Any] = {"neighborhoods": rows, "cheapest": _cheapest(places)}
    if args.max_room_rent is not None:
        for row, n in zip(rows, places):
            row["budget_fit"] = _budget_fit(n, args.max_room_rent)
    if args.campus:
        found = store.find_campuses(args.campus)
        if len(found) != 1:
            options = ", ".join(f"{c.name} ({c.institution})" for c in (found or store.campuses()))
            return {"error": f"'{args.campus}' matches {len(found)} campuses; ask the user which one: {options}."}
        result["campus"] = found[0].name
        for row, n in zip(rows, places):
            row["commute"] = store.commute(n.id, found[0].id)
        if all(row["commute"] for row in rows):
            shortest = min(row["commute"]["minutes"] for row in rows)
            result["closest"] = [row["name"] for row in rows if row["commute"]["minutes"] <= shortest + SIMILAR_MINUTES]
    return result


def list_residences(args: ListResidencesArgs) -> dict[str, Any]:
    data = store.residences()
    rows = data["residences"]
    if args.neighborhood:
        n = store.find_neighborhood(args.neighborhood)
        if n is None:
            return {"error": f"No data on '{args.neighborhood}'. Known neighborhoods: {', '.join(_names())}."}
        rows = [r for r in rows if r["neighborhood"] == n.name]
    if args.max_price is not None:
        rows = [r for r in rows if r["price_min_eur"] <= args.max_price]
    return {"residences": rows, "note": data["_meta"]["description"], "not_included": data["_meta"]["not_included"]}


def get_living_costs(args: NoArgs) -> dict[str, Any]:
    return store.costs()


def _verified(node: Any) -> Any:
    """Drop every entry marked "verified": false, so the model never shows it."""
    if isinstance(node, dict):
        return {k: _verified(v) for k, v in node.items() if not (isinstance(v, dict) and v.get("verified") is False)}
    if isinstance(node, list):
        return [_verified(x) for x in node if not (isinstance(x, dict) and x.get("verified") is False)]
    return node


def get_safety_info(args: SafetyArgs) -> dict[str, Any]:
    data = _verified(store.safety())
    result: dict[str, Any] = {
        "why_no_neighborhood_ranking": data["_meta"]["why_no_neighbourhood_ranking"],
        "city_and_country": data["city_and_country"],
        "rental_scams": data["rental_scams"],
        "get_help": data["get_help"],
        "general_guidance": data["general_guidance"],
    }
    if args.neighborhood:
        n = store.find_neighborhood(args.neighborhood)
        if n is None:
            return {"error": f"No data on '{args.neighborhood}'. Known neighborhoods: {', '.join(_names())}."}
        result["neighborhood"] = n.name
        result["area_risks"] = _area_risks(n)
        if not result["area_risks"]:
            result["area_risks_note"] = "No area-type risks on record for this neighborhood. This is not a safety verdict."
    return result


# The shortlist functions also get the logged-in user's id, from the app and never from the model.
def save_to_shortlist(args: SaveToShortlistArgs, user_id: str) -> dict[str, Any]:
    n = store.find_neighborhood(args.neighborhood)
    db.save_to_shortlist(user_id, n.id, n.name, args.note)
    return {"saved": n.name}


def get_shortlist(args: NoArgs, user_id: str) -> dict[str, Any]:
    known = {n.id: n for n in store.neighborhoods()}
    items = db.get_shortlist(user_id)
    return {"shortlist": [
        {**(_summary(known[k]) if k in known else {"name": item["name"]}), "note": item.get("note")}
        for k, item in items.items()
    ]}


def remove_from_shortlist(args: RemoveFromShortlistArgs, user_id: str) -> dict[str, Any]:
    n = store.find_neighborhood(args.neighborhood)
    if not db.remove_from_shortlist(user_id, n.id):
        return {"error": f"{n.name} is not on the shortlist."}
    return {"removed": n.name}


def update_profile(args: UpdateProfileArgs, user_id: str) -> dict[str, Any]:
    fields = args.model_dump(exclude_none=True)
    if args.campus:
        found = store.find_campuses(args.campus)
        if len(found) != 1:
            options = ", ".join(f"{c.name} ({c.institution})" for c in (found or store.campuses()))
            return {"error": f"Nothing saved. '{args.campus}' matches {len(found)} campuses; ask the user which one: {options}."}
        fields["campus"] = f"{found[0].name} ({found[0].institution})"
    db.update_profile(user_id, fields)
    return {"remembered": fields}


def forget_profile(args: ForgetProfileArgs, user_id: str) -> dict[str, Any]:
    db.forget_profile(user_id, args.fields)
    return {"forgotten": args.fields}


def analyse_contract(args: NoArgs, c: Contract) -> dict[str, Any]:
    return {"report": contract.report(c)}


MAX_CLAUSE = 4000  # characters: one runaway summary can't flood the model, and a list of fines still fits


def get_contract_clauses(args: NoArgs, c: Contract) -> dict[str, Any]:
    if not c.clauses:
        return {"error": "No clauses were read from this contract. Tell the user to check the PDF themselves."}
    return {"clauses": [{"clause": cl.number, "title": cl.title[:80], "summary": cl.summary[:MAX_CLAUSE]}
                        for cl in c.clauses],
            "price_list": [line[:200] for line in c.price_list]}


# Tools that delete something -> the question the app asks the user first. run_tool() enforces it.
ASK_FIRST: dict[str, Callable[[Any], str]] = {
    "remove_from_shortlist": lambda args: f"Remove {store.find_neighborhood(args.neighborhood).name} from your shortlist?",
    "forget_profile": lambda args: f"Forget your saved {' and '.join(args.fields)}?",
}


def check(name: str, args: BaseModel) -> str | None:
    # recommending by commute without a budget would mean guessing what the user can pay
    if isinstance(args, ListNeighborhoodsArgs) and args.campus and args.max_room_rent is None and not args.no_budget:
        return ("Ask the user for their monthly rent budget first, and name no neighborhoods until they answer. "
                "If they already said money isn't a problem or they don't know, call again with no_budget=true.")
    if isinstance(args, SaveToShortlistArgs | RemoveFromShortlistArgs) and store.find_neighborhood(args.neighborhood) is None:
        return f"No data on '{args.neighborhood}'. Known neighborhoods: {', '.join(_names())}."
    if isinstance(args, UpdateProfileArgs):
        if not args.model_dump(exclude_none=True):
            return "Give at least one of campus, budget or lifestyle."
        if args.budget is not None and not 0 < args.budget <= MAX_RENT:
            return f"budget must be between 1 and {MAX_RENT} EUR per month."
    if isinstance(args, ListNeighborhoodsArgs | CompareNeighborhoodsArgs) and args.max_room_rent is not None:
        if not 0 < args.max_room_rent <= MAX_RENT:
            return f"max_room_rent must be between 1 and {MAX_RENT} EUR per month."
    if isinstance(args, ListResidencesArgs) and args.max_price is not None:
        if not 0 < args.max_price <= MAX_RENT:
            return f"max_price must be between 1 and {MAX_RENT} EUR per month."
    return None


@dataclass(frozen=True)
class Tool:
    description: str
    args: type[BaseModel]
    fn: Callable[..., dict[str, Any]]
    needs_user: bool = False
    needs_contract: bool = False  # gets the contract the user attached to this chat


TOOLS: dict[str, Tool] = {
    "list_neighborhoods": Tool(
        "List Lisbon-area neighborhoods we have data on, optionally filtered by room rent, metro line or lifestyle tags. With a campus, sorted by commute time.",
        ListNeighborhoodsArgs,
        list_neighborhoods,
    ),
    "get_neighborhood": Tool(
        "Get all stored facts about one Lisbon-area neighborhood, with sources, dates and the campuses nearby.",
        GetNeighborhoodArgs,
        get_neighborhood,
    ),
    "find_campus": Tool(
        "Find a university campus in the Lisbon area by university, school or campus name; returns its parish and nearest transit.",
        FindCampusArgs,
        find_campus,
    ),
    "direct_routes": Tool(
        "Get the door-to-door public transport commute time from a neighborhood to a campus, and any metro line serving both.",
        DirectRoutesArgs,
        direct_routes,
    ),
    "compare_neighborhoods": Tool(
        "Compare two or three named neighborhoods side by side: room rent, metro, lifestyle, area risks and, with a campus, commute time. Says which is cheapest and closest. Never ranks safety.",
        CompareNeighborhoodsArgs,
        compare_neighborhoods,
    ),
    "list_residences": Tool(
        "List student residences (public and private) with monthly prices, optionally by neighborhood or maximum price.",
        ListResidencesArgs,
        list_residences,
    ),
    "get_living_costs": Tool(
        "Get monthly transport pass prices (including the free Sub23 pass) and typical utility bills, with sources.",
        NoArgs,
        get_living_costs,
    ),
    "get_safety_info": Tool(
        "Sourced safety facts for Lisbon and Portugal, common risks by type of area, rental scams and where to get help. Never ranks neighborhoods.",
        SafetyArgs,
        get_safety_info,
    ),
    "save_to_shortlist": Tool(
        "Save a neighborhood to the user's shortlist, or update its note.",
        SaveToShortlistArgs,
        save_to_shortlist,
        needs_user=True,
    ),
    "get_shortlist": Tool(
        "List the neighborhoods on the user's shortlist, with their notes, rents and metro lines.",
        NoArgs,
        get_shortlist,
        needs_user=True,
    ),
    "remove_from_shortlist": Tool(
        "Remove a neighborhood from the user's shortlist. The app asks the user to confirm.",
        RemoveFromShortlistArgs,
        remove_from_shortlist,
        needs_user=True,
    ),
    "update_profile": Tool(
        "Remember the user's own campus, rent budget or lifestyle for future chats. Overwrites the old value.",
        UpdateProfileArgs,
        update_profile,
        needs_user=True,
    ),
    "forget_profile": Tool(
        "Forget the user's saved campus, budget or lifestyle. The app asks the user to confirm.",
        ForgetProfileArgs,
        forget_profile,
        needs_user=True,
    ),
    "analyse_contract": Tool(
        "Check the rental contract the user attached against Portuguese law. Returns the report to answer from.",
        NoArgs,
        analyse_contract,
        needs_contract=True,
    ),
    "get_contract_clauses": Tool(
        "Summaries of every clause in the contract the user attached, and its price list or fines, to answer what it says about something.",
        NoArgs,
        get_contract_clauses,
        needs_contract=True,
    ),
}


def _parameters(model: type[BaseModel]) -> dict[str, Any]:
    schema = model.model_json_schema()
    schema.pop("title", None)
    for prop in schema.get("properties", {}).values():
        prop.pop("title", None)
        prop.pop("default", None)
    return schema


DECLARATIONS: list[dict[str, Any]] = [
    {"type": "function", "name": name, "description": t.description, "parameters": _parameters(t.args)}
    for name, t in TOOLS.items()
]


def declarations(user_id: str | None) -> list[dict[str, Any]]:
    """Guests don't get the memory tools, so mentioning a budget doesn't turn into a request to log in."""
    return [d for d in DECLARATIONS if user_id or d["name"] not in ("update_profile", "forget_profile")]


def run_tool(
    name: str, raw_args: dict[str, Any] | None, user_id: str | None = None, confirmed: bool = False,
    contract: Contract | None = None,
) -> dict[str, Any]:
    """A tool in ASK_FIRST returns {"needs_confirmation": question} and does nothing until confirmed=True."""
    tool = TOOLS.get(name)
    if tool is None:
        return {"error": f"Unknown tool '{name}'. Available: {', '.join(TOOLS)}."}
    try:
        args = tool.args.model_validate(raw_args or {})
    except ValidationError as e:
        problems = "; ".join(f"{'.'.join(map(str, err['loc']))}: {err['msg']}" for err in e.errors())
        return {"error": f"Invalid arguments for {name}: {problems}"}
    if tool.needs_user and user_id is None:
        return {"error": "The user is not logged in. Tell them to log in with Google in the sidebar to use this."}
    if tool.needs_contract and contract is None:
        return {"error": "No contract in this chat. Tell the user to attach the PDF with the paperclip in the message box."}
    if problem := check(name, args):
        return {"error": problem}
    if name in ASK_FIRST and not confirmed:
        return {"needs_confirmation": ASK_FIRST[name](args)}
    try:
        if tool.needs_contract:
            return tool.fn(args, contract)
        return tool.fn(args, user_id) if tool.needs_user else tool.fn(args)
    except Exception as e:  # a bug in a tool must not crash the turn
        return {"error": f"{name} failed: {type(e).__name__}"}