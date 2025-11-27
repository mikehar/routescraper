"""Domain-based scraper registry for auto-selecting scrapers."""
from typing import Dict, Type, Optional, List
from urllib.parse import urlparse


class ScraperRegistry:
    """
    Registry for domain-based scraper selection.

    Scrapers register themselves using the @register decorator,
    then get_scraper() auto-selects based on URL domain.
    """

    _scrapers: Dict[str, Type] = {}

    @classmethod
    def register(cls, domain: str):
        """
        Decorator to register a scraper class for a domain.

        Usage:
            @ScraperRegistry.register("slowboat.com")
            class SlowboatScraper(BaseScraper):
                ...
        """
        def decorator(scraper_class):
            cls._scrapers[domain.lower()] = scraper_class
            return scraper_class
        return decorator

    @classmethod
    def get_scraper(cls, url: str, **kwargs):
        """
        Get the appropriate scraper for a URL based on domain.

        Args:
            url: The URL to scrape
            **kwargs: Arguments passed to scraper constructor

        Returns:
            Instantiated scraper for the domain

        Raises:
            ValueError: If no scraper is registered for the domain
        """
        domain = cls._extract_domain(url)

        if domain not in cls._scrapers:
            raise ValueError(
                f"No scraper registered for domain: {domain}\n"
                f"Supported domains: {', '.join(cls.list_supported_domains())}"
            )

        scraper_class = cls._scrapers[domain]
        return scraper_class(**kwargs)

    @classmethod
    def get_scraper_class(cls, url: str) -> Optional[Type]:
        """
        Get the scraper class for a URL without instantiating.

        Args:
            url: The URL to check

        Returns:
            Scraper class or None if not found
        """
        domain = cls._extract_domain(url)
        return cls._scrapers.get(domain)

    @classmethod
    def list_supported_domains(cls) -> List[str]:
        """List all registered domains."""
        return sorted(cls._scrapers.keys())

    @classmethod
    def is_supported(cls, url: str) -> bool:
        """Check if a URL's domain is supported."""
        domain = cls._extract_domain(url)
        return domain in cls._scrapers

    @classmethod
    def _extract_domain(cls, url: str) -> str:
        """Extract the base domain from a URL."""
        parsed = urlparse(url)
        domain = parsed.netloc.lower()

        # Remove www. prefix
        if domain.startswith("www."):
            domain = domain[4:]

        return domain

    @classmethod
    def clear(cls):
        """Clear all registrations (mainly for testing)."""
        cls._scrapers.clear()
