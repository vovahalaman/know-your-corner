# Agent Tools Reference

All tools live in `know_your_corner/tools.py` and are called through `run_tool(name, raw_args, user_id, confirmed, contract)`. Every tool validates its arguments with Pydantic (`know_your_corner/schemas.py`), returns a JSON-serializable `dict`, and never raises unhandled exceptions (`{"error": ...}` is returned instead).

## Summary

| Tool | Data Source | Login Required | Contract Required | Confirmation (`ASK_FIRST`) | Private in Langfuse |
| :--- | :--- | :---: | :---: | :---: | :---: |
| `list_neighborhoods` | `neighborhoods.json`, `campuses.json`, `commutes.json` | No | No | No | No |
| `get_neighborhood` | `neighborhoods.json`, `campuses.json` | No | No | No | No |
| `find_campus` | `campuses.json` | No | No | No | No |
| `direct_routes` | `neighborhoods.json`, `campuses.json`, `commutes.json` | No | No | No | No |
| `list_residences` | `residences.json`, `neighborhoods.json` | No | No | No | No |
| `get_living_costs` | `costs.json` | No | No | No | No |
| `get_safety_info` | `safety.json`, `neighborhoods.json` | No | No | No | No |
| `save_to_shortlist` | MongoDB (`shortlists`) | Yes | No | No | No |
| `get_shortlist` | MongoDB (`shortlists`), `neighborhoods.json` | Yes | No | No | No |
| `remove_from_shortlist` | MongoDB (`shortlists`) | Yes | No | **Yes** | No |
| `update_profile` | MongoDB (`users`), `campuses.json` | Yes *(hidden from guests)* | No | No | No |
| `forget_profile` | MongoDB (`users`) | Yes *(hidden from guests)* | No | **Yes** | No |
| `analyse_contract` | Attached PDF (`Contract`), `contract_rules.json` | No | **Yes** | No | **Yes** |
| `get_contract_clauses` | Attached PDF (`Contract`) | No | **Yes** | No | **Yes** |
| `search_tenant_law` | `tenant_law.json` | No | No | No | No |

---

## Tool Details

### Neighborhoods, Campuses & Commutes

#### `list_neighborhoods`
List Lisbon-area neighborhoods with optional filters; sorted by shortest commute when `campus` is provided.
- **Arguments (`ListNeighborhoodsArgs`):** `campus: str | None`, `max_room_rent: int | None` (`1..5000`), `metro_line: MetroLine | None`, `tags: list[LifestyleTag] | None`, `no_budget: bool = False`.
- **Validation (`check()`):** Requires `max_room_rent` when `campus` is given unless `no_budget=True`.
- **Returns:** `{"neighborhoods": [...], "campus"?, "commute_source"?, "tags_note"?, "no_rent_data"?, "city_average_room"?}`.

#### `get_neighborhood`
Return full stored facts, sources, dates, and nearby campuses for one neighborhood.
- **Arguments (`GetNeighborhoodArgs`):** `name: str`.
- **Returns:** Full `Neighborhood` fields plus `sources`, `campuses_nearby`, and `campuses_nearby_basis`.

#### `find_campus`
Search university campuses by institution, campus name, or school abbreviation (e.g. `"NOVA IMS"`, `"IST"`).
- **Arguments (`FindCampusArgs`):** `query: str`.
- **Returns:** `{"campuses": [...]}` or `{"error": ...}` listing known institutions.

#### `direct_routes`
Return door-to-door public transport commute time and shared Lisbon Metro lines between a neighborhood and a campus.
- **Arguments (`DirectRoutesArgs`):** `neighborhood: str`, `campus: str` (must match exactly 1 campus).
- **Returns:** `{"neighborhood", "campus", "shared_metro_lines", "commute", "commute_missing"?}`.

#### `list_residences`
List public and private student residences with monthly prices.
- **Arguments (`ListResidencesArgs`):** `max_price: int | None` (`1..5000`), `neighborhood: str | None`.
- **Returns:** `{"residences": [...], "note", "not_included"}`.

