"""Try to prove the answer wrong. Recalculates the food-gerai result with separate code (nothing is imported
from simulate.py), then looks for bias from luck, map gaps, grid lines, the UiTM focus, assumed habits and town size.
Every check is written to data/output/bias_checks.csv whether or not it flatters the project."""
import numpy as np, pandas as pd, h3
from scipy.stats import spearmanr
from sklearn.model_selection import GroupKFold
from config import *
from features import window
from train import NB, FEATS, design
A = pd.read_csv(ROOT/"assumptions.csv").set_index("name"); ALL = pd.read_csv(OUT/"zones.csv"); M = ALL[ALL.merbok].reset_index(drop=True)
EXP = pd.read_csv(OUT/"expected_all.csv").query("target == 'food'").set_index("hex").expected
OUTLETS = pd.Series(np.maximum(ALL.food.to_numpy(float), EXP.reindex(ALL.hex).to_numpy()), index=ALL.hex)
NEAR = [[x for x in h3.grid_disk(h, 1) if x in OUTLETS.index] for h in M.hex]
CROP = max(M.crop.mean(), .01)
HABIT = np.array([1.3, 1.0, 1.2, .7])        # students, farmers, workers, others: assumed
def rival(o): return np.array([o.loc[n].sum() for n in NEAR])
def trial(seed, runs=5000, outlets=None, students=1., habit=HABIT, local=1., M=M, near=None):
    """Yearly average profit per month, shape (areas, runs). local: how much people in each area buy, against the average."""
    r = np.random.default_rng(seed)
    v = lambda k: A.mid[k] if A.low[k] == A.high[k] else r.triangular(A.low[k], A.mid[k], A.high[k], runs)
    res = M["pop"].to_numpy()[:, None] + v("near_reach")*M.pop_near.to_numpy()[:, None]
    land = np.clip((M.crop + .5*(M.aquaculture > 0))/CROP, 0, 3).to_numpy()[:, None]
    work = res*v("employed_share"); farm = work*np.clip(v("farmer_share")*land, 0, .6)
    campus = students*v("student_total")*v("student_goes_out")*v("student_not_in_pop")*np.exp(-M.km_uitm.to_numpy()[:, None]/v("student_decay_km"))
    like = np.asarray(habit)[:, None]*np.exp(v("taste_spread")*r.normal(size=(4, runs))); freq, spot = v("freq_food"), np.exp(.35*r.normal(size=(len(M), runs))-.35**2/2)
    share = A.mid["pull_gerai"]/(A.mid["pull_gerai"]+(rival(OUTLETS if outlets is None else outlets) if near is None else near)[:, None]*A.mid["comp_food"]+v("elsewhere")); cap = v("cap_gerai")
    sell = lambda present: np.minimum((campus*present*like[0]+farm*like[1]+(work-farm)*like[2]+(res-work)*like[3])*freq*spot*np.reshape(local, (-1, 1))*share, cap)
    b = v("break_share"); sold = sell(v("student_teaching"))*(1-b)+sell(v("student_break"))*b
    days = v("days_gerai"); keep = v("spend_food")*(v("margin_food")-v("waste"))-v("packaging")
    return sold*days*keep-v("rent_gerai")-v("staff_gerai")*v("wage_month")*days/26-v("other_gerai")*days-v("setup_gerai")-v("overhead_month")
