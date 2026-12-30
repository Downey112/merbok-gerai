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
BASE = [r for r in csv.DictReader(open(DATA/"options.csv", encoding="utf-8")) if r["product"] == "Food and drinks" and r["format"] == "Gerai (stall)" and r["rank"] == "1"][0]
ROWS = {n: list(csv.DictReader(open(DATA/f"{n}.csv", encoding="utf-8"))) for n in ("scenarios", "checks", "model_test")}
TOWN, CHANCE, LIKELY = BASE["zone"].split(". ", 1)[1], float(BASE["p_break_even"]), round(float(BASE["customers_year"]))
TENTH = round(CHANCE*10)
COST = 1700+250+26*12+200+150; KEEP = 7*(.50-.08)-.50; NEEDED = -(-COST//(26*KEEP)); NEEDED = int(NEEDED)
SETTINGS = """VAR p = SELECTEDVALUE ( price[price], 7 )
VAR r = SELECTEDVALUE ( rent[rent], 250 )
VAR w = SELECTEDVALUE ( workers[workers], 1 )
VAR s = SELECTEDVALUE ( pay[pay], 1700 )
VAR keep = p * ( 0.50 - 0.08 ) - 0.50
VAR costs = w * s + r + 26 * 12 + 200 + 150
"""
EXPECT = 'ROUND ( CALCULATE ( MAX ( options[customers_year] ), REMOVEFILTERS ( areas ), REMOVEFILTERS ( options ), options[rank] = 1, options[product] = "Food and drinks", options[format] = "Gerai (stall)" ), 0 )'
VERDICT = """VAR g = [Customer Gap]
RETURN SWITCH ( TRUE (),
    g > 0, "If about " & [Customers Expected] & " customers come each day, you would cover your costs with " & g & " to spare.",
    g = 0, "If about " & [Customers Expected] & " customers come each day, you would only just cover your costs.",
    "If about " & [Customers Expected] & " customers come each day, you would be " & -g & " a day short of covering your costs." )"""
def model_files():
    for n, c, v in (("price", "price", range(4, 16)), ("rent", "rent", [50, 150, 250, 400, 600, 800, 1000, 1500]), ("workers", "workers", [1, 2, 3]), ("pay", "pay", [1700, 2000])): series(n, c, v)
    T = {}
    T["options"] = csv_table("options", cols(("product", TXT, None), ("format", TXT, None), ("p_break_even", DBL, "0%"), ("profit_p5", DBL, RM), ("profit_median", DBL, RM), ("profit_p95", DBL, RM),
        ("customers_teaching", DBL, "0"), ("customers_break", DBL, "0"), ("top10_share", DBL, "0%"), ("zone", TXT, None), ("rank", INT, "0"),
        ("km_uitm", DBL, "0.0"), ("food", INT, "0"), ("food_expected", DBL, "0.0"), ("people", INT, "#,0"), ("customers_year", DBL, "0")), [
        ("Best Area", f'COALESCE ( {best("zone")}, "Pick an area" )', None), ("Best Chance", best("p_break_even"), "0%"), ("Best Customers", best("customers_year"), "0"), ("Best Profit", best("profit_median"), RM), ("Best People", best("people"), "#,0"),
        ("Label Area", '"no. " & ' + best("rank") + ' & " of 92 for a food stall"', None), ("Label Chance", 'IF ( [Best Chance] < 0.05, "fewer than 1 in 10 test runs", "about " & ROUND ( [Best Chance] * 10, 0 ) & " in 10 test runs" )', None), ("Label Customers", '"a guess, averaged over a year"', None),
        ("Label Profit", '"a month, after paying workers"', None), ("Label People", '"live in this area"', None),
        ("Highest Chance", "MAX ( options[p_break_even] )", "0%"),
        ("Customers Needed", SETTINGS + "RETURN ROUNDUP ( DIVIDE ( costs, 26 * keep ), 0 )", "0"), ("Customers Expected", EXPECT, "0"), ("Customer Gap", "[Customers Expected] - [Customers Needed]", "+0;-0;0"),
        ("Money Left", SETTINGS + "RETURN [Customers Expected] * 26 * keep - costs", RM), ("Verdict", VERDICT, None), ("Verdict Colour", f'IF ( [Customer Gap] >= 0, "{BLUE}", "{AMBER}" )', None),
        ("Label Needed", '"a day, to cover every cost"', None), ("Label Expected", '"a day, at the best area"', None), ("Label Gap", 'IF ( [Customer Gap] < 0, "customers a day too few", "customers a day to spare" )', None), ("Label Money", '"a month, after everyone is paid"', None)], sort_by={"zone": "rank"})
    T["areas"] = csv_table("areas", cols(("area", TXT, None), ("area_rank", INT, "0"), ("tier", TXT, None), ("tier_order", INT, "0"), ("lat", DBL, "0.000"), ("lon", DBL, "0.000"), ("residents", INT, "#,0")),
        [("East", "AVERAGE ( areas[lon] )", "0.000"), ("North", "AVERAGE ( areas[lat] )", "0.000"), ("People Living There", "SUM ( areas[residents] )", "#,0")], sort_by={"tier": "tier_order", "area": "area_rank"})
    T["buyers"] = csv_table("buyers", cols(("product", TXT, None), ("group", TXT, None), ("share", DBL, "0%"), ("zone", TXT, None), ("rank", INT, "0"), ("group_order", INT, "0")), [("Buyer Share", "AVERAGE ( buyers[share] )", "0%")], sort_by={"group": "group_order", "zone": "rank"})
    T["crops"] = csv_table("crops", cols(("year", INT, "0"), ("crop", TXT, None), ("production", DBL, "#,0"), ("planted_area", DBL, "#,0")), [("Harvest 2024", "CALCULATE ( SUM ( crops[production] ), crops[year] = 2024 )", "#,0")])
    T["scenarios"] = csv_table("scenarios", cols(("scenario", TXT, None), ("scenario_order", INT, "0"), ("p_break_even", DBL, "0%"), ("profit_median", DBL, RM), ("customers", DBL, "0"), ("same_best", TXT, None)),
        [("Scenario Chance", "MAX ( scenarios[p_break_even] )", "0%"), ("Scenario Colour", f'IF ( MAX ( scenarios[scenario_order] ) = 1, "{BLUE}", "{SOFT}" )', None)])
    T["sensitivity"] = csv_table("sensitivity", cols(("input", TXT, None), ("effect", DBL, "+0.00;-0.00"), ("strength", DBL, "0.00")), [("Input Strength", "SUM ( sensitivity[strength] )", "0.00")])
    T["model_test"] = csv_table("model_test", cols(("model", TXT, None), ("deviance", DBL, "0.000"), ("top10_capture", DBL, "0%"), ("top10_lo", DBL, "0%"), ("top10_hi", DBL, "0%")), [("Found", "MAX ( model_test[top10_capture] )", "0%")])
    T["checks"] = csv_table("checks", cols(("question", TXT, None), ("what_we_did", TXT, None), ("what_happened", TXT, None), ("verdict", TXT, None), ("check_order", INT, "0")), [("Check Colour", f'IF ( MAX ( checks[verdict] ) = "Holds up", "{BLUE}", "{AMBER}" )', None)], sort_by={"question": "check_order"})
    T["sources"] = csv_table("sources", cols(("kind", TXT, None), ("reference", TXT, None), ("used_for", TXT, None)))
    for n in ("price", "rent", "workers", "pay"): T[n] = csv_table(n, cols((n, INT, "0" if n == "workers" else '"RM"#,0')))
    return {"definition/database.tmdl": "database\n\tcompatibilityLevel: 1567\n",
        "definition/model.tmdl": "\n".join(["model Model", "\tculture: en-US", "\tdefaultPowerBIDataSourceVersion: powerBI_V3", "\tsourceQueryCulture: en-US", "\tdataAccessOptions", "\t\tlegacyRedirects", "\t\treturnErrorValuesAsNull", "",
            "annotation __PBI_TimeIntelligenceEnabled = 0", "", f"annotation PBI_QueryOrder = {json.dumps(['DataFolder']+list(T))}", "", *[f"ref table {t}" for t in T], ""]),
        "definition/relationships.tmdl": f"relationship {tag('rel', 'areas')}\n\tfromColumn: options.zone\n\ttoColumn: areas.area\n",
        "definition/expressions.tmdl": f'expression DataFolder = "{FOLDER}" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]\n\tlineageTag: {tag("DataFolder")}\n\n\tannotation PBI_ResultType = Text\n',
        **{f"definition/tables/{n}.tmdl": b for n, b in T.items()}, ".platform": platform("SemanticModel"),
        "definition.pbism": json.dumps({"$schema": f"{SCHEMA}/item/semanticModel/definitionProperties/1.0.0/schema.json", "version": "4.2", "settings": {}}, indent=2)}
SB, RG = "Segoe UI Semibold", "Segoe UI"
def note(p, name, pos, title, lines, size="11pt"):
    """lines: plain text, or (bold start, rest)"""
    p.text(name, pos, [(title, SB, "13pt", INK)]+[[(x[0]+"  ", SB, size, BLUE), (x[1], RG, size, INK)] if isinstance(x, tuple) else (x, RG, size, INK) for x in lines], background=True)
LEGEND = [{"properties": {"show": lit("true"), "position": s("Top"), "showTitle": lit("false"), "fontSize": lit("10D")}}]
WIDE = [{"properties": {"maxMarginFactor": lit("50L")}}]
def start():
    p = Page("start", "Short answer")
    p.header("Where should you open a food stall in Merbok?", "Merbok, Kedah · the area within 5 km of the UiTM campus")
    p.text("hero", (24, 88, 1232, 112), [(f"Sell food from a small stall near {TOWN}. But count the customers before you spend.", SB, "18pt", DEEP),
        (f"It was the best of the 92 areas we compared. Even so, a stall there covered its costs in only about {TENTH} of every 10 computer test runs, so treat it as the first place to visit, not a promise. It leads mainly because the most people live there.", RG, "13pt", INK)], fill=TINT, pad=(10, 6, 20, 20))
    km = float(BASE["km_uitm"])
    for x, (k, q, a, c, d) in zip((24, 336, 648, 960), [
        ("where", "Where?", TOWN, BLUE, f"About {km:.1f} km from UiTM. Around {round(int(float(BASE['people'])), -2):,} people live there, the most of any area."),
        ("what", "What to sell?", "Food and drinks", BLUE, "It did best with our guesses. Fruit, juice or daily goods alone almost never covered the costs."),
        ("pay", "Will it pay?", "Probably not yet", AMBER, None),
        ("need", "How many customers?", f"{NEEDED} a day", BLUE, f"That is what you need at RM7 each. Our best guess is that about {LIKELY} would come.")]):
        body = [[("●"*TENTH, RG, "16pt", AMBER), ("●"*(10-TENTH), RG, "16pt", "#CBD5E1")], (f"{TENTH} of 10 test runs covered all costs, including your own pay.", RG, "12pt", INK)] if d is None else [(d, RG, "12pt", INK)]
        p.text(k, (x, 208, 304 if x < 960 else 296, 164), [(q, SB, "11pt", MUTED), (a, SB, "18pt", c)]+body, background=True, pad=(12, 8, 16, 12))
    note(p, "steps", (24, 380, 612, 316), "Do this before you spend any money", [("1. Go and look.", "Visit the five best areas on the next page. Check for stalls our map does not show."),
        ("2. Count people.", "Count who walks or rides past at breakfast, lunch and evening, on a few different days."), ("3. Ask about rent.", "We found no real rents for Merbok, so ask owners and the council."),
        ("4. Try it small.", "Sell for a few days first. Then put your own numbers into the Calculator page.")], "14pt")
    note(p, "words", (644, 380, 612, 316), "Words used in this report", [("Gerai", "A small fixed stall, open most days."), ("Pop-up", "A stall you set up on some days only, about 4 to 12 days a month."), ("Kedai", "A shop with its own space and higher costs."),
        ("Cover the costs", "Sales pay for food, rent, equipment and everyone's pay, including yours."), ("Test run", "One pretend business in the computer. We ran 10,000 for each choice, each with slightly different prices, rent and customers."),
        ("Area", "A piece of the map about 0.7 square km, roughly 100 football fields.")], "13pt")
    return p
def where():
    p = Page("where", "Where")
    p.header("Which area should you visit first?", "Click any dot or table row to see that area's numbers")
    p.tiles("s_product", (24, 80, 612, 68), "options", "product", "What would you sell?", "'Food and drinks'", "Choose what to sell."); p.tiles("s_format", (644, 80, 612, 68), "options", "format", "What kind of place?", "'Gerai (stall)'", "Choose a kind of place.")
    for x, (k, v, l, t) in zip(KPI_X, [("area", "Best Area", "Label Area", "Area"), ("chance", "Best Chance", "Label Chance", "Chance of covering costs"), ("cust", "Best Customers", "Label Customers", "Customers a day"), ("profit", "Best Profit", "Label Profit", "Typical money left"), ("people", "Best People", "Label People", "Residents")]):
        p.kpi(k, (x, 156, 240, 100), "options", v, l, t, t+".", 13 if k == "area" else 24)
    T = lambda v: {"data": [{"scopeId": {"Comparison": {"ComparisonKind": 0, "Left": col_ref("areas", "tier"), "Right": {"Literal": {"Value": f"'{v}'"}}}}}]}
    p.chart("map", (24, 264, 560, 440), "scatterChart", {"Category": {"projections": [C("areas", "area", "Area", True)]}, "Series": {"projections": [C("areas", "tier", "Group")]},
        "X": {"projections": [M("areas", "East")]}, "Y": {"projections": [M("areas", "North")]}, "Size": {"projections": [M("areas", "People Living There")]}},
        "Merbok seen from above", "Each dot is an area. A bigger dot means more people. The small orange ring is UiTM.", "Dot map of 92 areas around the UiTM campus.",
        objects={"legend": LEGEND, **{a: [{"properties": {"show": lit("false"), "showAxisTitle": lit("false"), "gridlineShow": lit("false")}}] for a in ("categoryAxis", "valueAxis")}, "bubbles": [{"properties": {"bubbleSize": lit("-10L")}}],
            "dataPoint": [{"properties": {"fill": color(c)}, "selector": T(v)} for v, c in (("Best 5", BLUE), ("Next 15", SOFT), ("Other areas", "#CBD5E1"), ("UiTM campus", AMBER))]})
    p.table("table_areas", (592, 264, 664, 440), [C("options", "zone", "Area"), C("options", "km_uitm", "Km from UiTM"), C("options", "people", "Residents"), C("options", "food", "Food places on the map"), C("options", "p_break_even", "Chance of covering costs")],
        "All 92 areas, best first", "The map misses some stalls, so 0 may not mean there are none", "Table of areas.", sort=(col_ref("options", "zone"), "Ascending"), widths=[224, 84, 88, 106, 108])
    return p
def who():
    p = Page("who", "Who buys")
    p.header("Who would buy, and what should you sell?", "Buyer groups are our guesses. Crop figures are official records.")
    p.tiles("s_product", (24, 80, 612, 68), "buyers", "product", "What would you sell?", "'Food and drinks'", "Choose what to sell.")
    p.text("tip", (644, 80, 612, 68), [("Most buyers are likely to be workers and residents.", SB, "13pt", DEEP), ("This rests on our guesses. Students matter most right beside the campus.", RG, "11pt", INK)], fill=TINT, pad=(8, 4, 16, 16))
    p.chart("buyers", (24, 156, 612, 288), "hundredPercentStackedBarChart", {"Category": {"projections": [C("buyers", "zone", active=True)]}, "Series": {"projections": [C("buyers", "group", "Buyers")]}, "Y": {"projections": [M("buyers", "Buyer Share")]}},
        "Who would buy in the 8 best areas", "A longer colour means more of the buyers come from that group", "Stacked bars of buyer groups by area.", objects={"legend": LEGEND, "categoryAxis": [{"properties": {"maxMarginFactor": lit("50L"), "preferredCategoryWidth": lit("16D"), "innerPadding": lit("20L")}}], "valueAxis": [{"properties": {"show": lit("false")}}]}, sort=(col_ref("buyers", "zone"), "Ascending"))
    p.chart("products", (644, 156, 612, 288), "clusteredBarChart", {"Category": {"projections": [C("options", "product", active=True)]}, "Series": {"projections": [C("options", "format", "Format")]}, "Y": {"projections": [M("options", "Highest Chance")]}},
        "Food and drinks did best in our test runs", "Chance of covering all costs, at the best area for each choice", "Bars of chance by product and kind of place.", objects={"legend": LEGEND, "labels": [{"properties": {"show": lit("true"), "fontSize": lit("10D")}}], "categoryAxis": WIDE}, sort=(measure_ref("options", "Highest Chance"), "Descending"))
    bar(p, "crops", (24, 452, 612, 252), "crops", "crop", "Harvest 2024", "What farmers nearby grow", "Tonnes harvested in 2024 in the whole Kuala Muda district, not Merbok alone", "Bars of 2024 harvest by crop.", (measure_ref("crops", "Harvest 2024"), "Descending"))
    note(p, "notes", (644, 452, 612, 252), "What this means for you", [("Think of workers first.", "Open when people go to and from work, not only at student hours."),
        ("Fruit alone did badly.", "We guess people buy it far less often than meals. Local coconut, rambutan or durian in a drink is an idea to try, but we did not test it."),
        ("Ask local farmers.", "They look like a small group here, but that share is our guess."), ("Careful with coconut.", "The official figure jumps about five times between 2021 and 2022.")], "12pt")
    return p
def pay():
    p = Page("pay", "Calculator")
    p.header("How many customers would you need?", "For a food stall in the best area. Change the four boxes below.")
    for x, n, t, d in ((24, "price", "Each customer spends", "7L"), (336, "rent", "Rent a month", "250L"), (648, "workers", "Workers, including you", "1L"), (960, "pay", "Pay for each worker a month", "1700L")): p.slicer("s_"+n, (x, 80, 304 if x < 960 else 296, 70), n, n, t, d, t)
    p.card("verdict", (24, 156, 1232, 42), "options", "Verdict", 16, measure_ref("options", "Verdict Colour"), alt="Result in one sentence.", fill=TINT)
    for x, (k, v, l, t) in zip((24, 336, 648, 960), [("need", "Customers Needed", "Label Needed", "Customers you need"), ("exp", "Customers Expected", "Label Expected", "Customers we expect"), ("gap", "Customer Gap", "Label Gap", "Difference"), ("money", "Money Left", "Label Money", "Money left")]):
        p.kpi(k, (x, 204, 304 if x < 960 else 296, 94), "options", v, l, t, t+".")
    bar(p, "scen", (24, 304, 612, 304), "scenarios", "scenario", "Scenario Chance", "What if our guesses are wrong?", "Chance of covering costs at the best area. The dark bar is our main guess.", "Bars of chance by what-if case.", (measure_ref("scenarios", "Scenario Chance"), "Descending"), paint="Scenario Colour")
    bar(p, "sens", (644, 304, 612, 304), "sensitivity", "input", "Input Strength", "What changes the result most?", "A longer bar matters more. Find out these numbers first.", "Bars of input importance.", (measure_ref("sensitivity", "Input Strength"), "Descending"), labels=False)
    typical = -round(float(BASE["profit_median"]), -1)
    note(p, "notes", (24, 614, 1232, 98), "Good to know", ["We also count RM12 a day to run the stall and RM350 a month for equipment and repairs, open 26 days. Out of each RM7 sale, RM3.50 buys ingredients, RM0.56 is waste and RM0.50 is packaging. The minimum wage is RM1,700, and RM2,000 from June 2027.",
        f"A higher price can lose customers in real life, but not here. The Where page shows a bigger loss (RM{typical:,.0f}) because it changes every cost and price, not only these four."], "10pt")
    return p
def trust():
    p = Page("trust", "Can I trust it?")
    p.header("How far can you trust this?", "We tried to prove ourselves wrong. Here is what happened.")
    weak = sum(r["verdict"] == "Weak spot" for r in ROWS["checks"]); good = len(ROWS["checks"])-weak
    p.text("sum", (24, 80, 1232, 60), [(f"Good for choosing where to visit first, not where to open. {good} checks held up and {weak} found weak spots.", SB, "14pt", DEEP), ("Our best area leads mostly because the most people live there. If they buy about a third less than people elsewhere, another area wins. Only counting real customers can settle it.", RG, "11pt", INK)], fill=TINT, pad=(6, 4, 16, 16))
    p.table("checks", (24, 148, 1232, 376), [C("checks", "question", "Question"), C("checks", "what_we_did", "What we did"), C("checks", "what_happened", "What happened"), C("checks", "verdict", "Result")], "Eleven checks for mistakes and bias", None, "Table of checks and their results.", sort=(col_ref("checks", "question"), "Ascending"), widths=[290, 390, 410, 90])
    p.visuals["checks"]["visual"]["objects"]["values"] = [{"properties": {"fontColor": {"solid": {"color": {"expr": measure_ref("checks", "Check Colour")}}}}, "selector": {"data": [{"dataViewWildcard": {"matchingOption": 1}}], "metadata": "checks.verdict"}}]
    note(p, "real", (24, 532, 405, 172), "Real data", ["Where people live, from a world population map.", "Roads, schools and food places, from OpenStreetMap. Only 11 food places are mapped in Merbok.", "Crops, jobs and population for Kuala Muda, from official statistics."], "12pt")
    note(p, "guess", (437, 532, 405, 172), "Our guesses", ["How often people buy, what they spend, and where else they eat.", "Rent, waste and running costs.", "Nobody has counted customers or sales in Merbok for this project."], "12pt")
    bar(p, "test", (850, 532, 406, 172), "model_test", "model", "Found", "Does the computer model help?", "Share of food places found. It helps only a little.", "Bars of food places found by each method.", (col_ref("model_test", "top10_capture"), "Ascending"))
    p.visuals["test"]["visual"]["query"]["sortDefinition"]["sort"][0]["field"] = measure_ref("model_test", "Found")
    return p
def sources():
    p = Page("sources", "Sources")
    p.header("Where did the information come from?", "For readers who want the details")
    m = {r["model"]: r for r in ROWS["model_test"]}; d = lambda k: f"{float(m[k]['deviance']):.3f}"
    note(p, "method", (24, 80, 1232, 128), "For technical readers", ["Negative binomial regression of mapped food outlets on population, roads, land use, schools and industry, trained on 2,355 zones around Merbok, with Merbok's 92 held out. Then 10,000 Monte Carlo runs per zone, product and format.",
        f"Mean deviance on held-out map blocks: {d('Our model')}, against {d('Counting residents')} for population only and {d('A more complex model')} for a random forest. With a 2 km gap between training and test blocks, the lead over population only is no longer certain."], "10pt")
    p.table("sources", (24, 216, 1232, 456), [C("sources", "kind", "Type"), C("sources", "reference", "Reference"), C("sources", "used_for", "Used for")], "Sources", None, "Table of references.", sort=(col_ref("sources", "kind"), "Ascending"), widths=[100, 840, 240])
    p.visuals["sources"]["visual"]["objects"]["values"] = [{"properties": {"wordWrap": lit("true")}}]
    p.text("credit", (24, 680, 1232, 24), [("© OpenStreetMap contributors (ODbL) · © ESA WorldCover project 2021 / Contains modified Copernicus Sentinel data (2021) processed by ESA WorldCover consortium · WorldPop (CC BY 4.0)", RG, "8pt", MUTED)])
    return p
def report_files():
    pages = [start(), where(), who(), pay(), trust(), sources()]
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
