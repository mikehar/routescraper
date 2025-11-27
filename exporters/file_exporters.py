"""Export routes to GPX and GeoJSON formats."""
import json
from datetime import datetime
from typing import Any

import gpxpy
import gpxpy.gpx

from models import Route, Waypoint


class GPXExporter:
    """Export routes to GPX format."""

    def export(self, route: Route, filepath: str) -> None:
        """Export a route and waypoints to separate GPX files."""
        # Export route (LineString only)
        self._export_route(route, filepath)

        # Export waypoints to separate file
        waypoints_filepath = filepath.replace(".gpx", "_waypoints.gpx")
        self._export_waypoints(route, waypoints_filepath)

    def _export_route(self, route: Route, filepath: str) -> None:
        """Export just the route (no waypoints)."""
        gpx = gpxpy.gpx.GPX()

        # Set metadata
        gpx.name = route.name
        gpx.description = route.description
        if route.attribution:
            gpx.author_name = route.attribution.author
            gpx.author_link = route.attribution.source_url
            gpx.author_link_text = route.attribution.source_name

        # Create a route connecting the waypoints
        if route.waypoints:
            gpx_route = gpxpy.gpx.GPXRoute(name=route.name)
            gpx_route.description = route.description

            for wp in route.waypoints:
                route_point = gpxpy.gpx.GPXRoutePoint(
                    latitude=wp.latitude,
                    longitude=wp.longitude,
                    name=wp.name
                )
                gpx_route.points.append(route_point)

            gpx.routes.append(gpx_route)

        with open(filepath, "w", encoding="utf-8") as f:
            f.write(gpx.to_xml())

        print(f"GPX route exported to: {filepath}")

    def _export_waypoints(self, route: Route, filepath: str) -> None:
        """Export points of interest as waypoints."""
        gpx = gpxpy.gpx.GPX()

        # Set metadata
        gpx.name = f"{route.name} - Points of Interest"
        gpx.description = f"Points of interest for {route.name}"
        if route.attribution:
            gpx.author_name = route.attribution.author
            gpx.author_link = route.attribution.source_url
            gpx.author_link_text = route.attribution.source_name

        # Use poi_waypoints if available, otherwise fall back to route waypoints
        waypoints_to_export = route.poi_waypoints if route.poi_waypoints else route.waypoints

        for wp in waypoints_to_export:
            gpx_waypoint = gpxpy.gpx.GPXWaypoint(
                latitude=wp.latitude,
                longitude=wp.longitude,
                name=wp.name,
                description=self._build_waypoint_description(wp),
                type=wp.waypoint_type
            )
            gpx.waypoints.append(gpx_waypoint)

        with open(filepath, "w", encoding="utf-8") as f:
            f.write(gpx.to_xml())

        print(f"GPX waypoints exported to: {filepath}")

    def _build_waypoint_description(self, wp: Waypoint) -> str:
        """Build a description string for a waypoint."""
        parts = []
        if wp.notes:
            parts.append(wp.notes)
        if wp.attribution:
            parts.append(f"Source: {wp.attribution.source_name}")
            parts.append(f"URL: {wp.attribution.source_url}")
        return "\n".join(parts) if parts else ""


class GeoJSONExporter:
    """Export routes to GeoJSON format."""

    def export(self, route: Route, filepath: str) -> None:
        """Export a route and waypoints to separate GeoJSON files."""
        # Export route (LineString only)
        self._export_route(route, filepath)

        # Export waypoints to separate file
        waypoints_filepath = filepath.replace(".geojson", "_waypoints.geojson")
        self._export_waypoints(route, waypoints_filepath)

    def _export_route(self, route: Route, filepath: str) -> None:
        """Export just the route as a LineString."""
        features = []

        if len(route.waypoints) >= 2:
            coordinates = [
                [wp.longitude, wp.latitude] for wp in route.waypoints
            ]
            route_feature = {
                "type": "Feature",
                "geometry": {
                    "type": "LineString",
                    "coordinates": coordinates
                },
                "properties": {
                    "name": route.name,
                    "description": route.description,
                    "total_distance_nm": route.total_distance_nm,
                    **self._attribution_properties(route.attribution)
                }
            }
            features.append(route_feature)

        geojson = {
            "type": "FeatureCollection",
            "features": features
        }

        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(geojson, f, indent=2, default=self._json_serializer)

        print(f"GeoJSON route exported to: {filepath}")

    def _export_waypoints(self, route: Route, filepath: str) -> None:
        """Export points of interest as Point features."""
        features = []

        # Use poi_waypoints if available, otherwise fall back to route waypoints
        waypoints_to_export = route.poi_waypoints if route.poi_waypoints else route.waypoints

        for i, wp in enumerate(waypoints_to_export):
            feature = {
                "type": "Feature",
                "geometry": {
                    "type": "Point",
                    "coordinates": [wp.longitude, wp.latitude]  # GeoJSON uses [lon, lat]
                },
                "properties": {
                    "name": wp.name,
                    "waypoint_type": wp.waypoint_type,
                    "notes": wp.notes,
                    "sequence": i + 1,
                    **self._attribution_properties(wp.attribution)
                }
            }
            features.append(feature)

        geojson = {
            "type": "FeatureCollection",
            "features": features
        }

        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(geojson, f, indent=2, default=self._json_serializer)

        print(f"GeoJSON waypoints exported to: {filepath}")

    def _attribution_properties(self, attribution) -> dict[str, Any]:
        """Convert attribution to GeoJSON properties."""
        if not attribution:
            return {}
        return {
            "source_url": attribution.source_url,
            "source_name": attribution.source_name,
            "author": attribution.author,
            "retrieved_at": attribution.retrieved_at.isoformat() if attribution.retrieved_at else None
        }

    def _json_serializer(self, obj: Any) -> Any:
        """Custom JSON serializer for non-standard types."""
        if isinstance(obj, datetime):
            return obj.isoformat()
        raise TypeError(f"Object of type {type(obj)} is not JSON serializable")
