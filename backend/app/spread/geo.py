"""Coordinates for taluks.

The existing `taluks` table has NO latitude/longitude and we are not allowed
to change the schema (zero breaking changes), so coordinates live here.

Resolution order for a taluk name:
  1. TALUK_GEO (explicit, editable below)
  2. the 40-city table from your original locations.py (same name)
<<<<<<< HEAD
  3. approximate point near the district anchor (DISTRICT_ANCHOR below),
     flagged `approximate` and listed in /spread/meta.approximate_taluks
  4. unmapped (district unknown too) -> skipped, listed in /spread/meta.unmapped_taluks
=======
  3. unmapped -> skipped on the map and listed in /spread/meta.unmapped_taluks
>>>>>>> fe0407c8ffe7eea519a2a2fe489a0a3a634582d5

Coordinates below are APPROXIMATE town-centre values (good enough for a
50 km neighbour radius). Verify/replace them for anything you present.
Format: name -> (lat, lon, connectivity_score 1-10, healthcare_index 1-10)
"""

<<<<<<< HEAD
import math
import zlib

=======
>>>>>>> fe0407c8ffe7eea519a2a2fe489a0a3a634582d5
TALUK_GEO = {
    # Kodagu
    "Madikeri":                (12.4244, 75.7382, 6, 7),
    "Somwarpet":               (12.5970, 75.8520, 4, 5),
    "Virajpet":                (12.1930, 75.8040, 5, 5),
    "Ponnampet":               (12.1450, 75.9300, 4, 4),
    "Kushalnagar":             (12.4590, 75.9570, 5, 5),
    # Mysuru
    "Mysuru":                  (12.2958, 76.6394, 9, 9),
    "Hunsur":                  (12.3030, 76.2900, 6, 5),
    "Nanjangud":               (12.1180, 76.6800, 6, 6),
    "Tirumakudalu Narasipura": (12.2130, 76.9020, 5, 5),
    "Krishnarajanagara":       (12.4350, 76.3770, 5, 5),
    "Heggadadevankote":        (12.0860, 76.3400, 4, 4),
    "Periyapatna":             (12.3360, 76.0970, 4, 4),
    "Saraguru":                (11.9870, 76.4600, 3, 3),
    "Saligrama":               (12.4150, 76.3430, 4, 4),
}

_CITY_CACHE = None


def _cities():
    """Lazy import so a missing/renamed file can never break startup."""
    global _CITY_CACHE
    if _CITY_CACHE is None:
        try:
            from .cities import CITIES
            _CITY_CACHE = {c["name"].lower(): c for c in CITIES}
        except Exception:
            _CITY_CACHE = {}
    return _CITY_CACHE


<<<<<<< HEAD
# District anchor points for taluks that have no exact coordinates yet.
# Inland towns are used for coastal districts so offsets stay on land.
# Format: district name (as in the districts table) -> (lat, lon)
DISTRICT_ANCHOR = {
    "Bagalkot": (16.1867, 75.6961),
    "Ballari": (15.1394, 76.9214),
    "Belagavi": (15.8497, 74.4977),
    "Bengaluru Rural": (13.2925, 77.5385),     # Doddaballapura
    "Bengaluru Urban": (12.9716, 77.5946),
    "Bidar": (17.9133, 77.5301),
    "Chamarajanagar": (11.9261, 76.9437),
    "Chikkaballapur": (13.4355, 77.7315),
    "Chikkamagaluru": (13.3153, 75.7754),
    "Chitradurga": (14.2251, 76.3983),
    "Dakshina Kannada": (12.7597, 75.2017),    # Puttur (inland)
    "Davanagere": (14.4644, 75.9218),
    "Dharwad": (15.4589, 75.0078),
    "Gadag": (15.4315, 75.6350),
    "Hassan": (13.0033, 76.1004),
    "Haveri": (14.7935, 75.4041),
    "Kalaburagi": (17.3297, 76.8343),
    "Kodagu": (12.4244, 75.7382),
    "Kolar": (13.1367, 78.1290),
    "Koppal": (15.3452, 76.1548),
    "Mandya": (12.5218, 76.8951),
    "Mysuru": (12.2958, 76.6394),
    "Raichur": (16.2076, 77.3463),
    "Ramanagara": (12.7219, 77.2810),
    "Shivamogga": (13.9299, 75.5681),
    "Tumakuru": (13.3409, 77.1010),
    "Udupi": (13.3500, 74.9500),               # inland of Udupi town
    "Uttara Kannada": (14.6196, 74.8355),      # Sirsi (inland)
    "Vijayanagara": (15.2695, 76.3871),
    "Vijayapura": (16.8302, 75.7100),
    "Yadgir": (16.7704, 77.1376),
}
_ANCHOR_ALIASES = {"bagalkote": "Bagalkot", "chikkaballapura": "Chikkaballapur",
                   "chamarajanagara": "Chamarajanagar", "yadagiri": "Yadgir",
                   "mysore": "Mysuru", "bangalore urban": "Bengaluru Urban",
                   "bangalore rural": "Bengaluru Rural"}


