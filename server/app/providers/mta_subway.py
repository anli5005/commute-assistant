from provider import Provider, ProviderRouteData, ProviderStopData, ProviderDepartureData, ProviderTimetableData, ProviderTimetableGroupData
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
        id = self.stop_id
        routes = []

        if id.startswith("1"):
            routes.append("1")
            if id in ("120", "123", "127", "128", "132", "137"):
                routes.extend(["2", "3"])
        
        if id.startswith("2"):
            if id <= "247":
                routes.append("2")
                if id >= "213" and id <= "222":
                    routes.append("5")
                if id >= "224" and id <= "239":
                    routes.append("3")
                if id in ("234", "235", "239"):
                    routes.extend(["4", "5"])
                if id >= "241":
                    routes.append("5")
            else:
                routes.append("3")
                if id == "250":
                    routes.append("4")
        
        if id.startswith("3"):
            routes.append("3")
        
        if id.startswith("4"):
            routes.append("4")
            if id >= "416" and id <= "423":
                routes.append("5")

        if id.startswith("5"):
            routes.append("5")

        if id.startswith("6"):
            routes.append("6")
            if id >= "601" and id <= "608":
                routes.append("6X")
            if id in ("613", "619"):
                routes.append("6X")
            if id in ("621", "626", "629", "631", "635", "640"):
                routes = ["4", "5", "6"]

        if id.startswith("7"):
            routes.append("7")
            if id in ("701", "702", "707"):
                routes.append("7X")
            if id >= "710" and id <= "718":
                routes.append("7X")

        if id.startswith("9"):
            routes.append("GS")

        if id.startswith("A"):
            if id >= "A09" and id <= "A55":
                if id in ("A09", "A27", "A28", "A31", "A32", "A34"):
                    routes.append("A")
                if id >= "A36" and id <= "A42":
                    routes.append("A")
                if id in ("A46", "A48", "A51", "A55"):
                    routes.append("A")
                if id in ("A15", "A24"):
                    routes.extend(["A", "C", "B", "D"])
                else:
                    if id >= "A14" and id <= "A24":
                        routes.append("B")
                    routes.append("C")
                if id >= "A25" and id <= "A34":
                    routes.append("E")
                if id == "A41":
                    routes.append("F")
                if id == "A42":
                    routes.append("G")
            else:
                routes.append("A")

        if id.startswith("B"):
            if id >= "B06" and id <= "B10":
                routes.append("M")
            if id >= "B12" and id <= "B23":
                routes.append("D")
            if id == "B08":
                routes.append("Q")

        if id.startswith("D"):
            if id in ("D18", "D19"): 
                routes.extend(["F", "M"])
            elif id <= "D22":
                if id >= "D03":
                    routes.append("B")
                routes.append("D")
                if id == "D14":
                    routes.append("E")
                if id in ("D15", "D16", "D17", "D20", "D21"):
                    routes.extend(["F", "M"])
            else:
                if id in ("D24", "D25", "D26", "D28", "D31", "D35", "D39", "D40"):
                    routes.append("B")
                if id == "D42":
                    routes.append("F")
                if id == "D43":
                    routes.extend(["D", "F", "N"])
                routes.append("Q")

        if id.startswith("E"):
            routes.append("E")

        if id.startswith("F"):
            if id in ("F06", "F09", "F11", "F12"):
                routes.append("E")
            routes.append("F")
            if id >= "F20" and id <= "F27":
                routes.append("G")

        if id.startswith("G"):
            if id >= "G22":
                routes.append("G")
            else:
                if id >= "G05" and id <= "G06":
                    routes.extend(["E", "J", "Z"])
                if id == "G07":
                    routes.append("E")
                if id in ("G08", "G14", "G21"):
                    routes.extend(["E", "F"])
                if id >= "G08" and id <= "G20":
                    routes.extend(["M", "R"])
                if id == "G21":
                    routes.append("R")

        if id.startswith("H"):
            if id <= "H11":
                routes.append("A")
            if id == "H04" or id >= "H12":
                routes.append("H")

        if id.startswith("J"):
            routes.append("J")
            if id in ("J12", "J14", "J15", "J18", "J20", "J21", "J23", "J24", "J27", "J28", "J30"):
                routes.append("Z")

        if id.startswith("L"):
            routes.append("L")

        if id.startswith("M"):
            if id >= "M11":
                routes.append("J")
            if id == "M11" or id >= "M16":
                routes.append("Z")
            if id <= "M18":
                routes.append("M")

        if id.startswith("N"):
            routes.append("N")

        if id.startswith("Q"):
            if id == "Q01":
                routes.append("N")
            routes.append("Q")

        if id.startswith("R"):
            has_n = False
            has_q = False
            has_r = False
            has_w = False

            if id <= "R09":
                has_n = True
                has_w = True

            if id >= "R10" and id <= "R17":
                has_n = True
                has_r = True
                has_w = True

            if id in ("R14", "R16", "R17"):
                has_q = True

            if id >= "R18" and id <= "R19":
                has_n = True
                has_w = True

            if id == "R20":
                has_n = True
                has_q = True
                has_r = True
                has_w = True

            if id >= "R21" and id <= "R27":
                has_r = True
                has_w = True

            if id >= "R28":
                has_r = True

            if id == "R30":
                routes.append("B")
                has_q = True

            if id in ("R31", "R36"):
                routes.append("D")
                has_n = True

            if id == "R41":
                has_n = True

            if has_n:
                routes.append("N")
            if has_q:
                routes.append("Q")
            if has_r:
                routes.append("R")
            if has_w:
                routes.append("W")

        if id.startswith("S"):
            if id <= "S04":
                routes.append("FS")
            else:
                routes.append("SI")

        return routes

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