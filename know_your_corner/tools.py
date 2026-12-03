"""The functions the agent may call, and run_tool() (issues #10, #11).

Every tool returns a dict. Failures come back as {"error": ...} that say what
is allowed; run_tool() never raises.
"""

import heapq
from collections.abc import Callable
from dataclasses import dataclass
from functools import cache
from typing import Any

from pydantic import BaseModel, ValidationError

from know_your_corner import store
from know_your_corner.schemas import Campus, DirectRoutesArgs, FindCampusArgs, GetNeighborhoodArgs, ListNeighborhoodsArgs, Neighborhood

MAX_RENT = 5000


def _summary(n: Neighborhood) -> dict[str, Any]:
    return {"name": n.name, "rent_room": n.rent_room and n.rent_room.model_dump(),
            "price_date": n.price_date, "metro_lines": n.metro_lines,
            "tags": n.lifestyle.tags if n.lifestyle else []}


def _names() -> list[str]:
    return [n.name for n in store.neighborhoods()]

# lists all neighborhoods from data/neighborhoods.json
def list_neighborhoods(args: ListNeighborhoodsArgs) -> dict[str, Any]:
    rows = list(store.neighborhoods())
    if args.metro_line:
        rows = [n for n in rows if args.metro_line in n.metro_lines]
    if args.tags:
        rows = [n for n in rows if n.lifestyle and set(args.tags) <= set(n.lifestyle.tags)]
    no_rent_data: list[str] = []
    if args.max_room_rent is not None:
        no_rent_data = [n.name for n in rows if n.rent_room is None]
        rows = [n for n in rows if n.rent_room is not None and n.rent_room.min <= args.max_room_rent]
    result: dict[str, Any] = {"neighborhoods": [_summary(n) for n in rows]}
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
    return row


def find_campus(args: FindCampusArgs) -> dict[str, Any]:
    found = store.find_campuses(args.query)
    if not found:
        institutions = sorted({c.institution for c in store.campuses()})
        return {"error": f"No campus matches '{args.query}'. Known institutions: {'; '.join(institutions)}."}
    return {"campuses": [c.model_dump(mode="json") for c in found]}


@cache
def _metro_graph() -> dict[tuple[str, str], list[tuple[tuple[str, str], int, str]]]:
    """(station, line) -> [(next state, minutes, "ride" or "change")]."""
    m = store.metro()
    stop_min, change_min = m["_meta"]["assumptions"]["minutes_per_stop"], m["_meta"]["assumptions"]["transfer_minutes"]
    graph: dict[tuple[str, str], list] = {}
    lines_at: dict[str, list[str]] = {}
    for line, stops in m["lines"].items():
        for st in stops:
            lines_at.setdefault(st, []).append(line)
            graph.setdefault((st, line), [])
        for a, b in zip(stops, stops[1:]):
            graph[a, line].append(((b, line), stop_min, "ride"))
            graph[b, line].append(((a, line), stop_min, "ride"))
    for st, lines in lines_at.items():
        for l1 in lines:
            graph[st, l1] += [((st, l2), change_min, "change") for l2 in lines if l2 != l1]
    return graph


