"""Geocoding service for converting place names to coordinates."""
import time
from typing import Optional
from geopy.geocoders import Nominatim
from geopy.exc import GeocoderTimedOut, GeocoderServiceError


class Geocoder:
    """Geocode place names using OpenStreetMap Nominatim."""

    def __init__(self, user_agent: str = "routescraper/1.0"):
        self.geolocator = Nominatim(user_agent=user_agent)
        self._cache: dict[str, tuple[float, float] | None] = {}
        self._last_request_time = 0.0
        self._min_delay = 1.0  # Nominatim requires 1 second between requests

    def _rate_limit(self) -> None:
        """Ensure we respect rate limits."""
        elapsed = time.time() - self._last_request_time
        if elapsed < self._min_delay:
            time.sleep(self._min_delay - elapsed)
        self._last_request_time = time.time()

    def geocode(self, place_name: str, region_hint: Optional[str] = None) -> tuple[float, float] | None:
        """
        Convert a place name to coordinates.

        Args:
            place_name: Name of the place to geocode
            region_hint: Optional region to narrow search (e.g., "British Columbia, Canada")

        Returns:
            Tuple of (latitude, longitude) or None if not found
        """
        cache_key = f"{place_name}|{region_hint or ''}"
        if cache_key in self._cache:
            return self._cache[cache_key]

        query = place_name
        if region_hint:
            query = f"{place_name}, {region_hint}"

        self._rate_limit()

        try:
            location = self.geolocator.geocode(query, timeout=10)
            if location:
                coords = (location.latitude, location.longitude)
                self._cache[cache_key] = coords
                return coords
            else:
                self._cache[cache_key] = None
                return None
        except (GeocoderTimedOut, GeocoderServiceError) as e:
            print(f"Geocoding error for '{place_name}': {e}")
            return None
