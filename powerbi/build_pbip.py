"""Generate the Power BI Project (PBIP) for the South African Economy Tracker report.

Report-as-code: this script writes the semantic model (TMDL) and the report
(PBIR JSON) so the whole Power BI report lives in Git as readable text.

"""
from __future__ import annotations

import json
import shutil
import uuid
from pathlib import Path

NAME = "SAEconomyTracker"
ROOT = Path(__file__).resolve().parent
REPORT = ROOT / f"{NAME}.Report"
MODEL = ROOT / f"{NAME}.SemanticModel"
RAW = "https://raw.githubusercontent.com/Khoro2001/sa-economy-tracker/main/data/processed/"
S = "https://developer.microsoft.com/json-schemas/fabric"
NS = uuid.UUID("0b7d1e44-2c9a-4f6e-8a31-5e2d7c9fbeef")


def gid(*parts: str) -> str:
    """Stable GUID so regenerating the project produces no noise in Git diffs."""
    return str(uuid.uuid5(NS, "/".join(parts)))


def write(path: Path, content) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not isinstance(content, str):
        content = json.dumps(content, indent=2, ensure_ascii=False)
    path.write_text(content + "\n", encoding="utf-8", newline="\n")


# ---------------------------------------------------------------------------
# Semantic model (TMDL)
# ---------------------------------------------------------------------------
TABLES = {
    "dim_date": [("date", "dateTime"), ("year", "int64"), ("quarter", "string"), ("month_number", "int64"),
                 ("month_name", "string"), ("year_month", "string"), ("month_label", "string")],
    "dim_indicator": [("indicator_key", "string"), ("indicator", "string"), ("category", "string"), ("unit", "string"),
                      ("sarb_code", "string"), ("published_frequency", "string"), ("monthly_aggregation", "string"),
                      ("sort_order", "int64")],
    "fact_monthly": [("date", "dateTime"), ("indicator_key", "string"), ("value", "double")],
    "fact_gdp_quarterly": [("date", "dateTime"), ("quarter_label", "string"), ("sector", "string"), ("is_total", "boolean"),
                           ("real_gdp_rm", "double"), ("growth_yoy_pct", "double"), ("growth_qoq_saar_pct", "double"),
                           ("share_of_gdp_pct", "double")],
    "latest_snapshot": [("indicator_key", "string"), ("indicator", "string"), ("category", "string"), ("unit", "string"),
                        ("latest_date", "dateTime"), ("latest_value", "double"), ("previous_value", "double"),
                        ("change", "double"), ("change_12m", "double"), ("direction", "string"),
                        ("assessment", "string"), ("summary", "string")],
}
M_TYPES = {"string": "type text", "int64": "Int64.Type", "double": "type number", "dateTime": "type date",
           "boolean": "type logical"}
FORMATS = {"value": "0.00", "real_gdp_rm": "#,0", "growth_yoy_pct": "0.0", "growth_qoq_saar_pct": "0.0",
           "share_of_gdp_pct": "0.0", "latest_value": "0.00", "previous_value": "0.00", "change": "0.00",
           "change_12m": "0.00", "date": "mmm yyyy", "latest_date": "mmm yyyy", "year": "0"}
SORT_BY = {("dim_date", "month_label"): "date", ("fact_gdp_quarterly", "quarter_label"): "date",
           ("dim_indicator", "indicator"): "sort_order"}

IND = {"CPI Inflation": "cpi_inflation", "PPI Inflation": "ppi_inflation", "Repo Rate": "policy_rate",
       "Prime Rate": "prime_rate", "Real Repo Rate": "real_policy_rate", "USD ZAR": "usd_zar", "EUR ZAR": "eur_zar",
       "GBP ZAR": "gbp_zar", "PMI": "pmi", "Retail Sales": "retail_sales", "Manufacturing": "manufacturing",
       "Leading Indicator": "leading_indicator"}
LATEST_GDP_DATE = ("CALCULATE ( MAX ( fact_gdp_quarterly[date] ), fact_gdp_quarterly[is_total] = TRUE (), "
                   "NOT ISBLANK ( fact_gdp_quarterly[growth_yoy_pct] ), REMOVEFILTERS ( dim_date ) )")
