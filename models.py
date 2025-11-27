"""Data models for route scraping."""
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional


@dataclass
class Attribution:
    """Source attribution for routes and waypoints."""
    source_url: str
    source_name: str
    author: Optional[str] = None
    retrieved_at: datetime = field(default_factory=datetime.now)


@dataclass
class Waypoint:
    """A single waypoint along a route."""
    name: str
    latitude: float
    longitude: float
    notes: Optional[str] = None
    waypoint_type: Optional[str] = None  # e.g., "anchorage", "marina", "poi"
    attribution: Optional[Attribution] = None


@dataclass
class Route:
    """A complete route with waypoints."""
    name: str
    waypoints: list[Waypoint] = field(default_factory=list)  # Route waypoints only
    poi_waypoints: list[Waypoint] = field(default_factory=list)  # All points of interest
    description: Optional[str] = None
    total_distance_nm: Optional[float] = None
    attribution: Optional[Attribution] = None

    def add_waypoint(self, waypoint: Waypoint) -> None:
        """Add a waypoint to the route."""
        self.waypoints.append(waypoint)
