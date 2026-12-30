"""Shared helpers that write a Power BI project (TMDL model + PBIR report). From my pricecatcher-anomaly project."""
import json
import shutil
import uuid
from pathlib import Path

NAME = "MerbokGerai"
ROOT = Path(__file__).resolve().parents[1]
PBI = ROOT / "powerbi"
DATA = PBI / "data"
NS = uuid.UUID("8c41d7f2-5e0b-4f6a-9d27-1b3e6a90c5d4")
SCHEMA = "https://developer.microsoft.com/json-schemas/fabric"
BLUE, INK, MUTED = "#0F766E", "#0F172A", "#52606D"
DEEP, TINT, SOFT, AMBER, LINE = "#0B4F4A", "#E6F2F0", "#8CC5BE", "#B45309", "#DDE5E4"
CANVAS = "#F3F6F5"
SERIES = ["#0F766E", "#8CC5BE", "#CBD5E1", "#94A3B8", "#B45309", "#334155"]


# ---------------------------------------------------------------- semantic model (TMDL)

def tag(*parts):
    return str(uuid.uuid5(NS, "/".join(parts)))


# ---------------------------------------------------------------- semantic model (TMDL)

def csv_table(name, cols, measures=(), calc_cols=(), sort_by=None):
    """cols: [(column, tmdl type, M type, format or None)]; sort_by: {column: column it sorts by}"""
    sort_by = sort_by or {}
    out = [f"table {name}", f"\tlineageTag: {tag(name)}", ""]
    for m in measures:
        out += measure_lines(name, *m)
    for c, typ, _, fmt in cols:
        out += [f"\tcolumn {q(c)}", f"\t\tdataType: {typ}"]
        if fmt:
            out.append(f"\t\tformatString: {fmt}")
        out += [f"\t\tlineageTag: {tag(name, c)}", "\t\tsummarizeBy: none", f"\t\tsourceColumn: {c}"]
        if c in sort_by:
            out.append(f"\t\tsortByColumn: {sort_by[c]}")
        out.append("")
    for c, typ, expr, fmt in calc_cols:
        out += [f"\tcolumn {q(c)} = {expr}", f"\t\tdataType: {typ}"]
        if fmt:
            out.append(f"\t\tformatString: {fmt}")
        out += [f"\t\tlineageTag: {tag(name, c)}", "\t\tsummarizeBy: none", ""]
    types = ",\n".join(f'\t\t\t\t        {{"{c}", {mt}}}' for c, _, mt, _ in cols)
    out += [f"\tpartition {name} = m", "\t\tmode: import", "\t\tsource =", "\t\t\t\tlet",
            f'\t\t\t\t    Source = Csv.Document(File.Contents(DataFolder & "\\{name}.csv"), '
            '[Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),',
            "\t\t\t\t    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),",
            "\t\t\t\t    Typed = Table.TransformColumnTypes(Promoted, {", types, '\t\t\t\t    }, "en-US")',
            "\t\t\t\tin", "\t\t\t\t    Typed", ""]
    return "\n".join(out)


def measure_lines(table, name, expr, fmt=None, folder=None, hidden=False):
    lines = expr.strip().splitlines()
    if len(lines) == 1:
        out = [f"\tmeasure {q(name)} = {lines[0]}"]
    else:
        out = [f"\tmeasure {q(name)} ="] + [f"\t\t\t{ln}" for ln in lines]
    if fmt:
        out.append(f"\t\tformatString: {fmt}")
    if hidden:
        out.append("\t\tisHidden")
    if folder:
        out.append(f"\t\tdisplayFolder: {folder}")
    out += [f"\t\tlineageTag: {tag(table, 'm', name)}", ""]
    return out


def q(name):
    return f"'{name}'" if any(ch in name for ch in " -()/%") else name


def platform(kind):
    return json.dumps({
        "$schema": f"{SCHEMA}/gitIntegration/platformProperties/2.0.0/schema.json",
        "metadata": {"type": kind, "displayName": NAME},
        "config": {"version": "2.0", "logicalId": tag("platform", kind)}}, indent=2)


# ---------------------------------------------------------------- report (PBIR)

def lit(v):
    return {"expr": {"Literal": {"Value": v}}}


def s(text):
    return lit("'" + text.replace("'", "''") + "'")


def color(hexv):
    return {"solid": {"color": lit(f"'{hexv}'")}}


def measure_ref(entity, prop):
    return {"Measure": {"Expression": {"SourceRef": {"Entity": entity}}, "Property": prop}}


