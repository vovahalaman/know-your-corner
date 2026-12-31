"""Pydantic models for the data, tool arguments and structured output."""

from typing import Literal

from pydantic import BaseModel, Field

MetroLine = Literal["blue", "yellow", "green", "red"]
LifestyleTag = Literal[
    "nightlife", "lively", "quiet", "residential", "touristy", "local-traditional", "multicultural", "upscale",
    "student-heavy", "family", "green", "nature", "sporty", "riverside", "beach-access", "hilly", "flat",
]

ProfileField = Literal["campus", "budget", "lifestyle"]


class Lifestyle(BaseModel):
    note: str
    tags: list[LifestyleTag]
    sources: list[str]
    flags: str | None = None  # what is unverified, for the team


class RentRange(BaseModel):
    min: int
    max: int


class Neighborhood(BaseModel):
    id: str
    name: str
    aliases: list[str] = []
    municipality: str = "Lisboa"
    parish_id: str | None = None
    lat: float | None = None
    lon: float | None = None
    rent_room: RentRange | None = None
    rent_room_avg: int | None = Field(None, description="Single published average (EUR/month), when no range exists")
    rent_studio: RentRange | None = None
    rent_t1: RentRange | None = None
    rent_t2: RentRange | None = None
    sources: list[str] = Field([], description="Keys into _meta.sources")
    price_date: str | None = Field(None, description="YYYY-MM")
    metro_lines: list[MetroLine] = []
    nearest_stations: list[str] = []
    train_stations: list[str] = Field([], description="Train, light-rail and ferry stations, names as in data/trains.json")
    train_or_bus_notes: str | None = None
    student_notes: str | None = None
    lifestyle: Lifestyle | None = None


class Campus(BaseModel):
    id: str
    institution: str
    name: str
    schools: list[str] = []
    address: str
    municipality: str
    lat: float | None = None
    lon: float | None = None
    parish_id: str | None = None
    nearest_transit: list[str] = []
    metro_lines: list[MetroLine] = Field([], description="Metro lines at the campus's nearest stations")
    metro_stations: list[str] = Field([], description="Nearest metro stations, names as in data/metro.json")
    train_stations: list[str] = Field([], description="Train, light-rail and ferry stations, names as in data/trains.json")


RedFlagKind = Literal[
    "undefined_fees", "entry_without_notice", "short_deadline_loses_rights",
    "rules_changeable_by_landlord", "belongings_abandoned", "missing_annex",
]


class Clause(BaseModel):
    number: str | None = Field(description=(
        "The clause number in digits, e.g. '9' for 'Cláusula Nona' or 'Ninth Clause'; null if there is none"
    ))
    title: str = Field(description="A few words on what it is about, e.g. 'Guests' or 'Deposit return'")
    summary: str = Field(description=(
        "What the clause says, in plain English, keeping every amount, deadline, condition, permission and ban. "
        "Where it doesn't say what a payment is for, say so. In a contract in two languages, include what only one version says"
    ))
    # Per clause, not one list for the whole contract: in a long contract the model skipped most of them.
    risks: list[RedFlagKind] = Field(description=(
        "Every one of these that a paragraph of this clause says; empty if none. "
        "undefined_fees: a payment whose purpose or amount isn't stated, e.g. a paragraph that has the tenant pay a "
        "sum at signing without saying what it is for, or costs 'to be agreed'; "
        "entry_without_notice: the landlord or their staff may enter or inspect the room with no notice mentioned, while the "
        "tenant is away, or without the tenant being able to object; "
        "short_deadline_loses_rights: the tenant loses a right if they don't act within a few hours or days; "
        "rules_changeable_by_landlord: the tenant must follow rules that the landlord may still set, change or communicate during "
        "the contract; "
        "belongings_abandoned: belongings left behind count as abandoned or can be thrown away at once, without a warning; "
        "missing_annex: it refers to an annex that isn't in the document, other than an inventory"
    ))


