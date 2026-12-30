"""Reads and writes the app's data; the tools go through it."""

import json
import re
import unicodedata
from functools import cache
from pathlib import Path
from typing import Any

from know_your_corner.schemas import Campus, Neighborhood

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


def _key(name: str) -> str:
    plain = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    return " ".join(plain.lower().split())


def _words(text: str) -> set[str]:
    return set(re.findall(r"\w+", _key(text)))


@cache
def _load(file: str) -> dict[str, Any]:
    return json.loads((DATA_DIR / file).read_text(encoding="utf-8"))


@cache
def neighborhoods() -> tuple[Neighborhood, ...]:
    return tuple(Neighborhood.model_validate(r) for r in _load("neighborhoods.json")["neighborhoods"])


def sources() -> dict[str, dict[str, str]]:
    return _load("neighborhoods.json")["_meta"]["sources"]


def city_reference() -> dict[str, Any]:
    return _load("neighborhoods.json")["_meta"]["city_reference"]


def find_neighborhood(name: str) -> Neighborhood | None:
    wanted = _key(name)
    for n in neighborhoods():
        if wanted in {_key(n.name), *map(_key, n.aliases)}:
            return n
    return None


@cache
def campuses() -> tuple[Campus, ...]:
    return tuple(Campus.model_validate(c) for c in _load("campuses.json")["campuses"])


def find_campuses(query: str) -> list[Campus]:
    """Campuses where every word of the query appears in the name, institution or a school."""
    wanted = _words(query)
    if not wanted:
        return []
    return [
        c for c in campuses()
        if any(wanted <= _words(text) for text in (c.name, c.institution, *c.schools))
    ]


@cache
def _commutes() -> tuple[dict[str, Any], dict[tuple[str, str], dict[str, Any]]]:
    data = _load("commutes.json")
    return data["_meta"], {(r["neighborhood_id"], r["campus_id"]): r for r in data["commutes"]}


def commute(neighborhood_id: str, campus_id: str) -> dict[str, Any] | None:
    """Door-to-door time from data/commutes.json (built by data/build_commute_matrix.py), or None."""
    if not (DATA_DIR / "commutes.json").exists():
        return None
    meta, rows = _commutes()
    row = rows.get((neighborhood_id, campus_id))
    if row is None:
        return None
    return {"minutes": row["minutes"], "departure": meta["departure"],
            "method": meta["method"], "source": meta["attribution"]}


def residences() -> dict[str, Any]:
    return _load("residences.json")


def costs() -> dict[str, Any]:
    return _load("costs.json")


def safety() -> dict[str, Any]:
    return _load("safety.json")


def contract_rules() -> dict[str, Any]:
    return _load("contract_rules.json")


def tenant_law() -> dict[str, Any]:
    return _load("tenant_law.json")


_STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "can", "do", "does", "for", "from", "how",
    "i", "if", "in", "is", "it", "me", "my", "of", "on", "or", "the", "to", "what", "when",
    "o", "os", "um", "uma", "de", "da", "do", "das", "dos", "e", "em", "na", "no", "para", "por", "que", "com",
}


def search_tenant_law(query: str, limit: int = 3) -> list[dict[str, Any]]:
    """Offline keyword search over data/tenant_law.json, sorted by relevance."""
    wanted = _words(query) - _STOPWORDS
    if not wanted:
        return []
    article_nums = set(re.findall(r"\b\d{3,4}\b", query))
    scored: list[tuple[int, str, dict[str, Any]]] = []
    for p in tenant_law()["passages"]:
        header = _words(" ".join([p["law"], p["article"], p["title"], *p["topics"]]))
        body = _words(f"{p['summary']} {p['excerpt']}")
        score = 3 * len(wanted & header) + len(wanted & body)
        if article_nums & set(re.findall(r"\b\d{3,4}\b", p["article"])):
            score += 5
        if score > 0:
            scored.append((score, p["id"], p))
    scored.sort(key=lambda item: (-item[0], item[1]))
    return [p for _, _, p in scored[:limit]]
