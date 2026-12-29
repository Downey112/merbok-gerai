"""Monte Carlo: chance that a zone x product x format covers its costs, owner's labour included.
The same random draws are used for every zone, so zones are compared fairly. Output is a scenario
result, not a forecast: most inputs are assumptions (see assumptions.csv)."""
import json, numpy as np, pandas as pd, h3
from scipy.stats import rankdata
from config import *
from features import km
RUNS, SEED = 10_000, 42
PRODUCTS, FORMATS, GROUPS = ("food", "fruit", "goods"), ("popup", "gerai", "kedai"), ("students", "farmers", "workers", "others")
# Relative buying frequency by group. ASSUMED, no Merbok survey exists.
TASTE = {"food": (1.3, 1.0, 1.2, .7), "fruit": (.7, .4, 1.0, 1.1), "goods": (.8, 1.1, 1.0, 1.0)}
def draws(seed=SEED, runs=RUNS):
    a, r = pd.read_csv(ROOT/"assumptions.csv"), np.random.default_rng(seed)
    return {x.name_: (np.full(runs, float(x.mid)) if x.low == x.high else r.triangular(x.low, x.mid, x.high, runs))
            for x in a.rename(columns={"name": "name_"}).itertuples()}
def monthly_profit(cust, spend, margin, days, rent_month, staff, wage, other_day, setup, packaging=0, waste=0, overhead=0):
    """Operating profit per month after paying everyone who works, the owner included (26-day month)."""
    return cust*days*(spend*(margin-waste) - packaging) - rent_month - staff*wage*days/26 - other_day*days - setup - overhead
def people(z, zones, d, present):
    """People who could stop at one zone per day, by group, shape (4, runs)."""
    reach = z["pop"] + d["near_reach"]*z.pop_near
    stu = d["student_total"]*d[present]*d["student_goes_out"]*d["student_not_in_pop"]*np.exp(-z.km_uitm/d["student_decay_km"])
    land = np.clip((z.crop + .5*(z.aquaculture > 0))/max(zones.crop.mean(), .01), 0, 3)
    emp = reach*d["employed_share"]; far = emp*np.clip(d["farmer_share"]*land, 0, .6)
    return np.stack([stu, far, emp-far, reach-emp])
def top_share(M, k=10):
    """Chance of being in the top k per run; ties share the remaining places."""
    lo = rankdata(-M, method="min", axis=0)-1
    n = np.stack([(M == M[i]).sum(0) for i in range(len(M))]); return np.clip((k-lo)/n, 0, 1).mean(1)
def simulate(seed=SEED, runs=RUNS, tweak=None, use_model=True, full=True):
    allz = pd.read_csv(OUT/"zones.csv").set_index("hex"); m = allz[allz.merbok]; d = draws(seed, runs)
    for k, f in (tweak or {}).items(): d[k] = f(d[k])
    ex = pd.read_csv(OUT/"expected_all.csv").pivot(index="hex", columns="target", values="expected").reindex(allz.index)
    r = np.random.default_rng(seed+1); taste = {p: np.array(TASTE[p])[:, None]*np.exp(d["taste_spread"]*r.normal(size=(4, runs))) for p in PRODUCTS}
    site = {h: np.exp(.35*r.normal(size=runs) - .35**2/2) for h in m.index}       # site quality we cannot see: mean 1
    cnt = {t: np.maximum(allz[t], ex[t]) if use_model else allz[t].astype(float) for t in ("food", "shop")}
    comp = {t: {h: sum(cnt[t].get(x, 0) for x in h3.grid_disk(h, 1)) for h in m.index} for t in cnt}
    rows, grp, P = [], [], {}
    for h, z in m.iterrows():
        ppl = {s: people(z, m, d, "student_"+s) for s in ("teaching", "break")}
        for p in PRODUCTS:
            buy = {s: v*d[f"freq_{p}"]*taste[p]*site[h] for s, v in ppl.items()}; c = comp["food" if p == "food" else "shop"][h]*d[f"comp_{p}"]
            t = buy["teaching"]; sh = (t/np.maximum(t.sum(0), 1e-9)).mean(1); grp += [dict(hex=h, product=p, group=g, share=v) for g, v in zip(GROUPS, sh)]
            for f in FORMATS:
                w = d[f"pull_{f}"]; days = d[f"days_{f}"]; rent = d["rent_popup"]*days if f == "popup" else d[f"rent_{f}"]
                cu = {s: np.minimum(b.sum(0)*w/(w+c+d["elsewhere"]), d[f"cap_{f}"]) for s, b in buy.items()}
                pf = {s: monthly_profit(x, d[f"spend_{p}"], d[f"margin_{p}"], days, rent, d[f"staff_{f}"], d["wage_month"], d[f"other_{f}"],
                                        d[f"setup_{f}"], d["packaging"], d["waste"], d["overhead_month"]) for s, x in cu.items()}
                year = pf["teaching"]*(1-d["break_share"]) + pf["break"]*d["break_share"]; P[h, p, f] = year; q = np.percentile(year, [5, 50, 95])
                rows.append(dict(hex=h, product=p, format=f, p_break_even=(year >= 0).mean(), p_teaching=(pf["teaching"] >= 0).mean(), p_semester_break=(pf["break"] >= 0).mean(),
                    profit_p5=q[0], profit_median=q[1], profit_p95=q[2], customers_teaching=np.median(cu["teaching"]), customers_break=np.median(cu["break"])))
    s = pd.DataFrame(rows); s["top10_share"] = 0.0
    if not full: return s
    for p in PRODUCTS:
        for f in FORMATS: s.loc[(s["product"] == p) & (s.format == f), "top10_share"] = top_share(np.stack([P[h, p, f] for h in m.index]))
    b = s.sort_values("profit_median").iloc[-1]; y = rankdata(P[b.hex, b["product"], b.format])
    sens = pd.DataFrame([dict(input=k, rank_corr=np.corrcoef(rankdata(v), y)[0, 1]) for k, v in d.items() if v.std() > 0])
    use = lambda k: not any(k.endswith("_"+x) for x in PRODUCTS+FORMATS) or k.endswith(("_"+b["product"], "_"+b.format))
    return s, pd.DataFrame(grp), sens[sens.input.map(use)].sort_values("rank_corr", key=abs, ascending=False)
