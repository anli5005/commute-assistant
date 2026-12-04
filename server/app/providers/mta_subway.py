from provider import Provider, ProviderRouteData, ProviderStopData, ProviderDepartureData
from localized_str import LocalizedStr

from dataclasses import dataclass
import functools
from pathlib import Path
import polars as pl

routes_schema = pl.Schema({
    "route_id": pl.String(),
    "route_short_name": pl.String(),
    "route_long_name": pl.String(),
})

stop_times_schema = pl.Schema({
    "trip_id": pl.String(),
    "departure_time": pl.String(),
    "stop_id": pl.String(),
})

stops_schema = pl.Schema({
    "stop_id": pl.String(),
    "stop_name": pl.String(),
    "stop_lat": pl.Float64(),
    "stop_lon": pl.Float64(),
    "parent_station": pl.String(),
})

transfers_schema = pl.Schema({
    "from_stop_id": pl.String(),
    "to_stop_id": pl.String(),
})

trips_schema = pl.Schema({
    "route_id": pl.String(),
    "trip_id": pl.String(),
    "service_id": pl.String(),
    "trip_headsign": pl.String(),
    "direction_id": pl.String(),
})

def en(value: str) -> LocalizedStr:
    return LocalizedStr(value=value, language="en")

@dataclass
class MTASubwayStop:
    stop_id: str
    stop_name: str
    stop_lat: float
    stop_lon: float

    def to_provider_data(self) -> ProviderStopData:
        return ProviderStopData(
            stop_id=self.stop_id,
            stop_name=en(self.stop_name),
            stop_lat=self.stop_lat,
            stop_lon=self.stop_lon,
            timetable_groups=[]
        )

class MTASubwayProvider(Provider):
    data_path: Path
    provider_id = "mta-subway"

    routes_df: pl.DataFrame
    stop_times_df: pl.DataFrame
    stops_df: pl.DataFrame
    transfers_df: pl.DataFrame
    trips_df: pl.DataFrame

    def __init__(self, data_path: Path):
        self.data_path = data_path

        self.routes_df = pl.read_csv(data_path / "routes.txt", schema=routes_schema, infer_schema=False, extra_columns="ignore")
        self.stop_times_df = pl.read_csv(data_path / "stop_times.txt", infer_schema=False)
        self.stops_df = pl.read_csv(data_path / "stops.txt", schema=stops_schema, infer_schema=False, extra_columns="ignore")
        self.transfers_df = pl.read_csv(data_path / "transfers.txt", infer_schema=False)
        self.trips_df = pl.read_csv(data_path / "trips.txt", infer_schema=False)

    @functools.cache
    def stops(self) -> dict[str, MTASubwayStop]:
        stops = {}
        for row in self.stops_df.iter_rows(named=True):
            if row["parent_station"]:
                continue

            stop = MTASubwayStop(
                stop_id=row["stop_id"],
                stop_name=row["stop_name"],
                stop_lat=row["stop_lat"],
                stop_lon=row["stop_lon"]
            )
            stops[stop.stop_id] = stop
        
        return stops

    def get_routes(self) -> list[ProviderRouteData]:
        routes = []
        for row in self.routes_df.iter_rows(named=True):
            route_id = row["route_id"]
            short_name = row["route_short_name"]
            long_name = row["route_long_name"]
            if route_id == "SI":
                accessibility_name = None
            elif route_id in ("FX", "6X", "7X"):
                accessibility_name = en(f"{short_name[0]} Express ({long_name})")
                short_name = f"<{short_name[0]}>"
            else:
                accessibility_name = en(f"{short_name} ({long_name})")

            route = ProviderRouteData(
                route_id=route_id,
                route_abbreviation=short_name,
                route_name=en(long_name),
                route_accessibility_name=accessibility_name
            )
            routes.append(route)
        return routes

    def get_stops(self) -> list[ProviderStopData]:
        return [stop.to_provider_data() for stop in self.stops().values()]

    def get_stop(self, stop_id: str) -> ProviderStopData | None:
        stop = self.stops().get(stop_id)
        return stop.to_provider_data() if stop is not None else None

    def get_departures(self, timetable_id: str) -> list[ProviderDepartureData] | None:
        return None