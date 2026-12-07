import re, os, urllib.request, urllib.parse
from pathlib import Path

BASE = "https://api.transitous.org/source-data/processed/"
UA = {"User-Agent": "know-your-corner/0.1 (+https://github.com/vovahalaman/know-your-corner)"}
OUT = Path(__file__).resolve().parent.parent / "gtfs_pt"  # data/gtfs_pt
os.makedirs(OUT, exist_ok=True)

html = urllib.request.urlopen(urllib.request.Request(BASE, headers=UA)).read().decode("utf-8", errors="replace")
WANT = [
    "pt_Metro-Lisboa.gtfs.zip",
    "pt_Carris.gtfs.zip",
    "pt_Carris-Metropolitana.gtfs.zip",
    "pt_Comboios-de-Portugal%28CP%29.gtfs.zip",
    "pt_Fergatus.gtfs.zip",                 # Fertagus (their file name has the typo)
    "pt_Metro-Transportes-do-Sul.gtfs.zip",
    "pt_Transtejo-Soflusa.gtfs.zip",
    "pt_Barreiro.gtfs.zip",
    "pt_Cascais-Pr%C3%B3xima.gtfs.zip",
]
files = [f for f in WANT if f'href="{f}"' in html]
missing = set(WANT) - set(files)
if missing:
    print("NOT FOUND in listing (renamed?):", missing)
lic = sorted(set(re.findall(r'href="([^"]*licen[cs]e[^"]*)"', html, re.I)))
print(f"{len(files)} Portugal feeds; licence files: {lic or 'none in this folder'}")

for name in files + lic:
    out = os.path.join(OUT, urllib.parse.unquote(name))
    if os.path.exists(out):
        print("have ", out); continue
    req = urllib.request.Request(BASE + name, headers=UA)
    with urllib.request.urlopen(req) as r, open(out, "wb") as f:
        f.write(r.read())
    print("saved", out, f"{os.path.getsize(out) / 1e6:.1f} MB")

print("done")