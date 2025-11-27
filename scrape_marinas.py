#!/usr/bin/env python3
"""Script to scrape marinas from marinas.com and add to database."""
import argparse
import os
import sys
from pathlib import Path

# Load .env file if present
env_path = Path(__file__).parent / ".env"
if env_path.exists():
    with open(env_path) as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, value = line.split("=", 1)
                os.environ.setdefault(key.strip(), value.strip())

from scrapers import MarinasScraper
from exporters import PostgresExporter


def main():
    parser = argparse.ArgumentParser(
        description="Scrape marinas from marinas.com and add to database"
    )
    parser.add_argument(
        "base_url",
        nargs="?",
        default="https://marinas.com/browse/marina/CA/BC",
        help="Base browse URL (default: https://marinas.com/browse/marina/CA/BC)"
    )
    parser.add_argument(
        "--pages",
        type=int,
        default=18,
        help="Number of pages to scrape (default: 18)"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Don't save to database, just print what would be added"
    )

    args = parser.parse_args()

    print(f"Scraping marinas from: {args.base_url}")
    print(f"Pages to scrape: {args.pages}")
    print("-" * 70)

    # Create scraper
    scraper = MarinasScraper()

    # Scrape all pages
    marinas = scraper.scrape_all_pages(args.base_url, args.pages)

    print()
    print("=" * 70)
    print(f"Total marinas found: {len(marinas)}")

    if args.dry_run:
        print("\nDry run - not saving to database")
        for marina in marinas:
            print(f"  - {marina.name}: ({marina.latitude:.4f}, {marina.longitude:.4f})")
        sys.exit(0)

    # Save to database
    print("\nSaving to database...")
    try:
        db_exporter = PostgresExporter()
        new_count = 0
        existing_count = 0

        for marina in marinas:
            _, is_new = db_exporter._save_waypoint(marina, is_route_waypoint=False)
            if is_new:
                new_count += 1
                print(f"  + {marina.name}")
            else:
                existing_count += 1
                print(f"  = {marina.name} (already exists)")

        db_exporter.close()

        print()
        print(f"Database update complete:")
        print(f"  New marinas added: {new_count}")
        print(f"  Existing marinas: {existing_count}")

    except Exception as e:
        print(f"Database error: {e}", file=sys.stderr)
        import traceback
        traceback.print_exc()
        sys.exit(1)

    print("\nDone!")


if __name__ == "__main__":
    main()
