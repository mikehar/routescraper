"""Export routes to PostgreSQL database."""
import re
from datetime import datetime
from typing import List, Tuple

from models import Route, Waypoint
from database.repository import RouteRepository


class PostgresExporter:
    """Export routes to PostgreSQL database with PostGIS."""

    def __init__(self):
        self.repo = RouteRepository()

    def export(self, route: Route, trip_id: str = None) -> str:
        """
        Export a route to the database.

        Args:
            route: The route to export
            trip_id: Optional trip ID (will be generated from name if not provided)

        Returns:
            The trip ID used
        """
        # Generate trip ID if not provided
        if trip_id is None:
            trip_id = self._generate_trip_id(route.name)

        print(f"Exporting to database: {trip_id}")

        # Get attribution info
        source_url = route.attribution.source_url if route.attribution else None
        source_name = route.attribution.source_name if route.attribution else None
        author = route.attribution.author if route.attribution else None

        # Save trip
        self.repo.save_trip(
            trip_id=trip_id,
            name=route.name,
            description=route.description,
            total_distance_nm=route.total_distance_nm,
            total_days=len(set(wp.attribution.source_url for wp in route.waypoints if wp.attribution)) if route.waypoints else None,
            source_url=source_url,
            source_name=source_name,
            author=author,
        )

        # Save waypoints and collect IDs for route linking
        route_waypoint_ids = []
        route_count = 0
        route_existing = 0

        for i, wp in enumerate(route.waypoints):
            waypoint_model, is_new = self._save_waypoint(
                waypoint=wp,
                is_route_waypoint=True,
            )
            route_waypoint_ids.append((waypoint_model.id, i + 1))
            if is_new:
                route_count += 1
            else:
                route_existing += 1

        # Save POI waypoints (if any)
        poi_count = 0
        poi_existing = 0
        if hasattr(route, 'poi_waypoints') and route.poi_waypoints:
            for i, wp in enumerate(route.poi_waypoints):
                waypoint_model, is_new = self._save_waypoint(
                    waypoint=wp,
                    is_route_waypoint=False,
                )
                if is_new:
                    poi_count += 1
                else:
                    poi_existing += 1

        # Create route record and link waypoints
        route_model = self.repo.save_route(
            name=route.name,
            trip_id=trip_id,
            day_number=None,  # Full trip route
            description=route.description,
            distance_nm=route.total_distance_nm,
        )

        # Link waypoints to route
        for waypoint_id, sequence in route_waypoint_ids:
            self.repo.link_waypoint_to_route(route_model.id, waypoint_id, sequence)

        existing_msg = f" ({route_existing + poi_existing} existing reused)" if (route_existing + poi_existing) > 0 else ""
        print(f"Database export complete: {route_count} new route waypoints, {poi_count} new POI waypoints{existing_msg}")
        print(f"Route created: ID {route_model.id} with {len(route_waypoint_ids)} waypoints linked")
        return trip_id

    def export_trip(self, trip, trip_id: str = None) -> str:
        """
        Export a MultiDayTrip to the database.

        For slowboat.com trips:
        - One trip = one route
        - Each day's destination = one waypoint in the route
        - POIs are saved separately (not part of the route)

        Args:
            trip: MultiDayTrip object
            trip_id: Optional trip ID

        Returns:
            The trip ID used
        """
        # Generate trip ID if not provided
        if trip_id is None:
            trip_id = self._generate_trip_id(trip.name)

        print(f"Exporting trip to database: {trip_id}")

        # Get attribution info
        source_url = trip.attribution.source_url if trip.attribution else None
        source_name = trip.attribution.source_name if trip.attribution else None
        author = trip.attribution.author if trip.attribution else None

        # Save trip metadata
        self.repo.save_trip(
            trip_id=trip_id,
            name=trip.name,
            description=None,
            total_distance_nm=trip.total_distance_nm,
            total_days=len(trip.days),
            source_url=source_url,
            source_name=source_name,
            author=author,
        )

        # Track stats
        waypoint_count = 0
        waypoint_existing = 0
        poi_count = 0
        poi_existing = 0

        # Collect waypoint IDs for the single route (one waypoint per day destination)
        route_waypoint_ids: List[Tuple[int, int]] = []
        seen_waypoint_ids = set()  # Avoid duplicates in route
        sequence = 0

        for day in trip.days:
            # Save day summary (for reference/metadata)
            self.repo.save_day(
                trip_id=trip_id,
                day_number=day.day_number,
                url=day.url,
                title=day.title,
                start_location=day.start_location,
                start_location_type=None,
                end_location=day.end_location,
                end_location_type=None,
                summary=day.summary,
                highlights=day.highlights if day.highlights else None,
                distance_nm=day.distance_nm,
                weather_conditions=None,
            )

            # Save route waypoints (day destinations) - these become the route
            for wp in day.route_waypoints:
                waypoint_model, is_new = self._save_waypoint(
                    waypoint=wp,
                    is_route_waypoint=True,
                )
                # Only add to route if not already there (avoid duplicates)
                if waypoint_model.id not in seen_waypoint_ids:
                    sequence += 1
                    route_waypoint_ids.append((waypoint_model.id, sequence))
                    seen_waypoint_ids.add(waypoint_model.id)

                if is_new:
                    waypoint_count += 1
                else:
                    waypoint_existing += 1

            # Save POI waypoints (not part of route, just reference data)
            for wp in day.poi_waypoints:
                waypoint_model, is_new = self._save_waypoint(
                    waypoint=wp,
                    is_route_waypoint=False,
                )
                if is_new:
                    poi_count += 1
                else:
                    poi_existing += 1

        # Create ONE route for the entire trip
        if route_waypoint_ids:
            route = self.repo.save_route(
                name=trip.name,
                trip_id=trip_id,
                day_number=None,
                description=f"{len(trip.days)}-day voyage",
                distance_nm=trip.total_distance_nm,
            )
            for waypoint_id, seq in route_waypoint_ids:
                self.repo.link_waypoint_to_route(route.id, waypoint_id, seq)

            print(f"Route created: {route.name} with {len(route_waypoint_ids)} waypoints")

        existing_msg = f" ({waypoint_existing + poi_existing} existing reused)" if (waypoint_existing + poi_existing) > 0 else ""
        print(f"Database export complete: {len(trip.days)} days, {waypoint_count} new waypoints, {poi_count} new POIs{existing_msg}")
        return trip_id

    def export_waypoints_only(self, data) -> None:
        """
        Export only waypoints/POIs to the database.

        No trip, day, or route records are created - just the POIs.

        Args:
            data: Either a MultiDayTrip or a Route object
        """
        print("Exporting waypoints only (no trip/route records)...")

        new_count = 0
        existing_count = 0

        # Check if it's a MultiDayTrip or Route
        if hasattr(data, 'days'):
            # MultiDayTrip - collect all waypoints from all days
            for day in data.days:
                # Route waypoints
                for wp in day.route_waypoints:
                    _, is_new = self._save_waypoint(wp, is_route_waypoint=True)
                    if is_new:
                        new_count += 1
                    else:
                        existing_count += 1

                # POI waypoints
                for wp in day.poi_waypoints:
                    _, is_new = self._save_waypoint(wp, is_route_waypoint=False)
                    if is_new:
                        new_count += 1
                    else:
                        existing_count += 1
        else:
            # Route object
            for wp in data.waypoints:
                _, is_new = self._save_waypoint(wp, is_route_waypoint=True)
                if is_new:
                    new_count += 1
                else:
                    existing_count += 1

            # POI waypoints if present
            if hasattr(data, 'poi_waypoints') and data.poi_waypoints:
                for wp in data.poi_waypoints:
                    _, is_new = self._save_waypoint(wp, is_route_waypoint=False)
                    if is_new:
                        new_count += 1
                    else:
                        existing_count += 1

        existing_msg = f" ({existing_count} existing reused)" if existing_count > 0 else ""
        print(f"Waypoints export complete: {new_count} new waypoints added{existing_msg}")

    def _save_waypoint(
        self,
        waypoint: Waypoint,
        is_route_waypoint: bool = False,
    ) -> Tuple:
        """
        Save a single waypoint/POI to the database.

        Returns:
            Tuple of (POIModel, is_new)
        """
        # Extract attribution
        source_url = waypoint.attribution.source_url if waypoint.attribution else None
        source_name = waypoint.attribution.source_name if waypoint.attribution else None
        author = waypoint.attribution.author if waypoint.attribution else None
        retrieved_at = waypoint.attribution.retrieved_at if waypoint.attribution else None

        return self.repo.save_poi(
            name=waypoint.name,
            latitude=waypoint.latitude,
            longitude=waypoint.longitude,
            poi_type="waypoint",
            waypoint_type=waypoint.waypoint_type,
            is_route_waypoint=is_route_waypoint,
            notes=waypoint.notes,
            source_url=source_url,
            source_name=source_name,
            author=author,
            retrieved_at=retrieved_at,
        )

    def _generate_trip_id(self, name: str) -> str:
        """Generate a trip ID from the name."""
        # Convert to lowercase, replace spaces with hyphens, remove special chars
        trip_id = name.lower()
        trip_id = re.sub(r'[^a-z0-9\s-]', '', trip_id)
        trip_id = re.sub(r'\s+', '-', trip_id)
        trip_id = re.sub(r'-+', '-', trip_id)
        return trip_id.strip('-')

    def close(self):
        """Close the database connection."""
        self.repo.close()
