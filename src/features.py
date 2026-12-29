"""One row per hexagon: people, land cover, crowd-pullers, roads, food outlets."""
import json, math, numpy as np, pandas as pd, h3, rasterio
from rasterio.windows import from_bounds
from config import *
FOOD = {"restaurant", "cafe", "fast_food", "food_court"}
def km(a, b): return math.hypot((a[0]-b[0])*110.6, (a[1]-b[1])*111.3*math.cos(math.radians(5.7)))
def window(path):
    with rasterio.open(path) as r:
        w = from_bounds(W, S, E, N, r.transform).round_offsets().round_lengths()
        return r.read(1, window=w), r.window_transform(w), r.nodata
def build():
    a, t, nd = window(RAW / "pop_2026.tif"); a = np.where((a == nd) | (a < 0) | np.isnan(a), 0, a)
    pop = {}
    for i, j in zip(*np.nonzero(a)):
        c = h3.latlng_to_cell(t.f + (i+.5)*t.e, t.c + (j+.5)*t.a, RES); pop[c] = pop.get(c, 0) + float(a[i, j])
    lc, t, _ = window(RAW / "worldcover.tif"); k = 10                      # 10 m pixels -> ~100 m blocks
    H, V = lc.shape[0]//k, lc.shape[1]//k; b = lc[:H*k, :V*k].reshape(H, k, V, k)
    share = {n: (b == v).mean((1, 3)) for n, v in dict(tree=10, crop=40, built=50, water=80, mangrove=95).items()}
    acc = {}
    for i in range(H):
        for j in range(V):
            c = h3.latlng_to_cell(t.f + (i+.5)*k*t.e, t.c + (j+.5)*k*t.a, RES)
            v = acc.setdefault(c, [0]*6); v[0] += 1
            for n, s in enumerate(share.values()): v[n+1] += s[i, j]
    full = np.median([v[0] for v in acc.values()])
    d = pd.DataFrame([{"hex": c, **{n: v[m+1]/v[0] for m, n in enumerate(share)}} for c, v in acc.items() if v[0] > .8*full])
    d = d[d.water < .8].set_index("hex")
    cnt = {k: {} for k in ("food", "shop", "school", "higher_ed", "worship", "health", "industrial", "aquaculture")}
    for e in json.loads((RAW/"osm_places.json").read_text(encoding="utf-8"))["elements"]:
        g = e["tags"]; p = e.get("center", e); m = g.get("amenity"); lu = g.get("landuse")
        q = ("food" if m in FOOD else "shop" if "shop" in g else "school" if m == "school" else "higher_ed" if m in ("university", "college")
             else "worship" if m == "place_of_worship" else "health" if m in ("clinic", "hospital")
             else lu if lu in ("industrial", "aquaculture") else None)
        if q: c = h3.latlng_to_cell(p["lat"], p["lon"], RES); cnt[q][c] = cnt[q].get(c, 0) + 1
    road = {}
    for e in json.loads((RAW/"osm_roads.json").read_text(encoding="utf-8"))["elements"]:
        g = e["geometry"]
        for x, y in zip(g, g[1:]):
            c = h3.latlng_to_cell((x["lat"]+y["lat"])/2, (x["lon"]+y["lon"])/2, RES)
            road[c] = road.get(c, 0) + km((x["lat"], x["lon"]), (y["lat"], y["lon"]))
    d["pop"] = [pop.get(c, 0) for c in d.index]
    d["pop_near"] = [sum(pop.get(x, 0) for x in h3.grid_disk(c, 2)) - pop.get(c, 0) for c in d.index]   # ~2 km ring
    d["road_km"] = [road.get(c, 0) for c in d.index]
    for q, m in cnt.items(): d[q] = [m.get(c, 0) for c in d.index]
    d["anchors_near"] = [sum(cnt[q].get(x, 0) for q in ("school", "higher_ed", "worship", "health", "industrial")
                             for x in h3.grid_disk(c, 1)) for c in d.index]
    d["lat"], d["lon"] = zip(*[h3.cell_to_latlng(c) for c in d.index])
    d["km_uitm"] = [km(p, UITM) for p in zip(d.lat, d.lon)]
    d["merbok"] = d.km_uitm <= MERBOK_KM
    d["block"] = [h3.cell_to_parent(c, 6) for c in d.index]                 # ~36 km2 blocks for spatial CV
    return d.reset_index()
if __name__ == "__main__":
    d = build(); d.to_csv(OUT/"zones.csv", index=False)
    print("zones", len(d), "| Merbok", int(d.merbok.sum()), "| food", int(d.food.sum()), "| shops", int(d["shop"].sum()), "| people", round(d["pop"].sum()))
