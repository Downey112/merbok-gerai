"""Download map, population and official district data. Saved copies are reused; add --refresh to download again."""
import json, sys, time, requests, pandas as pd
from concurrent.futures import ThreadPoolExecutor
from config import *
B = f"{S},{W},{N},{E}"
Q = {
 "osm_places": f'''[out:json][timeout:50];(nwr({B})[amenity];nwr({B})[shop];nwr({B})[office];nwr({B})[landuse=industrial];
   nwr({B})[landuse=aquaculture];nwr({B})[railway=station];);out tags center;''',
 "osm_roads": f'[out:json][timeout:50];way({B})[highway~"^(trunk|primary|secondary|tertiary)$"];out tags geom;',
 "osm_names": '[out:json][timeout:40];node(5.64,100.38,5.78,100.52)[place~"^(town|village|suburb|hamlet|neighbourhood)$"][name];out;',
}
REFRESH = "--refresh" in sys.argv
RASTERS = {"pop_2026.tif": "https://data.worldpop.org/GIS/Population/Global_2015_2030/R2025A/2026/MYS/v1/100m/constrained/mys_pop_2026_CN_100m_R2025A_v1.tif",
    "worldcover.tif": "https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/ESA_WorldCover_10m_2021_v200_N03E099_Map.tif"}
def raster(n):
    if (RAW/n).exists() and not REFRESH: return n, "saved copy"
    r = requests.get(RASTERS[n], timeout=300); r.raise_for_status(); (RAW/n).write_bytes(r.content); return n, len(r.content)
def osm(name):
    if (RAW/f"{name}.json").exists() and not REFRESH: return name, "saved copy"
    err = None
    for ep in 2*("https://overpass-api.de/api/interpreter", "https://overpass.kumi.systems/api/interpreter"):
        try:
            r = requests.post(ep, data={"data": Q[name]}, headers={"User-Agent": "research-script/1.0"}, timeout=55)
            r.raise_for_status(); d = r.json()
            assert d["elements"], "empty"
            (RAW / f"{name}.json").write_text(json.dumps(d), encoding="utf-8")
            return name, len(d["elements"])
        except Exception as e: err = e; time.sleep(5)
    raise RuntimeError(f"{name}: {err}")
def table(n):
    if (RAW/f"{n}.csv").exists() and not REFRESH: return n, "saved copy"
    b = "https://storage.data.gov.my/agriculture/" if n.startswith("crops") else "https://storage.dosm.gov.my/hies/"
    d = pd.read_parquet(b + n + ".parquet"); d = d[d.district == "Kuala Muda"]
    d.to_csv(RAW / f"{n}.csv", index=False); return n, len(d)
if __name__ == "__main__":
    RAW.mkdir(parents=True, exist_ok=True); OUT.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(5) as ex:
        jobs = [ex.submit(osm, k) for k in Q] + [ex.submit(table, t) for t in ("crops_district_area", "crops_district_production", "hies_district")] + [ex.submit(raster, r) for r in RASTERS]
        for j in jobs: print(*j.result())
