"""Pydantic models for the data, tool arguments and structured output."""

from typing import Literal

from pydantic import BaseModel, Field

MetroLine = Literal["blue", "yellow", "green", "red"]
LifestyleTag = Literal[
    "nightlife", "lively", "quiet", "residential", "touristy", "local-traditional", "multicultural", "upscale",
    "student-heavy", "family", "green", "nature", "sporty", "riverside", "beach-access", "hilly", "flat",
]


class Lifestyle(BaseModel):
    """Character of a neighborhood, from the guides in `sources` (reports/Lisbon neighborhood lifestyle notes.md)."""

    note: str
    tags: list[LifestyleTag]
    sources: list[str]
    flags: str | None = None  # what is unverified, for the team


class RentRange(BaseModel):
    min: int
    max: int


class Neighborhood(BaseModel):
    """One row of data/neighborhoods.json. Rents are monthly EUR ranges, bills not included."""

    id: str
    name: str
    aliases: list[str] = []
    parish_id: str | None = None
    rent_room: RentRange | None = None
    rent_studio: RentRange | None = None
    rent_t1: RentRange | None = None
    rent_t2: RentRange | None = None
    sources: list[str] = Field([], description="Keys into _meta.sources")
    price_date: str | None = Field(None, description="YYYY-MM")
    metro_lines: list[MetroLine] = []
    nearest_stations: list[str] = []
    bus_lines: list[str] = Field([], description="Carris bus line numbers serving the neighborhood")
    train_or_bus_notes: str | None = None
    student_notes: str | None = None
    lifestyle: Lifestyle | None = None


class Campus(BaseModel):
    """One row of data/campuses.json: one physical site, not one faculty."""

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
    bus_lines: list[str] = Field([], description="Carris bus line numbers stopping at the campus")


class ListNeighborhoodsArgs(BaseModel):
    max_room_rent: int | None = Field(
        None, description="Only neighborhoods where rooms start at or below this many EUR per month"
    )
    metro_line: MetroLine | None = Field(None, description="Only neighborhoods on this Lisbon Metro line")
    tags: list[LifestyleTag] | None = Field(None, description="Only neighborhoods that have all these lifestyle tags")


class GetNeighborhoodArgs(BaseModel):
    name: str = Field(description="Neighborhood name as the user wrote it, e.g. 'Arroios'")

class FindCampusArgs(BaseModel):
    query: str = Field(description="University, school or campus as the user wrote it, e.g. 'NOVA IMS' or 'IST'")


class DirectRoutesArgs(BaseModel):
    neighborhood: str = Field(description="Neighborhood name, e.g. 'Benfica'")
    campus: str = Field(description="University, school or campus, e.g. 'NOVA IMS'")
