import csv, sys, pandas as pd
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parents[1]/"src")); sys.path.insert(0, str(Path(__file__).parents[1]/"scripts"))
from config import *
C = pd.read_csv(OUT/"bias_checks.csv").set_index("check"); BI = ROOT/"powerbi/data"
def test_separate_recalculation_agrees(): assert C.value["recalc_max_gap"] < .015 and C.detail["recalc_max_gap"].endswith("True")
def test_best_area_is_not_luck_or_habit(): assert C.value["seeds_first"] == 1 and C.value["random_habits_first"] > .9
def test_weak_spots_are_shown():             # the report must keep admitting them
    v = pd.read_csv(BI/"checks.csv"); assert (v.verdict == "Weak spot").sum() >= 4 and len(v) == 11
def test_report_numbers_match_simulation():
    o = pd.read_csv(BI/"options.csv").query("product == 'Food and drinks' and format == 'Gerai (stall)' and rank == 1").iloc[0]
    s = pd.read_csv(OUT/"simulation.csv").query("product == 'food' and format == 'gerai'").sort_values("profit_median").iloc[-1]
    assert abs(o.p_break_even-s.p_break_even) < 1e-9 and abs(o.customers_year-(.7*s.customers_teaching+.3*s.customers_break)) < 1e-6
def test_third_less_claim(): assert .25 <= C.value["fewer_buyers_to_lose_first"] <= .35
def test_every_area_name_links_once():
    a, o = pd.read_csv(BI/"areas.csv"), pd.read_csv(BI/"options.csv"); assert a.area.is_unique and set(o.zone) == set(a.area)-{"UiTM campus"} and o.zone.nunique() == 92
def test_calculator_by_hand():               # RM1,700 + 250 + 312 + 350 = 2,612; each customer leaves RM2.44; 2,612 / (26 x 2.44) = 41.2
    import build_powerbi as b
    assert b.NEEDED == 42 and b.LIKELY == 38 and b.TENTH == 3
def test_no_unexplained_jargon():            # technical words belong on the Sources page only
    import build_powerbi as b, json, re
    for p in (b.start(), b.where(), b.who(), b.pay(), b.trust()):
        t = json.dumps(p.visuals).lower(); assert not re.search("binomial|deviance|monte carlo|confidence interval|break-even|zone[s ]", t), p.name
