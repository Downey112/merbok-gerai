"""Build powerbi/MerbokGerai.pbip from the CSVs in powerbi/data. Edit this file, not the report JSON.
Power BI needs a full folder path: --placeholder writes a neutral one, which is what the repository holds."""
import csv, json, shutil, sys
from pbi_helpers import *
TXT, INT, DBL = ("string", "type text"), ("int64", "Int64.Type"), ("double", "type number")
RM = '"RM"#,0;-"RM"#,0;"RM"0'
FOLDER = r"C:\path\to\merbok-gerai\powerbi\data" if "--placeholder" in sys.argv else DATA
def cols(*x): return [(n, *t, f) for n, t, f in x]
def series(name, col, vals):
    with open(DATA/f"{name}.csv", "w", newline="") as f: w = csv.writer(f); w.writerow([col]); w.writerows([v] for v in vals)
def best(col): return f"MAXX ( TOPN ( 1, options, options[profit_median], DESC, options[rank], ASC ), options[{col}] )"
NEED = '''VAR p = SELECTEDVALUE ( price[price], 7 )
VAR r = SELECTEDVALUE ( rent[rent], 250 )
VAR w = SELECTEDVALUE ( workers[workers], 1 )
VAR keep = p * ( 0.50 - 0.08 ) - 0.50
RETURN ROUNDUP ( DIVIDE ( w * 1700 + r + 26 * 12 + 200 + 150, 26 * keep ), 0 )'''
EXPECT = 'CALCULATE ( MAX ( options[customers_teaching] ), options[rank] = 1, options[product] = "Food and drinks", options[format] = "Gerai" )'
def model_files():
    for n, c, v in (("price", "price", range(4, 16)), ("rent", "rent", [50, 150, 250, 400, 600, 800, 1000, 1500]), ("workers", "workers", [1, 2, 3])): series(n, c, v)
    T = {}
    T["options"] = csv_table("options", cols(("product", TXT, None), ("format", TXT, None), ("p_break_even", DBL, "0%"), ("profit_p5", DBL, RM), ("profit_median", DBL, RM), ("profit_p95", DBL, RM),
        ("customers_teaching", DBL, "0"), ("customers_break", DBL, "0"), ("top10_share", DBL, "0%"), ("zone", TXT, None), ("rank", INT, "0"), ("tier", TXT, None), ("tier_order", INT, "0"),
        ("lat", DBL, "0.000"), ("lon", DBL, "0.000"), ("km_uitm", DBL, "0.0"), ("near_km", DBL, "0.0"), ("food", INT, "0"), ("food_expected", DBL, "0.0"), ("people", INT, "#,0")), [
        ("Best Area", best("zone"), None), ("Best Chance", best("p_break_even"), "0%"), ("Best Customers", best("customers_teaching"), "0"), ("Best Profit", best("profit_median"), RM), ("Best People", best("people"), "#,0"),
        ("Label Area", '"ranked 1 of 92 zones"', None), ("Label Chance", '"of simulated cases cover all costs"', None), ("Label Customers", '"simulated, per teaching day"', None),
        ("Label Profit", '"a month, after paying every worker"', None), ("Label People", '"living in the zone"', None),
        ("East", "AVERAGE ( options[lon] )", "0.000"), ("North", "AVERAGE ( options[lat] )", "0.000"), ("Residents", "SUM ( options[people] )", "#,0"), ("Highest Chance", "MAX ( options[p_break_even] )", "0%"),
        ("Customers Needed", NEED, "0"), ("Customers Expected", EXPECT, "0"), ("Customer Gap", "[Customers Expected] - [Customers Needed]", "+0;-0;0"),
        ("Answer", 'IF ( [Customer Gap] >= 0, "Could cover costs", "Falls short" )', None),
        ("Label Needed", '"a day, to cover every cost"', None), ("Label Expected", '"a day, at the best area"', None), ("Label Gap", '"expected minus needed"', None), ("Label Answer", '"under these settings"', None)], sort_by={"tier": "tier_order"})
    T["buyers"] = csv_table("buyers", cols(("product", TXT, None), ("group", TXT, None), ("share", DBL, "0%"), ("zone", TXT, None), ("rank", INT, "0"), ("group_order", INT, "0")), [("Buyer Share", "AVERAGE ( buyers[share] )", "0%")], sort_by={"group": "group_order"})
    T["crops"] = csv_table("crops", cols(("year", INT, "0"), ("crop", TXT, None), ("production", DBL, "#,0"), ("planted_area", DBL, "#,0")), [("Harvest 2024", "CALCULATE ( SUM ( crops[production] ), crops[year] = 2024 )", "#,0")])
    T["scenarios"] = csv_table("scenarios", cols(("scenario", TXT, None), ("scenario_order", INT, "0"), ("p_break_even", DBL, "0%"), ("profit_median", DBL, RM), ("customers", DBL, "0"), ("same_best", TXT, None)), [("Scenario Chance", "MAX ( scenarios[p_break_even] )", "0%")], sort_by={"scenario": "scenario_order"})
    T["sensitivity"] = csv_table("sensitivity", cols(("input", TXT, None), ("effect", DBL, "+0.00;-0.00"), ("strength", DBL, "0.00")), [("Input Effect", "SUM ( sensitivity[effect] )", "+0.00;-0.00"), ("Input Strength", "SUM ( sensitivity[strength] )", "0.00")])
    T["model_test"] = csv_table("model_test", cols(("model", TXT, None), ("deviance", DBL, "0.000"), ("top10_capture", DBL, "0%"), ("top10_lo", DBL, "0%"), ("top10_hi", DBL, "0%")))
    T["sources"] = csv_table("sources", cols(("kind", TXT, None), ("reference", TXT, None), ("used_for", TXT, None)))
    for n in ("price", "rent", "workers"): T[n] = csv_table(n, cols((n, INT, "0" if n == "workers" else '"RM"0')))
    return {"definition/database.tmdl": "database\n\tcompatibilityLevel: 1567\n",
        "definition/model.tmdl": "\n".join(["model Model", "\tculture: en-US", "\tdefaultPowerBIDataSourceVersion: powerBI_V3", "\tsourceQueryCulture: en-US", "\tdataAccessOptions", "\t\tlegacyRedirects", "\t\treturnErrorValuesAsNull", "",
            "annotation __PBI_TimeIntelligenceEnabled = 0", "", f"annotation PBI_QueryOrder = {json.dumps(['DataFolder']+list(T))}", "", *[f"ref table {t}" for t in T], ""]),
        "definition/expressions.tmdl": f'expression DataFolder = "{FOLDER}" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]\n\tlineageTag: {tag("DataFolder")}\n\n\tannotation PBI_ResultType = Text\n',
        **{f"definition/tables/{n}.tmdl": b for n, b in T.items()}, ".platform": platform("SemanticModel"),
        "definition.pbism": json.dumps({"$schema": f"{SCHEMA}/item/semanticModel/definitionProperties/1.0.0/schema.json", "version": "4.2", "settings": {}}, indent=2)}
