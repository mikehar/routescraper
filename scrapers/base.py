"""Base scraper class for route extraction."""
from abc import ABC, abstractmethod
from datetime import datetime
from typing import Optional, Any

import requests
from bs4 import BeautifulSoup

from models import Route, Attribution
from geocoder import Geocoder


class BaseScraper(ABC):
    """Base class for all route scrapers."""

    # Override in subclass to indicate multi-day support
    supports_multiday: bool = False

    def __init__(self, geocoder: Optional[Geocoder] = None, **kwargs):
        self.geocoder = geocoder or Geocoder()
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": "RouteScraper/1.0 (route extraction for personal use)"
        })

    def fetch_page(self, url: str) -> BeautifulSoup:
        """Fetch and parse a webpage."""
        response = self.session.get(url, timeout=30)
        response.raise_for_status()
        return BeautifulSoup(response.text, "lxml")

    def create_attribution(self, url: str, source_name: str, author: Optional[str] = None) -> Attribution:
        """Create an attribution object for the source."""
        return Attribution(
            source_url=url,
            source_name=source_name,
            author=author,
            retrieved_at=datetime.now()
        )

    @abstractmethod
    def scrape(self, url: str) -> Route:
        """Scrape a single page/route from the given URL."""
        pass

    def scrape_trip(self, url: str, max_days: int = 50, force_days: int = None) -> Any:
        """
        Scrape a multi-day trip.

        Args:
            url: Starting URL (first day)
            max_days: Maximum days to scrape (stop early if final day detected)
            force_days: Force exactly N days (ignore final day detection)

        Returns:
            Trip object (implementation-specific)

        Raises:
            NotImplementedError: If scraper doesn't support multi-day
        """
        if not self.supports_multiday:
            raise NotImplementedError(
                f"{self.__class__.__name__} does not support multi-day trips"
            )
        # Subclass should override this
        raise NotImplementedError("Subclass must implement scrape_trip()")

    @abstractmethod
    def can_handle(self, url: str) -> bool:
        """Check if this scraper can handle the given URL."""
        pass
