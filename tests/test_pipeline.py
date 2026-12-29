import sys, numpy as np, pandas as pd, pytest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parents[1]/"src"))
from config import *
import simulate, features, train
Z = pd.read_csv(OUT/"zones.csv")
def test_zones_unique(): assert Z.hex.is_unique and Z.merbok.sum() == 92
def test_population_preserved():
    a, _, nd = features.window(RAW/"pop_2026.tif"); a = np.where((a == nd) | (a < 0) | np.isnan(a), 0, a)
    assert .95 < Z["pop"].sum()/a.sum() <= 1.0001        # edge and water zones are trimmed
def test_predictions_only_merbok():
    p = pd.read_csv(OUT/"predictions.csv"); assert set(p.hex) == set(Z.hex[Z.merbok]) and (p.expected >= 0).all()
def test_profit_by_hand():   # 50*8*.5*26=5200; -150 -1700 -12*26 -200
    assert simulate.monthly_profit(50, 8, .5, 26, 150, 1, 1700, 12, 200) == pytest.approx(2838)
def test_profit_with_all_costs():   # 50*26*(8*.42-.5)=3718; -150 -1700 -312 -200 -100
    assert simulate.monthly_profit(50, 8, .5, 26, 150, 1, 1700, 12, 200, .5, .08, 100) == pytest.approx(1256)
def test_top_share_splits_ties():
    assert simulate.top_share(np.array([[5.], [1.], [1.], [0.]]), 2) == pytest.approx([1, .5, .5, 0])
def test_same_seed():
    a, b = simulate.draws(1, 100), simulate.draws(1, 100); assert all((a[k] == b[k]).all() for k in a)
def test_probabilities():
    s = pd.read_csv(OUT/"simulation.csv"); assert len(s) == 92*9 and s.p_break_even.between(0, 1).all()
    assert np.allclose(s.groupby(["product", "format"]).top10_share.sum(), 10)
def test_groups_sum_to_one(): assert np.allclose(pd.read_csv(OUT/"group_share.csv").groupby(["hex", "product"]).share.sum(), 1)
def test_nb_recovers_known_effect():
    r = np.random.default_rng(0); x = r.normal(size=4000); mu = np.exp(.3+.7*x); y = r.negative_binomial(1, 1/(1+mu)).astype(float)
    m = train.NB(["x"]).fit(pd.DataFrame({"x": x}), y); assert abs(m.r.params["x"]-.7) < .08 and abs(m.alpha-1) < .15
def test_assumptions_labelled():
    a = pd.read_csv(ROOT/"assumptions.csv"); assert set(a.basis) == {"cited", "assumed"} and a[a.basis == "cited"].source_key.notna().all()
    assert (a.low <= a.mid).all() and (a.mid <= a.high).all()
def test_powerbi_names_do_not_clash():      # Power BI ignores case, so a measure cannot share a column's name
    import re
    seen = set()
    for f in (ROOT/"powerbi/MerbokGerai.SemanticModel/definition/tables").glob("*.tmdl"):
        t = f.read_text(encoding="utf-8"); c = {x.strip("'").lower() for x in re.findall(r"^\tcolumn ('[^']+'|\S+)", t, re.M)}
        m = [x.strip("'").lower() for x in re.findall(r"^\tmeasure ('[^']+'|\S+)", t, re.M)]
        assert not c & set(m) and len(m) == len(set(m)) and not seen & set(m); seen |= set(m)