def metro_estimate(starts: list[str], c: Campus) -> dict[str, Any] | None:
    """Fastest metro trip from any start station to any of the campus's stations, plus the walk."""
    m, graph = store.metro(), _metro_graph()
    a = m["_meta"]["assumptions"]
    targets = [t for t in c.metro_stations if t in m["stations"]]
    states = [s for s in graph if s[0] in starts]
    if not states or not targets or c.lat is None or c.lon is None:
        return None
    # Dijkstra from all start states at once
    best = {s: 0 for s in states}
    prev: dict[tuple[str, str], tuple[tuple[str, str], str]] = {}
    queue = [(0, s) for s in states]
    while queue:
        d, s = heapq.heappop(queue)
        if d > best[s]:
            continue
        for nxt, cost, kind in graph[s]:
            if d + cost < best.get(nxt, 10**9):
                best[nxt], prev[nxt] = d + cost, (s, kind)
                heapq.heappush(queue, (d + cost, nxt))

    def walk(station: str) -> int:
        p = m["stations"][station]
        return round(store.distance_m((c.lat, c.lon), (p["lat"], p["lon"])) * a["walk_detour"] / a["walk_m_per_min"])

    end = min((s for s in best if s[0] in targets), key=lambda s: best[s] + walk(s[0]), default=None)
    if end is None:
        return None
    stops = changes = 0
    lines = [end[1]]
    s = end
    while s in prev:
        s, kind = prev[s]
        if kind == "ride":
            stops += 1
        else:
            changes += 1
            lines.insert(0, s[1])
    return {
        "from_station": s[0], "to_station": end[0], "lines_used": lines, "changes": changes, "stops": stops,
        "ride_minutes": best[end], "walk_station_to_campus_minutes": walk(end[0]),
        "total_minutes_estimate": best[end] + walk(end[0]),
        "basis": f"Estimate, not a timetable: {a['minutes_per_stop']} min per stop, {a['transfer_minutes']} min per "
                 f"line change, straight-line walk x{a['walk_detour']} at {a['walk_m_per_min']} m/min. Waiting time "
                 "and the walk from home to the first station are not included.",
    }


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
        "shared_bus_lines": sorted(set(n.bus_lines) & set(c.bus_lines)),
        "note": "A shared line serves both places; travel time is only in metro_estimate.",
        "metro_estimate": metro_estimate(n.nearest_stations, c),
    }
    if result["metro_estimate"] is None:
        result["metro_estimate_missing"] = "No metro station on record for one of the two places."
    if not n.bus_lines or not c.bus_lines:
        result["bus_data_missing"] = True
    elif not result["shared_bus_lines"]:
        # an empty list alone was read by the model as "no data"
        result["bus_answer"] = "We have bus data for both places, and no Carris line connects them directly."
    return result


def check(name: str, args: BaseModel) -> str | None:
    if isinstance(args, ListNeighborhoodsArgs) and args.max_room_rent is not None:
        if not 0 < args.max_room_rent <= MAX_RENT:
            return f"max_room_rent must be between 1 and {MAX_RENT} EUR per month."
    return None


@dataclass(frozen=True)
class Tool:
    description: str
    args: type[BaseModel]
    fn: Callable[[Any], dict[str, Any]]


TOOLS: dict[str, Tool] = {
    "list_neighborhoods": Tool(
        "List Lisbon neighborhoods we have data on, optionally filtered by room rent or metro line.",
        ListNeighborhoodsArgs,
        list_neighborhoods,
    ),
    "get_neighborhood": Tool(
        "Get all stored facts about one Lisbon neighborhood, with sources and dates.",
        GetNeighborhoodArgs,
        get_neighborhood,
    ),
    "find_campus": Tool(
        "Find a university campus in the Lisbon area by university, school or campus name; returns its parish and nearest transit.",
        FindCampusArgs,
        find_campus,
    ),
    "direct_routes": Tool(
        "Check which metro and bus lines directly connect a neighborhood and a campus, with no change.",
        DirectRoutesArgs,
        direct_routes,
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


def run_tool(name: str, raw_args: dict[str, Any] | None) -> dict[str, Any]:
    tool = TOOLS.get(name)
    if tool is None:
        return {"error": f"Unknown tool '{name}'. Available: {', '.join(TOOLS)}."}
    try:
        args = tool.args.model_validate(raw_args or {})
    except ValidationError as e:
        problems = "; ".join(f"{'.'.join(map(str, err['loc']))}: {err['msg']}" for err in e.errors())
        return {"error": f"Invalid arguments for {name}: {problems}"}
    if problem := check(name, args):
        return {"error": problem}
    try:
        return tool.fn(args)
    except Exception as e:  # a bug in a tool must not crash the turn
        return {"error": f"{name} failed: {type(e).__name__}"}