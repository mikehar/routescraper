"""Route scrapers package."""
from .base import BaseScraper
from .registry import ScraperRegistry
from .slowboat import SlowboatScraper
from .slowboat_multiday import SlowboatMultiDayScraper, MultiDayTrip
from .marinas import MarinasScraper

__all__ = [
    "BaseScraper",
    "ScraperRegistry",
    "SlowboatScraper",
    "SlowboatMultiDayScraper",
    "MultiDayTrip",
    "MarinasScraper",
]
