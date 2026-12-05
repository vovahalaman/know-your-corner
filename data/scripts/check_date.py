import zipfile, csv, io, datetime as dt
from pathlib import Path

GTFS = Path(__file__).resolve().parent.parent / "gtfs_pt"
TODAY = dt.date.today()
DAYS = [TODAY + dt.timedelta(d) for d in range(60)]
HOLIDAYS = {dt.date(2026, 12, 8), dt.date(2026, 12, 25), dt.date(2027, 1, 1)}
WD = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]

def rows(z, name):
    return list(csv.DictReader(io.TextIOWrapper(z.open(name), "utf-8-sig"))) if name in z.namelist() else []

def d(s): return dt.datetime.strptime(s, "%Y%m%d").date()

def trips_per_day(path):
    with zipfile.ZipFile(path) as z:
        cal, exc, trips = rows(z, "calendar.txt"), rows(z, "calendar_dates.txt"), rows(z, "trips.txt")
    per_service = {}
    for t in trips:
        per_service[t["service_id"]] = per_service.get(t["service_id"], 0) + 1
    active = {day: set() for day in DAYS}
    for c in cal:
        for day in DAYS:
            if d(c["start_date"]) <= day <= d(c["end_date"]) and c[WD[day.weekday()]] == "1":
                active[day].add(c["service_id"])
    for e in exc:
        day = d(e["date"])
        if day in active:
            (active[day].add if e["exception_type"] == "1" else active[day].discard)(e["service_id"])
    return {day: sum(per_service.get(s, 0) for s in active[day]) for day in DAYS}

feeds = sorted(GTFS.glob("pt_*.zip"))
counts = {f.name: trips_per_day(f) for f in feeds}

print("trips on each weekday (0 = no service):")
print("date        " + " ".join(f.name[3:13].ljust(10) for f in feeds))
for day in DAYS:
    if day.weekday() < 5:
        mark = " holiday" if day in HOLIDAYS else ""
        print(day, " ".join(str(counts[f.name][day]).ljust(10) for f in feeds), mark)

good = [day for day in DAYS if day.weekday() in (1, 2, 3) and day not in HOLIDAYS
        and all(counts[f.name][day] > 0 for f in feeds)]
print("\nUsable Tue-Thu dates (every feed running):", [str(x) for x in good[:10]] or "NONE")