def note(p, name, pos, title, lines): p.text(name, pos, [(title, "Segoe UI Semibold", "12pt", INK)]+[(x, "Segoe UI", "10pt", INK) for x in lines], background=True)
def where():
    p = Page("where", "Where")
    p.header((24, 24, 736, 56), "Where in Merbok is worth visiting first?", "92 zones within 5 km of UiTM · scenario results built on assumptions, not a sales forecast")
    p.slicer("s_product", (768, 12, 240, 70), "options", "product", "Product", "'Food and drinks'", "Choose a product."); p.slicer("s_format", (1016, 12, 240, 70), "options", "format", "Format", "'Gerai'", "Choose a format.")
    for x, (k, v, l, t) in zip(KPI_X, [("area", "Best Area", "Label Area", "Best area"), ("chance", "Best Chance", "Label Chance", "Break-even chance"), ("cust", "Best Customers", "Label Customers", "Customers a day"), ("profit", "Best Profit", "Label Profit", "Typical profit"), ("people", "Best People", "Label People", "Residents")]):
        p.kpi(k, (x, 88, 240, 104), "options", v, l, t, t+".")
    p.visuals["kpi_area_value"]["visual"]["objects"]["labels"][0]["properties"]["fontSize"] = lit("13D")
    p.chart("map", (24, 200, 560, 496), "scatterChart", {"Category": {"projections": [C("options", "zone", "Area", True)]}, "Series": {"projections": [C("options", "tier", "Food gerai rank")]},
        "X": {"projections": [M("options", "East")]}, "Y": {"projections": [M("options", "North")]}, "Size": {"projections": [M("options", "Residents")]}},
        "Merbok seen from above", "One dot = one zone · bigger = more residents · UiTM is in the centre", "Dot map of 92 zones around UiTM Merbok.",
        objects={"legend": [{"properties": {"show": lit("true"), "position": s("Top")}}], **{a: [{"properties": {"show": lit("false"), "showAxisTitle": lit("false")}}] for a in ("categoryAxis", "valueAxis")}, "bubbles": [{"properties": {"bubbleSize": lit("-10L")}}]})
    p.table("table_zones", (592, 200, 664, 496), [C("options", "zone", "Area"), C("options", "km_uitm", "km to UiTM"), C("options", "people", "Residents"), C("options", "food", "Food outlets mapped"), C("options", "food_expected", "Outlets model expects"), C("options", "p_break_even", "Break-even chance"), C("options", "top10_share", "In top 10")],
        "All areas, best first", "In top 10 = how often the zone stays in the top 10 when assumptions change", "Table of zones.", sort=(col_ref("options", "p_break_even"), "Descending"), widths=[176, 66, 76, 76, 84, 80, 66])
    return p