MEASURES = {
    "fact_monthly": [("Value", "AVERAGE ( fact_monthly[value] )", "0.00")]
    + [(m, f'CALCULATE ( [Value], dim_indicator[indicator_key] = "{k}" )', "0.00") for m, k in IND.items()]
    + [("PMI Neutral Line", "IF ( NOT ISBLANK ( [PMI] ), 50 )", "0")],
    "latest_snapshot": [
        (f"Latest {m}", f'CALCULATE ( MAX ( latest_snapshot[latest_value] ), latest_snapshot[indicator_key] = "{k}" )', "0.00")
        for m, k in IND.items() if k in ("cpi_inflation", "policy_rate", "real_policy_rate", "usd_zar", "pmi")
    ] + [
        ("Assessment Colour", 'SWITCH ( SELECTEDVALUE ( latest_snapshot[assessment] ), "Positive", "#E3F4EA", '
                              '"Negative", "#FBE4E4", "#F0F2F5" )', None),
    ],
    "fact_gdp_quarterly": [
        ("GDP Growth YoY", "CALCULATE ( AVERAGE ( fact_gdp_quarterly[growth_yoy_pct] ), fact_gdp_quarterly[is_total] = TRUE () )", "0.0"),
        ("Latest GDP Growth", f"VAR d = {LATEST_GDP_DATE} RETURN CALCULATE ( MAX ( fact_gdp_quarterly[growth_yoy_pct] ), "
                              "fact_gdp_quarterly[is_total] = TRUE (), fact_gdp_quarterly[date] = d, REMOVEFILTERS ( dim_date ) )", "0.0"),
        ("Sector Growth Latest Quarter", f"VAR d = {LATEST_GDP_DATE} RETURN CALCULATE ( AVERAGE ( fact_gdp_quarterly[growth_yoy_pct] ), "
                                         "fact_gdp_quarterly[is_total] = FALSE (), fact_gdp_quarterly[date] = d, REMOVEFILTERS ( dim_date ) )", "0.0"),
        ("GDP Bar Colour", 'IF ( [GDP Growth YoY] < 0, "#D64545", "#2A7F8E" )', None),
        ("Sector Bar Colour", 'IF ( [Sector Growth Latest Quarter] < 0, "#D64545", "#2E9E5B" )', None),
    ],
}
RELATIONSHIPS = [("fact_monthly", "date", "dim_date", "date"),
                 ("fact_monthly", "indicator_key", "dim_indicator", "indicator_key"),
                 ("fact_gdp_quarterly", "date", "dim_date", "date")]


def q(name: str) -> str:
    return f"'{name}'" if any(c in name for c in " %()-") else name


def table_tmdl(table: str, cols: list[tuple[str, str]]) -> str:
    t = "\t"
    out = [f"table {table}", f"{t}lineageTag: {gid(table)}", ""]
    for mname, expr, fmt in MEASURES.get(table, []):
        out.append(f"{t}measure {q(mname)} = {expr}")
        if fmt:
            out.append(f"{t*2}formatString: {fmt}")
        out.append(f"{t*2}lineageTag: {gid(table, 'm', mname)}")
        out.append("")
    for col, dtype in cols:
        out.append(f"{t}column {col}")
        out.append(f"{t*2}dataType: {dtype}")
        if col in FORMATS:
            out.append(f"{t*2}formatString: {FORMATS[col]}")
        out.append(f"{t*2}lineageTag: {gid(table, col)}")
        out.append(f"{t*2}summarizeBy: none")
        out.append(f"{t*2}sourceColumn: {col}")
        if (table, col) in SORT_BY:
            out.append(f"{t*2}sortByColumn: {SORT_BY[(table, col)]}")
        out.append("")
        out.append(f"{t*2}annotation SummarizationSetBy = User")
        out.append("")
    names = ", ".join(f'"{c}"' for c, _ in cols)
    types = ", ".join(f'{{"{c}", {M_TYPES[d]}}}' for c, d in cols)
    m = [
        "let",
        f'    Source = Csv.Document(Web.Contents("{RAW}{table}.csv"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),',
        "    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),",
        f"    Selected = Table.SelectColumns(Promoted, {{{names}}}, MissingField.UseNull),",
        "    Blanks = Table.ReplaceValue(Selected, \"\", null, Replacer.ReplaceValue, Table.ColumnNames(Selected)),",
        f'    Typed = Table.TransformColumnTypes(Blanks, {{{types}}}, "en-US")',
        "in",
        "    Typed",
    ]
    out.append(f"{t}partition {table} = m")
    out.append(f"{t*2}mode: import")
    out.append(f"{t*2}source =")
    out.extend(f"{t*4}{line}" for line in m)
    out.append("")
    return "\n".join(out)


