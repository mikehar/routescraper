"""Known boating locations with coordinates for Pacific Northwest."""

# Dictionary of known PNW boating locations
# Format: "location_name": (latitude, longitude, waypoint_type)
KNOWN_LOCATIONS = {
    # Washington - San Juan Islands
    "cap sante": (48.5126, -122.6108, "marina"),
    "cap sante marina": (48.5126, -122.6108, "marina"),
    "anacortes": (48.5126, -122.6128, "town"),

    # Stuart Island
    "prevost harbor": (48.6833, -123.2000, "anchorage"),
    "stuart island": (48.6750, -123.1917, "island"),
    "reid harbor": (48.6694, -123.2103, "anchorage"),
    "turn point": (48.6897, -123.2367, "lighthouse"),

    # San Juan Island
    "roche harbor": (48.6083, -123.1528, "marina"),
    "friday harbor": (48.5350, -123.0164, "marina"),
    "san juan island": (48.5331, -123.0639, "island"),

    # Orcas Island
    "orcas island": (48.6400, -122.8700, "island"),
    "deer harbor": (48.6256, -123.0050, "marina"),
    "west sound": (48.6261, -122.9500, "anchorage"),
    "rosario resort": (48.6450, -122.8683, "marina"),

    # Shaw Island
    "shaw island": (48.5750, -122.9300, "island"),

    # Lopez Island
    "lopez island": (48.4839, -122.8828, "island"),
    "fisherman bay": (48.5194, -122.9150, "anchorage"),

    # Sucia Island
    "sucia island": (48.7550, -122.9017, "island"),
    "fossil bay": (48.7567, -122.9017, "anchorage"),
    "echo bay": (48.7600, -122.8967, "anchorage"),

    # Patos Island
    "patos island": (48.7883, -122.9700, "island"),

    # Matia Island
    "matia island": (48.7500, -122.8467, "island"),

    # British Columbia - Gulf Islands
    "ganges": (48.8550, -123.5003, "town"),
    "ganges marina": (48.8550, -123.5003, "marina"),
    "ganges harbour": (48.8550, -123.5003, "marina"),
    "salt spring island": (48.8167, -123.4833, "island"),

    # Saturna Island
    "saturna island": (48.7833, -123.1333, "island"),
    "lyall harbour": (48.7833, -123.1667, "anchorage"),

    # Pender Islands
    "north pender island": (48.7667, -123.2500, "island"),
    "south pender island": (48.7500, -123.2333, "island"),
    "bedwell harbour": (48.7500, -123.2333, "marina"),
    "port browning": (48.7750, -123.2667, "marina"),

    # Mayne Island
    "mayne island": (48.8500, -123.3000, "island"),
    "miners bay": (48.8500, -123.3000, "anchorage"),

    # Galiano Island
    "galiano island": (48.9167, -123.4167, "island"),
    "montague harbour": (48.8917, -123.3917, "anchorage"),

    # Sidney area
    "sidney": (48.6508, -123.3997, "town"),
    "sidney spit": (48.6500, -123.3333, "anchorage"),
    "van isle marina": (48.6508, -123.3997, "marina"),

    # Victoria area
    "victoria": (48.4284, -123.3656, "city"),
    "inner harbour": (48.4228, -123.3692, "marina"),
    "oak bay": (48.4258, -123.3039, "anchorage"),

    # Nanaimo area
    "nanaimo": (49.1659, -123.9401, "city"),
    "nanaimo harbour": (49.1659, -123.9401, "marina"),
    "newcastle island": (49.1833, -123.9167, "island"),
    "pirates cove": (49.0917, -123.7250, "anchorage"),
    "dodd narrows": (49.1333, -123.8167, "narrows"),
    "silva bay": (49.1500, -123.6967, "marina"),

    # Hornby/Denman Islands
    "hornby island": (49.5333, -124.6667, "island"),
    "tribune bay": (49.5333, -124.6333, "anchorage"),
    "denman island": (49.5333, -124.8167, "island"),

    # Comox/Courtenay area
    "comox": (49.6733, -124.9283, "town"),
    "comox marina": (49.6733, -124.9283, "marina"),
    "courtenay": (49.6878, -124.9903, "city"),

    # Campbell River area
    "campbell river": (50.0244, -125.2475, "city"),
    "discovery harbour marina": (50.0244, -125.2475, "marina"),
    "seymour narrows": (50.1333, -125.3500, "narrows"),
    "quadra island": (50.1000, -125.2167, "island"),

    # Discovery Islands
    "small inlet": (50.2167, -125.2000, "anchorage"),
    "octopus islands": (50.2833, -125.1833, "anchorage"),
    "waiatt bay": (50.2667, -125.1500, "anchorage"),
    "surge narrows": (50.2333, -125.1500, "narrows"),
    "dent rapids": (50.3833, -125.2333, "rapids"),
    "stuart island bc": (50.3833, -125.1167, "island"),
    "big bay": (50.4000, -125.1333, "anchorage"),

    # Desolation Sound
    "desolation sound": (50.0833, -124.6833, "area"),
    "prideaux haven": (50.1167, -124.6500, "anchorage"),
    "tenedos bay": (50.1333, -124.6667, "anchorage"),
    "grace harbour": (50.0667, -124.7000, "anchorage"),
    "refuge cove": (50.1167, -124.8417, "marina"),
    "squirrel cove": (50.1333, -124.9167, "anchorage"),
    "cortes island": (50.0667, -124.9667, "island"),
    "von donop inlet": (50.1167, -124.9833, "anchorage"),
    "gorge harbour": (50.0833, -124.9667, "marina"),
    "blind channel": (50.4167, -125.4833, "marina"),

    # Johnstone Strait area
    "kelsey bay": (50.3958, -125.9550, "marina"),
    "sayward": (50.3833, -125.9500, "town"),
    "helmcken island": (50.4500, -125.9833, "island"),
    "forward harbour": (50.4500, -125.6333, "anchorage"),
    "port neville": (50.4833, -126.0833, "anchorage"),
    "lagoon cove": (50.5833, -126.3167, "marina"),
    "minstrel island": (50.6000, -126.3000, "marina"),
    "bones bay": (50.6833, -126.3833, "anchorage"),
    "potts lagoon": (50.5833, -126.5667, "anchorage"),
    "hanson island": (50.5667, -126.7333, "island"),

    # Broughton Islands
    "telegraph cove": (50.5464, -126.8342, "marina"),
    "alert bay": (50.5903, -126.9200, "town"),
    "sointula": (50.6258, -127.0406, "town"),
    "port mcneill": (50.5875, -127.0850, "town"),
    "port hardy": (50.7233, -127.4928, "town"),
    "echo bay": (50.7333, -126.4833, "marina"),
    "shawl bay": (50.8167, -126.3667, "anchorage"),
    "greenway sound": (50.8000, -126.3167, "anchorage"),
    "sullivan bay": (50.8833, -126.8333, "marina"),
    "blunden harbour": (50.8167, -127.1500, "anchorage"),
    "god's pocket": (50.8333, -127.5667, "marina"),
    "browning passage": (50.8500, -127.5000, "anchorage"),

    # North of Vancouver Island
    "bull harbour": (50.9167, -127.9333, "anchorage"),
    "shushartie bay": (50.8333, -127.7500, "anchorage"),
    "millbrook cove": (51.0000, -127.4333, "anchorage"),
    "allison harbour": (51.0667, -127.5167, "anchorage"),
    "miles inlet": (51.1833, -127.6500, "anchorage"),
    "fury cove": (51.4333, -127.8333, "anchorage"),

    # Central BC Coast
    "rivers inlet": (51.5167, -127.3500, "inlet"),
    "dawsons landing": (51.5333, -127.4000, "marina"),
    "hakai pass": (51.6667, -128.0500, "pass"),
    "spider anchorage": (51.6667, -127.9000, "anchorage"),
    "pruth bay": (51.6833, -128.0833, "anchorage"),
    "namu": (51.8667, -127.8667, "town"),
    "ocean falls": (52.3500, -127.6833, "town"),
    "shearwater": (52.1500, -128.0833, "marina"),
    "bella bella": (52.1667, -128.1500, "town"),

    # Bella Coola area
    "bella coola": (52.3833, -126.7500, "town"),
    "ocean falls": (52.3500, -127.6833, "town"),

    # North Coast BC
    "klemtu": (52.5917, -128.5250, "town"),
    "butedale": (53.1333, -128.6833, "anchorage"),
    "hartley bay": (53.4167, -129.2500, "town"),
    "bishop bay": (53.4833, -129.1000, "anchorage"),
    "kitimat": (54.0500, -128.6500, "city"),
    "prince rupert": (54.3150, -130.3208, "city"),
    "cow bay": (54.3167, -130.3333, "marina"),
    "rushbrook harbour": (54.3150, -130.3208, "marina"),

    # Grenville Channel / Inside Passage
    "lowe inlet": (53.5500, -129.5833, "anchorage"),
    "klewnuggit inlet": (53.6500, -129.7000, "anchorage"),
    "kumealon inlet": (53.4500, -129.4000, "anchorage"),
    "grenville channel": (53.6667, -129.5833, "channel"),

    # Portland Canal area
    "stewart": (55.9333, -130.0000, "town"),
    "hyder": (55.9167, -130.0333, "town"),

    # Alaska - Southeast
    "ketchikan": (55.3422, -131.6461, "city"),
    "wrangell": (56.4700, -132.3767, "town"),
    "petersburg": (56.8128, -132.9556, "town"),
    "juneau": (58.3019, -134.4197, "city"),
    "sitka": (57.0531, -135.3300, "city"),
    "metlakatla": (55.1283, -131.5761, "town"),
    "meyers chuck": (55.7392, -132.2578, "anchorage"),
    "thorne bay": (55.6878, -132.5214, "town"),
    "klawock": (55.5519, -133.0917, "town"),
    "craig": (55.4764, -133.1483, "town"),
    "elfin cove": (58.1944, -136.3433, "town"),
    "hoonah": (58.1103, -135.4436, "town"),
    "tenakee springs": (57.7806, -135.2189, "town"),
    "angoon": (57.5033, -134.5850, "town"),
    "baranof": (57.0897, -134.8367, "town"),
    "port alexander": (56.2478, -134.6456, "town"),
    "warm springs bay": (57.0886, -134.8333, "anchorage"),
    "red bluff bay": (56.8500, -134.7500, "anchorage"),
    "thomas bay": (57.0833, -132.8500, "anchorage"),
    "le conte bay": (56.8333, -132.5000, "anchorage"),
    "fords terror": (57.5833, -133.0000, "anchorage"),
    "tracy arm": (57.8333, -133.6167, "inlet"),
    "endicott arm": (57.6667, -133.3000, "inlet"),
    "taku harbour": (58.0667, -134.0167, "anchorage"),
    "auke bay": (58.3800, -134.6400, "marina"),
    "funter bay": (58.2500, -134.9000, "anchorage"),
    "icy strait": (58.2000, -135.5000, "strait"),

    # Tenderfoot Creek / Clam Bay area (Gulf Islands BC)
    "clam bay": (48.8000, -123.2833, "anchorage"),
    "thetis island": (48.9833, -123.6667, "island"),
    "telegraph harbour": (48.9833, -123.6500, "marina"),
    "chemainus": (48.9267, -123.7100, "town"),
    "ladysmith": (48.9975, -123.8203, "town"),
    "boat harbour": (49.0667, -123.8167, "anchorage"),
}


def lookup_location(name: str) -> tuple[float, float, str] | None:
    """
    Look up a location by name.

    Args:
        name: Location name to look up (case-insensitive)

    Returns:
        Tuple of (latitude, longitude, waypoint_type) or None if not found
    """
    normalized = name.lower().strip()
    return KNOWN_LOCATIONS.get(normalized)


def find_locations_in_text(text: str) -> list[tuple[str, float, float, str]]:
    """
    Find all known locations mentioned in text.

    Args:
        text: Text to search for location mentions

    Returns:
        List of tuples: (matched_name, latitude, longitude, waypoint_type)
    """
    text_lower = text.lower()
    found = []
    seen = set()

    # Sort by length (longest first) to match more specific names first
    sorted_locations = sorted(KNOWN_LOCATIONS.keys(), key=len, reverse=True)

    for location_name in sorted_locations:
        if location_name in text_lower and location_name not in seen:
            lat, lon, wp_type = KNOWN_LOCATIONS[location_name]
            # Use title case for display
            display_name = location_name.title()
            found.append((display_name, lat, lon, wp_type))
            seen.add(location_name)

    return found
