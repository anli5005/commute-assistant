from fastapi import FastAPI
from pathlib import Path
from provider import Provider
from providers.mta_subway import MTASubwayProvider
from pydantic import BaseModel
from localized_str import LocalizedStr
from typing import overload, Union

data_dir = Path(__file__).resolve().parent.parent / "data"
providers: list[Provider] = [
    MTASubwayProvider(data_dir / "mta/gtfs_subway")
]

app = FastAPI()

@overload
def resolve(lstr: LocalizedStr) -> str: ...

@overload
def resolve(lstr: LocalizedStr | None) -> str | None: ...

def resolve(lstr: LocalizedStr | None) -> str | None:
    return lstr.resolve("en") if lstr is not None else None


class RouteListing(BaseModel):
    provider_id: str
    route_id: str
    route_abbreviation: str | None
    route_name: str | None
    route_accessibility_name: str | None


class TimetableListing(BaseModel):
    timetable_id: str
    timetable_title: str | None
    route_ids: list[str]


class TimetableGroupListing(BaseModel):
    group_id: str
    group_title: str | None
    timetables: list[TimetableListing]


class StopListing(BaseModel):
    provider_id: str
    stop_id: str
    stop_name: str | None
    stop_lat: float | None
    stop_lon: float | None
    timetable_groups: list[TimetableGroupListing]
    default_group_ids: list[str]


@app.get("/routes")
def get_routes() -> list[RouteListing]:
    routes = []
    for provider in providers:
        for route in provider.get_routes():
            routes.append(RouteListing(
                provider_id=provider.provider_id,
                route_id=route.route_id,
                route_abbreviation=route.route_abbreviation,
                route_name=resolve(route.route_name),
                route_accessibility_name=resolve(route.route_accessibility_name)
            ))
    return routes


@app.get("/stops")
def get_stops() -> list[StopListing]:
    stops = []
    for provider in providers:
        for stop in provider.get_stops():
            groups = []
            for group in stop.timetable_groups:
                timetables = []
                for timetable in group.timetables:
                    timetables.append(TimetableListing(
                        timetable_id=timetable.timetable_id,
                        timetable_title=resolve(timetable.timetable_title),
                        route_ids=timetable.route_ids
                    ))
                groups.append(TimetableGroupListing(
                    group_id=group.group_id,
                    group_title=resolve(group.group_title),
                    timetables=timetables
                ))

            stops.append(StopListing(
                provider_id=provider.provider_id,
                stop_id=stop.stop_id,
                stop_name=resolve(stop.stop_name),
                stop_lat=stop.stop_lat,
                stop_lon=stop.stop_lon,
                timetable_groups=groups,
                default_group_ids=stop.default_group_ids
            ))

    return stops