def build_model() -> None:
    write(MODEL / "definition.pbism", {
        "$schema": f"{S}/item/semanticModel/definitionProperties/1.0.0/schema.json",
        "version": "4.0", "settings": {}})
    write(MODEL / ".platform", {
        "$schema": f"{S}/gitIntegration/platformProperties/2.0.0/schema.json",
        "metadata": {"type": "SemanticModel", "displayName": NAME},
        "config": {"version": "2.0", "logicalId": gid("model")}})
    d = MODEL / "definition"
    write(d / "database.tmdl", "database\n\tcompatibilityLevel: 1567\n")
    refs = "\n".join(f"ref table {t}" for t in TABLES)
    write(d / "model.tmdl",
          "model Model\n\tculture: en-US\n\tdefaultPowerBIDataSourceVersion: powerBI_V3\n"
          "\tsourceQueryCulture: en-US\n\tdataAccessOptions\n\t\tlegacyRedirects\n\t\treturnErrorValuesAsNull\n\n"
          "annotation PBI_QueryOrder = " + json.dumps(list(TABLES)) + "\n\n"
          f"{refs}\n")
    for table, cols in TABLES.items():
        write(d / "tables" / f"{table}.tmdl", table_tmdl(table, cols))
    rels = [f"relationship {gid('rel', f, fc)}\n\tfromColumn: {f}.{fc}\n\ttoColumn: {t}.{tc}\n"
            for f, fc, t, tc in RELATIONSHIPS]
    write(d / "relationships.tmdl", "\n".join(rels))


# ---------------------------------------------------------------------------
# Report (PBIR)
# ---------------------------------------------------------------------------
def lit(v) -> dict:
    if isinstance(v, bool):
        s = "true" if v else "false"
    elif isinstance(v, (int, float)):
        s = f"{v}D"
    else:
        s = "'" + str(v).replace("'", "''") + "'"
    return {"expr": {"Literal": {"Value": s}}}


def col(table: str, column: str) -> dict:
    return {"field": {"Column": {"Expression": {"SourceRef": {"Entity": table}}, "Property": column}},
            "queryRef": f"{table}.{column}", "nativeQueryRef": column}


def measure(table: str, name: str) -> dict:
    return {"field": {"Measure": {"Expression": {"SourceRef": {"Entity": table}}, "Property": name}},
            "queryRef": f"{table}.{name}", "nativeQueryRef": name}


def title(text: str) -> dict:
    return {"title": [{"properties": {"show": lit(True), "text": lit(text)}}]}


def visual(name, vtype, x, y, w, h, roles: dict, heading=None, objects=None, z=0):
    v = {"visualType": vtype,
         "query": {"queryState": {role: {"projections": projs} for role, projs in roles.items()}},
         "drillFilterOtherVisuals": True}
    if objects:
        v["objects"] = objects
    if heading:
        v["visualContainerObjects"] = title(heading)
    return name, {
        "$schema": f"{S}/item/report/definition/visualContainer/1.0.0/schema.json",
        "name": name,
        "position": {"x": x, "y": y, "z": z, "width": w, "height": h, "tabOrder": z},
        "visual": v,
    }


def slicer(name, x, y, w, h, table, column, heading):
    return visual(name, "slicer", x, y, w, h, {"Values": [col(table, column)]}, heading,
                  objects={"data": [{"properties": {"mode": lit("Dropdown")}}]})