first = lambda p: int(np.median(p, 1).argmax())
def main():
    rows = []; add = lambda key, value, text: rows.append(dict(check=key, value=value, detail=text))
    s = pd.read_csv(OUT/"simulation.csv").query("product == 'food' and format == 'gerai'").set_index("hex").reindex(M.hex); TOP = int(s.profit_median.to_numpy().argmax())
    # 1 separate recalculation
    p = trial(7, 40000); c = (p >= 0).mean(1); add("recalc_max_gap", np.abs(c-s.p_break_even).max(), f"best area {c[TOP]:.3f} here, {s.p_break_even.iloc[TOP]:.3f} in the project; same first area: {first(p) == TOP}")
    # 2 luck of the draw
    q = [trial(k) for k in range(100, 120)]; ch = [(x[TOP] >= 0).mean() for x in q]
    add("seeds_first", np.mean([first(x) == TOP for x in q]), f"20 fresh sets of random numbers; chance {min(ch):.3f} to {max(ch):.3f}")
    tie = p == p.max(0)                    # tied wins are shared
    w = (tie/tie.sum(0)).mean(1); add("single_try_first", w[TOP], f"share of single tries it wins; next best wins {np.sort(w)[-2]:.3f}")
    # 3 stalls missing from the map
    lose = None
    for n in range(1, 61):
        o = OUTLETS.copy(); o[M.hex[TOP]] += n
        if first(trial(1, outlets=o)) != TOP: lose = n; break
    add("hidden_stalls_to_lose_first", lose, "unmapped food places in the best area before another area takes first")
    o = OUTLETS.copy(); o[M.hex[TOP]] += 10; add("chance_if_10_hidden", (trial(1, 40000, outlets=o)[TOP] >= 0).mean(), "chance if 10 food places there are missing from the map")
    for per in (500, 200, 100):
        o = OUTLETS + ALL.set_index("hex")["pop"]/per; x = trial(1, outlets=o); add(f"missing_1_per_{per}", (x[TOP] >= 0).mean(), f"one extra stall per {per} residents everywhere; still first: {first(x) == TOP}")
    # 4 UiTM focus
    x = trial(1, students=0); add("no_students", (x[TOP] >= 0).mean(), f"still first: {first(x) == TOP}")
    # 5 assumed habits
    r = np.random.default_rng(5); H = r.uniform(.3, 2, (300, 4)); add("random_habits_first", np.mean([first(trial(1, 1000, habit=h)) == TOP for h in H]), "300 random sets of buying habits, each group 0.3 to 2 times")
    L = r.uniform(.5, 1.5, (300, len(M))); add("local_habits_first", np.mean([first(trial(1, 1000, local=l)) == TOP for l in L]), "300 tries where people in each area buy 50% to 150% of the average")
    for cut in range(5, 100, 5):
        l = np.ones(len(M)); l[TOP] -= cut/100
        if first(trial(1, local=l)) != TOP: add("fewer_buyers_to_lose_first", cut/100, "cut in buyers at the best area alone before another area takes first"); break
    # 6 is it just a head count?
    med = np.median(p, 1); add("rank_vs_residents", spearmanr(med, M["pop"]).statistic, "rank match between our order and simply counting residents (1 = same)")
    add("top10_same_as_residents", len(set(np.argsort(-med)[:10]) & set(M["pop"].nlargest(10).index)), "of our 10 best areas, how many are also the 10 most populated")
    # 7 another source for where people are: satellite built-up land
    add("built_rank", int(M.built.rank(ascending=False)[TOP]), "place of the best area on satellite built-up land, of 92"); add("pop_vs_built", spearmanr(M["pop"], M.built).statistic, "agreement of population map and satellite built-up land")
    # 8 grid lines: slide a circle over the raw population map, without hexagons
    a, t, nd = window(RAW/"pop_2026.tif"); a = np.where((a == nd) | (a < 0) | np.isnan(a), 0, a); i, j = np.nonzero(a)
    ky, kx = 110.6, 111.3*np.cos(np.radians(5.7)); P = np.c_[(t.f+(i+.5)*t.e)*ky, (t.c+(j+.5)*t.a)*kx]; W8 = a[i, j]; U = np.array([UITM[0]*ky, UITM[1]*kx])
    k = np.hypot(*(P-U).T) < 6; P, W8 = P[k], W8[k]; g = np.mgrid[-5:5.01:.1, -5:5.01:.1].reshape(2, -1).T; g = g[np.hypot(*g.T) <= 5]+U
    n = np.array([W8[np.hypot(*(P-c).T) <= .48].sum() for c in g]); b = g[n.argmax()]; T = np.array([M.lat[TOP]*ky, M.lon[TOP]*kx]); inside = np.hypot(*(g-T).T) <= .7
    add("grid_free_peak_km", np.hypot(*(b-T)), f"distance from our best area to the busiest circle on the raw map ({n.max():.0f} people; best circle at our area {n[inside].max():.0f})")
    Q = g[::9]; d2 = lambda c: np.hypot(*(P-c).T); pop = np.array([[W8[(q := d2(c)) <= .48].sum(), W8[(q > .48) & (q <= 2)].sum()] for c in Q])       # profit worked out again at each circle, no hexagons
    z = np.array([np.hypot(M.lat*ky-c[0], M.lon*kx-c[1]).argmin() for c in Q]); F = pd.DataFrame({"pop": pop[:, 0], "pop_near": pop[:, 1], "crop": M.crop.to_numpy()[z], "aquaculture": M.aquaculture.to_numpy()[z], "km_uitm": np.hypot(*(Q-U).T)})
    x = np.median(trial(3, 1500, M=F, near=rival(OUTLETS)[z]), 1); add("grid_free_profit_km", np.hypot(*(Q[x.argmax()]-T)), f"{len(Q)} circles over the raw map: distance from our best area to the circle with the best profit")
    # 9 is the trained model fair to small and large places?
    tr = ALL[~ALL.merbok].reset_index(drop=True); X, y = design(tr), tr.food.to_numpy(float); e = np.zeros(len(y))
    for u, z in GroupKFold(10).split(X, y, tr.block): e[z] = NB(FEATS).fit(X.iloc[u], y[u]).predict(X.iloc[z])
    for name, m in {"quiet (under 500 people)": tr["pop"] < 500, "middle (500 to 2,000)": tr["pop"].between(500, 2000), "busy (over 2,000)": tr["pop"] > 2000, "farm land over half": tr.crop > .5, "farm land under half": tr.crop <= .5}.items():
        add("model_ratio: "+name, e[m].sum()/y[m].sum(), f"guessed {e[m].sum():.0f}, on the map {y[m].sum():.0f}, zones {m.sum()}")
    add("assumed_inputs", int((A.basis == "assumed").sum()), f"of {len(A)} inputs are our own assumptions")
    d = pd.DataFrame(rows); d.to_csv(OUT/"bias_checks.csv", index=False); print(d.to_string())
if __name__ == "__main__": main()
