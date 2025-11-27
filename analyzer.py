"""AI-powered page analysis for voyage blog posts."""
import json
import re
from dataclasses import dataclass
from typing import Optional


@dataclass
class VoyageAnalysis:
    """Analysis results for a voyage day."""
    day_number: int
    is_final_day: bool
    start_location: str
    start_location_type: str  # "marina", "anchorage", "mooring", "dock"
    end_location: str
    end_location_type: str    # "marina", "anchorage", "mooring", "dock"
    summary: str
    highlights: list[str]
    weather_conditions: Optional[str]
    distance_nm: Optional[float]
    next_day_url: Optional[str]
    locations_mentioned: list[str]


def parse_ai_response(response_text: str) -> dict:
    """Parse JSON from AI response, handling markdown code blocks."""
    response_text = response_text.strip()

    # First, try direct JSON parse (if it's already valid JSON)
    try:
        return json.loads(response_text)
    except json.JSONDecodeError:
        pass

    # Try to extract JSON from markdown code block
    json_match = re.search(r'```(?:json)?\s*(\{.*?\})\s*```', response_text, re.DOTALL)
    if json_match:
        return json.loads(json_match.group(1))

    # Try to find JSON object between first { and last }
    start_idx = response_text.find('{')
    end_idx = response_text.rfind('}')
    if start_idx != -1 and end_idx != -1 and end_idx > start_idx:
        json_str = response_text[start_idx:end_idx + 1]
        try:
            return json.loads(json_str)
        except json.JSONDecodeError:
            pass

    raise ValueError(f"Could not parse JSON from response: {response_text[:200]}")


# Prompt template for analyzing voyage pages
VOYAGE_ANALYSIS_PROMPT = """Analyze this boating voyage blog post and extract key information.

Return ONLY a JSON object (no markdown, no explanation) with these fields:
{
  "day_number": <integer day number from the title, e.g. 1, 2, 3>,
  "is_final_day": <true if this appears to be the final day of the trip, false otherwise>,
  "start_location": "<specific starting point - use marina/harbor name if mentioned, e.g. 'Ganges Marina' not just 'Ganges'>",
  "start_location_type": "<one of: marina, anchorage, mooring, dock>",
  "end_location": "<specific ending point - use marina/harbor name if mentioned, e.g. 'Clam Bay' for an anchorage>",
  "end_location_type": "<one of: marina, anchorage, mooring, dock>",
  "summary": "<2-3 sentence summary of this day's voyage, including key events>",
  "highlights": ["<highlight 1>", "<highlight 2>", ...],
  "weather_conditions": "<weather mentioned, or null if not mentioned>",
  "distance_nm": <distance in nautical miles if mentioned, or null>,
  "locations_mentioned": ["<location 1>", "<location 2>", ...]
}

IMPORTANT for start/end locations:
- Be SPECIFIC: If they stayed at "Ganges Marina" in Ganges, use "Ganges Marina" not "Ganges"
- If they anchored in a bay, use the bay name (e.g., "Clam Bay") with type "anchorage"
- If they tied to a dock or marina, use the marina name with type "marina" or "dock"
- If they picked up a mooring ball, use the location with type "mooring"
- The title format is usually "Day X | Trip Name | Start to End" - use this as a hint

Location types:
- "marina" = tied up at a marina with services
- "dock" = tied to a public dock or private dock
- "anchorage" = anchored in a bay, cove, or harbor
- "mooring" = picked up a mooring ball

Signs that this is the FINAL day of the trip:
- Mentions arriving at final destination (like Ketchikan, Juneau for Alaska trips)
- Says "end of the trip", "journey complete", "arrived safely"
- Mentions goodbyes, trip wrap-up, or returning home

Extract ALL location names mentioned (harbors, islands, marinas, bays, coves, towns, etc.)"""
