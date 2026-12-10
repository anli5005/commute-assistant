from dataclasses import dataclass
from enum import StrEnum
from localized_str import LocalizedStr
from pydantic import BaseModel
from typing import Protocol
from whenever import Instant


class ServicePatternStyle(StrEnum):
    LOCAL = "local"
    EXPRESS = "express"
    SEMI_EXPRESS = "semi_express"
    LIMITED_EXPRESS = "limited_express"
    AIRPORT = "airport"


class ServicePatternDescription(BaseModel):
    pattern_style: ServicePatternStyle | None
    pattern_name: LocalizedStr


# e.g. Times Sq-42 St
@dataclass
class ProviderStopData:
    stop_id: str
    stop_name: LocalizedStr | None
    stop_lat: float | None
    stop_lon: float | None
    timezone: str

    timetable_groups: list[ProviderTimetableGroupData]
    default_group_ids: list[str]


# e.g. 1/2/3 platforms at Times Sq
@dataclass
class ProviderTimetableGroupData:
    group_id: str
    group_title: LocalizedStr | None

    timetables: list[ProviderTimetableData]


# e.g. Downtown 1/2/3 at Times Sq
@dataclass
class ProviderTimetableData:
    timetable_id: str
    timetable_title: LocalizedStr | None
    timetable_disposition: str | None

    route_ids: list[str]


# e.g. the 1 train
@dataclass
class ProviderRouteData:
    route_id: str
    route_abbreviation: str
    route_name: LocalizedStr
    route_accessibility_name: LocalizedStr | None


# e.g. the 13:37 uptown 1 at Times Sq
@dataclass
class ProviderDepartureData:
    departure_id: str
    route_id: str

    departure_scheduled_time: Instant | None = None
    departure_actual_time: Instant | None = None
    departure_platform: str | None = None
    departure_service_pattern: ServicePatternDescription | None = None
    departure_direction: LocalizedStr | None = None
    departure_headsign: LocalizedStr | None = None

    is_pending: bool = False
    is_delayed: bool = False

    updated_at: Instant | None = None


class Provider(Protocol):
    provider_id: str

    def get_routes(self) -> list[ProviderRouteData]: ...
    def get_stops(self) -> list[ProviderStopData]: ...
    def get_stop(self, stop_id: str) -> ProviderStopData | None: ...
    def get_departures(self, timetable_id: str) -> list[ProviderDepartureData] | None: ...

    async def fetch_loop(self) -> None: ...