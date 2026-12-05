import json, math
from pathlib import Path
D = Path(__file__).resolve().parent.parent
hoods = json.load(open(D / "neighborhoods.json", encoding="utf-8"))["neighborhoods"]
metro = json.load(open(D / "metro.json", encoding="utf-8"))["stations"]
trains = json.load(open(D / "trains.json", encoding="utf-8"))["stations"]

def km(a, b):
    p1, p2 = math.radians(a[0]), math.radians(b[0])
    h = math.sin((p2-p1)/2)**2 + math.cos(p1)*math.cos(p2)*math.sin(math.radians(b[1]-a[1])/2)**2
    return 12742 * math.asin(math.sqrt(h))

bad = 0
for h in hoods:
    p = (h["lat"], h["lon"])
    msgs = []
    if not (38.45 <= p[0] <= 39.10 and -9.55 <= p[1] <= -8.75):
        msgs.append("OUTSIDE Lisbon box")
    for s in h.get("nearest_stations", []):
        if s in metro and km(p, (metro[s]["lat"], metro[s]["lon"])) > 1.5:
            msgs.append(f"listed metro {s} is {km(p, (metro[s]['lat'], metro[s]['lon'])):.1f} km away")
    for s in h.get("train_stations", []):
        if s in trains and km(p, (trains[s]["lat"], trains[s]["lon"])) > 2.0:
            msgs.append(f"listed train {s} is {km(p, (trains[s]['lat'], trains[s]['lon'])):.1f} km away")
    for o in hoods:
        if o["id"] < h["id"] and km(p, (o["lat"], o["lon"])) < 0.3:
            msgs.append(f"within 300 m of {o['id']} (duplicate point?)")
    if msgs:
        bad += 1
        print(f"CHECK {h['id']:28} {p}  " + "; ".join(msgs))
print(f"\n{len(hoods) - bad}/{len(hoods)} look consistent")