def col_ref(entity, prop):
    return {"Column": {"Expression": {"SourceRef": {"Entity": entity}}, "Property": prop}}


def proj(entity, prop, display=None, measure=False, active=None):
    p = {"field": measure_ref(entity, prop) if measure else col_ref(entity, prop),
         "queryRef": f"{entity}.{prop}", "nativeQueryRef": prop}
    if display:
        p["displayName"] = display
    if active:
        p["active"] = True
    return p


def M(entity, prop, display=None):
    return proj(entity, prop, display, measure=True)


def C(entity, prop, display=None, active=None):
    return proj(entity, prop, display, active=active)


def padding(t, b, l, r):
    return [{"properties": {"top": lit(f"{t}D"), "bottom": lit(f"{b}D"), "left": lit(f"{l}D"), "right": lit(f"{r}D")}}]


class Page:
    def __init__(self, name, display):
        self.name, self.display, self.visuals, self.z, self.interactions = name, display, {}, 1000, []

    def add(self, name, pos, visual, title=None, subtitle=None, alt=None, background=True, pad=None, fill=None):
        x, y, w, h = pos
        self.z += 1000
        vco = {"title": [{"properties": {"show": lit("true" if title else "false")}}],
               "background": [{"properties": {"show": lit("true" if background else "false")}}],
               "border": [{"properties": {"show": lit("true" if background and not fill else "false"), "color": color(LINE), "radius": lit("8D")}}]}
        if fill:
            vco["background"][0]["properties"].update(color=color(fill), transparency=lit("0D"))
        if title:
            t = vco["title"][0]["properties"]
            t["text"] = title if isinstance(title, dict) else s(title)
        if subtitle:
            vco["subTitle"] = [{"properties": {"show": lit("true"), "text": s(subtitle)}}]
        if alt:
            vco["general"] = [{"properties": {"altText": s(alt)}}]
        if pad:
            vco["padding"] = padding(*pad)
        self.visuals[name] = {
            "$schema": f"{SCHEMA}/item/report/definition/visualContainer/2.3.0/schema.json",
            "name": name, "position": {"x": x, "y": y, "z": self.z, "height": h, "width": w, "tabOrder": self.z},
            "visual": {**visual, "visualContainerObjects": vco, "drillFilterOtherVisuals": True}}

    def text(self, name, pos, paragraphs, background=False, fill=None, pad=None):
        """paragraphs: (text, font, size, colour), or a list of those for one line with mixed styles"""
        runs = [{"textRuns": [{"value": v, "textStyle": {"fontFamily": f, "fontSize": sz, "color": c}} for v, f, sz, c in (p if isinstance(p, list) else [p])]}
                for p in paragraphs]
        self.add(name, pos, {"visualType": "textbox", "objects": {"general": [{"properties": {"paragraphs": runs}}]}},
                 background=background or bool(fill), fill=fill, pad=pad or ((12, 8, 16, 16) if background or fill else (0, 0, 0, 0)))

    def header(self, title, subtitle):
        self.text("header", (0, 0, 1280, 72), [(title, "Segoe UI Semibold", "20pt", "#FFFFFF"), (subtitle, "Segoe UI", "10pt", "#CFE5E2")], fill=DEEP, pad=(8, 0, 24, 16))
        self.add("nav", (640, 18, 624, 36), {"visualType": "pageNavigator", "objects": {}}, alt="Buttons to move between pages.", background=False, pad=(0, 0, 0, 0))

    def kpi(self, key, pos, entity, value, label, title, alt, size=24):
        x, y, w, h = pos
        self.add(f"kpi_{key}_tile", pos, {"visualType": "textbox", "objects": {"general": [{"properties": {"paragraphs": []}}]}}, pad=(0, 0, 0, 0))
        self.card(f"kpi_{key}_value", (x, y, w, 68), entity, value, size, INK, title, alt)
        self.card(f"kpi_{key}_label", (x, y + 66, w, h - 70), entity, label, 10, MUTED)

    def card(self, name, pos, entity, value, size, ink, title=None, alt=None, fill=None):
        self.add(name, pos, {"visualType": "card", "query": {"queryState": {"Values": {"projections": [M(entity, value)]}}},
                             "objects": {"labels": [{"properties": {"fontSize": lit(f"{size}D"), "labelDisplayUnits": lit("1D"), "color": color(ink) if isinstance(ink, str) else {"solid": {"color": {"expr": ink}}}}}]}},
                 title=title, alt=alt, background=bool(fill), fill=fill, pad=(8, 0, 12, 12))
        if title:
            self.visuals[name]["visual"]["visualContainerObjects"]["title"][0]["properties"].update({"fontSize": lit("11D"), "fontColor": color(MUTED), "alignment": s("center")})

    def tiles(self, name, pos, entity, column, display, default, alt):
        """A slicer drawn as a row of buttons, for short lists."""
        self.slicer(name, pos, entity, column, display, default, alt)
        o = self.visuals[name]["visual"]["objects"]; o["data"][0]["properties"]["mode"] = s("Basic"); o["general"][0]["properties"]["orientation"] = lit("1D")

    def slicer(self, name, pos, entity, column, display, default=None, alt=None, single=True):
        objects = {"data": [{"properties": {"mode": s("Dropdown")}}],
                   "header": [{"properties": {"show": lit("true"), "text": s(display)}}]}
        if single:
            objects["selection"] = [{"properties": {"singleSelect": lit("true")}}]
        if default is not None:
            objects["general"] = [{"properties": {"filter": {"filter": {
                "Version": 2, "From": [{"Name": "p", "Entity": entity, "Type": 0}],
                "Where": [{"Condition": {"In": {
                    "Expressions": [{"Column": {"Expression": {"SourceRef": {"Source": "p"}}, "Property": column}}],
                    "Values": [[{"Literal": {"Value": default}}]]}}}]}}}}]
        self.add(name, pos, {"visualType": "slicer",
                             "query": {"queryState": {"Values": {"projections": [C(entity, column, display, True)]}}},
                             "objects": objects}, alt=alt, pad=(4, 4, 12, 12))

    def chart(self, name, pos, vtype, query, title, subtitle=None, alt=None, objects=None, sort=None, pad=None):
        v = {"visualType": vtype, "query": {"queryState": query}, "objects": objects or {}}
        if sort:
            v["query"]["sortDefinition"] = {"sort": [{"field": sort[0], "direction": sort[1]}]}
        self.add(name, pos, v, title=title, subtitle=subtitle, alt=alt, pad=pad)

    def table(self, name, pos, projections, title, subtitle=None, alt=None, sort=None, widths=None):
        objects = {"total": [{"properties": {"totals": lit("false")}}],
                   "columnHeaders": [{"properties": {"wordWrap": lit("true")}}]}
        if widths:  # one width per projection, in order
            objects["columnWidth"] = [{"properties": {"value": lit(f"{w}D")},
                                       "selector": {"metadata": pr["queryRef"]}}
                                      for pr, w in zip(projections, widths)]
        self.chart(name, pos, "tableEx", {"Values": {"projections": projections}}, title, subtitle, alt,
                   objects=objects, sort=sort, pad=(8, 8, 16, 16))

    def files(self):
        bg = {"color": color("#F3F6F5"), "transparency": lit("0D")}
        out = {f"definition/pages/{self.name}/page.json": {
            "$schema": f"{SCHEMA}/item/report/definition/page/2.0.0/schema.json",
            "name": self.name, "displayName": self.display, "displayOption": "FitToPage", "height": 720, "width": 1280,
            "objects": {"background": [{"properties": bg}], "outspace": [{"properties": bg}]},
            **({"visualInteractions": self.interactions} if self.interactions else {})}}
        for vn, v in self.visuals.items():
            out[f"definition/pages/{self.name}/visuals/{vn}/visual.json"] = v
        return out


