"""Learn outlet counts around Merbok, test on held-out map blocks, then predict Merbok.
Decision rule fixed before seeing results: a more complex model replaces a simpler one only if the
95% block-bootstrap interval of the paired deviance difference lies entirely below zero."""
import json, numpy as np, pandas as pd, h3, statsmodels.api as sm
from scipy.optimize import minimize_scalar
from sklearn.ensemble import RandomForestRegressor
from sklearn.model_selection import GroupKFold
from statsmodels.stats.outliers_influence import variance_inflation_factor as vif
from config import *
FEATS = ["log_pop", "log_pop_near", "built", "crop", "log_road", "anchors", "industrial"]   # aquaculture dropped: 38 training zones, none with a shop (separation)
RNG = 42
def design(d):
    return pd.DataFrame({"log_pop": np.log1p(d["pop"]), "log_pop_near": np.log1p(d.pop_near), "built": d.built, "crop": d.crop,
        "log_road": np.log1p(d.road_km), "anchors": np.log1p(d.school + d.higher_ed + d.worship + d.health),
        "industrial": np.log1p(d.industrial)}, index=d.index)
class NB:
    """Negative binomial regression; inputs standardised on the training rows only."""
    def __init__(s, cols): s.cols = cols
    def fit(s, X, y, groups=None):
        X = X[s.cols]; s.m, s.s = X.mean(), X.std().replace(0, 1); Z = sm.add_constant((X-s.m)/s.s, has_constant="add")
        glm = lambda al: sm.GLM(y, Z, family=sm.families.NegativeBinomial(alpha=al))
        o = minimize_scalar(lambda la: -glm(np.exp(la)).fit().llf, bounds=(-4, 4), method="bounded")   # profile likelihood for alpha
        s.alpha = float(np.exp(o.x)); kw = dict(cov_type="cluster", cov_kwds={"groups": pd.factorize(groups)[0]}) if groups is not None else {}
        s.r = glm(s.alpha).fit(**kw); s.pois_aic = sm.GLM(y, Z, family=sm.families.Poisson()).fit().aic
        s.aic = 2*(Z.shape[1]+1) - 2*s.r.llf; s.ok = bool(s.r.converged and o.success and -3.9 < o.x < 3.9); return s
    def predict(s, X): return np.asarray(s.r.predict(sm.add_constant((X[s.cols]-s.m)/s.s, has_constant="add")))
class RF:
    def fit(s, X, y): s.r = RandomForestRegressor(300, criterion="poisson", min_samples_leaf=10, max_features=.5, random_state=RNG, n_jobs=2).fit(X[FEATS], y); return s
    def predict(s, X): return s.r.predict(X[FEATS])
MODELS = {"population_only": lambda: NB(["log_pop"]), "negative_binomial": lambda: NB(FEATS), "random_forest": RF}
def dev(y, p):
    p = np.clip(p, 1e-6, None); return 2*(np.where(y > 0, y*np.log(np.where(y > 0, y, 1)/p), 0) - (y-p))
def capture(y, p, q=.1):
    k = int(np.ceil(q*len(y))); return y[np.argsort(-p, kind="stable")[:k]].sum()/max(y.sum(), 1)
def boot(blocks, f, n=1000):
    r = np.random.default_rng(RNG); g = [np.flatnonzero(blocks == b) for b in np.unique(blocks)]
    return np.percentile([f(np.concatenate([g[i] for i in r.integers(len(g), size=len(g))])) for _ in range(n)], [2.5, 97.5])
def moran(hexes, e, n=499):
    ix = {h: i for i, h in enumerate(hexes)}; I, J = zip(*[(i, ix[x]) for h, i in ix.items() for x in h3.grid_ring(h, 1) if x in ix]); I, J = np.array(I), np.array(J)
    z = e-e.mean(); f = lambda z: len(z)/len(I)*(z[I]*z[J]).sum()/(z**2).sum(); o = f(z); r = np.random.default_rng(RNG)
    return float(o), float((1+sum(f(r.permutation(z)) >= o for _ in range(n)))/(n+1))
