"""Multi-day scraper for slowboat.com flotilla trips using AI analysis."""
import re
import sys
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional, Callable
from urllib.parse import urlparse, urljoin

import requests
from bs4 import BeautifulSoup

from models import Route, Waypoint, Attribution
from locations import find_locations_in_text, lookup_location
from analyzer import VOYAGE_ANALYSIS_PROMPT, VoyageAnalysis, parse_ai_response
from .base import BaseScraper
from .registry import ScraperRegistry


def log(msg: str) -> None:
    """Print with immediate flush for real-time output."""
    print(msg)
    sys.stdout.flush()


@dataclass
class DaySummary:
    """Summary of a single day's voyage."""
    day_number: int
    url: str
    title: str
    start_location: str
    end_location: str
    summary: str
    highlights: list[str]
    distance_nm: Optional[float]
    route_waypoints: list[Waypoint]  # Just start/end for route
    poi_waypoints: list[Waypoint]    # All points of interest mentioned


@dataclass
class MultiDayTrip:
    """Complete multi-day voyage."""
    name: str
    days: list[DaySummary] = field(default_factory=list)
    total_distance_nm: float = 0.0
    attribution: Optional[Attribution] = None

    def route_waypoints(self) -> list[Waypoint]:
        """Get route waypoints only (start/end of each day)."""
        route_wp = []
        seen = set()
        for day in self.days:
            for wp in day.route_waypoints:
                # Dedupe by coordinates
                key = (round(wp.latitude, 3), round(wp.longitude, 3))
                if key not in seen:
                    seen.add(key)
                    route_wp.append(wp)
        return route_wp

    def all_poi_waypoints(self) -> list[Waypoint]:
        """Get all points of interest across all days."""
        all_wp = []
        seen = set()
        for day in self.days:
            for wp in day.poi_waypoints:
                key = (round(wp.latitude, 3), round(wp.longitude, 3))
                if key not in seen:
                    seen.add(key)
                    all_wp.append(wp)
        return all_wp

    def to_route(self) -> Route:
        """Convert to a Route for export (route waypoints only)."""
        route = Route(
            name=self.name,
            waypoints=self.route_waypoints(),
            total_distance_nm=self.total_distance_nm,
            attribution=self.attribution
        )

        # Build description from day summaries
        descriptions = []
        for day in self.days:
            descriptions.append(f"Day {day.day_number}: {day.start_location} to {day.end_location}")
            descriptions.append(day.summary)
            descriptions.append("")

        route.description = "\n".join(descriptions)

        # Attach POI waypoints separately for the exporter
        route.poi_waypoints = self.all_poi_waypoints()
        return route