KPI_X = [24, 272, 520, 768, 1016]  # 5 x 240 + 4 x 8 gutter + 2 x 24 margin = 1280


def bar(p, name, pos, entity, category, measure, title, subtitle, alt, sort, labels=True, paint=None):
    """paint: a measure that returns each bar's colour"""
    objects = {"dataPoint": [{"properties": {"fill": {"solid": {"color": {"expr": measure_ref(entity, paint)}}}}, "selector": {"data": [{"dataViewWildcard": {"matchingOption": 1}}]}}
                             if paint else {"properties": {"fill": color(BLUE)}}],
               "categoryAxis": [{"properties": {"maxMarginFactor": lit("40L")}}]}
    if labels:
        objects["labels"] = [{"properties": {"show": lit("true"), "labelDisplayUnits": lit("1D")}}]
    p.chart(name, pos, "clusteredBarChart",
            {"Category": {"projections": [C(entity, category, active=True)]},
             "Y": {"projections": [M(entity, measure)]}},
            title, subtitle, alt, objects=objects, sort=sort)


def theme():
    axis = {"labelColor": {"solid": {"color": MUTED}}, "fontSize": 10, "fontFamily": "Segoe UI", "showAxisTitle": False}
    return {
        "name": NAME, "dataColors": SERIES, "background": "#FFFFFF", "foreground": INK, "tableAccent": BLUE, "backgroundNeutral": SOFT, "backgroundLight": TINT,
        "good": "#16A34A", "neutral": MUTED, "bad": "#DC2626",
        "textClasses": {"callout": {"fontSize": 26, "fontFace": "Segoe UI Semibold", "color": INK},
                        "title": {"fontSize": 12, "fontFace": "Segoe UI Semibold", "color": INK},
                        "header": {"fontSize": 10, "fontFace": "Segoe UI Semibold", "color": INK},
                        "label": {"fontSize": 10, "fontFace": "Segoe UI", "color": MUTED}},
        "visualStyles": {
            "page": {"*": {"background": [{"color": {"solid": {"color": "#F3F6F5"}}, "transparency": 0}],
                           "outspace": [{"color": {"solid": {"color": "#F3F6F5"}}, "transparency": 0}]}},
            "*": {"*": {"background": [{"show": True, "color": {"solid": {"color": "#FFFFFF"}}, "transparency": 0}],
                        "border": [{"show": False, "radius": 6}], "dropShadow": [{"show": False}],
                        "padding": [{"top": 12, "bottom": 12, "left": 16, "right": 16}],
                        "title": [{"show": True, "fontColor": {"solid": {"color": INK}}, "fontSize": 12,
                                   "fontFamily": "Segoe UI Semibold", "alignment": "left"}],
                        "subTitle": [{"fontColor": {"solid": {"color": MUTED}}, "fontSize": 10}]}},
            "card": {"*": {"labels": [{"color": {"solid": {"color": INK}}, "fontSize": 26,
                                       "fontFamily": "Segoe UI Semibold"}], "categoryLabels": [{"show": False}]}},
            "lineChart": {"*": {"lineStyles": [{"strokeWidth": 2}], "categoryAxis": [{**axis, "gridlineShow": False}],
                                "valueAxis": [{**axis, "gridlineShow": True,
                                               "gridlineColor": {"solid": {"color": "#E2E8F0"}}}],
                                "legend": [{"show": True, "position": "Top", "fontSize": 10, "showTitle": False,
                                            "labelColor": {"solid": {"color": MUTED}}}]}},
            "clusteredBarChart": {"*": {"categoryAxis": [axis], "valueAxis": [{**axis, "show": False}]}},
            "columnChart": {"*": {"categoryAxis": [{**axis, "gridlineShow": False}], "valueAxis": [{**axis, "gridlineShow": True,
                            "gridlineColor": {"solid": {"color": "#E2E8F0"}}}],
                            "legend": [{"show": True, "position": "Top", "fontSize": 10, "showTitle": False}]}},
            "clusteredColumnChart": {"*": {"categoryAxis": [axis], "valueAxis": [{**axis, "gridlineShow": True,
                                     "gridlineColor": {"solid": {"color": "#E2E8F0"}}}],
                                     "legend": [{"show": True, "position": "Top", "fontSize": 10, "showTitle": False}]}},
            "tableEx": {"*": {"grid": [{"gridHorizontal": True, "gridHorizontalColor": {"solid": {"color": "#E2E8F0"}},
                                        "gridVertical": False, "rowPadding": 4}],
                              "columnHeaders": [{"fontColor": {"solid": {"color": MUTED}}, "fontSize": 10,
                                                 "backColor": {"solid": {"color": "#FFFFFF"}}}],
                              "values": [{"fontSize": 10, "fontColorPrimary": {"solid": {"color": INK}},
                                          "backColorPrimary": {"solid": {"color": "#FFFFFF"}},
                                          "backColorSecondary": {"solid": {"color": "#FFFFFF"}}}]}},
            "slicer": {"*": {"header": [{"fontColor": {"solid": {"color": MUTED}}, "fontSize": 10}],
                             "items": [{"fontColor": {"solid": {"color": INK}}, "fontSize": 10}]}},
        }}


def write(base: Path, files: dict):
    for rel, content in files.items():
        path = base / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        text = content if isinstance(content, str) else json.dumps(content, indent=2, ensure_ascii=False)
        path.write_text(text + ("" if text.endswith("\n") else "\n"), encoding="utf-8")