def card(name, x, y, w, h, table, m, heading):
    return visual(name, "card", x, y, w, h, {"Values": [measure(table, m)]}, heading)


def colour_rule(table, colour_measure, prop="fill", obj="dataPoint", metadata=None):
    sel = {"data": [{"dataViewWildcard": {"matchingOption": 1}}]}
    if metadata:
        sel["metadata"] = metadata
    return {obj: [{"properties": {prop: {"solid": {"color": {"expr": {"Measure": {
        "Expression": {"SourceRef": {"Entity": table}}, "Property": colour_measure}}}}}}, "selector": sel}]}


FM, D, GDP, SNAP = "fact_monthly", "dim_date", "fact_gdp_quarterly", "latest_snapshot"
MONTH = col(D, "month_label")


def trend(name, x, y, w, h, measures, heading):
    return visual(name, "lineChart", x, y, w, h, {"Category": [MONTH], "Y": [measure(FM, m) for m in measures]}, heading)


def year_slicer(name):
    return slicer(name, 20, 16, 260, 64, D, "year", "Year")


PAGES = {
    "overview": ("Overview", [
        year_slicer("slicerYear"),
        card("cardCpi", 296, 16, 155, 64, SNAP, "Latest CPI Inflation", "CPI inflation %"),
        card("cardRepo", 459, 16, 155, 64, SNAP, "Latest Repo Rate", "Repo rate %"),
        card("cardReal", 622, 16, 155, 64, SNAP, "Latest Real Repo Rate", "Real repo rate %"),
        card("cardUsd", 785, 16, 155, 64, SNAP, "Latest USD ZAR", "Rand per US$"),
        card("cardPmi", 948, 16, 150, 64, SNAP, "Latest PMI", "Absa PMI"),
        card("cardGdp", 1106, 16, 154, 64, GDP, "Latest GDP Growth", "GDP growth y/y %"),
        trend("lineInflation", 20, 96, 1240, 300, ["CPI Inflation", "PPI Inflation", "Repo Rate"],
              "Inflation (% y/y) vs the SARB repo rate (%)"),
        trend("lineRealRate", 20, 412, 610, 288, ["Real Repo Rate"], "Real repo rate: repo minus CPI inflation (%)"),
        trend("lineUsdOverview", 650, 412, 610, 288, ["USD ZAR"], "Rand per US dollar (monthly average)"),
    ]),
    "rand": ("The rand", [
        year_slicer("slicerYearRand"),
        trend("lineFx", 20, 96, 1240, 604, ["USD ZAR", "EUR ZAR", "GBP ZAR"],
              "Rand per US dollar, euro and pound (monthly average; higher = weaker rand)"),
    ]),
    "growth": ("Growth", [
        year_slicer("slicerYearGrowth"),
        visual("barGdp", "clusteredColumnChart", 20, 96, 1240, 300,
               {"Category": [col(GDP, "quarter_label")], "Y": [measure(GDP, "GDP Growth YoY")]},
               "Real GDP growth, % year on year", objects=colour_rule(GDP, "GDP Bar Colour")),
        visual("barSector", "clusteredBarChart", 20, 412, 1240, 288,
               {"Category": [col(GDP, "sector")], "Y": [measure(GDP, "Sector Growth Latest Quarter")]},
               "Growth by sector in the latest quarter, % year on year",
               objects=colour_rule(GDP, "Sector Bar Colour")),
    ]),
    "cycle": ("Business cycle", [
        year_slicer("slicerYearCycle"),
        trend("linePmi", 20, 96, 1240, 300, ["PMI", "PMI Neutral Line"],
              "Absa PMI (above 50 = manufacturing expanding)"),
        trend("lineActivity", 20, 412, 1240, 288, ["Retail Sales", "Manufacturing", "Leading Indicator"],
              "Retail sales, manufacturing production and the SARB leading indicator (index)"),
    ]),
    "changes": ("What changed", [
        visual("tableChanges", "tableEx", 20, 20, 1240, 680, {"Values": [
            col(SNAP, "indicator"), col(SNAP, "latest_date"), col(SNAP, "latest_value"), col(SNAP, "previous_value"),
            col(SNAP, "change"), col(SNAP, "change_12m"), col(SNAP, "direction"), col(SNAP, "summary")]},
            "What changed this month (green = good news, red = bad news)",
            objects=colour_rule(SNAP, "Assessment Colour", prop="backColor", obj="values",
                                metadata=f"{SNAP}.summary")),
    ]),
}


