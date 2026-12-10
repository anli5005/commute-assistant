import logging
logging.basicConfig(level=logging.INFO)

import asyncio
from contextlib import asynccontextmanager
from fastapi import FastAPI, Depends, HTTPException
from pathlib import Path
from provider import Provider, ServicePatternDescription
from providers.mta.subway import MTASubwayProvider
from pydantic import BaseModel
from localized_str import LocalizedStr
from typing import Annotated, overload
from whenever import Instant

data_dir = Path(__file__).resolve().parent.parent / "data"
providers: list[Provider] = [
    MTASubwayProvider(data_dir / "mta/gtfs_subway")
]

@asynccontextmanager
async def lifespan(app: FastAPI):
    tasks: list[asyncio.Task] = []
    for provider in providers:
        tasks.append(asyncio.create_task(provider.fetch_loop()))

    yield

    for task in tasks:
        task.cancel()

app = FastAPI(lifespan=lifespan)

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
    timezone: str
    timetable_groups: list[TimetableGroupListing]
    default_group_ids: list[str]


class DepartureListing(BaseModel):
    departure_id: str
    route_id: str

    departure_scheduled_time: Instant | None
    departure_actual_time: Instant | None
    departure_platform: str | None
    departure_service_pattern: ServicePatternDescription | None
    departure_direction: str | None
    departure_headsign: str | None

    is_pending: bool
    is_delayed: bool

    updated_at: Instant | None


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
                timezone=stop.timezone,
                timetable_groups=groups,
                default_group_ids=stop.default_group_ids
            ))

    return stops

def provider_dependency(provider_id: str) -> Provider:
    for provider in providers:
        if provider.provider_id == provider_id:
            return provider

    raise HTTPException(status_code=404, detail=f"Provider with id {provider_id} not found")

PathProvider = Annotated[Provider, Depends(provider_dependency)]

@app.get("/providers/{provider_id}/departures/{timetable_id}")
def get_departures(provider: PathProvider, timetable_id: str) -> list[DepartureListing]:
    departures = provider.get_departures(timetable_id)
    if departures is None:
        raise HTTPException(status_code=404, detail=f"Timetable with id {timetable_id} not found")

    result = []
    for departure in departures:
        result.append(DepartureListing(
            departure_id=departure.departure_id,
            route_id=departure.route_id,
            departure_scheduled_time=departure.departure_scheduled_time,
            departure_actual_time=departure.departure_actual_time,
            departure_platform=departure.departure_platform,
            departure_service_pattern=departure.departure_service_pattern,
            departure_direction=resolve(departure.departure_direction),
            departure_headsign=resolve(departure.departure_headsign),
            is_pending=departure.is_pending,
            is_delayed=departure.is_delayed,
            updated_at=departure.updated_at,
        ))

    return result