SCENARIOS = {"Base case": {}, "No students at all": dict(student_teaching=lambda v: v*0, student_break=lambda v: v*0), "Half the students go out": dict(student_goes_out=lambda v: v/2),
    "All students go out": dict(student_goes_out=lambda v: v*0+1), "Twice the pull of other places": dict(elsewhere=lambda v: v*2), "Half the pull of other places": dict(elsewhere=lambda v: v/2),
    "People buy half as often": dict(freq_food=lambda v: v/2), "Rent RM1,000": dict(rent_gerai=lambda v: v*0+1000), "Nobody helps (one worker)": dict(staff_gerai=lambda v: v*0+1)}
def scenario(a):
    n, tw, um = a; s = simulate(tweak=SCENARIOS.get(tw, {}), use_model=um, full=False); g = s[(s["product"] == "food") & (s.format == "gerai")].sort_values("profit_median", ascending=False)
    return dict(scenario=n, best_hex=g.hex.iloc[0], p_break_even=g.p_break_even.iloc[0], profit_median=g.profit_median.iloc[0], customers=g.customers_teaching.iloc[0], top5=" ".join(g.hex.head(5)))
def names():
    pl = [(e["tags"]["name"], (e["lat"], e["lon"])) for e in json.loads((RAW/"osm_names.json").read_text(encoding="utf-8"))["elements"] if not e["tags"]["name"].isdigit()]
    z = pd.read_csv(OUT/"zones.csv"); z = z[z.merbok]; near = [min((km((a, b), q), n) for n, q in pl) for a, b in zip(z.lat, z.lon)]
    return pd.DataFrame({"hex": z.hex, "near": [n for _, n in near], "near_km": [k for k, _ in near], "km_uitm": z.km_uitm, "pop": z["pop"], "road_km": z.road_km})
if __name__ == "__main__":
    from concurrent.futures import ProcessPoolExecutor
    with ProcessPoolExecutor(3) as ex:
        main = ex.submit(simulate); sc = pd.DataFrame(ex.map(scenario, [(k, k, True) for k in SCENARIOS] + [("Without the trained model", "Base case", False)])); s, g, sens = main.result()
    n = names(); base = set(sc.top5[0].split()); sc["same_top5"] = [len(base & set(t.split())) for t in sc.top5]
    for nme, t in dict(simulation=s, group_share=g, sensitivity=sens, zone_names=n, scenarios=sc).items(): t.to_csv(OUT/f"{nme}.csv", index=False)
    v = s.merge(n[["hex", "near", "near_km", "km_uitm", "pop"]], on="hex"); pd.set_option("display.width", 240, "display.max_columns", 30)
    print(v.sort_values("profit_median", ascending=False).head(10).round(2).to_string(index=False))
    print(s.loc[s.groupby(["product", "format"]).profit_median.idxmax(), ["product", "format", "p_break_even", "profit_median", "customers_teaching"]].round(2).to_string(index=False))
    print(sc.drop(columns="top5").round(2).to_string(index=False)); print(sens.head(8).round(2).to_string(index=False))
