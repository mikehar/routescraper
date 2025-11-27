"""Scraper for slowboat.com flotilla blog posts."""
import re
from typing import Optional
from urllib.parse import urlparse

from bs4 import BeautifulSoup

from models import Route, Waypoint, Attribution
from locations import find_locations_in_text, lookup_location
from .base import BaseScraper


class SlowboatScraper(BaseScraper):
    """Scraper for slowboat.com voyage blog posts."""

    REGION_HINT = "Pacific Northwest, USA"

    def can_handle(self, url: str) -> bool:
        """Check if this is a slowboat.com URL."""
        parsed = urlparse(url)
        return "slowboat.com" in parsed.netloc

    def scrape(self, url: str) -> Route:
        """Scrape a route from a slowboat.com blog post."""
        soup = self.fetch_page(url)

        # Extract title and parse route info
        title = self._extract_title(soup)
        route_name = self._parse_route_name(title)
        route_endpoints = self._parse_route_endpoints(title)

        # Create attribution
        author = self._extract_author(soup)
        attribution = self.create_attribution(url, "Slowboat.com", author)

        # Create route
        route = Route(
            name=route_name,
            attribution=attribution
        )

        # Extract content and find waypoints
        content = self._extract_content(soup)
        waypoints = self._extract_waypoints(content, attribution, route_endpoints)

        for wp in waypoints:
            route.add_waypoint(wp)

        # Try to extract distance
        route.total_distance_nm = self._extract_distance(content)

        # Extract description
        route.description = self._extract_description(content)

        return route

    def _extract_title(self, soup: BeautifulSoup) -> str:
        """Extract the page title."""
        title_tag = soup.find("h1", class_="entry-title")
        if title_tag:
            return title_tag.get_text(strip=True)

        title_tag = soup.find("title")
        if title_tag:
            return title_tag.get_text(strip=True).split("|")[0].strip()

        return "Unknown Route"

    def _parse_route_name(self, title: str) -> str:
        """Parse the route name from the title."""
        # Titles often follow pattern: "Day X | Year Flotilla to Destination | Start to End"
        if "|" in title:
            parts = title.split("|")
            if len(parts) >= 3:
                return parts[-1].strip()
            return parts[-1].strip()
        return title

    def _parse_route_endpoints(self, title: str) -> tuple[str, str] | None:
        """Parse start and end points from route title like 'Start to End'."""
        route_name = self._parse_route_name(title)
        if " to " in route_name.lower():
            parts = re.split(r'\s+to\s+', route_name, flags=re.IGNORECASE)
            if len(parts) == 2:
                return (parts[0].strip(), parts[1].strip())
        return None

    def _extract_author(self, soup: BeautifulSoup) -> Optional[str]:
        """Extract the author name."""
        author_tag = soup.find("span", class_="author")
        if author_tag:
            return author_tag.get_text(strip=True)
        return None

    def _extract_content(self, soup: BeautifulSoup) -> str:
        """Extract the main content text."""
        content_div = soup.find("div", class_="entry-content")
        if content_div:
            return content_div.get_text(separator="\n", strip=True)

        article = soup.find("article")
        if article:
            return article.get_text(separator="\n", strip=True)

        return soup.get_text(separator="\n", strip=True)

    def _extract_waypoints(
        self,
        content: str,
        attribution: Attribution,
        route_endpoints: tuple[str, str] | None = None
    ) -> list[Waypoint]:
        """Extract waypoints from the content."""
        seen_locations = set()
        ordered_waypoints = []
        end_waypoint = None

        # First, try to find start/end from route title
        if route_endpoints:
            start_name, end_name = route_endpoints
            start_loc = lookup_location(start_name)
            end_loc = lookup_location(end_name)

            if start_loc:
                lat, lon, wp_type = start_loc
                ordered_waypoints.append(Waypoint(
                    name=start_name.title(),
                    latitude=lat,
                    longitude=lon,
                    waypoint_type=wp_type,
                    notes="Route start",
                    attribution=attribution
                ))
                seen_locations.add(start_name.lower())
                print(f"  Start: {start_name.title()} ({lat:.4f}, {lon:.4f})")

            if end_loc:
                lat, lon, wp_type = end_loc
                # Store end waypoint to add last
                end_waypoint = Waypoint(
                    name=end_name.title(),
                    latitude=lat,
                    longitude=lon,
                    waypoint_type=wp_type,
                    notes="Route end",
                    attribution=attribution
                )
                seen_locations.add(end_name.lower())

        # Find all known locations in the content
        found_locations = find_locations_in_text(content)

        for name, lat, lon, wp_type in found_locations:
            if name.lower() in seen_locations:
                continue
            seen_locations.add(name.lower())

            waypoint = Waypoint(
                name=name,
                latitude=lat,
                longitude=lon,
                waypoint_type=wp_type,
                attribution=attribution
            )
            ordered_waypoints.append(waypoint)
            print(f"  Found: {name} ({lat:.4f}, {lon:.4f})")

        # Fallback: try geocoding for locations not in our database
        # Look for specific patterns
        location_patterns = [
            r"(?:at|to|from|anchored? (?:at|in))\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)*(?:\s+(?:Marina|Harbor|Harbour|Cove|Bay)))",
        ]

        for pattern in location_patterns:
            matches = re.finditer(pattern, content)
            for match in matches:
                location_name = match.group(1).strip()
                normalized = location_name.lower()

                if normalized in seen_locations:
                    continue

                # Try geocoding
                coords = self.geocoder.geocode(location_name, self.REGION_HINT)
                if coords:
                    seen_locations.add(normalized)
                    waypoint = Waypoint(
                        name=location_name,
                        latitude=coords[0],
                        longitude=coords[1],
                        waypoint_type="poi",
                        attribution=attribution
                    )
                    ordered_waypoints.append(waypoint)
                    print(f"  Geocoded: {location_name} ({coords[0]:.4f}, {coords[1]:.4f})")

        # Add end waypoint last if we have it
        if end_waypoint:
            ordered_waypoints.append(end_waypoint)
            print(f"  End: {end_waypoint.name} ({end_waypoint.latitude:.4f}, {end_waypoint.longitude:.4f})")

        return ordered_waypoints

    def _extract_distance(self, content: str) -> Optional[float]:
        """Extract total distance in nautical miles."""
        # Look for patterns like "16nm" or "16 nm" or "16 nautical miles"
        patterns = [
            r"(\d+(?:\.\d+)?)\s*nm\b",
            r"(\d+(?:\.\d+)?)\s*nautical\s*miles?",
        ]

        total = 0.0
        for pattern in patterns:
            matches = re.findall(pattern, content, re.IGNORECASE)
            for match in matches:
                total += float(match)

        return total if total > 0 else None

    def _extract_description(self, content: str) -> str:
        """Extract a brief description from the content."""
        # Take first few sentences
        sentences = content.split(".")
        if len(sentences) > 3:
            return ". ".join(sentences[:3]) + "."
        return content[:500]
