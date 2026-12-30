"""Write the small, readable tables the Power BI report uses."""
import math, pandas as pd
from config import *
BI = ROOT/"powerbi/data"
PN = {"food": "Food and drinks", "fruit": "Fruit and juice", "goods": "Daily goods"}; FN = {"popup": "Pop-up (some days)", "gerai": "Gerai (stall)", "kedai": "Kedai (shop)"}
IN = dict(elsewhere="How tempting other food places are", spend_food="How much each customer spends", freq_food="How often people buy food out", margin_food="Money left after ingredients", staff_gerai="How many workers you pay",
    near_reach="Neighbours who pass by", packaging="Cost of packaging", waste="Food thrown away", rent_gerai="Rent", student_goes_out="Students leaving campus", student_decay_km="Distance students travel",
    overhead_month="Licences and repairs", days_gerai="Days open", wage_month="Wage", setup_gerai="Equipment", other_gerai="Daily running cost")
SC = {"Base case": "Our main guess", "No students at all": "No students come at all", "Half the students go out": "Half as many students come", "All students go out": "Every student goes out to eat",
    "Twice the pull of other places": "Other food places twice as tempting", "Half the pull of other places": "Other food places half as tempting", "People buy half as often": "People buy food half as often",
    "Rent RM1,000": "Rent is RM1,000 a month", "Nobody helps (one worker)": "You work alone", "Without the trained model": "Computer model left out"}
def checks():
    # "about a third less" on the trust page is fewer_buyers_to_lose_first (30%)
    """The bias checks in everyday words. Weak spots are listed too."""
    c = pd.read_csv(OUT/"bias_checks.csv").set_index("check"); v = c.value; pc = lambda k: f"{v[k]:.0%}"; same = lambda k: "still first: True" in c.detail[k]
    ok = lambda b: "Holds up" if b else "Weak spot"
    return pd.DataFrame([
        ("Did we do the sums right?", "Wrote new code and used the same data and guesses", f"Same best area. The chance differs by at most {v['recalc_max_gap']*100:.1f} points", ok(v["recalc_max_gap"] < .015)),
        ("Was it luck?", "Ran it 20 times with new random numbers", f"On average, the same area came first {v['seeds_first']*20:.0f} out of 20 times", ok(v["seeds_first"] == 1)),
        ("Does it win every single test run?", "Looked at each test run on its own", f"No. It was the best area in {v['single_try_first']:.0%} of single runs", ok(v["single_try_first"] > .5)),
        ("Did we favour UiTM?", "Took out the extra customers from UiTM", f"{'The same area still came first' if same('no_students') else 'Another area came first'}, chance {pc('no_students')}", ok(same("no_students"))),
        ("Did our guesses about habits decide it?", "Tried 300 random sets of buying habits", f"The same area came first in {pc('random_habits_first')} of them", ok(v["random_habits_first"] > .9)),
        ("What if habits differ from area to area?", "Let each area buy half to one and a half times as much", f"The same area came first in {pc('local_habits_first')} of 300 tries", ok(v["local_habits_first"] > .9)),
        ("Did the way we cut up the map decide it?", "Worked it out again with circles all over the map", f"The best circle is {v['grid_free_profit_km']:.1f} km from our best area", ok(v["grid_free_profit_km"] < .7)),
        ("Are food stalls missing from the map?", "Added 1 more stall for every 500 residents, then every 100", f"Chance falls to {pc('missing_1_per_500')}, then {pc('missing_1_per_100')}{'' if same('missing_1_per_100') else ' and another area wins'}", "Weak spot"),
        ("Is this only a head count?", "Compared our 10 best areas with the 10 most crowded", f"{v['top10_same_as_residents']:.0f} of the 10 are the same, so where people live decides most of it", ok(v["top10_same_as_residents"] < 8)),
        ("Is the computer model fair to every place?", "Compared its guesses with the map, by crowd size", f"In busy areas it guesses {v['model_ratio: busy (over 2,000)']-1:.0%} more food places than the map shows", ok(abs(v["model_ratio: busy (over 2,000)"]-1) < .15)),
        ("Is it built on facts?", "Counted where each number came from", f"{v['assumed_inputs']:.0f} of the {len(pd.read_csv(ROOT/'assumptions.csv'))} numbers we put in are our own guesses", "Weak spot")],
        columns=["question", "what_we_did", "what_happened", "verdict"]).assign(check_order=range(1, 12))
