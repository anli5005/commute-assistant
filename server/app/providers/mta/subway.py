from provider import Provider, ProviderRouteData, ProviderStopData, ProviderDepartureData, ProviderTimetableData, ProviderTimetableGroupData
from providers.mta.subway_quirks import route_ids_for_stop
from localized_str import LocalizedStr

from collections import defaultdict, deque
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
class MTASubwayTimetable:
    timetable_id: str
    timetable_title: LocalizedStr
    timetable_disposition: str | None
    route_ids: list[str]

    def convert_to_provider_timetable_data(self) -> ProviderTimetableData:
        return ProviderTimetableData(
            timetable_id=self.timetable_id,
            timetable_title=self.timetable_title,
            timetable_disposition=self.timetable_disposition,
            route_ids=self.route_ids,
        )


@dataclass
class MTASubwayTimetableGroup:
    group_id: str
    timetables: list[MTASubwayTimetable]

    group_title: LocalizedStr | None = None

    def convert_to_provider_timetable_group_data(self) -> ProviderTimetableGroupData:
        return ProviderTimetableGroupData(
            group_id=self.group_id,
            group_title=self.group_title,
            timetables=[t.convert_to_provider_timetable_data() for t in self.timetables],
        )

@dataclass
class MTASubwayStop:
    stop_id: str
    stop_name: str
    stop_lat: float
    stop_lon: float

    def get_route_ids(self) -> list[str]:
        return route_ids_for_stop(self.stop_id)

    def vends_uptown_timetable(self) -> bool:
        return True

    def vends_downtown_timetable(self) -> bool:
        return True

    def uptown_title(self) -> LocalizedStr:
        routes = self.get_route_ids()
        if routes == ["GS"]:
            return en("Times Square")
        return en("Uptown")

    def downtown_title(self) -> LocalizedStr:
        routes = self.get_route_ids()
        if routes == ["GS"]:
            return en("Grand Central")
        return en("Downtown")

    def timetable_groups(self) -> list[MTASubwayTimetableGroup]:
        routes = self.get_route_ids()

        timetables = []
        if self.vends_uptown_timetable():
            uptown = MTASubwayTimetable(
                timetable_id=f"{self.stop_id}N",
                timetable_title=self.uptown_title(),
                timetable_disposition="uptown",
                route_ids=routes,
            )
            timetables.append(uptown)
        if self.vends_downtown_timetable():
            downtown = MTASubwayTimetable(
                timetable_id=f"{self.stop_id}S",
                timetable_title=self.downtown_title(),
                timetable_disposition="downtown",
                route_ids=routes,
            )
            timetables.append(downtown)
        
        group = MTASubwayTimetableGroup(
            group_id=self.stop_id,
            timetables=timetables,
        )

        return [group]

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

    @functools.cache
    def transfers(self) -> defaultdict[str, list[str]]:
        transfers = defaultdict(list)
        for row in self.transfers_df.iter_rows(named=True):
            from_stop_id = row["from_stop_id"]
            to_stop_id = row["to_stop_id"]
            transfers[from_stop_id].append(to_stop_id)
        
        return transfers

    @functools.cache
    def get_connected_stops(self, stop_id: str) -> list[str]:
        transfers = self.transfers()
        seen = set()
        queue = deque([stop_id])
        while queue:
            current = queue.popleft()
            if current in seen:
                continue
            seen.add(current)
            for neighbor in transfers.get(current, []):
                if neighbor not in seen:
                    queue.append(neighbor)
        return list(sorted(seen))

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

    def convert_stop_to_provider_data(self, stop: MTASubwayStop) -> ProviderStopData:
        all_stop_ids = self.get_connected_stops(stop.stop_id)
        timetable_groups = [group for stop_id in all_stop_ids for group in self.stops()[stop_id].timetable_groups()]
        
        return ProviderStopData(
            stop_id=stop.stop_id,
            stop_name=en(stop.stop_name),
            stop_lat=stop.stop_lat,
            stop_lon=stop.stop_lon,
            timetable_groups=[group.convert_to_provider_timetable_group_data() for group in timetable_groups],
            default_group_ids=[group.group_id for group in stop.timetable_groups()]
        )

    def get_stops(self) -> list[ProviderStopData]:
        return [self.convert_stop_to_provider_data(stop) for stop in self.stops().values()]

    def get_stop(self, stop_id: str) -> ProviderStopData | None:
        stop = self.stops().get(stop_id)
        return self.convert_stop_to_provider_data(stop) if stop is not None else None

    def get_departures(self, timetable_id: str) -> list[ProviderDepartureData] | None:
        return None