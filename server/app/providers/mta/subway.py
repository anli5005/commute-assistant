from provider import Provider, ProviderRouteData, ProviderStopData, ProviderDepartureData, ProviderTimetableData, ProviderTimetableGroupData
from providers.mta.subway_quirks import route_ids_for_stop
from localized_str import LocalizedStr

import asyncio
import aiohttp
from collections import defaultdict, deque
from dataclasses import dataclass
import functools
from google.transit import gtfs_realtime_pb2
import logging
from pathlib import Path
import polars as pl
from whenever import Instant

logger = logging.getLogger(__name__)

routes_schema = pl.Schema({
    "route_id": pl.String(),
    "route_short_name": pl.String(),
    "route_long_name": pl.String(),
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
class MTASubwayDeparture:
    timetable_id: str
    departure_time: Instant | None
    headsign: str | None

    @classmethod
    def from_stop_time_update(cls, update: gtfs_realtime_pb2.TripUpdate.StopTimeUpdate) -> "MTASubwayDeparture":
        departure_time = None
        if update.HasField("departure"):
            departure_time = Instant.from_timestamp(update.departure.time)
        elif update.HasField("arrival"):
            departure_time = Instant.from_timestamp(update.arrival.time)

        headsign = None
        if update.HasField("stop_time_properties"):
            headsign = update.stop_time_properties.stop_headsign
        
        return cls(
            timetable_id=update.stop_id,
            departure_time=departure_time,
            headsign=headsign,
        )


@dataclass
class MTASubwayTrip:
    trip_id: str
    route_id: str
    headsign: str | None
    departures: list[MTASubwayDeparture]

    @classmethod
    def from_trip_update(cls, update: gtfs_realtime_pb2.TripUpdate, stops: dict[str, MTASubwayStop]) -> "MTASubwayTrip":
        trip_id = update.trip.trip_id
        route_id = update.trip.route_id
        
        headsign = None
        if update.HasField("trip_properties"):
            headsign = update.trip_properties.trip_headsign
        elif len(update.stop_time_update) > 0:
            last_stop = update.stop_time_update[-1].stop_id
            if len(last_stop) > 0:
                last_stop = last_stop[:-1]
            if last_stop in stops:
                headsign = stops[last_stop].stop_name
        
        departures = [MTASubwayDeparture.from_stop_time_update(u) for u in update.stop_time_update]

        return cls(
            trip_id=trip_id,
            route_id=route_id,
            headsign=headsign,
            departures=departures,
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
    stops_df: pl.DataFrame
    transfers_df: pl.DataFrame
    trips_df: pl.DataFrame

    realtime_feeds = [
        "https://api-endpoint.mta.info/Dataservice/mtagtfsfeeds/nyct%2Fgtfs-ace",
        "https://api-endpoint.mta.info/Dataservice/mtagtfsfeeds/nyct%2Fgtfs-bdfm",
        "https://api-endpoint.mta.info/Dataservice/mtagtfsfeeds/nyct%2Fgtfs-g",
        "https://api-endpoint.mta.info/Dataservice/mtagtfsfeeds/nyct%2Fgtfs-jz",
        "https://api-endpoint.mta.info/Dataservice/mtagtfsfeeds/nyct%2Fgtfs-nqrw",
        "https://api-endpoint.mta.info/Dataservice/mtagtfsfeeds/nyct%2Fgtfs-l",
        "https://api-endpoint.mta.info/Dataservice/mtagtfsfeeds/nyct%2Fgtfs",
        "https://api-endpoint.mta.info/Dataservice/mtagtfsfeeds/nyct%2Fgtfs-si",
    ]

    realtime_trips: dict[str, MTASubwayTrip] = {}
    timetable_ids_to_trip_ids: dict[str, set[str]] = {}

    tz = "America/New_York"

    def __init__(self, data_path: Path):
        self.data_path = data_path

        self.routes_df = pl.read_csv(data_path / "routes.txt", schema=routes_schema, infer_schema=False, extra_columns="ignore")
        self.stops_df = pl.read_csv(data_path / "stops.txt", schema=stops_schema, infer_schema=False, extra_columns="ignore")
        self.transfers_df = pl.read_csv(data_path / "transfers.txt", schema=transfers_schema, infer_schema=False, extra_columns="ignore")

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
            timezone=self.tz,
            timetable_groups=[group.convert_to_provider_timetable_group_data() for group in timetable_groups],
            default_group_ids=[group.group_id for group in stop.timetable_groups()]
        )

    def get_stops(self) -> list[ProviderStopData]:
        return [self.convert_stop_to_provider_data(stop) for stop in self.stops().values()]

    def get_stop(self, stop_id: str) -> ProviderStopData | None:
        stop = self.stops().get(stop_id)
        return self.convert_stop_to_provider_data(stop) if stop is not None else None

    def get_departures(self, timetable_id: str) -> list[ProviderDepartureData] | None:
        if len(timetable_id) < 1:
            return None
        
        stop = self.stops()[timetable_id[:-1]]
        if not stop:
            return None

        timetable = None
        for group in stop.timetable_groups():
            for t in group.timetables:
                if t.timetable_id == timetable_id:
                    timetable = t
                    break
            if timetable:
                break
        if not timetable:
            return None

        trip_ids = self.timetable_ids_to_trip_ids.get(timetable_id)
        if not trip_ids:
            return []

        departures = []
        for trip_id in trip_ids:
            trip = self.realtime_trips.get(trip_id)
            if not trip:
                continue

            for departure in trip.departures:
                if departure.timetable_id == timetable_id:
                    headsign = None
                    if departure.headsign:
                        headsign = en(departure.headsign)
                    elif trip.headsign:
                        headsign = en(trip.headsign)

                    direction = timetable.timetable_title
                    
                    departures.append(
                        ProviderDepartureData(
                            departure_id=f"{trip.trip_id}-{timetable_id}",
                            route_id=trip.route_id,
                            departure_actual_time=departure.departure_time,
                            departure_direction=direction,
                            departure_headsign=headsign,
                        )
                    )

        departures.sort(key=lambda d: d.departure_actual_time or d.departure_scheduled_time)
        
        return departures


    async def fetch_feed(self, session: aiohttp.ClientSession, feed_url: str) -> gtfs_realtime_pb2.FeedMessage | None:
        try:
            async with session.get(feed_url) as response:
                if response.status == 200:
                    feed = gtfs_realtime_pb2.FeedMessage()
                    feed.ParseFromString(await response.read())
                    return feed
        except Exception as e:
            logger.error(f"Failed to fetch feed {feed_url}: {e}")
        return None

    async def fetch_loop(self) -> None:
        while True:
            async with aiohttp.ClientSession() as session:
                tasks = [self.fetch_feed(session, feed) for feed in self.realtime_feeds]
                results = await asyncio.gather(*tasks, return_exceptions=True)
                logger.info("Fetched feeds")

            trips = {}
            trip_index = {}

            for feed in results:
                if isinstance(feed, gtfs_realtime_pb2.FeedMessage):
                    try:
                        for entity in feed.entity:
                            if entity.HasField("trip_update"):
                                update = entity.trip_update
                                trip = MTASubwayTrip.from_trip_update(update, self.stops())
                                trips[trip.trip_id] = trip
                                for departure in trip.departures:
                                    if departure.timetable_id not in trip_index:
                                        trip_index[departure.timetable_id] = set()
                                    trip_index[departure.timetable_id].add(trip.trip_id)
                    except Exception as e:
                        logger.error(f"Failed to process feed: {e}")

            logger.info(f"Fetched {len(trips)} trips")
            self.realtime_trips = trips
            self.timetable_ids_to_trip_ids = trip_index

            await asyncio.sleep(15)