def who():
    p = Page("who", "Who and what")
    p.header((24, 24, 984, 56), "Who would buy, and what should you sell?", "Buyer shares come from assumed habits, because no Merbok survey exists · crops are official district records")
    p.slicer("s_product", (1016, 12, 240, 70), "buyers", "product", "Product", "'Food and drinks'", "Choose a product.")
    p.chart("buyers", (24, 88, 616, 304), "hundredPercentStackedBarChart", {"Category": {"projections": [C("buyers", "zone", active=True)]}, "Series": {"projections": [C("buyers", "group", "Buyers")]}, "Y": {"projections": [M("buyers", "Buyer Share")]}},
        "Likely buyers in the 10 best areas", "Simulated share of purchases on a teaching day", "Stacked bars of buyer groups by area.", objects={"legend": [{"properties": {"show": lit("true"), "position": s("Top")}}], "categoryAxis": [{"properties": {"maxMarginFactor": lit("40L")}}], "valueAxis": [{"properties": {"show": lit("false")}}]}, sort=(col_ref("buyers", "zone"), "Ascending"))
    p.chart("products", (648, 88, 608, 304), "clusteredBarChart", {"Category": {"projections": [C("options", "product", active=True)]}, "Series": {"projections": [C("options", "format", "Format")]}, "Y": {"projections": [M("options", "Highest Chance")]}},
        "Food and drinks is the only product with a real chance", "Break-even chance at each option's best area", "Bars of break-even chance by product and format.", objects={"legend": [{"properties": {"show": lit("true"), "position": s("Top")}}], "labels": [{"properties": {"show": lit("true")}}], "categoryAxis": [{"properties": {"maxMarginFactor": lit("40L")}}]}, sort=(measure_ref("options", "Highest Chance"), "Descending"))
    bar(p, "crops", (24, 400, 616, 296), "crops", "crop", "Harvest 2024", "What local farmers grow", "Kuala Muda district, 2024 harvest in tonnes · eight largest crops in the district table", "Bars of 2024 harvest by crop.", (measure_ref("crops", "Harvest 2024"), "Descending"))
    note(p, "notes", (648, 400, 608, 296), "Reading this page", ["Students matter most right beside UiTM. A little further out, workers and other residents make up most buyers.",
        "Farmers and fishers look like a small group in the best zones. That share is assumed, so check it on the ground.",
        "Selling fruit alone does not cover the costs here. Coconut, rambutan, durian and watermelon are grown in the district, so using them in drinks is an idea to test, not a result.",
        "The crop records cover the whole Kuala Muda district, not Merbok alone. The coconut figure jumps about five times between 2021 and 2022, so treat it with care."])
    return p
def pay():
    p = Page("pay", "Will it pay")
    p.header((24, 24, 480, 56), "How many customers would you need?", "Food gerai · change price, rent and workers")
    for x, n, t, d in ((520, "price", "Spend per customer", "7L"), (768, "rent", "Rent per month", "250L"), (1016, "workers", "Workers, you included", "1L")): p.slicer("s_"+n, (x, 12, 240, 70), n, n, t, d, t)
    for x, (k, v, l, t) in zip((24, 336, 648, 960), [("need", "Customers Needed", "Label Needed", "Customers you need"), ("exp", "Customers Expected", "Label Expected", "Customers simulated"), ("gap", "Customer Gap", "Label Gap", "Difference"), ("ans", "Answer", "Label Answer", "Result")]):
        p.kpi(k, (x, 88, 304 if x < 960 else 296, 104), "options", v, l, t, t+".")
    p.visuals["kpi_ans_value"]["visual"]["objects"]["labels"][0]["properties"]["fontSize"] = lit("18D")
    bar(p, "scen", (24, 200, 616, 320), "scenarios", "scenario", "Scenario Chance", "The chance changes a lot when the assumptions change", "Break-even chance at the best area · that area stays first in all 10 cases", "Bars of break-even chance by scenario.", (col_ref("scenarios", "scenario"), "Ascending"))
    bar(p, "sens", (648, 200, 608, 320), "sensitivity", "input", "Input Strength", "What moves the profit most", "Strength of link with profit, 0 to 1 · these are the numbers to measure first", "Bars of input importance.", (measure_ref("sensitivity", "Input Strength"), "Descending"))
    note(p, "notes", (24, 528, 1232, 168), "How the calculator works", ["Costs per month: RM1,700 per worker, rent, RM12 a day to run, RM200 equipment, RM150 licences and repairs, 26 days open. Half of each sale goes on ingredients, 8% is wasted and packaging is RM0.50.",
        "Your own RM1,700 pay is counted as a cost. Breaking even means everyone, you included, has been paid.", "Count passers-by for a few days before you spend money. The customer number is simulated, not measured."])
    return p
