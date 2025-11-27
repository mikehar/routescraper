"""Scraper for marinas.com marina listings."""
import json
import re
from typing import List, Optional
from urllib.parse import urlparse

from bs4 import BeautifulSoup

from .base import BaseScraper
from .registry import ScraperRegistry
from models import Route, Waypoint, Attribution
from datetime import datetime


@ScraperRegistry.register("marinas.com")
class MarinasScraper(BaseScraper):
    """Scraper for marinas.com marina directory."""

    supports_multiday: bool = False

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.source_name = "Marinas.com"

    def can_handle(self, url: str) -> bool:
        """Check if this scraper can handle the given URL."""
        parsed = urlparse(url)
        return "marinas.com" in parsed.netloc.lower()

    def scrape(self, url: str) -> Route:
        """
        Scrape a single marina page.

        Returns a Route with one waypoint (the marina).
        """
        soup = self.fetch_page(url)
        marina = self._extract_marina_from_page(soup, url)

        if marina is None:
            raise ValueError(f"Could not extract marina data from {url}")

        route = Route(
            name=marina.name,
            waypoints=[marina],
            description=f"Marina: {marina.name}",
            attribution=marina.attribution,
        )
        return route

    def scrape_browse_page(self, url: str) -> List[str]:
        """
        Scrape a browse/listing page and return marina URLs.

        Args:
            url: Browse page URL like https://marinas.com/browse/marina/CA/BC/1

        Returns:
            List of marina detail page URLs
        """
        soup = self.fetch_page(url)
        marina_urls = []

        # Find all marina links - they follow pattern /view/marina/...
        for link in soup.find_all("a", href=True):
            href = link["href"]
            if "/view/marina/" in href:
                # Make absolute URL if needed
                if href.startswith("/"):
                    href = f"https://marinas.com{href}"
                if href not in marina_urls:
                    marina_urls.append(href)

        return marina_urls

    def scrape_all_pages(self, base_url: str, num_pages: int) -> List[Waypoint]:
        """
        Scrape all browse pages and return marina waypoints.

        Args:
            base_url: Base browse URL like https://marinas.com/browse/marina/CA/BC
            num_pages: Number of pages to scrape

        Returns:
            List of Waypoint objects for all marinas
        """
        all_marinas = []
        all_urls = set()

        for page_num in range(1, num_pages + 1):
            page_url = f"{base_url}/{page_num}"
            print(f"Fetching page {page_num}/{num_pages}: {page_url}")

            marina_urls = self.scrape_browse_page(page_url)
            print(f"  Found {len(marina_urls)} marina links")

            for marina_url in marina_urls:
                if marina_url in all_urls:
                    continue
                all_urls.add(marina_url)

                try:
                    print(f"    Scraping: {marina_url.split('/')[-1][:50]}...")
                    soup = self.fetch_page(marina_url)
                    marina = self._extract_marina_from_page(soup, marina_url)
                    if marina:
                        all_marinas.append(marina)
                        print(f"      -> {marina.name} ({marina.latitude:.4f}, {marina.longitude:.4f})")
                    else:
                        print(f"      -> Could not extract marina data")
                except Exception as e:
                    print(f"      -> Error: {e}")

        return all_marinas

    def _extract_marina_from_page(self, soup: BeautifulSoup, url: str) -> Optional[Waypoint]:
        """
        Extract marina data from a detail page.

        Looks for JSON-LD structured data with latitude/longitude.
        """
        # Find JSON-LD script tag
        script_tag = soup.find("script", type="application/ld+json")
        if not script_tag or not script_tag.string:
            return None

        try:
            # Strip whitespace before parsing
            data = json.loads(script_tag.string.strip())
        except json.JSONDecodeError:
            return None

        # Handle @graph structure (marinas.com uses this)
        if isinstance(data, dict) and "@graph" in data:
            graph = data["@graph"]
            # Find LocalBusiness in the graph
            marina_data = None
            for item in graph:
                if item.get("@type") in ["LocalBusiness", "Marina", "BoatStorage"]:
                    marina_data = item
                    break
            if not marina_data:
                return None
        elif isinstance(data, list):
            # Find LocalBusiness or Marina type
            marina_data = None
            for item in data:
                if item.get("@type") in ["LocalBusiness", "Marina", "BoatStorage"]:
                    marina_data = item
                    break
            if not marina_data:
                marina_data = data[0] if data else None
        else:
            marina_data = data

        if not marina_data:
            return None

        # Extract coordinates
        geo = marina_data.get("geo", {})
        latitude = geo.get("latitude")
        longitude = geo.get("longitude")

        if latitude is None or longitude is None:
            return None

        # Extract name
        name = marina_data.get("name", "Unknown Marina")

        # Extract address for notes
        address = marina_data.get("address", {})
        if isinstance(address, dict):
            address_str = address.get("streetAddress", "")
            city = address.get("addressLocality", "")
            region = address.get("addressRegion", "")
            postal = address.get("postalCode", "")
            address_parts = [p for p in [address_str, city, region, postal] if p]
            notes = ", ".join(address_parts) if address_parts else None
        else:
            notes = str(address) if address else None

        # Create attribution
        attribution = Attribution(
            source_url=url,
            source_name=self.source_name,
            author=None,
            retrieved_at=datetime.now(),
        )

        return Waypoint(
            name=name,
            latitude=float(latitude),
            longitude=float(longitude),
            waypoint_type="marina",
            notes=notes,
            attribution=attribution,
        )