@ScraperRegistry.register("slowboat.com")
class SlowboatMultiDayScraper(BaseScraper):
    """Scraper for multi-day slowboat.com flotilla trips with AI analysis."""

    REGION_HINT = "Pacific Northwest, USA"
    supports_multiday = True

    def __init__(self, ai_fetcher: Callable = None, geocoder=None, use_ai: bool = True, **kwargs):
        """
        Initialize the multi-day scraper.

        Args:
            ai_fetcher: Function that takes (url, prompt) and returns AI analysis text
            geocoder: Optional geocoder instance
            use_ai: Whether to use AI analysis (creates default fetcher if True and ai_fetcher not provided)
        """
        super().__init__(geocoder, **kwargs)

        if ai_fetcher:
            self.ai_fetcher = ai_fetcher
        elif use_ai:
            # Create default AI fetcher
            self.ai_fetcher = self._create_default_ai_fetcher()
        else:
            # Use heuristic fetcher
            self.ai_fetcher = self._create_heuristic_fetcher()

    def _create_default_ai_fetcher(self) -> Callable:
        """Create the default Claude-based AI fetcher."""
        import os
        import json
        from anthropic import Anthropic

        api_key = os.environ.get("ANTHROPIC_API_KEY")
        if not api_key:
            log("Warning: ANTHROPIC_API_KEY not set, falling back to heuristic analysis")
            return self._create_heuristic_fetcher()

        client = Anthropic(api_key=api_key)
        session = requests.Session()
        session.headers.update({"User-Agent": "RouteScraper/1.0"})

        def fetcher(url: str, prompt: str) -> str:
            # Fetch page
            response = session.get(url, timeout=30)
            response.raise_for_status()
            soup = BeautifulSoup(response.text, "lxml")

            title = ""
            title_tag = soup.find("h1", class_="entry-title")
            if title_tag:
                title = title_tag.get_text(strip=True)

            content_div = soup.find("div", class_="entry-content")
            content = content_div.get_text(separator="\n", strip=True) if content_div else ""
            if len(content) > 4000:
                content = content[:4000] + "..."

            # Find next day link
            day_match = re.search(r'[Dd]ays?\s*(\d+)', title)
            day_number = int(day_match.group(1)) if day_match else 1
            next_day = day_number + 1

            # Look for next day link
            next_url = None
            for link in soup.find_all("a", href=True):
                href = link["href"]
                if f"day-{next_day}" in href.lower() and "flotilla" in href.lower():
                    next_url = urljoin(url, href) if not href.startswith("http") else href
                    break

            # Fallback to nav-next if no specific day link found
            if next_url is None:
                nav_next_div = soup.find("div", class_="nav-next")
                if nav_next_div:
                    nav_link = nav_next_div.find("a", href=True)
                    if nav_link:
                        next_url = urljoin(url, nav_link["href"])

            # Call Claude
            from scrape import ANALYSIS_PROMPT
            analysis_prompt = ANALYSIS_PROMPT.format(title=title, content=content)

            message = client.messages.create(
                model="claude-sonnet-4-20250514",
                max_tokens=1024,
                messages=[{"role": "user", "content": analysis_prompt}]
            )

            response_text = message.content[0].text.strip()

            # Parse JSON
            start_idx = response_text.find('{')
            end_idx = response_text.rfind('}')
            if start_idx != -1 and end_idx > start_idx:
                result = json.loads(response_text[start_idx:end_idx + 1])
            else:
                result = json.loads(response_text)

            result["next_day_url"] = next_url
            if next_url is None:
                result["is_final_day"] = True

            return json.dumps(result)

        return fetcher

    def _create_heuristic_fetcher(self) -> Callable:
        """Create a heuristic-based fetcher (no AI)."""
        import json
        session = requests.Session()
        session.headers.update({"User-Agent": "RouteScraper/1.0"})

        def fetcher(url: str, prompt: str) -> str:
            response = session.get(url, timeout=30)
            response.raise_for_status()
            soup = BeautifulSoup(response.text, "lxml")

            title = ""
            title_tag = soup.find("h1", class_="entry-title")
            if title_tag:
                title = title_tag.get_text(strip=True)

            content_div = soup.find("div", class_="entry-content")
            content = content_div.get_text(separator="\n", strip=True) if content_div else ""

            # Parse day number
            day_match = re.search(r'[Dd]ays?\s*(\d+)', title)
            day_number = int(day_match.group(1)) if day_match else 1

            # Parse route
            start_loc, end_loc = "", ""
            if "|" in title:
                route_part = title.split("|")[-1].strip()
                if " to " in route_part.lower():
                    parts = re.split(r'\s+to\s+', route_part, flags=re.IGNORECASE)
                    if len(parts) == 2:
                        start_loc, end_loc = parts[0].strip(), parts[1].strip()

            # Find next day link
            next_url = None
            next_day = day_number + 1
            for link in soup.find_all("a", href=True):
                href = link["href"]
                if f"day-{next_day}" in href.lower() and "flotilla" in href.lower():
                    next_url = urljoin(url, href) if not href.startswith("http") else href
                    break

            # Fallback to nav-next if no specific day link found
            if next_url is None:
                nav_next_div = soup.find("div", class_="nav-next")
                if nav_next_div:
                    nav_link = nav_next_div.find("a", href=True)
                    if nav_link:
                        next_url = urljoin(url, nav_link["href"])

            # Check for final day
            content_lower = content.lower()
            is_final = (
                next_url is None or
                "end of the trip" in content_lower or
                "journey complete" in content_lower or
                "final day" in content_lower
            )

            # Extract distance
            distance = None
            dist_match = re.search(r'(\d+(?:\.\d+)?)\s*nm\b', content, re.IGNORECASE)
            if dist_match:
                distance = float(dist_match.group(1))

            result = {
                "day_number": day_number,
                "is_final_day": is_final,
                "start_location": start_loc,
                "start_location_type": "anchorage",
                "end_location": end_loc,
                "end_location_type": "anchorage",
                "summary": content[:200] + "...",
                "highlights": [],
                "weather_conditions": None,
                "distance_nm": distance,
                "next_day_url": next_url,
                "locations_mentioned": []
            }

            return json.dumps(result)

        return fetcher

    def can_handle(self, url: str) -> bool:
        """Check if this is a slowboat.com URL."""
        parsed = urlparse(url)
        return "slowboat.com" in parsed.netloc

    def scrape_trip(self, url: str, max_days: int = 50, force_days: int = None, ignore_final: bool = False) -> MultiDayTrip:
        """
        Scrape a multi-day trip (implements BaseScraper interface).

        Args:
            url: Starting URL
            max_days: Maximum days to scrape
            force_days: Force exactly N days (ignore final day detection)
            ignore_final: If True, ignore final day detection and keep following nav-next

        Returns:
            MultiDayTrip object
        """
        return self.scrape_full_trip(url, max_days=max_days, force_days=force_days, ignore_final=ignore_final)

    def scrape_full_trip(self, start_url: str, max_days: int = 50, force_days: int = None, ignore_final: bool = False) -> MultiDayTrip:
        """
        Scrape an entire multi-day trip starting from the given URL.

        Args:
            start_url: URL of the first day's post
            max_days: Maximum number of days to scrape (safety limit)
            force_days: Force exactly N days (ignore final day detection)
            ignore_final: If True, ignore final day detection and keep following nav-next

        Returns:
            MultiDayTrip containing all days
        """
        trip = MultiDayTrip(name="")
        current_url = start_url
        days_scraped = 0

        # Determine effective limit
        effective_limit = force_days if force_days else max_days

        log(f"Starting multi-day trip scrape from: {start_url}")
        if force_days:
            log(f"Forcing exactly {force_days} days (ignoring final day detection)")
        else:
            log(f"Max days: {max_days} (will stop early if final day detected)")
        log("=" * 70)

        pages_fetched = 0
        max_pages = effective_limit * 2  # Safety limit to avoid infinite loops

        while current_url and days_scraped < effective_limit and pages_fetched < max_pages:
            pages_fetched += 1
            log(f"\n--- Fetching Page {pages_fetched} ---")
            log(f"URL: {current_url}")

            try:
                day_summary, next_url, is_final = self._scrape_day(current_url)

                if day_summary:
                    # This is a route day
                    days_scraped += 1
                    trip.days.append(day_summary)
                    if day_summary.distance_nm:
                        trip.total_distance_nm += day_summary.distance_nm

                    log(f"  Route day {days_scraped}: {day_summary.start_location} -> {day_summary.end_location}")
                    log(f"  Summary: {day_summary.summary[:100]}...")
                    log(f"  Route waypoints: {len(day_summary.route_waypoints)}, POI: {len(day_summary.poi_waypoints)}")

                    # Set trip name from first day
                    if not trip.name and day_summary.title:
                        # Extract trip name like "2025 Flotilla to Alaska"
                        if "|" in day_summary.title:
                            parts = day_summary.title.split("|")
                            if len(parts) >= 2:
                                trip.name = parts[1].strip()

                    # Only stop on final day if not forcing exact days and not ignoring final
                    if is_final and not force_days and not ignore_final:
                        log(f"\n*** Final day reached! Trip complete. ***")
                        break

                    # If forcing days, check if we've reached the limit
                    if force_days and days_scraped >= force_days:
                        log(f"\n*** Forced {force_days} days complete. ***")
                        break
                else:
                    # Non-route page - just continue to next
                    log("  Skipping non-route page, continuing...")

                current_url = next_url

                if not current_url:
                    log("\n*** No more pages to fetch. ***")
                    break

            except Exception as e:
                log(f"  Error scraping page: {e}")
                import traceback
                traceback.print_exc()
                break

        # Set attribution from first day URL
        trip.attribution = self.create_attribution(
            start_url,
            "Slowboat.com",
            None
        )

        log("\n" + "=" * 70)
        log(f"Trip complete: {len(trip.days)} days, {trip.total_distance_nm:.1f} nm total")
        log(f"Route waypoints: {len(trip.route_waypoints())}, Total POI: {len(trip.all_poi_waypoints())}")

        return trip

    def _scrape_day(self, url: str) -> tuple[Optional[DaySummary], Optional[str], bool]:
        """
        Scrape a single day's voyage.

        Returns:
            Tuple of (DaySummary, next_day_url, is_final_day)
            - DaySummary is None if page is not a route day (no "Day" in title)
        """
        # Fetch and parse the page
        log("  Fetching page...")
        soup = self.fetch_page(url)
        title = self._extract_title(soup)
        log(f"  Title: {title}")

        # Check if this is a route day (must have "Day" or "Days" in title)
        if not re.search(r'\bdays?\b', title, re.IGNORECASE):
            log("  Not a route day (no 'Day/Days' in title) - scanning for POIs only")
            return self._scrape_non_route_page(url, soup, title)

        content = self._extract_content(soup)
        log(f"  Content length: {len(content)} chars")

        # Use AI to analyze the page
        log("  Analyzing with AI...")
        analysis = self._analyze_page(url)

        if not analysis:
            log("  Warning: AI analysis failed, using fallback extraction")
            return self._fallback_scrape(url, soup, title, content)

        # Log AI analysis results
        log(f"  AI result: Day {analysis.day_number}, Final: {analysis.is_final_day}")
        log(f"  Start: {analysis.start_location} ({analysis.start_location_type})")
        log(f"  End: {analysis.end_location} ({analysis.end_location_type})")
        if analysis.distance_nm:
            log(f"  Distance: {analysis.distance_nm} nm")
        log(f"  Locations found: {len(analysis.locations_mentioned)}")
        if analysis.next_day_url:
            log(f"  Next day URL: {analysis.next_day_url}")

        # Create attribution
        attribution = self.create_attribution(url, "Slowboat.com", None)

        # Extract route waypoints (just start/end) and POI waypoints (all locations)
        log("  Geocoding waypoints...")
        route_waypoints, poi_waypoints = self._extract_waypoints_with_ai(
            content,
            attribution,
            analysis.start_location,
            analysis.start_location_type,
            analysis.end_location,
            analysis.end_location_type,
            analysis.locations_mentioned,
            is_first_day=(analysis.day_number == 1)
        )

        day_summary = DaySummary(
            day_number=analysis.day_number,
            url=url,
            title=title,
            start_location=analysis.start_location,
            end_location=analysis.end_location,
            summary=analysis.summary,
            highlights=analysis.highlights,
            distance_nm=analysis.distance_nm,
            route_waypoints=route_waypoints,
            poi_waypoints=poi_waypoints
        )

        return day_summary, analysis.next_day_url, analysis.is_final_day

    def _analyze_page(self, url: str) -> Optional[VoyageAnalysis]:
        """Use AI to analyze the voyage page."""
        try:
            response = self.ai_fetcher(url, VOYAGE_ANALYSIS_PROMPT)
            data = parse_ai_response(response)

            return VoyageAnalysis(
                day_number=data.get("day_number", 0),
                is_final_day=data.get("is_final_day", False),
                start_location=data.get("start_location", ""),
                start_location_type=data.get("start_location_type", "anchorage"),
                end_location=data.get("end_location", ""),
                end_location_type=data.get("end_location_type", "anchorage"),
                summary=data.get("summary", ""),
                highlights=data.get("highlights", []),
                weather_conditions=data.get("weather_conditions"),
                distance_nm=data.get("distance_nm"),
                next_day_url=data.get("next_day_url"),
                locations_mentioned=data.get("locations_mentioned", [])
            )
        except Exception as e:
            print(f"  AI analysis error: {e}")
            return None

    def _extract_waypoints_with_ai(
        self,
        content: str,
        attribution: Attribution,
        start_location: str,
        start_location_type: str,
        end_location: str,
        end_location_type: str,
        ai_locations: list[str],
        is_first_day: bool = False
    ) -> tuple[list[Waypoint], list[Waypoint]]:
        """
        Extract route waypoints and POI waypoints separately.

        Returns:
            Tuple of (route_waypoints, poi_waypoints)
            - route_waypoints: Just start (if first day) and end location
            - poi_waypoints: All points of interest mentioned
        """
        route_waypoints = []
        poi_waypoints = []
        seen_route = set()
        seen_poi = set()

        # For first day only, add start location to route
        if is_first_day and start_location:
            wp = self._location_to_waypoint(start_location, attribution, "Route start", start_location_type)
            if wp:
                route_waypoints.append(wp)
                seen_route.add(wp.name.lower())

        # Add end location to route (every day)
        if end_location:
            wp = self._location_to_waypoint(end_location, attribution, None, end_location_type)
            if wp and wp.name.lower() not in seen_route:
                route_waypoints.append(wp)
                seen_route.add(wp.name.lower())

        # Now collect all POI waypoints (all locations mentioned)
        # Add start location as POI
        if start_location:
            wp = self._location_to_waypoint(start_location, attribution, None, start_location_type)
            if wp and wp.name.lower() not in seen_poi:
                poi_waypoints.append(wp)
                seen_poi.add(wp.name.lower())

        # Add AI-identified locations as POI
        for loc_name in ai_locations:
            if loc_name.lower() in seen_poi:
                continue
            wp = self._location_to_waypoint(loc_name, attribution)
            if wp:
                poi_waypoints.append(wp)
                seen_poi.add(wp.name.lower())

        # Also scan content for locations in our database
        found_locations = find_locations_in_text(content)
        for name, lat, lon, wp_type in found_locations:
            if name.lower() in seen_poi:
                continue
            seen_poi.add(name.lower())
            poi_waypoints.append(Waypoint(
                name=name,
                latitude=lat,
                longitude=lon,
                waypoint_type=wp_type,
                attribution=attribution
            ))

        # Add end location as POI if not already there
        if end_location and end_location.lower() not in seen_poi:
            wp = self._location_to_waypoint(end_location, attribution, None, end_location_type)
            if wp:
                poi_waypoints.append(wp)

        return route_waypoints, poi_waypoints

    def _location_to_waypoint(
        self,
        name: str,
        attribution: Attribution,
        notes: Optional[str] = None,
        location_type: Optional[str] = None
    ) -> Optional[Waypoint]:
        """Convert a location name to a waypoint."""
        # Try our known locations first
        loc = lookup_location(name)
        if loc:
            lat, lon, wp_type = loc
            # Use provided location_type if given, otherwise use database type
            final_type = location_type if location_type else wp_type
            return Waypoint(
                name=name.title(),
                latitude=lat,
                longitude=lon,
                waypoint_type=final_type,
                notes=notes,
                attribution=attribution
            )

        # Try geocoding
        coords = self.geocoder.geocode(name, self.REGION_HINT)
        if coords:
            # Use provided location_type if given, otherwise default to "poi"
            final_type = location_type if location_type else "poi"
            return Waypoint(
                name=name.title(),
                latitude=coords[0],
                longitude=coords[1],
                waypoint_type=final_type,
                notes=notes,
                attribution=attribution
            )

        return None

    def _fallback_scrape(
        self,
        url: str,
        soup: BeautifulSoup,
        title: str,
        content: str
    ) -> tuple[Optional[DaySummary], Optional[str], bool]:
        """Fallback scraping when AI analysis fails."""
        attribution = self.create_attribution(url, "Slowboat.com", None)

        # Parse day number from title
        day_match = re.search(r'[Dd]ay\s*(\d+)', title)
        day_number = int(day_match.group(1)) if day_match else 0
        is_first_day = (day_number == 1)

        # Parse route endpoints from title
        route_endpoints = self._parse_route_from_title(title)
        start_loc = route_endpoints[0] if route_endpoints else ""
        end_loc = route_endpoints[1] if route_endpoints else ""

        # Build route waypoints (just start/end)
        route_waypoints = []
        if is_first_day and start_loc:
            wp = self._location_to_waypoint(start_loc, attribution, "Route start")
            if wp:
                route_waypoints.append(wp)
        if end_loc:
            wp = self._location_to_waypoint(end_loc, attribution)
            if wp:
                route_waypoints.append(wp)

        # Find all POI waypoints from our database
        poi_waypoints = []
        found_locations = find_locations_in_text(content)
        for name, lat, lon, wp_type in found_locations:
            poi_waypoints.append(Waypoint(
                name=name,
                latitude=lat,
                longitude=lon,
                waypoint_type=wp_type,
                attribution=attribution
            ))

        # Find next day link
        next_url = self._find_next_day_link(soup, url, day_number)

        # Extract distance
        distance = self._extract_distance(content)

        day_summary = DaySummary(
            day_number=day_number,
            url=url,
            title=title,
            start_location=start_loc,
            end_location=end_loc,
            summary=content[:200] + "...",
            highlights=[],
            distance_nm=distance,
            route_waypoints=route_waypoints,
            poi_waypoints=poi_waypoints
        )

        # Assume not final unless we can't find next link
        is_final = next_url is None

        return day_summary, next_url, is_final

    def _parse_route_from_title(self, title: str) -> tuple[str, str] | None:
        """Parse start and end from title like 'Day 1 | Trip | Start to End'."""
        if "|" in title:
            parts = title.split("|")
            route_part = parts[-1].strip()
        else:
            route_part = title

        if " to " in route_part.lower():
            endpoints = re.split(r'\s+to\s+', route_part, flags=re.IGNORECASE)
            if len(endpoints) == 2:
                return (endpoints[0].strip(), endpoints[1].strip())
        return None

    def _find_next_day_link(self, soup: BeautifulSoup, current_url: str, current_day: int) -> Optional[str]:
        """Find the link to the next day's post."""
        next_day = current_day + 1

        # Look for links containing "day-{next_day}"
        for link in soup.find_all("a", href=True):
            href = link["href"]
            if f"day-{next_day}" in href.lower():
                return urljoin(current_url, href)

        # Fall back to nav-next
        return self._find_nav_next_link(soup, current_url)

    def _find_nav_next_link(self, soup: BeautifulSoup, current_url: str) -> Optional[str]:
        """Find the next post link from nav-next div."""
        # Look for nav-next div containing a link
        nav_next_div = soup.find("div", class_="nav-next")
        if nav_next_div:
            link = nav_next_div.find("a", href=True)
            if link:
                href = link["href"]
                log(f"  Found nav-next link: {href}")
                return urljoin(current_url, href)

        # Fallback: look for any link with "next" class
        nav_next = soup.find("a", class_=re.compile(r"nav-next|next", re.I))
        if nav_next and nav_next.get("href"):
            href = nav_next["href"]
            log(f"  Found next link: {href}")
            return urljoin(current_url, href)

        return None

    def _scrape_non_route_page(
        self,
        url: str,
        soup: BeautifulSoup,
        title: str
    ) -> tuple[Optional[DaySummary], Optional[str], bool]:
        """
        Scrape a page that is not part of the route (no "Day" in title).

        Only extracts POIs and follows nav-next link.

        Returns:
            Tuple of (None, next_url, is_final)
            - DaySummary is always None for non-route pages
        """
        content = self._extract_content(soup)
        attribution = self.create_attribution(url, "Slowboat.com", None)

        # Extract POIs from content
        poi_waypoints = []
        found_locations = find_locations_in_text(content)
        for name, lat, lon, wp_type in found_locations:
            poi_waypoints.append(Waypoint(
                name=name,
                latitude=lat,
                longitude=lon,
                waypoint_type=wp_type,
                attribution=attribution
            ))

        if poi_waypoints:
            log(f"  Found {len(poi_waypoints)} POIs on non-route page")

        # Find next page via nav-next
        next_url = self._find_nav_next_link(soup, url)

        # Non-route pages are never "final" - keep following links
        is_final = next_url is None

        return None, next_url, is_final

    def _extract_title(self, soup: BeautifulSoup) -> str:
        """Extract the page title."""
        title_tag = soup.find("h1", class_="entry-title")
        if title_tag:
            return title_tag.get_text(strip=True)
        title_tag = soup.find("title")
        if title_tag:
            return title_tag.get_text(strip=True).split("|")[0].strip()
        return "Unknown"

    def _extract_content(self, soup: BeautifulSoup) -> str:
        """Extract the main content text."""
        content_div = soup.find("div", class_="entry-content")
        if content_div:
            return content_div.get_text(separator="\n", strip=True)
        article = soup.find("article")
        if article:
            return article.get_text(separator="\n", strip=True)
        return soup.get_text(separator="\n", strip=True)

    def _extract_distance(self, content: str) -> Optional[float]:
        """Extract distance in nautical miles."""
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

    def scrape(self, url: str) -> Route:
        """Scrape full trip and return as single route."""
        trip = self.scrape_full_trip(url)
        return trip.to_route()
