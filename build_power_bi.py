"""Build the editable Power BI project from the same snapshot as analysis.py."""

from pathlib import Path
import json

from analysis import COLORS, DATA, ROOT, WEIGHTS, YEARS, load_registrations, score_markets


PROJECT = ROOT / "PowerBI"
NAME = "EV Market Screen"
REPORT = PROJECT / f"{NAME}.Report"
MODEL = PROJECT / f"{NAME}.SemanticModel"
SCHEMAS = "https://developer.microsoft.com/json-schemas/fabric"
DEFINITION = "item/report/definition"
SOURCE_NOTE = "Source: Ministry of Road Transport & Highways, VAHAN Public Dashboard."


def write_json(path, document):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(document, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def schema(path, **document):
    return {"$schema": f"{SCHEMAS}/{path}/schema.json", **document}


def make_table(name, fields, rows, measures):
    # Each M record and Power BI model column uses the same declared type.
    types = {"string": "type text", "int64": "Int64.Type", "double": "type number"}
    cols = []
    for field, kind in fields:
        cols.append({
            "name": field, "dataType": kind, "sourceColumn": field,
            "summarizeBy": "none", "isHidden": field not in {"State", "Calendar Year"},
        })
    names = ", ".join(json.dumps(field) for field, _ in fields)
    conversions = ", ".join(
        "{" + json.dumps(field) + ", " + types[kind] + "}" for field, kind in fields
    )
    literals = [
        "        {" + ", ".join(json.dumps(value, allow_nan=False) for value in row) + "}"
        for row in rows
    ]
    m = [
        "let",
        "    Snapshot = #table({" + names + "}, {",
        ",\n".join(literals),
        "    }),",
        "    Typed = Table.TransformColumnTypes(Snapshot, {" + conversions + "}, \"en-US\")",
        "in",
        "    Typed",
    ]
    return {
        "name": name,
        "columns": cols,
        "partitions": [{"name": name, "mode": "import", "source": {"type": "m", "expression": m}}],
        "measures": [
            {"name": measure, "expression": expression, "formatString": fmt}
            for measure, expression, fmt in measures
        ],
    }


def build_model(data, shortlist):
    counts = make_table(
        "Registrations",
        [("State", "string"), ("Calendar Year", "string"), ("Electric Count", "int64"),
         ("All Count", "int64")],
        [(r.state, str(r.year), r.electric_registrations, r.all_registrations)
         for r in data.itertuples(index=False)],
        [
            ("Electric Registrations", "SUM('Registrations'[Electric Count])", "#,0"),
            ("All Two-wheeler Registrations", "SUM('Registrations'[All Count])", "#,0"),
            ("Electric Share", "DIVIDE([Electric Registrations], [All Two-wheeler Registrations])", "0.0%"),
        ],
    )
    scores = make_table(
        "Market Screening",
        [("State", "string"), ("Electric Count", "int64"), ("Share", "double"),
         ("Growth", "double"), ("Score", "double"), ("Balanced", "int64"),
         ("Volume First", "int64"), ("Adoption First", "int64")],
        [(r.state, r.electric_registrations, r.electric_share, r.electric_yoy, r.balanced_score,
          r.balanced_rank, r.volume_first_rank, r.adoption_first_rank)
         for r in shortlist.itertuples(index=False)],
        [
            ("2025 Electric Registrations", "SUM('Market Screening'[Electric Count])", "#,0"),
            ("2025 Electric Share", "SELECTEDVALUE('Market Screening'[Share])", "0.0%"),
            ("Electric Volume YoY", "SELECTEDVALUE('Market Screening'[Growth])", "0.0%;-0.0%;0.0%"),
            ("Balanced Score", "SELECTEDVALUE('Market Screening'[Score])", "0.0"),
            ("Balanced Rank", "SELECTEDVALUE('Market Screening'[Balanced])", "0"),
            ("Volume-first Rank", "SELECTEDVALUE('Market Screening'[Volume First])", "0"),
            ("Adoption-first Rank", "SELECTEDVALUE('Market Screening'[Adoption First])", "0"),
        ],
    )
    write_json(MODEL / "definition.pbism", schema("item/semanticModel/definitionProperties/1.0.0", version="1.0"))
    write_json(MODEL / "model.bim", {
        "name": NAME, "compatibilityLevel": 1600,
        "model": {
            "culture": "en-US", "sourceQueryCulture": "en-US",
            "defaultPowerBIDataSourceVersion": "powerBI_V3",
            "annotations": [{"name": "__PBI_TimeIntelligenceEnabled", "value": "0"}],
            "tables": [counts, scores],
        },
    })


def literal(value):
    return {"expr": {"Literal": {"Value": value}}}


def color(hex_value):
    return {"solid": {"color": literal(f"'{hex_value}'")}}


def prop(**properties):
    return [{"properties": properties}]


def field(table, name, kind="Column", active=False):
    binding = {kind: {"Expression": {"SourceRef": {"Entity": table}}, "Property": name}}
    result = {"field": binding, "queryRef": f"{table}.{name}", "nativeQueryRef": name}
    if active:
        result["active"] = True
    return result


def order(projection, direction):
    return {"sort": [{"field": projection["field"], "direction": direction}]}


def visual(page, name, bounds, kind, *, roles=None, title=None, objects=None, sort=None):
    x, y, width, height, z = bounds
    element = {"visualType": kind, "drillFilterOtherVisuals": True}
    formatting = {
        "background": prop(show=literal("true"), color=color("#FFFFFF"), transparency=literal("0D")),
    }
    if objects:
        element["objects"] = objects
    if roles:
        element["query"] = {"queryState": {
            role: {"projections": projections} for role, projections in roles.items()
        }}
        if sort:
            element["query"]["sortDefinition"] = sort
    if title:
        formatting["title"] = prop(
            show=literal("true"), text=literal("'" + title.replace("'", "''") + "'"),
            fontColor=color("#10213D"), fontSize=literal("13D"), bold=literal("true"),
        )
    else:
        formatting["title"] = prop(show=literal("false"))
    if kind == "textbox":
        formatting["background"] = prop(show=literal("false"))
    element["visualContainerObjects"] = formatting
    write_json(page / "visuals" / name / "visual.json", schema(
        f"{DEFINITION}/visualContainer/2.4.0", name=name,
        position={"x": x, "y": y, "width": width, "height": height, "z": z, "tabOrder": z},
        visual=element,
    ))


def textbox(page, name, bounds, lines):
    paragraphs = [
        {"textRuns": [{"value": text, "textStyle": {
            "fontFamily": "Segoe UI", "fontSize": size, "color": ink, "fontWeight": "bold" if bold else "normal",
        }}]}
        for text, size, ink, bold in lines
    ]
    visual(page, name, bounds, "textbox", objects={"general": prop(paragraphs=paragraphs)})


def report_page(identifier, name):
    folder = REPORT / "definition" / "pages" / identifier
    write_json(folder / "page.json", schema(
        f"{DEFINITION}/page/2.0.0",
        name=identifier, displayName=name, displayOption="FitToPage", width=1280, height=780,
        objects={"background": prop(color=color("#F4F7FC"), transparency=literal("0D"))},
    ))
    return folder


def build_report(shortlist):
    write_json(PROJECT / f"{NAME}.pbip", schema(
        "pbip/pbipProperties/1.0.0", version="1.0",
        artifacts=[{"report": {"path": REPORT.name}}],
    ))
    write_json(REPORT / "definition.pbir", schema(
        "item/report/definitionProperties/2.0.0", version="4.0",
        datasetReference={"byPath": {"path": f"../{MODEL.name}"}},
    ))
    write_json(REPORT / "definition" / "version.json", schema(
        f"{DEFINITION}/versionMetadata/1.0.0", version="2.0.0",
    ))
    theme = "EV Market Screen.json"
    write_json(REPORT / "StaticResources" / "RegisteredResources" / theme, {
        "name": "EV Market Screen", "background": "#FFFFFF", "foreground": "#10213D",
        "tableAccent": "#067962",
        "dataColors": [COLORS[state] for state in sorted(COLORS)],
        "textClasses": {
            "callout": {"fontFace": "Segoe UI", "color": "#10213D"},
            "title": {"fontFace": "Segoe UI", "color": "#10213D"},
            "label": {"fontFace": "Segoe UI", "color": "#43546C"},
        },
    })
    write_json(REPORT / "definition" / "report.json", schema(
        f"{DEFINITION}/report/3.0.0",
        themeCollection={
            "baseTheme": {"name": "CY24SU10", "reportVersionAtImport": {
                "visual": "1.8.95", "report": "2.0.95", "page": "1.3.95",
            }, "type": "SharedResources"},
            "customTheme": {"name": theme, "reportVersionAtImport": {
                "visual": "2.1.0", "report": "2.1.0", "page": "2.0.0",
            }, "type": "RegisteredResources"},
        },
        resourcePackages=[
            {"name": "SharedResources", "type": "SharedResources",
             "items": [{"name": "CY24SU10", "path": "BaseThemes/CY24SU10.json", "type": "BaseTheme"}]},
            {"name": "RegisteredResources", "type": "RegisteredResources",
             "items": [{"name": theme, "path": theme, "type": "CustomTheme"}]},
        ],
    ))
    write_json(REPORT / "definition" / "pages" / "pages.json", schema(
        f"{DEFINITION}/pagesMetadata/1.0.0", pageOrder=["AdoptionTrends", "MarketShortlist"],
        activePageName="MarketShortlist",
    ))
    trends = report_page("AdoptionTrends", "Adoption trends")
    heading = ("Electric two-wheeler adoption", "26pt", "#10213D", True)
    overview = (f"Four Indian states  /  Calendar years {min(YEARS)}–{max(YEARS)}", "13pt", "#43546C", False)
    textbox(trends, "Heading", (29, 27, 925, 105, 0), [heading, overview])
    state = field("Registrations", "State", active=True)
    year = field("Registrations", "Calendar Year", active=True)
    volume = field("Registrations", "Electric Registrations", "Measure")
    share = field("Registrations", "Electric Share", "Measure")
    total = field("Registrations", "All Two-wheeler Registrations", "Measure")
    visual(trends, "StateSelector", (982, 34, 266, 83, 1000), "slicer",
           roles={"Values": [state]}, title="State", objects={"data": prop(mode=literal("'Dropdown'"))})
    visual(trends, "ShareTrend", (32, 141, 599, 330, 2000), "lineChart",
           roles={"Category": [year], "Y": [share], "Series": [state]},
           title="Electric share of two-wheeler registrations", sort=order(year, "Ascending"))
    visual(trends, "VolumeTrend", (649, 141, 599, 330, 3000), "lineChart",
           roles={"Category": [year], "Y": [volume], "Series": [state]},
           title="Battery-electric registrations", sort=order(year, "Ascending"))
    visual(trends, "RegistrationData", (32, 491, 1216, 229, 4000), "tableEx",
           roles={"Values": [field("Registrations", "State"), field("Registrations", "Calendar Year"),
                             volume, total, share]}, title="State and year detail",
           objects={"total": prop(totals=literal("false"))}, sort=order(year, "Descending"))
    textbox(trends, "Source", (31, 733, 1216, 28, 5000),
            [(SOURCE_NOTE, "10pt", "#43546C", False)])

    markets = report_page("MarketShortlist", "Market shortlist")
    top_two = shortlist.head(2)["state"].tolist()
    volume_leader = shortlist.sort_values(["volume_first_rank", "state"]).iloc[0]["state"]
    textbox(markets, "Heading", (29, 26, 1219, 104, 0), [
        ("Which markets should a retailer assess first?", "26pt", "#10213D", True),
        (f"{max(YEARS)} screen  /  Shortlist {top_two[0]} and {top_two[1]} for pilot diligence",
         "13pt", "#43546C", False),
    ])
    m_state = field("Market Screening", "State", active=True)
    mscore = field("Market Screening", "Balanced Score", "Measure")
    mfields = [
        field("Market Screening", name, "Measure") for name in (
            "2025 Electric Registrations", "2025 Electric Share", "Electric Volume YoY",
            "Balanced Rank", "Volume-first Rank", "Adoption-first Rank",
        )
    ]
    visual(markets, "Scores", (32, 135, 595, 300, 1000), "clusteredBarChart",
           roles={"Category": [m_state], "Y": [mscore]}, title="Balanced market score out of 100",
           sort=order(mscore, "Descending"))
    vol_w, share_w, growth_w = WEIGHTS["balanced"]
    textbox(markets, "Interpretation", (655, 143, 573, 283, 2000), [
        ("How to read the shortlist", "16pt", "#10213D", True),
        (f"{top_two[0]} leads the balanced screen. {volume_leader} leads when electric volume gets the most weight.",
         "13pt", "#10213D", False),
        ("", "8pt", "#10213D", False),
        (f"Balanced weights  {vol_w:.0%} volume  /  {share_w:.0%} share  /  {growth_w:.0%} growth",
         "12pt", "#067962", True),
        ("Each metric is scaled within the four-state sample. Assess service coverage, competition, and unit economics before selecting a pilot.",
         "12pt", "#43546C", False),
    ])
    visual(markets, "ScenarioRanks", (32, 455, 1216, 263, 3000), "tableEx",
           roles={"Values": [field("Market Screening", "State"), *mfields]}, title="Metrics and sensitivity to scoring weights",
           objects={"total": prop(totals=literal("false"))}, sort=order(mfields[3], "Ascending"))
    textbox(markets, "Source", (31, 733, 1216, 28, 4000),
            [(SOURCE_NOTE, "10pt", "#43546C", False)])


def main():
    data = load_registrations(DATA / "vahan_source.json")
    shortlist = score_markets(data)
    build_model(data, shortlist)
    build_report(shortlist)
    print(PROJECT / f"{NAME}.pbip")


if __name__ == "__main__":
    main()
