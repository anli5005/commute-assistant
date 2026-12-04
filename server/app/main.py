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


class StopListing(BaseModel):
    provider_id: str
    stop_id: str
    stop_name: str | None
    stop_lat: float | None
    stop_lon: float | None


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
            stops.append(StopListing(
                provider_id=provider.provider_id,
                stop_id=stop.stop_id,
                stop_name=resolve(stop.stop_name),
                stop_lat=stop.stop_lat,
                stop_lon=stop.stop_lon,
            ))

    return stops