class Contract(BaseModel):
    is_rental_contract: bool = Field(description="False if the document is not a rental contract")
    monthly_rent: float | None = Field(description="Monthly rent in EUR")
    deposit: float | None = Field(description="Total security deposit (caução) in EUR, without rent paid in advance")
    advance_rent_months: int | None = Field(description="Months of rent paid in advance at the start, besides the first month")
    start_date: str | None = Field(description="YYYY-MM-DD")
    end_date: str | None = Field(description="YYYY-MM-DD, the end of the initial term")
    tenant_notice_days: int | None = Field(description="Days of notice the tenant must give to leave before the end")
    late_fee_percent: float | None = Field(description="Penalty for paying rent late, in percent of the rent owed")
    late_fee_grace_days: int | None = Field(description="Days of delay before the late-payment penalty applies, only if the contract gives a number; else null")
    tenant_min_stay_months: float | None = Field(description=(
        "Months from the start during which the tenant may not leave early, e.g. 4 for 'a third of the term' of a 12-month contract"
    ))
    renews: bool | None = Field(description="False if the contract says it ends on its end date without renewing")
    tenant_nonrenewal_notice_days: int | None = Field(description="Days of notice the tenant must give to stop the contract renewing")
    landlord_nonrenewal_notice_days: int | None = Field(description="Days of notice the landlord must give to stop the contract renewing")
    rent_increase_percent_per_year: float | None = Field(description="Fixed yearly rent increase in percent, if the contract sets one")
    landlord_is_owner: bool | None = Field(description="False if the person renting out the room is not the owner (subletting)")
    sublet_written_authorization: bool | None = Field(description="True if the owner's written permission to sublet is stated or attached")
    bills_included: bool | None = Field(description="True if the rent includes electricity, gas and water bills, even up to a limit")
    bills_limit: float | None = Field(description="EUR per person per month up to which the bills are included; null if no limit is stated")
    states_temporary_reason: bool = Field(description=(
        "The contract says the stay is temporary for a stated reason, such as studies, work or tourism (fins transitórios)"
    ))
    has_both_parties: bool = Field(description="Names and tax numbers (NIF/NIPC) of landlord and tenant are stated")
    has_address: bool = Field(description="The full address of the property is stated")
    has_licence: bool = Field(description="A licença de utilização number is stated")
    has_rent_due_day: bool = Field(description="The day the rent is due is stated")
    mentions_receipts: bool = Field(description="Rent receipts or registration with Finanças are mentioned")
    has_inventory: bool = Field(description=(
        "True if an inventory or condition report listing the items appears anywhere in the document, "
        "e.g. as an annex at the end; False if it is only mentioned. A list of prices for lost or damaged items isn't an inventory"
    ))
    two_language_versions: bool = Field(description="The contract is written in two languages, e.g. Portuguese and English")
    price_list: list[str] = Field(description=(
        "Every line of a price list or table of fines, with its price, e.g. 'Lost bedroom key: €40'; empty if there is none"
    ))
    clauses: list[Clause] = Field(description="Every clause, annex and house rule, in order; once each, also when it is in two languages")


class ListNeighborhoodsArgs(BaseModel):
    campus: str | None = Field(None, description="Where the user studies, e.g. 'NOVA IMS'; adds commute times, shortest first")
    max_room_rent: int | None = Field(
        None, description="Only neighborhoods where rooms start at or below this many EUR per month"
    )
    metro_line: MetroLine | None = Field(None, description="Only neighborhoods on this Lisbon Metro line")
    tags: list[LifestyleTag] | None = Field(None, description="Only neighborhoods that have all these lifestyle tags")
    no_budget: bool = Field(False, description=(
        "True only if the user said money isn't a problem, they don't know their budget, or they want no budget filter"
    ))


class GetNeighborhoodArgs(BaseModel):
    name: str = Field(description="Neighborhood name as the user wrote it, e.g. 'Arroios'")

class FindCampusArgs(BaseModel):
    query: str = Field(description="University, school or campus as the user wrote it, e.g. 'NOVA IMS' or 'IST'")


class DirectRoutesArgs(BaseModel):
    neighborhood: str = Field(description="Neighborhood name, e.g. 'Benfica'")
    campus: str = Field(description="University, school or campus, e.g. 'NOVA IMS'")


class CompareNeighborhoodsArgs(BaseModel):
    neighborhoods: list[str] = Field(
        min_length=2, max_length=3, description="The two or three neighborhoods to compare, e.g. ['Arroios', 'Benfica']"
    )
    campus: str | None = Field(None, description="Where the user studies, e.g. 'NOVA IMS'; adds commute times")
    max_room_rent: int | None = Field(None, description="The user's budget in EUR per month, if they stated one; adds budget_fit")


class ListResidencesArgs(BaseModel):
    max_price: int | None = Field(None, description="Only residences whose cheapest option is at or below this many EUR per month")
    neighborhood: str | None = Field(None, description="Only residences in this neighborhood, e.g. 'Benfica'")


class SafetyArgs(BaseModel):
    neighborhood: str | None = Field(None, description="Neighborhood the user asks about, e.g. 'Alfama'; omit for general questions")


class SaveToShortlistArgs(BaseModel):
    neighborhood: str = Field(description="Neighborhood to save, e.g. 'Benfica'")
    note: str | None = Field(None, max_length=200, description="Short reason in the user's words, e.g. 'cheap, close to IMS'")


class RemoveFromShortlistArgs(BaseModel):
    neighborhood: str = Field(description="Neighborhood to remove, e.g. 'Benfica'")


class UpdateProfileArgs(BaseModel):
    campus: str | None = Field(None, description="Where the user studies, as they wrote it, e.g. 'NOVA IMS'")
    budget: int | None = Field(None, description="The most the user wants to pay for rent, in EUR per month")
    lifestyle: list[LifestyleTag] | None = Field(None, description="Every lifestyle tag the user wants; replaces the old ones")


class ForgetProfileArgs(BaseModel):
    fields: list[ProfileField] = Field(min_length=1, description="What to forget")


class NoArgs(BaseModel):
    pass