#### `get_living_costs`
Return monthly public transport pass prices (including Sub23) and typical utility bill ranges with sources.
- **Arguments (`NoArgs`):** none.
- **Returns:** Contents of `data/costs.json`.

#### `get_safety_info`
Return verified safety facts for Lisbon/Portugal, rental scam warnings, help contacts, and area-type risks for an optional neighborhood. Unverified items (`"verified": false`) are filtered out by `_verified()`. Never ranks neighborhoods.
- **Arguments (`SafetyArgs`):** `neighborhood: str | None`.
- **Returns:** `{"why_no_neighborhood_ranking", "city_and_country", "rental_scams", "get_help", "general_guidance", "neighborhood"?, "area_risks"?, "area_risks_note"?}`.

---

### Shortlist & User Memory (MongoDB — Login Required)

#### `save_to_shortlist`
Save a neighborhood (and optional note) to the logged-in user's shortlist.
- **Arguments (`SaveToShortlistArgs`):** `neighborhood: str`, `note: str | None` (max 200 chars).
- **Returns:** `{"saved": "<Neighborhood Name>"}`.

#### `get_shortlist`
Return the logged-in user's saved neighborhoods enriched with current rents, metro lines, and notes.
- **Arguments (`NoArgs`):** none.
- **Returns:** `{"shortlist": [...]}`.

#### `remove_from_shortlist`
Remove a neighborhood from the user's shortlist. Enforced by `ASK_FIRST`: returns `{"needs_confirmation": ...}` until the user clicks **Yes**.
- **Arguments (`RemoveFromShortlistArgs`):** `neighborhood: str`.
- **Returns:** `{"removed": "<Neighborhood Name>"}` or `{"error": ...}` if not saved.

#### `update_profile`
Remember the logged-in user's `campus`, `budget` (`1..5000`), or `lifestyle` tags across chats. Hidden from guests by `declarations(None)`.
- **Arguments (`UpdateProfileArgs`):** `campus: str | None`, `budget: int | None`, `lifestyle: list[LifestyleTag] | None` (at least one required).
- **Returns:** `{"remembered": {...}}`.

#### `forget_profile`
Delete one or more saved profile fields (`"campus"`, `"budget"`, `"lifestyle"`). Enforced by `ASK_FIRST` and hidden from guests.
- **Arguments (`ForgetProfileArgs`):** `fields: list[ProfileField]` (min length 1).
- **Returns:** `{"forgotten": [...]}`.

---

### Rental Contracts & Portuguese Tenant Law

#### `analyse_contract`
Run the deterministic Portuguese lease rule engine (`know_your_corner/contract.py`) on the attached PDF's extracted `Contract`. Marked in `llm.PRIVATE_TOOLS` so tool results are redacted from Langfuse traces.
- **Arguments (`NoArgs`):** none (receives `contract` from app session state).
- **Returns:** `{"report": "<markdown report>"}`.

#### `get_contract_clauses`
Return plain-English summaries (capped at 500 chars each) of every extracted clause in the attached contract. Marked in `llm.PRIVATE_TOOLS`.
- **Arguments (`NoArgs`):** none (receives `contract` from app session state).
- **Returns:** `{"clauses": [{"clause", "title", "summary"}, ...]}` or `{"error": ...}` if none were extracted.

#### `search_tenant_law`
Offline keyword search over `data/tenant_law.json` (Código Civil, NRAU, DL n.º 160/2006, and Finanças registration/receipts) returning passages with exact article citations and verified Diário da República URLs.
- **Arguments (`SearchTenantLawArgs`):** `query: str` (non-blank), `limit: int = 3` (`1..5`).
- **Returns:** `{"passages": [{"law", "article", "title", "summary", "excerpt", "source_url"}, ...], "checked_on", "disclaimer", "note"?}`.