def trust():
    p = Page("trust", "Can you trust it")
    p.header((24, 24, 1232, 56), "How far can you trust this?", "The model learned from 2,355 zones around Merbok and never saw Merbok's own 92 zones")
    p.table("test", (24, 88, 616, 168), [C("model_test", "model", "Model"), C("model_test", "deviance", "Error (lower is better)"), C("model_test", "top10_capture", "Outlets found in top 10%"), C("model_test", "top10_lo", "Low"), C("model_test", "top10_hi", "High")],
        "Test on map areas the model had not seen", "Low and High = 95% interval · negative binomial was chosen", "Table of model test results.", sort=(col_ref("model_test", "deviance"), "Descending"), widths=[150, 140, 150, 60, 60])
    note(p, "limits", (648, 88, 608, 304), "Limits", ["The model predicts where food outlets are mapped, not sales or profit. Leaving it out does not change the best area.",
        "It beat the population-only version in the main test. In a stricter test with a 2 km gap, the lead was too small to be sure.", "Merbok has only 11 mapped food outlets, and some real ones are probably missing.",
        "Most money inputs are assumptions. No footfall, sales or Merbok rent data was found."])
    note(p, "method", (24, 264, 616, 128), "Method", ["Negative binomial regression on population, roads, land use, schools and industry, then 10,000 simulated cases for each zone, product and format."])
    p.table("sources", (24, 400, 1232, 272), [C("sources", "kind", "Type"), C("sources", "reference", "Reference"), C("sources", "used_for", "Used for")], "Sources", None, "Table of references.", sort=(col_ref("sources", "kind"), "Ascending"), widths=[100, 850, 240])
    p.visuals["sources"]["visual"]["objects"]["values"] = [{"properties": {"wordWrap": lit("true")}}]
    p.text("credit", (24, 680, 1232, 24), [("© OpenStreetMap contributors (ODbL) · © ESA WorldCover project 2021 / Contains modified Copernicus Sentinel data (2021) processed by ESA WorldCover consortium · WorldPop (CC BY 4.0)", "Segoe UI", "8pt", MUTED)])
    return p
def report_files():
    pages = [where(), who(), pay(), trust()]
    f = {".platform": platform("Report"), "definition.pbir": {"$schema": f"{SCHEMA}/item/report/definitionProperties/2.0.0/schema.json", "version": "4.0", "datasetReference": {"byPath": {"path": f"../{NAME}.SemanticModel"}}},
        "definition/version.json": {"$schema": f"{SCHEMA}/item/report/definition/versionMetadata/1.0.0/schema.json", "version": "2.0.0"},
        "definition/report.json": {"$schema": f"{SCHEMA}/item/report/definition/report/3.0.0/schema.json", "themeCollection": {"customTheme": {"name": f"{NAME}.json", "reportVersionAtImport": {"visual": "2.3.0", "report": "3.0.0", "page": "2.0.0"}, "type": "RegisteredResources"}},
            "resourcePackages": [{"name": "RegisteredResources", "type": "RegisteredResources", "items": [{"name": f"{NAME}.json", "path": f"{NAME}.json", "type": "CustomTheme"}]}], "settings": {"useEnhancedTooltips": True}},
        "definition/pages/pages.json": {"$schema": f"{SCHEMA}/item/report/definition/pagesMetadata/1.0.0/schema.json", "pageOrder": [p.name for p in pages], "activePageName": pages[0].name}, f"StaticResources/RegisteredResources/{NAME}.json": theme()}
    for p in pages: f.update(p.files())
    return f
if __name__ == "__main__":
    for part in ("Report", "SemanticModel"):
        d = PBI/f"{NAME}.{part}"
        for x in (d.iterdir() if d.exists() else ()):
            if x.name != ".pbi": shutil.rmtree(x) if x.is_dir() else x.unlink()
    write(PBI/f"{NAME}.SemanticModel", model_files()); write(PBI/f"{NAME}.Report", report_files())
    write(PBI, {f"{NAME}.pbip": {"$schema": f"{SCHEMA}/pbip/pbipProperties/1.0.0/schema.json", "version": "1.0", "artifacts": [{"report": {"path": f"{NAME}.Report"}}], "settings": {"enableAutoRecovery": True}}, ".gitignore": "**/.pbi/localSettings.json\n**/.pbi/cache.abf\n"})
    print("built", sum(1 for _ in (PBI/f"{NAME}.Report").rglob("visual.json")), "visuals")