def main():
    z = pd.read_csv(OUT/"zones.csv"); z = z[z.merbok].merge(pd.read_csv(OUT/"zone_names.csv")[["hex", "near", "near_km"]], on="hex")
    s = pd.read_csv(OUT/"simulation.csv"); f = s[(s["product"] == "food") & (s.format == "gerai")].sort_values("profit_median", ascending=False)
    rank = {h: i+1 for i, h in enumerate(f.hex)}; z["rank"] = z.hex.map(rank)
    def place(a):      # a village name only when it is within 1 km; otherwise distance and direction from UiTM
        if a.near_km <= 1: return a.near
        ang = math.degrees(math.atan2(a.lon-UITM[1], a.lat-UITM[0])) % 360
        return f"{a.km_uitm:.1f} km {['north','north-east','east','south-east','south','south-west','west','north-west'][round(ang/45) % 8]} of UiTM"
    z["zone"] = [f"{a.rank_}. {place(a)}" for a in z.rename(columns={"rank": "rank_"}).itertuples()]
    p = pd.read_csv(OUT/"predictions.csv"); p = p[p.target == "food"].set_index("hex"); z["food_expected"] = z.hex.map(p.expected)
    z["tier"] = ["Best 5" if r <= 5 else "Next 15" if r <= 20 else "Other areas" for r in z["rank"]]; z["tier_order"] = z.tier.map({"Best 5": 1, "Next 15": 2, "Other areas": 3})
    keep = z[["hex", "zone", "rank", "tier", "tier_order", "lat", "lon", "km_uitm", "near_km", "pop", "food", "food_expected"]]
    o = s.merge(keep, on="hex").drop(columns=["p_teaching", "p_semester_break"]); o["product"] = o["product"].map(PN); o["format"] = o.format.map(FN); o["people"] = o.pop("pop").round()
    share = pd.read_csv(ROOT/"assumptions.csv").set_index("name").mid["break_share"]; o["customers_year"] = o.customers_teaching*(1-share) + o.customers_break*share     # semester breaks are quieter
    o.drop(columns=["hex", "tier", "tier_order", "lat", "lon", "near_km"]).to_csv(BI/"options.csv", index=False)
    ar = keep[["zone", "rank", "tier", "tier_order", "lat", "lon", "pop"]].rename(columns={"zone": "area", "rank": "area_rank", "pop": "residents"}).round({"residents": 0})
    ar.loc[len(ar)+999] = ["UiTM campus", 999, "UiTM campus", 4, *UITM, None]; ar.sort_values("area_rank").to_csv(BI/"areas.csv", index=False); checks().to_csv(BI/"checks.csv", index=False)
    g = pd.read_csv(OUT/"group_share.csv").merge(keep[["hex", "zone", "rank"]], on="hex"); g = g[g["rank"] <= 8]
    g["group"] = g.group.map(dict(students="Students", farmers="Farmers and fishers", workers="Other workers", others="Other residents")); g["group_order"] = g.group.map({"Students": 1, "Farmers and fishers": 2, "Other workers": 3, "Other residents": 4})
    g["product"] = g["product"].map(PN); g.drop(columns="hex").to_csv(BI/"buyers.csv", index=False)
    c = pd.read_csv(RAW/"crops_district_production.csv"); a = pd.read_csv(RAW/"crops_district_area.csv"); k = ["date", "crop_type", "crop_species"]; c = c.merge(a[k+["planted_area"]], on=k)
    c["year"] = c.date.str[:4].astype(int); top = c[c.year == c.year.max()].nlargest(6, "production").crop_species; c = c[c.crop_species.isin(top)]
    c["crop"] = c.crop_species.str.replace("_", " ").str.capitalize().replace({"Ladys finger": "Okra (bendi)"}); c[["year", "crop", "production", "planted_area"]].to_csv(BI/"crops.csv", index=False)
    sc = pd.read_csv(OUT/"scenarios.csv"); sc["scenario"] = sc.scenario.map(SC); sc["scenario_order"] = range(1, len(sc)+1); sc["same_best"] = ["Yes" if h == sc.best_hex[0] else "No" for h in sc.best_hex]
    sc[["scenario", "scenario_order", "p_break_even", "profit_median", "customers", "same_best"]].to_csv(BI/"scenarios.csv", index=False)
    t = pd.read_csv(OUT/"sensitivity.csv").head(8); t["input"] = t.input.map(lambda x: IN.get(x, x.replace("_", " ").capitalize())); t["effect"] = t.rank_corr; t["strength"] = t.rank_corr.abs(); t[["input", "effect", "strength"]].to_csv(BI/"sensitivity.csv", index=False)
    m = pd.read_csv(OUT/"model_metrics.csv"); m = m[m.target == "food"]; m["model"] = m.model.map({"population_only": "Counting residents", "negative_binomial": "Our model", "random_forest": "A more complex model"})
    m[["model", "deviance", "top10_capture", "top10_lo", "top10_hi"]].to_csv(BI/"model_test.csv", index=False)
    q = pd.read_csv(ROOT/"docs/sources.csv"); q["kind"] = q.kind.str.capitalize(); q[["kind", "reference", "used_for"]].to_csv(BI/"sources.csv", index=False)
    for x in sorted(BI.glob("*.csv")): print(x.name, len(pd.read_csv(x)))
if __name__ == "__main__": main()
