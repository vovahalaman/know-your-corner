"""Pydantic models for the data, tool arguments and structured output."""

from typing import Literal

from pydantic import BaseModel, Field

MetroLine = Literal["blue", "yellow", "green", "red"]
LifestyleTag = Literal[
    "nightlife", "lively", "quiet", "residential", "touristy", "local-traditional", "multicultural", "upscale",
    "student-heavy", "family", "green", "nature", "sporty", "riverside", "beach-access", "hilly", "flat",
]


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


class ListResidencesArgs(BaseModel):
    max_price: int | None = Field(None, description="Only residences whose cheapest option is at or below this many EUR per month")
    neighborhood: str | None = Field(None, description="Only residences in this neighborhood, e.g. 'Benfica'")


class SafetyArgs(BaseModel):
    neighborhood: str | None = Field(None, description="Neighborhood the user asks about, e.g. 'Alfama'; omit for general questions")


class NoArgs(BaseModel):
    pass