def run(target, d):
    tr, mb = d[~d.merbok].reset_index(drop=True), d[d.merbok].reset_index(drop=True)
    assert not set(tr.hex) & set(mb.hex)
    X, y, Xm, ym, bl = design(tr), tr[target].to_numpy(float), design(mb), mb[target].to_numpy(float), tr.block.to_numpy()
    oof = {m: np.zeros(len(y)) for m in MODELS}; conv = {m: True for m in MODELS}; far = {m: np.zeros(len(y)) for m in ("population_only", "negative_binomial")}
    for a, b in GroupKFold(10).split(X, y, bl):
        for m, mk in MODELS.items():
            f = mk().fit(X.iloc[a], y[a]); oof[m][b] = f.predict(X.iloc[b]); conv[m] &= getattr(f, "ok", True)
        # stricter check: also drop training zones within ~2 km of the test blocks
        near = {x for h in tr.hex.iloc[b] for x in h3.grid_disk(h, 2)}; a2 = a[~tr.hex.iloc[a].isin(near).to_numpy()]
        for m in far: far[m][b] = MODELS[m]().fit(X.iloc[a2], y[a2]).predict(X.iloc[b])
    rows, fits = [], {m: mk().fit(X, y) for m, mk in MODELS.items()}
    for m, p in oof.items():
        lo, hi = boot(bl, lambda i: capture(y[i], p[i])); pm = fits[m].predict(Xm)
        rows.append(dict(target=target, model=m, deviance=dev(y, p).mean(), top10_capture=capture(y, p), top10_lo=lo, top10_hi=hi,
            total_actual=y.sum(), total_pred=p.sum(), merbok_deviance=dev(ym, pm).mean(), merbok_top10=capture(ym, pm), merbok_actual=ym.sum(), merbok_pred=pm.sum()))
    best, comp = "population_only", []
    for m in ("negative_binomial", "random_forest"):
        diff = dev(y, oof[m]) - dev(y, oof[best]); lo, hi = boot(bl, lambda i: diff[i].mean()); win = hi < 0 and conv[m]
        comp.append(dict(target=target, challenger=m, versus=best, diff=diff.mean(), lo=lo, hi=hi, wins=bool(win))); best = m if win else best
    bd = dev(y, far["negative_binomial"]) - dev(y, far["population_only"]); blo, bhi = boot(bl, lambda i: bd[i].mean())
    nb = NB(FEATS).fit(X, y, bl); r = nb.r
    coef = pd.DataFrame({"target": target, "feature": r.params.index, "coef": r.params.values, "se": r.bse.values, "p": r.pvalues.values})
    coef["rate_ratio_per_sd"] = np.exp(coef.coef)
    Z = sm.add_constant((X-X.mean())/X.std()); v = {c: float(vif(Z.values, i+1)) for i, c in enumerate(X)}
    p = nb.predict(X); al = nb.alpha; I, pv = moran(tr.hex, (y-p)/np.sqrt(p+al*p*p))
    info = dict(chosen=best, folds_converged=conv, buffered=dict(diff=float(bd.mean()), lo=float(blo), hi=float(bhi)), aic_poisson=float(nb.pois_aic), aic_nb=float(nb.aic), alpha=float(al), vif=v, morans_i=I, morans_p=pv)
    expect = d[["hex"]].assign(target=target, expected=fits[best].predict(design(d)))
    pred = mb[["hex"]].assign(target=target, actual=ym, expected=fits[best].predict(Xm), model=best)
    return pd.DataFrame(rows), pd.DataFrame(comp), coef, info, pred, expect
if __name__ == "__main__":
    from concurrent.futures import ProcessPoolExecutor
    d = pd.read_csv(OUT/"zones.csv")
    with ProcessPoolExecutor(2) as ex: res = list(ex.map(run, ["food", "shop"], [d, d]))
    for n, i in dict(model_metrics=0, model_comparison=1, coefficients=2, predictions=4, expected_all=5).items(): pd.concat([r[i] for r in res]).to_csv(OUT/f"{n}.csv", index=False)
    info = {t: r[3] for t, r in zip(["food", "shop"], res)}; (OUT/"model_info.json").write_text(json.dumps(info, indent=1))
    pd.set_option("display.width", 220, "display.max_columns", 30)
    for i in (0, 1, 2): print(pd.concat([r[i] for r in res]).round(3).to_string(index=False), "\n")
    print(json.dumps(info))
