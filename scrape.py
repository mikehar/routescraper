#!/usr/bin/env python3
"""Main script for scraping routes and exporting to GPX/GeoJSON."""
import argparse
import json
import os
import re
import sys
from pathlib import Path
from urllib.parse import urljoin

# Load .env file if present
env_path = Path(__file__).parent / ".env"
if env_path.exists():
    with open(env_path) as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, value = line.split("=", 1)
                os.environ.setdefault(key.strip(), value.strip())

import requests
from bs4 import BeautifulSoup

from models import Route
from geocoder import Geocoder
from scrapers import ScraperRegistry, SlowboatScraper, SlowboatMultiDayScraper
from exporters import GPXExporter, GeoJSONExporter, PostgresExporter

# Analysis prompt for Claude (double braces escape format placeholders)
ANALYSIS_PROMPT = """Analyze this boating voyage blog post and extract key information.

Return ONLY a JSON object (no markdown, no explanation) with these fields:
{{
  "day_number": <integer day number from the title, e.g. 1, 2, 3>,
  "is_final_day": <true if this appears to be the final day of the trip, false otherwise>,
  "start_location": "<starting point for this day's voyage>",
  "end_location": "<ending point/destination for this day>",
  "summary": "<2-3 sentence summary of this day's voyage, including key events>",
  "highlights": ["<notable event 1>", "<notable event 2>"],
  "weather_conditions": "<weather mentioned, or null if not mentioned>",
  "distance_nm": <distance in nautical miles if mentioned, or null>,
  "locations_mentioned": ["<location 1>", "<location 2>", ...]
}}

Signs that this is the FINAL day of the trip:
- Mentions arriving at final destination (like Ketchikan, Juneau for Alaska trips)
- Says "end of the trip", "journey complete", "arrived safely"
- Mentions goodbyes, trip wrap-up, or returning home

Extract ALL location names mentioned (harbors, islands, marinas, bays, coves, towns, etc.)

TITLE: {title}

CONTENT:
{content}"""


def main():
    parser = argparse.ArgumentParser(
        description="Scrape route information from web sources and export to GPX/GeoJSON"
    )
    parser.add_argument("url", nargs="?", help="URL to scrape (first day of trip for multi-day)")
    parser.add_argument(
        "-o", "--output",
        default="route",
        help="Output filename base (without extension). Default: route"
    )
    parser.add_argument(
        "--days",
        type=int,
        help="Force scraping exactly N days (ignores final day detection)"
    )
    parser.add_argument(
        "--max-days",
        type=int,
        default=50,
        help="Maximum number of days to scrape (default: 50, stops early if final day detected)"
    )
    parser.add_argument(
        "--gpx-only",
        action="store_true",
        help="Only export GPX format"
    )
    parser.add_argument(
        "--geojson-only",
        action="store_true",
        help="Only export GeoJSON format"
    )
    parser.add_argument(
        "--summary",
        action="store_true",
        help="Output trip summary to console"
    )
    parser.add_argument(
        "--no-ai",
        action="store_true",
        help="Use heuristic analysis instead of Claude AI"
    )
    parser.add_argument(
        "--db",
        action="store_true",
        help="Export to PostgreSQL database (in addition to files)"
    )
    parser.add_argument(
        "--db-only",
        action="store_true",
        help="Export to PostgreSQL database only (no files)"
    )
    parser.add_argument(
        "--trip-id",
        type=str,
        help="Custom trip ID for database export (auto-generated from name if not provided)"
    )
    parser.add_argument(
        "--list-domains",
        action="store_true",
        help="List supported domains and exit"
    )
    parser.add_argument(
        "--waypoints-only",
        action="store_true",
        help="Only add waypoints/POIs to database (no trip, days, or route records)"
    )
    parser.add_argument(
        "--no-final-check",
        action="store_true",
        help="Don't stop when final day is detected (keep following nav-next links)"
    )

    args = parser.parse_args()

    # Handle --list-domains
    if args.list_domains:
        print("Supported domains:")
        for domain in ScraperRegistry.list_supported_domains():
            print(f"  - {domain}")
        sys.exit(0)

    # URL is required if not using --list-domains
    if not args.url:
        parser.error("url is required")

    print(f"Scraping: {args.url}")
    print("-" * 70)

    # Initialize geocoder
    geocoder = Geocoder()

    # Get scraper from registry
    try:
        scraper = ScraperRegistry.get_scraper(
            args.url,
            geocoder=geocoder,
            use_ai=not args.no_ai
        )
        print(f"Using scraper: {scraper.__class__.__name__}")
        if args.no_ai:
            print("Mode: Heuristic analysis (no AI)")
        else:
            print("Mode: Claude AI analysis")
    except ValueError as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)

    # Scrape the route
    if scraper.supports_multiday:
        # Use scrape_trip for multi-day capable scrapers
        if args.days:
            print(f"Forcing exactly {args.days} days")
        else:
            print(f"Max days: {args.max_days} (will stop early if final day detected)")

        trip = scraper.scrape_trip(
            args.url,
            max_days=args.max_days,
            force_days=args.days,
            ignore_final=args.no_final_check
        )
        route = trip.to_route()

        if args.summary:
            print("\n" + "=" * 70)
            print("TRIP SUMMARY")
            print("=" * 70)
            for day in trip.days:
                print(f"\nDay {day.day_number}: {day.start_location} -> {day.end_location}")
                print(f"  {day.summary}")
                if day.highlights:
                    print(f"  Highlights: {', '.join(day.highlights)}")
    else:
        print("Extracting route information...")
        route = scraper.scrape(args.url)
        trip = None

    print(f"\nRoute: {route.name}")
    print(f"Waypoints found: {len(route.waypoints)}")
    if route.total_distance_nm:
        print(f"Total distance: {route.total_distance_nm:.1f} nm")
    print()

    # Export to files (unless --db-only or --waypoints-only)
    output_base = Path(args.output)

    if not args.db_only and not args.waypoints_only:
        if not args.geojson_only:
            gpx_exporter = GPXExporter()
            gpx_exporter.export(route, f"{output_base}.gpx")

        if not args.gpx_only:
            geojson_exporter = GeoJSONExporter()
            geojson_exporter.export(route, f"{output_base}.geojson")

    # Export to database (if --db or --db-only or --waypoints-only)
    if args.db or args.db_only or args.waypoints_only:
        print("\nExporting to database...")
        try:
            db_exporter = PostgresExporter()

            if args.waypoints_only:
                # Only add waypoints/POIs, no trip/route records
                db_exporter.export_waypoints_only(trip if trip else route)
            elif trip is not None:
                # Use export_trip for multi-day trips to preserve day structure
                trip_id = db_exporter.export_trip(trip, args.trip_id)
                print(f"Database export successful. Trip ID: {trip_id}")
            else:
                trip_id = db_exporter.export(route, args.trip_id)
                print(f"Database export successful. Trip ID: {trip_id}")

            db_exporter.close()
        except Exception as e:
            print(f"Database export failed: {e}", file=sys.stderr)
            import traceback
            traceback.print_exc()
            if args.db_only or args.waypoints_only:
                sys.exit(1)

    print("\nDone!")


if __name__ == "__main__":
    main()
