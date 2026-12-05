"""Build data/commutes.json: neighbourhood -> campus public-transport times with r5py."""
import sys
sys.argv += ["--max-memory", "6G"]          # must be set BEFORE importing r5py (Java heap)

import argparse, datetime as dt, json
from pathlib import Path

import geopandas as gpd
from shapely.geometry import Point
import r5py

HERE = Path(__file__).resolve().parent
DATA = HERE if (HERE / "neighborhoods.json").exists() else HERE.parent   # works from data/ or data/scripts/
GTFS_DIR = DATA / "gtfs_pt"            # where download_gtfs.py and check_date.py put the feeds
OSM = DATA / "lisbon.osm.pbf"


def points(items, kind):
    rows = [{"id": i["id"], "geometry": Point(i["lon"], i["lat"])}
            for i in items if i.get("lat") is not None]
    skipped = [i["id"] for i in items if i.get("lat") is None]
    if skipped:
        print(f"WARNING: {len(skipped)} {kind} without coordinates skipped: {skipped}")
    return gpd.GeoDataFrame(rows, crs="EPSG:4326")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", default="2026-12-09", help="weekday covered by ALL feeds (see check_dates.py)")
    ap.add_argument("--start", default="08:00")
    ap.add_argument("--window", type=int, default=60, help="minutes of departures sampled")
    ap.add_argument("--out", default=str(DATA / "commutes.json"))
    a, _ = ap.parse_known_args()  # sys.argv also carries --max-memory for r5py

    for p in [DATA / "neighborhoods.json", DATA / "campuses.json", OSM]:
        if not p.exists():
            sys.exit(f"missing file: {p}")
    feeds = sorted(str(p) for p in GTFS_DIR.glob("pt_*.zip"))
    if not feeds:
        sys.exit(f"no GTFS zips in {GTFS_DIR}")

    hoods = json.load(open(DATA / "neighborhoods.json", encoding="utf-8"))["neighborhoods"]
    camps = json.load(open(DATA / "campuses.json", encoding="utf-8"))["campuses"]
    origins, dests = points(hoods, "neighborhoods"), points(camps, "campuses")

    print(f"building network from {OSM.name} + {len(feeds)} GTFS feeds (first run takes a few minutes)...")
    network = r5py.TransportNetwork(str(OSM), feeds)

    departure = dt.datetime.fromisoformat(f"{a.date}T{a.start}")
    ttm = r5py.TravelTimeMatrix(
        network,
        origins=origins,
        destinations=dests,
        departure=departure,
        departure_time_window=dt.timedelta(minutes=a.window),
        percentiles=[50],
        transport_modes=[r5py.TransportMode.TRANSIT, r5py.TransportMode.WALK],
    )
    df = ttm.reset_index() if "from_id" not in ttm.columns else ttm
    print("result columns:", list(df.columns))
    p50 = "travel_time_p50" if "travel_time_p50" in df.columns else "travel_time"

    rows, unreachable = [], []
    for rec in df.to_dict("records"):
        v = rec.get(p50)
        if v is None or v != v:                       # None or NaN
            unreachable.append([rec["from_id"], rec["to_id"]])
            continue
        rows.append({
            "neighborhood_id": rec["from_id"],
            "campus_id": rec["to_id"],
            "minutes": int(v),
        })

    out = {
        "_meta": {
            "computed_on": dt.date.today().isoformat(),
            "departure": f"{a.date} {a.start} + {a.window} min window (median)",
            "router": f"r5py {r5py.__version__}",
            "feeds": [Path(f).name for f in feeds],
            "method": "Door-to-door public transport + walking, including waiting at stops. Neighbourhood point = neighborhoods.json lat/lon.",
            "unreachable_within_limit": unreachable,
            "attribution": "Timetables via Transitous",  # app.py shows the full Transitous / OpenStreetMap credit
        },
        "commutes": sorted(rows, key=lambda x: (x["neighborhood_id"], x["minutes"])),
    }
    Path(a.out).write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{len(rows)} commutes written, {len(unreachable)} unreachable -> {a.out}")

    for nid, cid in [("arroios", "ulisboa-ist-alameda"), ("cais-do-sodre", "nova-sbe"),
                     ("alfama", "nova-campolide"), ("almada", "nova-fct")]:
        hit = next((x for x in rows if x["neighborhood_id"] == nid and x["campus_id"] == cid), None)
        print(f"  {nid:15} -> {cid:22} {hit['minutes'] if hit else 'n/a'} min")


if __name__ == "__main__":
    main()