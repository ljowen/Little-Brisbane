"""Tiny Brisbane - shared settings for the fetch and bake scripts."""

# Bounding box of the diorama (south, west, north, east), WGS84 degrees.
# About 5.5 km square: West End to New Farm, Woolloongabba to Fortitude Valley.
BBOX = (-27.495, 153.000, -27.445, 153.055)

# Stored coordinates are integers in this many metres (0.5 = half-metre grid).
UNIT = 0.5

# Simplification tolerances, metres.
TOL_WATER = 2.0
TOL_GREEN = 3.0
TOL_LINE = 1.5
TOL_BUILDING = 1.0

# Minimum areas, square metres. Raise these to shrink the output.
MIN_WATER_AREA = 400
MIN_GREEN_AREA = 400
MIN_BUILDING_AREA = 25

# Buildings smaller than this footprint AND lower than this height are stored
# as an oriented rectangle (6 numbers) instead of a full outline.
RECT_MAX_AREA = 600
RECT_MAX_HEIGHT = 20

# Building height guesses when OpenStreetMap has no height tag.
LEVEL_HEIGHT = 3.2
DEFAULT_HEIGHTS = {
    "house": 5, "detached": 5, "semidetached_house": 6, "terrace": 6,
    "residential": 6, "garage": 3, "garages": 3, "shed": 3, "carport": 3,
    "roof": 4, "apartments": 14, "hotel": 20, "commercial": 10, "office": 14,
    "retail": 6, "industrial": 8, "warehouse": 8, "school": 8,
    "university": 12, "hospital": 16, "church": 12, "stadium": 25,
    "train_station": 8, "parking": 9,
}
FALLBACK_HEIGHT = 6

# Size budget for the baked map, gzipped bytes (the whole app aims for 1.5 MB).
MAP_BUDGET_GZ = 1_000_000

OVERPASS_URLS = [
    "https://overpass-api.de/api/interpreter",
    "https://overpass.private.coffee/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
    "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
]
RAW_DIR = "data/raw"
OUT_FILE = "data/tiny_brisbane.json"