def build_report() -> None:
    write(REPORT / "definition.pbir", {
        "$schema": f"{S}/item/report/definitionProperties/2.0.0/schema.json",
        "version": "4.0", "datasetReference": {"byPath": {"path": f"../{NAME}.SemanticModel"}}})
    write(REPORT / ".platform", {
        "$schema": f"{S}/gitIntegration/platformProperties/2.0.0/schema.json",
        "metadata": {"type": "Report", "displayName": NAME},
        "config": {"version": "2.0", "logicalId": gid("report")}})
    d = REPORT / "definition"
    write(d / "version.json", {"$schema": f"{S}/item/report/definition/versionMetadata/1.0.0/schema.json",
                               "version": "2.0.0"})
    theme = json.loads((ROOT / "theme.json").read_text())
    write(REPORT / "StaticResources" / "RegisteredResources" / "SAEconomyTracker.json", theme)
    write(REPORT / "StaticResources" / "SharedResources" / "BaseThemes" / "CY24SU10.json",
          {"name": "CY24SU10", "dataColors": theme["dataColors"], "foreground": "#252423",
           "background": "#FFFFFF", "tableAccent": theme["tableAccent"]})
    write(d / "report.json", {
        "$schema": f"{S}/item/report/definition/report/1.0.0/schema.json",
        "themeCollection": {
            "baseTheme": {"name": "CY24SU10", "reportVersionAtImport": "5.61", "type": "SharedResources"},
            "customTheme": {"name": "SAEconomyTracker.json", "reportVersionAtImport": "5.61",
                            "type": "RegisteredResources"}},
        "layoutOptimization": "None",
        "resourcePackages": [
            {"name": "SharedResources", "type": "SharedResources",
             "items": [{"name": "CY24SU10", "path": "BaseThemes/CY24SU10.json", "type": "BaseTheme"}]},
            {"name": "RegisteredResources", "type": "RegisteredResources",
             "items": [{"name": "SAEconomyTracker.json", "path": "SAEconomyTracker.json", "type": "CustomTheme"}]}],
        "settings": {"useStylableVisualContainerHeader": True, "exportDataMode": "AllowSummarized",
                     "defaultDrillFilterOtherVisuals": True, "allowChangeFilterTypes": True,
                     "useEnhancedTooltips": True, "useDefaultAggregateDisplayName": True},
    })
    write(d / "pages" / "pages.json", {"$schema": f"{S}/item/report/definition/pagesMetadata/1.0.0/schema.json",
                                       "pageOrder": list(PAGES), "activePageName": "overview"})
    for page, (display, visuals) in PAGES.items():
        write(d / "pages" / page / "page.json", {
            "$schema": f"{S}/item/report/definition/page/1.0.0/schema.json",
            "name": page, "displayName": display, "displayOption": "FitToPage", "height": 720, "width": 1280})
        for i, (vname, body) in enumerate(visuals):
            body["position"]["z"] = i * 1000
            body["position"]["tabOrder"] = i * 1000
            write(d / "pages" / page / "visuals" / vname / "visual.json", body)


def main() -> None:
    for folder in (REPORT, MODEL):
        if folder.exists():
            shutil.rmtree(folder)
    build_model()
    build_report()
    write(ROOT / f"{NAME}.pbip", {
        "$schema": f"{S}/pbip/pbipProperties/1.0.0/schema.json",
        "version": "1.0",
        "artifacts": [{"report": {"path": f"{NAME}.Report"}}],
        "settings": {"enableAutoRecovery": True}})
    write(ROOT / ".gitignore", "**/.pbi/localSettings.json\n**/.pbi/cache.abf\n")
    print("Power BI project written to", ROOT / f"{NAME}.pbip")


if __name__ == "__main__":
    main()
