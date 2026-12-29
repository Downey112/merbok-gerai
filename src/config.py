from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
RAW, OUT = ROOT / "data/raw", ROOT / "data/output"
S, W, N, E = 5.45, 100.33, 5.90, 100.75        # study box: Merbok and its surroundings
UITM = (5.7074, 100.4465)                      # UiTM Kedah, from OpenStreetMap
MERBOK_KM = 5                                  # "Merbok" = zones within 5 km of UiTM
RES = 8                                        # H3 resolution, about 0.7 km2
MONGO, DB = "mongodb://127.0.0.1:27027", "merbok_gerai"
