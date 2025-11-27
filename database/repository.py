"""Data access layer for route storage."""
from datetime import datetime
from typing import Optional, List

from sqlalchemy import func, text
from sqlalchemy.orm import Session
from geoalchemy2.functions import ST_DWithin, ST_MakePoint, ST_Distance

from .models import TripModel, DayModel, POIModel, WaypointModel, RouteModel, RouteWaypointModel
from .connection import session_scope


class RouteRepository:
    """Repository for managing trips, days, and waypoints."""

    def __init__(self, session: Optional[Session] = None):
        """Initialize with optional session (creates new if not provided)."""
        self._session = session
        self._owns_session = session is None

    def _get_session(self) -> Session:
        """Get or create a session."""
        if self._session is None:
            from .connection import get_session
            self._session = get_session()
        return self._session

    def save_trip(
        self,
        trip_id: str,
        name: str,
        description: Optional[str] = None,
        total_distance_nm: Optional[float] = None,
        total_days: Optional[int] = None,
        source_url: Optional[str] = None,
        source_name: Optional[str] = None,
        author: Optional[str] = None,
    ) -> TripModel:
        """Save or update a trip."""
        session = self._get_session()

        # Check if trip exists
        trip = session.query(TripModel).filter(TripModel.id == trip_id).first()

        if trip:
            # Update existing trip
            trip.name = name
            trip.description = description
            trip.total_distance_nm = total_distance_nm
            trip.total_days = total_days
            trip.source_url = source_url
            trip.source_name = source_name
            trip.author = author
            trip.updated_at = datetime.utcnow()
        else:
            # Create new trip
            trip = TripModel(
                id=trip_id,
                name=name,
                description=description,
                total_distance_nm=total_distance_nm,
                total_days=total_days,
                source_url=source_url,
                source_name=source_name,
                author=author,
            )
            session.add(trip)

        session.commit()
        return trip

    def save_day(
        self,
        trip_id: str,
        day_number: int,
        url: Optional[str] = None,
        title: Optional[str] = None,
        start_location: Optional[str] = None,
        start_location_type: Optional[str] = None,
        end_location: Optional[str] = None,
        end_location_type: Optional[str] = None,
        summary: Optional[str] = None,
        highlights: Optional[List[str]] = None,
        distance_nm: Optional[float] = None,
        weather_conditions: Optional[str] = None,
    ) -> DayModel:
        """Save or update a day."""
        session = self._get_session()

        # Check if day exists
        day = session.query(DayModel).filter(
            DayModel.trip_id == trip_id,
            DayModel.day_number == day_number
        ).first()

        if day:
            # Update existing day
            day.url = url
            day.title = title
            day.start_location = start_location
            day.start_location_type = start_location_type
            day.end_location = end_location
            day.end_location_type = end_location_type
            day.summary = summary
            day.highlights = highlights
            day.distance_nm = distance_nm
            day.weather_conditions = weather_conditions
        else:
            # Create new day
            day = DayModel(
                trip_id=trip_id,
                day_number=day_number,
                url=url,
                title=title,
                start_location=start_location,
                start_location_type=start_location_type,
                end_location=end_location,
                end_location_type=end_location_type,
                summary=summary,
                highlights=highlights,
                distance_nm=distance_nm,
                weather_conditions=weather_conditions,
            )
            session.add(day)

        session.commit()
        return day

    def save_poi(
        self,
        name: str,
        latitude: float,
        longitude: float,
        poi_type: Optional[str] = None,
        waypoint_type: Optional[str] = None,
        is_route_waypoint: bool = False,
        notes: Optional[str] = None,
        source_url: Optional[str] = None,
        source_name: Optional[str] = None,
        author: Optional[str] = None,
        retrieved_at: Optional[datetime] = None,
    ) -> tuple[POIModel, bool]:
        """
        Save a POI or return existing if duplicate found.

        Duplicate detection:
        - If a POI with the same name exists within 5nm, return existing
        - If name matches but location is >5nm away, add it (different place, same name)
        - If no name match, add it

        Args:
            name: POI name
            latitude: Latitude
            longitude: Longitude
            poi_type: Type of POI (waypoint, buoy, marina, etc.)
            waypoint_type: Subtype (anchorage, mooring, dock, etc.)
            is_route_waypoint: Whether this is a route waypoint
            notes: Optional notes
            source_url: Source URL
            source_name: Source name
            author: Author name
            retrieved_at: When the data was retrieved

        Returns:
            Tuple of (POI model, is_new) where is_new is False if existing was returned
        """
        session = self._get_session()

        # Check for existing POI with same name within 5nm
        existing = self._find_duplicate_poi(name, latitude, longitude, radius_nm=5.0)
        if existing:
            # Return existing POI
            return existing, False

        # Create PostGIS point using raw SQL for the location
        location_wkt = f"SRID=4326;POINT({longitude} {latitude})"

        poi = POIModel(
            name=name,
            location=location_wkt,
            latitude=latitude,
            longitude=longitude,
            type=poi_type,
            waypoint_type=waypoint_type,
            is_route_waypoint=is_route_waypoint,
            notes=notes,
            source_url=source_url,
            source_name=source_name,
            author=author,
            retrieved_at=retrieved_at,
        )
        session.add(poi)
        session.commit()
        return poi, True

    # Alias for backwards compatibility
    def save_waypoint(
        self,
        name: str,
        latitude: float,
        longitude: float,
        trip_id: Optional[str] = None,
        day_number: Optional[int] = None,
        sequence: Optional[int] = None,
        waypoint_type: Optional[str] = None,
        is_route_waypoint: bool = False,
        notes: Optional[str] = None,
        source_url: Optional[str] = None,
        source_name: Optional[str] = None,
        author: Optional[str] = None,
        retrieved_at: Optional[datetime] = None,
    ) -> tuple[POIModel, bool]:
        """
        Save a waypoint (alias for save_poi for backwards compatibility).
        Note: trip_id, day_number, sequence are ignored in new schema.
        """
        return self.save_poi(
            name=name,
            latitude=latitude,
            longitude=longitude,
            poi_type="waypoint",
            waypoint_type=waypoint_type,
            is_route_waypoint=is_route_waypoint,
            notes=notes,
            source_url=source_url,
            source_name=source_name,
            author=author,
            retrieved_at=retrieved_at,
        )

    def _find_duplicate_poi(
        self,
        name: str,
        latitude: float,
        longitude: float,
        radius_nm: float = 5.0,
    ) -> Optional[POIModel]:
        """
        Check if a POI with the same name exists within the given radius.

        Args:
            name: POI name to check
            latitude: Latitude of new POI
            longitude: Longitude of new POI
            radius_nm: Radius in nautical miles (default 5nm)

        Returns:
            Existing POI if duplicate found, None otherwise
        """
        session = self._get_session()
        radius_meters = radius_nm * 1852  # Convert nm to meters

        # Find POIs with matching name within radius
        query = text("""
            SELECT id, name, latitude, longitude
            FROM poi
            WHERE LOWER(name) = LOWER(:name)
            AND ST_DWithin(location, ST_MakePoint(:lon, :lat)::geography, :radius)
            LIMIT 1
        """)

        result = session.execute(query, {
            "name": name,
            "lat": latitude,
            "lon": longitude,
            "radius": radius_meters,
        })

        row = result.fetchone()
        if row:
            return session.query(POIModel).filter(POIModel.id == row.id).first()
        return None

    # Alias for backwards compatibility
    def _find_duplicate_waypoint(
        self,
        name: str,
        latitude: float,
        longitude: float,
        radius_nm: float = 5.0,
    ) -> Optional[POIModel]:
        """Alias for _find_duplicate_poi."""
        return self._find_duplicate_poi(name, latitude, longitude, radius_nm)

    def get_trip(self, trip_id: str) -> Optional[TripModel]:
        """Get a trip by ID."""
        session = self._get_session()
        return session.query(TripModel).filter(TripModel.id == trip_id).first()

    def list_trips(self) -> List[TripModel]:
        """List all trips."""
        session = self._get_session()
        return session.query(TripModel).order_by(TripModel.created_at.desc()).all()

    def delete_trip(self, trip_id: str) -> bool:
        """Delete a trip and all related data."""
        session = self._get_session()
        trip = session.query(TripModel).filter(TripModel.id == trip_id).first()
        if trip:
            session.delete(trip)
            session.commit()
            return True
        return False

    def get_pois_by_route(
        self,
        route_id: int,
        route_only: bool = False
    ) -> List[POIModel]:
        """Get all POIs for a route."""
        session = self._get_session()
        links = session.query(RouteWaypointModel).filter(
            RouteWaypointModel.route_id == route_id
        ).order_by(RouteWaypointModel.sequence).all()

        pois = [link.poi for link in links]
        if route_only:
            pois = [p for p in pois if p.is_route_waypoint]
        return pois

    # Deprecated - routes no longer directly tied to POIs
    def get_waypoints_by_trip(
        self,
        trip_id: str,
        route_only: bool = False
    ) -> List[POIModel]:
        """Get all POIs linked to routes for a trip."""
        session = self._get_session()
        routes = self.get_routes_by_trip(trip_id)
        all_pois = []
        seen_ids = set()
        for route in routes:
            for link in route.poi_links:
                if link.poi.id not in seen_ids:
                    if not route_only or link.poi.is_route_waypoint:
                        all_pois.append(link.poi)
                        seen_ids.add(link.poi.id)
        return all_pois

    def get_pois_near(
        self,
        latitude: float,
        longitude: float,
        radius_nm: float,
        poi_type: Optional[str] = None,
        waypoint_type: Optional[str] = None,
    ) -> List[dict]:
        """
        Find POIs within a radius of a point.

        Args:
            latitude: Center point latitude
            longitude: Center point longitude
            radius_nm: Radius in nautical miles
            poi_type: Optional filter by POI type (waypoint, buoy, marina)
            waypoint_type: Optional filter by waypoint subtype

        Returns:
            List of POIs with distance in nm
        """
        session = self._get_session()
        radius_meters = radius_nm * 1852  # Convert nm to meters

        # Build the query using raw SQL for PostGIS functions
        query = text("""
            SELECT
                id, name, latitude, longitude, type, waypoint_type,
                is_route_waypoint, notes,
                ST_Distance(location, ST_MakePoint(:lon, :lat)::geography) / 1852 AS distance_nm
            FROM poi
            WHERE ST_DWithin(location, ST_MakePoint(:lon, :lat)::geography, :radius)
            AND (:poi_type IS NULL OR type = :poi_type)
            AND (:waypoint_type IS NULL OR waypoint_type = :waypoint_type)
            ORDER BY distance_nm
        """)

        result = session.execute(query, {
            "lat": latitude,
            "lon": longitude,
            "radius": radius_meters,
            "poi_type": poi_type,
            "waypoint_type": waypoint_type,
        })

        pois = []
        for row in result:
            pois.append({
                "id": row.id,
                "name": row.name,
                "latitude": float(row.latitude),
                "longitude": float(row.longitude),
                "type": row.type,
                "waypoint_type": row.waypoint_type,
                "is_route_waypoint": row.is_route_waypoint,
                "notes": row.notes,
                "distance_nm": float(row.distance_nm),
            })

        return pois

    # Alias for backwards compatibility
    def get_waypoints_near(
        self,
        latitude: float,
        longitude: float,
        radius_nm: float,
        waypoint_type: Optional[str] = None,
    ) -> List[dict]:
        """Alias for get_pois_near."""
        return self.get_pois_near(latitude, longitude, radius_nm, waypoint_type=waypoint_type)

    def get_nearest_pois(
        self,
        latitude: float,
        longitude: float,
        limit: int = 5,
        poi_type: Optional[str] = None,
        waypoint_type: Optional[str] = None,
    ) -> List[dict]:
        """
        Find the nearest N POIs to a point.

        Args:
            latitude: Center point latitude
            longitude: Center point longitude
            limit: Maximum number of results
            poi_type: Optional filter by POI type (waypoint, buoy, marina)
            waypoint_type: Optional filter by waypoint subtype

        Returns:
            List of POIs with distance in nm
        """
        session = self._get_session()

        query = text("""
            SELECT
                id, name, latitude, longitude, type, waypoint_type,
                is_route_waypoint, notes,
                ST_Distance(location, ST_MakePoint(:lon, :lat)::geography) / 1852 AS distance_nm
            FROM poi
            WHERE (:poi_type IS NULL OR type = :poi_type)
            AND (:waypoint_type IS NULL OR waypoint_type = :waypoint_type)
            ORDER BY location <-> ST_MakePoint(:lon, :lat)::geography
            LIMIT :limit
        """)

        result = session.execute(query, {
            "lat": latitude,
            "lon": longitude,
            "poi_type": poi_type,
            "waypoint_type": waypoint_type,
            "limit": limit,
        })

        pois = []
        for row in result:
            pois.append({
                "id": row.id,
                "name": row.name,
                "latitude": float(row.latitude),
                "longitude": float(row.longitude),
                "type": row.type,
                "waypoint_type": row.waypoint_type,
                "is_route_waypoint": row.is_route_waypoint,
                "notes": row.notes,
                "distance_nm": float(row.distance_nm),
            })

        return pois

    # Alias for backwards compatibility
    def get_nearest_waypoints(
        self,
        latitude: float,
        longitude: float,
        limit: int = 5,
        waypoint_type: Optional[str] = None,
    ) -> List[dict]:
        """Alias for get_nearest_pois."""
        return self.get_nearest_pois(latitude, longitude, limit, waypoint_type=waypoint_type)

    def get_pois_by_type(self, poi_type: str) -> List[POIModel]:
        """Get all POIs of a specific type (waypoint, buoy, marina)."""
        session = self._get_session()
        return session.query(POIModel).filter(
            POIModel.type == poi_type
        ).order_by(POIModel.name).all()

    def get_pois_by_waypoint_type(self, waypoint_type: str) -> List[POIModel]:
        """Get all POIs with a specific waypoint subtype."""
        session = self._get_session()
        return session.query(POIModel).filter(
            POIModel.waypoint_type == waypoint_type
        ).order_by(POIModel.name).all()

    # Alias for backwards compatibility
    def get_waypoints_by_type(self, waypoint_type: str) -> List[POIModel]:
        """Alias for get_pois_by_waypoint_type."""
        return self.get_pois_by_waypoint_type(waypoint_type)

    # Route methods

    def save_route(
        self,
        name: str,
        trip_id: Optional[str] = None,
        day_number: Optional[int] = None,
        description: Optional[str] = None,
        distance_nm: Optional[float] = None,
    ) -> RouteModel:
        """
        Save a new route.

        Args:
            name: Route name
            trip_id: Optional trip ID to associate with
            day_number: Optional day number (NULL for full-trip routes)
            description: Optional description
            distance_nm: Optional distance in nautical miles

        Returns:
            The created route model
        """
        session = self._get_session()

        route = RouteModel(
            trip_id=trip_id,
            day_number=day_number,
            name=name,
            description=description,
            distance_nm=distance_nm,
        )
        session.add(route)
        session.commit()
        return route

    def link_poi_to_route(
        self,
        route_id: int,
        poi_id: int,
        sequence: int,
    ) -> RouteWaypointModel:
        """
        Link a POI to a route with a sequence number.

        Args:
            route_id: The route ID
            poi_id: The POI ID
            sequence: The sequence/order in the route

        Returns:
            The created route-POI link
        """
        session = self._get_session()

        # Check if link already exists
        existing = session.query(RouteWaypointModel).filter(
            RouteWaypointModel.route_id == route_id,
            RouteWaypointModel.poi_id == poi_id,
        ).first()

        if existing:
            # Update sequence if needed
            existing.sequence = sequence
            session.commit()
            return existing

        link = RouteWaypointModel(
            route_id=route_id,
            poi_id=poi_id,
            sequence=sequence,
        )
        session.add(link)
        session.commit()
        return link

    # Alias for backwards compatibility
    def link_waypoint_to_route(
        self,
        route_id: int,
        waypoint_id: int,
        sequence: int,
    ) -> RouteWaypointModel:
        """Alias for link_poi_to_route."""
        return self.link_poi_to_route(route_id, waypoint_id, sequence)

    def get_route(self, route_id: int) -> Optional[RouteModel]:
        """Get a route by ID."""
        session = self._get_session()
        return session.query(RouteModel).filter(RouteModel.id == route_id).first()

    def get_routes_by_trip(self, trip_id: str) -> List[RouteModel]:
        """Get all routes for a trip."""
        session = self._get_session()
        return session.query(RouteModel).filter(
            RouteModel.trip_id == trip_id
        ).order_by(RouteModel.day_number).all()

    def get_route_pois(self, route_id: int) -> List[POIModel]:
        """
        Get all POIs for a route in sequence order.

        Args:
            route_id: The route ID

        Returns:
            List of POIs in route order
        """
        session = self._get_session()

        # Join through route_waypoints to get POIs in order
        links = session.query(RouteWaypointModel).filter(
            RouteWaypointModel.route_id == route_id
        ).order_by(RouteWaypointModel.sequence).all()

        return [link.poi for link in links]

    # Alias for backwards compatibility
    def get_route_waypoints(self, route_id: int) -> List[POIModel]:
        """Alias for get_route_pois."""
        return self.get_route_pois(route_id)

    def delete_route(self, route_id: int) -> bool:
        """Delete a route and its waypoint links."""
        session = self._get_session()
        route = session.query(RouteModel).filter(RouteModel.id == route_id).first()
        if route:
            session.delete(route)
            session.commit()
            return True
        return False

    def close(self):
        """Close the session if we own it."""
        if self._owns_session and self._session:
            self._session.close()
            self._session = None