def _anchor(district_name):
    if not district_name:
        return None
    if district_name in DISTRICT_ANCHOR:
        return DISTRICT_ANCHOR[district_name]
    key = district_name.strip().lower()
    for name, point in DISTRICT_ANCHOR.items():
        if name.lower() == key:
            return point
    alias = _ANCHOR_ALIASES.get(key)
    return DISTRICT_ANCHOR.get(alias) if alias else None


def _approximate(taluk_name: str, district_name: str):
    """Stable point ~7-11 km from the district anchor (same taluk -> same point)."""
    anchor = _anchor(district_name)
    if anchor is None:
        return None
    h = zlib.crc32(taluk_name.strip().lower().encode("utf-8"))
    angle = (h % 360) * math.pi / 180
    radius = 0.06 + ((h >> 9) % 40) / 1000          # 0.06-0.10 degrees
    return {"latitude": round(anchor[0] + radius * math.sin(angle), 4),
            "longitude": round(anchor[1] + radius * math.cos(angle), 4),
            "connectivity_score": DEFAULT_SCORE, "healthcare_index": DEFAULT_SCORE,
            "approximate": True}


DEFAULT_SCORE = 5


def resolve_geo(taluk_name: str, district_name: str = None):
    """Return dict(latitude, longitude, connectivity_score, healthcare_index, approximate) or None.

    Exact coordinates (TALUK_GEO, then the city table) are preferred. Without
    them, the taluk gets an approximate point near its district anchor so its
    reports still reach the map and the forecast; `approximate` is True then.
    None only when neither the taluk nor its district is known.
    """
    if taluk_name in TALUK_GEO:
        lat, lon, conn, hc = TALUK_GEO[taluk_name]
        return {"latitude": lat, "longitude": lon,
                "connectivity_score": conn, "healthcare_index": hc, "approximate": False}
=======
def resolve_geo(taluk_name: str):
    """Return dict(latitude, longitude, connectivity_score, healthcare_index) or None."""
    if taluk_name in TALUK_GEO:
        lat, lon, conn, hc = TALUK_GEO[taluk_name]
        return {"latitude": lat, "longitude": lon,
                "connectivity_score": conn, "healthcare_index": hc}
>>>>>>> fe0407c8ffe7eea519a2a2fe489a0a3a634582d5
    city = _cities().get(taluk_name.lower())
    if city:
        return {"latitude": city["latitude"], "longitude": city["longitude"],
                "connectivity_score": city["connectivity_score"],
<<<<<<< HEAD
                "healthcare_index": city["healthcare_index"], "approximate": False}
    return _approximate(taluk_name, district_name)
=======
                "healthcare_index": city["healthcare_index"]}
    return None
>>>>>>> fe0407c8ffe7eea519a2a2fe489a0a3a634582d5
