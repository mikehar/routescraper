#!/usr/bin/env python3
"""Import waypoints from a GPX file to the database."""
import argparse
import os
import sys
from pathlib import Path
from datetime import datetime
import xml.etree.ElementTree as ET

# Load .env file if present
env_path = Path(__file__).parent / ".env"
if env_path.exists():
    with open(env_path) as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, value = line.split("=", 1)
                os.environ.setdefault(key.strip(), value.strip())

from models import Waypoint, Attribution
from exporters import PostgresExporter
from database.models import POIModel as POI


def parse_gpx(gpx_file: str) -> list:
    """Parse GPX file and extract waypoints from wpt or rtept elements."""
    tree = ET.parse(gpx_file)
    root = tree.getroot()

    # GPX namespace
    ns = {'gpx': 'http://www.topografix.com/GPX/1/1'}

    # Also try without namespace for older GPX files
    waypoints = []

    # Try to find route name
    route_name = None
    rte = root.find('.//gpx:rte', ns) or root.find('.//rte')
    if rte is not None:
        name_elem = rte.find('gpx:name', ns) or rte.find('name')
        if name_elem is not None:
            route_name = name_elem.text

    # Look for waypoints (wpt elements)
    for wpt in root.findall('.//gpx:wpt', ns) + root.findall('.//wpt'):
        lat = float(wpt.get('lat'))
        lon = float(wpt.get('lon'))

        # Get name
        name_elem = wpt.find('gpx:name', ns) or wpt.find('name')
        name = name_elem.text.strip() if name_elem is not None and name_elem.text else "Unknown"

        # Get type if available
        type_elem = wpt.find('gpx:type', ns) or wpt.find('type')
        wpt_type = type_elem.text.lower() if type_elem is not None and type_elem.text else "waypoint"

        # Check for label_text in extensions (for some GPX formats)
        label_ns = {'label': 'http://www.topografix.com/GPX/gpx_overlay/0/3'}
        label_text = wpt.find('.//label:label_text', label_ns)
        if label_text is not None and label_text.text:
            name = label_text.text.strip()

        waypoints.append({
            'name': name,
            'lat': lat,
            'lon': lon,
            'type': wpt_type,
            'route_name': route_name,
        })

    # Look for route points (rtept elements) - try with namespace first
    import re
    rtept_elements = root.findall('.//gpx:rtept', ns)
    if not rtept_elements:
        rtept_elements = root.findall('.//rtept')

    for rtept in rtept_elements:
        lat = float(rtept.get('lat'))
        lon = float(rtept.get('lon'))

        # Get name - try with namespace first, then without
        name_elem = rtept.find('gpx:name', ns)
        if name_elem is None:
            name_elem = rtept.find('name')
        name = name_elem.text.strip() if name_elem is not None and name_elem.text else "Unknown"

        # Clean up name (remove leading numbers like "01 ", "02 ")
        clean_name = re.sub(r'^\d+\s+', '', name)

        waypoints.append({
            'name': clean_name,
            'lat': lat,
            'lon': lon,
            'type': 'waypoint',
            'route_name': route_name,
        })

    return waypoints


def main():
    parser = argparse.ArgumentParser(
        description="Import waypoints from a GPX file to the database"
    )
    parser.add_argument("gpx_file", help="Path to the GPX file")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Don't save to database, just show what would be imported"
    )
    parser.add_argument(
        "--type",
        default=None,
        help="Override waypoint type (e.g., 'marina', 'anchorage', 'waypoint')"
    )
    parser.add_argument(
        "--source",
        default=None,
        help="Source name for attribution"
    )

    args = parser.parse_args()

    gpx_path = Path(args.gpx_file).expanduser()
    if not gpx_path.exists():
        print(f"Error: File not found: {gpx_path}", file=sys.stderr)
        sys.exit(1)

    print(f"Parsing GPX file: {gpx_path}")
    waypoints = parse_gpx(str(gpx_path))

    print(f"Found {len(waypoints)} waypoints")
    if waypoints and waypoints[0].get('route_name'):
        print(f"Route name: {waypoints[0]['route_name']}")

    if args.dry_run:
        print("\nDry run - not saving to database")
        for wp in waypoints:
            print(f"  - {wp['name']}: ({wp['lat']:.4f}, {wp['lon']:.4f}) [{wp['type']}]")
        sys.exit(0)

    # Determine source name
    source_name = args.source or gpx_path.stem

    # Save to database
    print("\nSaving to database...")
    db_exporter = PostgresExporter()
    new_count = 0
    existing_count = 0

    for wp_data in waypoints:
        # Check if waypoint with this name already exists
        existing = db_exporter.repo._get_session().query(POI).filter(
            POI.name == wp_data['name']
        ).first()

        if existing:
            existing_count += 1
            print(f"  = {wp_data['name']} (already exists)")
            continue

        # Create waypoint
        attribution = Attribution(
            source_url=f"file://{gpx_path}",
            source_name=source_name,
            author=None,
            retrieved_at=datetime.now(),
        )

        wp = Waypoint(
            name=wp_data['name'],
            latitude=wp_data['lat'],
            longitude=wp_data['lon'],
            waypoint_type=args.type or wp_data['type'],
            notes=wp_data.get('route_name'),
            attribution=attribution,
        )

        _, is_new = db_exporter._save_waypoint(wp, is_route_waypoint=True)
        if is_new:
            new_count += 1
            print(f"  + {wp_data['name']}")
        else:
            existing_count += 1
            print(f"  ~ {wp_data['name']} (nearby duplicate)")

    db_exporter.close()

    print()
    print(f"Import complete:")
    print(f"  New waypoints added: {new_count}")
    print(f"  Existing/skipped: {existing_count}")


if __name__ == "__main__":
    main()
