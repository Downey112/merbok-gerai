"""Write the small, readable tables the Power BI report uses."""
import math, pandas as pd
from config import *
BI = ROOT/"powerbi/data"
PN = {"food": "Food and drinks", "fruit": "Fruit and juice", "goods": "Daily goods"}; FN = {"popup": "Pop-up", "gerai": "Gerai", "kedai": "Kedai"}
IN = dict(elsewhere="Pull of other places", spend_food="Spend per customer", freq_food="How often people buy", margin_food="Food margin", staff_gerai="Number of workers",
    near_reach="Neighbours who pass by", packaging="Packaging cost", waste="Wasted stock", rent_gerai="Rent", student_goes_out="Students leaving campus", student_decay_km="Distance students travel",
    overhead_month="Licences and repairs", days_gerai="Days open", wage_month="Wage", setup_gerai="Equipment", other_gerai="Daily running cost")
def main():
    z = pd.read_csv(OUT/"zones.csv"); z = z[z.merbok].merge(pd.read_csv(OUT/"zone_names.csv")[["hex", "near", "near_km"]], on="hex")
    s = pd.read_csv(OUT/"simulation.csv"); f = s[(s["product"] == "food") & (s.format == "gerai")].sort_values("profit_median", ascending=False)
    rank = {h: i+1 for i, h in enumerate(f.hex)}; z["rank"] = z.hex.map(rank)
    def place(a):      # a village name only when it is within 1 km; otherwise distance and direction from UiTM
        if a.near_km <= 1: return a.near
        ang = math.degrees(math.atan2(a.lon-UITM[1], a.lat-UITM[0])) % 360
        return f"{a.km_uitm:.1f} km {['north','north-east','east','south-east','south','south-west','west','north-west'][round(ang/45) % 8]} of UiTM"
    z["zone"] = [f"{a.rank_:02d} {place(a)}" for a in z.rename(columns={"rank": "rank_"}).itertuples()]
    p = pd.read_csv(OUT/"predictions.csv"); p = p[p.target == "food"].set_index("hex"); z["food_expected"] = z.hex.map(p.expected)
    z["tier"] = ["Top 5" if r <= 5 else "Top 6 to 20" if r <= 20 else "Others" for r in z["rank"]]; z["tier_order"] = z.tier.map({"Top 5": 1, "Top 6 to 20": 2, "Others": 3})
    keep = z[["hex", "zone", "rank", "tier", "tier_order", "lat", "lon", "km_uitm", "near_km", "pop", "food", "food_expected"]]
    o = s.merge(keep, on="hex").drop(columns=["p_teaching", "p_semester_break"]); o["product"] = o["product"].map(PN); o["format"] = o.format.map(FN); o["people"] = o.pop("pop").round()
    o.drop(columns="hex").to_csv(BI/"options.csv", index=False)
    g = pd.read_csv(OUT/"group_share.csv").merge(keep[["hex", "zone", "rank"]], on="hex"); g = g[g["rank"] <= 10]
    g["group"] = g.group.map(dict(students="Students", farmers="Farmers and fishers", workers="Other workers", others="Other residents")); g["group_order"] = g.group.map({"Students": 1, "Farmers and fishers": 2, "Other workers": 3, "Other residents": 4})
    g["product"] = g["product"].map(PN); g.drop(columns="hex").to_csv(BI/"buyers.csv", index=False)
    c = pd.read_csv(RAW/"crops_district_production.csv"); a = pd.read_csv(RAW/"crops_district_area.csv"); k = ["date", "crop_type", "crop_species"]; c = c.merge(a[k+["planted_area"]], on=k)
    c["year"] = c.date.str[:4].astype(int); top = c[c.year == c.year.max()].nlargest(8, "production").crop_species; c = c[c.crop_species.isin(top)]
    c["crop"] = c.crop_species.str.replace("_", " ").str.capitalize(); c[["year", "crop", "production", "planted_area"]].to_csv(BI/"crops.csv", index=False)
    sc = pd.read_csv(OUT/"scenarios.csv"); sc["scenario_order"] = range(1, len(sc)+1); sc["same_best"] = ["Yes" if h == sc.best_hex[0] else "No" for h in sc.best_hex]
    sc[["scenario", "scenario_order", "p_break_even", "profit_median", "customers", "same_best"]].to_csv(BI/"scenarios.csv", index=False)
    t = pd.read_csv(OUT/"sensitivity.csv").head(8); t["input"] = t.input.map(lambda x: IN.get(x, x.replace("_", " ").capitalize())); t["effect"] = t.rank_corr; t["strength"] = t.rank_corr.abs(); t[["input", "effect", "strength"]].to_csv(BI/"sensitivity.csv", index=False)
    m = pd.read_csv(OUT/"model_metrics.csv"); m = m[m.target == "food"]; m["model"] = m.model.map({"population_only": "Population only", "negative_binomial": "Negative binomial", "random_forest": "Random forest"})
    m[["model", "deviance", "top10_capture", "top10_lo", "top10_hi"]].to_csv(BI/"model_test.csv", index=False)
    q = pd.read_csv(ROOT/"docs/sources.csv"); q["kind"] = q.kind.str.capitalize(); q[["kind", "reference", "used_for"]].to_csv(BI/"sources.csv", index=False)
    for x in sorted(BI.glob("*.csv")): print(x.name, len(pd.read_csv(x)))
if __name__ == "__main__": main()
