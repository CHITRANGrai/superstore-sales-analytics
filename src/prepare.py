"""Clean the Tableau Sample Superstore file and write the portfolio artifacts.

Numbers printed by this module come from the CSV. Nothing here is typed in by hand.
"""

import json
import uuid
from pathlib import Path

import pandas as pd
from openpyxl import Workbook
from openpyxl.chart import BarChart, Reference
from openpyxl.chart.label import DataLabelList
from openpyxl.formatting.rule import ColorScaleRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.worksheet.table import Table, TableStyleInfo
from sklearn.compose import ColumnTransformer
from sklearn.linear_model import LinearRegression
from sklearn.metrics import r2_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "superstore.csv"
CLEAN = ROOT / "data" / "clean" / "superstore_clean.csv"
INSIGHTS = ROOT / "docs" / "insights.json"
DASH_DATA = ROOT / "dashboard" / "data" / "lines.json"
EXCEL = ROOT / "excel" / "superstore-sales-analytics.xlsx"
PBI = ROOT / "powerbi"

NAVY = "1B3A4B"
TEAL = "1A5F7A"
INK = "1C2830"
PALE = "F4F7F8"
RED = "B42318"
GREEN = "1F7A4D"


def load_clean():
    df = pd.read_csv(RAW)
    df["Order Date"] = pd.to_datetime(df["Order Date"], dayfirst=True, format="mixed")
    df["Ship Date"] = pd.to_datetime(df["Ship Date"], dayfirst=True, format="mixed")
    before = len(df)
    df = df.drop_duplicates(subset=["Row ID"])
    df = df.dropna(subset=["Order ID", "Order Date", "Sales", "Profit", "Quantity"])
    df = df[df["Sales"] >= 0]
    df["Discount"] = df["Discount"].clip(0, 1)
    df["Year"] = df["Order Date"].dt.year
    df["Month"] = df["Order Date"].dt.to_period("M").astype(str)
    late_ship = int((df["Ship Date"] < df["Order Date"]).sum())
    meta = {
        "rows_in_file": before,
        "rows_kept": int(len(df)),
        "rows_dropped": int(before - len(df)),
        "ship_before_order": late_ship,
    }
    return df, meta


def discount_band(value):
    if value <= 0:
        return "0%"
    if value <= 0.2:
        return "0-20%"
    if value <= 0.4:
        return "20-40%"
    return "Above 40%"


def fit_model(df):
    work = df[["Profit", "Discount", "Quantity", "Category", "Region"]].copy()
    y = work["Profit"]
    X = work[["Discount", "Quantity", "Category", "Region"]]
    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.25, random_state=42)
    pre = ColumnTransformer(
        [
            ("num", "passthrough", ["Discount", "Quantity"]),
            ("cat", OneHotEncoder(handle_unknown="ignore"), ["Category", "Region"]),
        ]
    )
    model = Pipeline([("pre", pre), ("lr", LinearRegression())])
    model.fit(X_train, y_train)
    pred = model.predict(X_test)
    names = list(model.named_steps["pre"].get_feature_names_out())
    coefs = model.named_steps["lr"].coef_
    discount_coef = float(coefs[names.index("num__Discount")])
    return {
        "target": "Profit on a line item",
        "features": ["Discount", "Quantity", "Category", "Region"],
        "split": "75/25 random holdout, random_state 42",
        "holdout_r2": round(float(r2_score(y_test, pred)), 3),
        "discount_coefficient": round(discount_coef, 2),
        "note": "A line-level fit. It is an association in this file, not a pricing rule.",
    }


def build_insights(df, meta):
    sales = float(df["Sales"].sum())
    profit = float(df["Profit"].sum())
    orders = int(df["Order ID"].nunique())
    by_year = df.groupby("Year").agg(sales=("Sales", "sum"), profit=("Profit", "sum"), orders=("Order ID", "nunique"))
    y2017 = by_year.loc[2017]
    y2016 = by_year.loc[2016]
    region = (
        df.groupby("Region")
        .agg(sales=("Sales", "sum"), profit=("Profit", "sum"))
        .reset_index()
    )
    region["margin"] = region["profit"] / region["sales"]
    category = (
        df.groupby("Category")
        .agg(sales=("Sales", "sum"), profit=("Profit", "sum"))
        .reset_index()
    )
    category["margin"] = category["profit"] / category["sales"]
    sub = (
        df.groupby("Sub-Category")
        .agg(sales=("Sales", "sum"), profit=("Profit", "sum"), discount=("Discount", "mean"))
        .reset_index()
        .sort_values("profit")
    )
    df = df.copy()
    df["Band"] = df["Discount"].map(discount_band)
    bands = (
        df.groupby("Band")
        .agg(sales=("Sales", "sum"), profit=("Profit", "sum"), lines=("Row ID", "count"))
        .reset_index()
    )
    bands["margin"] = bands["profit"] / bands["sales"]
    band_order = ["0%", "0-20%", "20-40%", "Above 40%"]
    bands["Band"] = pd.Categorical(bands["Band"], band_order, ordered=True)
    bands = bands.sort_values("Band")

    def pack_year(row):
        return {
            "sales": round(float(row.sales), 2),
            "profit": round(float(row.profit), 2),
            "orders": int(row.orders),
        }

    insights = {
        "source": "Tableau Sample - Superstore, public demonstration file",
        "source_url": "https://gist.githubusercontent.com/SharmaAshwini/8bd642f6c46792a9c40c8ccad60391e9/raw/Sample_Superstore.csv",
        "license_note": "Tableau publishes this file as sample data for learning. This copy was downloaded from a public gist mirror of that sample. It is not store data from a real company.",
        "rows": meta,
        "date_min": df["Order Date"].min().strftime("%Y-%m-%d"),
        "date_max": df["Order Date"].max().strftime("%Y-%m-%d"),
        "sales": round(sales, 2),
        "profit": round(profit, 2),
        "margin": round(profit / sales, 4),
        "orders": orders,
        "quantity": int(df["Quantity"].sum()),
        "avg_order_value": round(sales / orders, 2),
        "years": {str(year): pack_year(by_year.loc[year]) for year in by_year.index},
        "sales_yoy_2017": round(float(y2017.sales / y2016.sales - 1), 4),
        "profit_yoy_2017": round(float(y2017.profit / y2016.profit - 1), 4),
        "regions": region.round(4).to_dict(orient="records"),
        "categories": category.round(4).to_dict(orient="records"),
        "worst_subcategories": sub.head(3).round(2).to_dict(orient="records"),
        "best_subcategory": sub.tail(1).round(2).to_dict(orient="records")[0],
        "discount_bands": bands.round(4).assign(Band=lambda frame: frame["Band"].astype(str)).to_dict(orient="records"),
        "model": fit_model(df),
    }
    return insights


def write_clean(df):
    out = df.copy()
    out["Order Date"] = out["Order Date"].dt.strftime("%Y-%m-%d")
    out["Ship Date"] = out["Ship Date"].dt.strftime("%Y-%m-%d")
    keep = [
        "Row ID",
        "Order ID",
        "Order Date",
        "Ship Date",
        "Ship Mode",
        "Customer ID",
        "Segment",
        "City",
        "State",
        "Postal Code",
        "Region",
        "Category",
        "Sub-Category",
        "Product Name",
        "Sales",
        "Quantity",
        "Discount",
        "Profit",
        "Year",
        "Month",
    ]
    out[keep].to_csv(CLEAN, index=False)


def write_dashboard_json(df):
    DASH_DATA.parent.mkdir(parents=True, exist_ok=True)
    slim = pd.DataFrame(
        {
            "d": df["Order Date"].dt.strftime("%Y-%m-%d"),
            "r": df["Region"],
            "g": df["Segment"],
            "c": df["Category"],
            "s": df["Sub-Category"],
            "t": df["State"],
            "m": df["Ship Mode"],
            "a": df["Sales"].round(2),
            "p": df["Profit"].round(2),
            "q": df["Quantity"].astype(int),
            "u": df["Discount"].round(2),
            "o": df["Order ID"],
        }
    )
    DASH_DATA.write_text(slim.to_json(orient="records"), encoding="utf-8")


def _font(bold=False, size=11, color=INK, name="Calibri"):
    return Font(name=name, bold=bold, size=size, color=color)


def write_excel(df):
    wb = Workbook()
    cover = wb.active
    cover.title = "Cover"
    cover["A1"] = "Superstore sales analytics"
    cover["A1"].font = _font(True, 20, NAVY)
    cover["A3"] = "What this workbook is"
    cover["A3"].font = _font(True, 14, TEAL)
    cover["A4"] = "Line items from the Tableau Sample Superstore file, 3 Jan 2014 to 30 Dec 2017. Customer names are left out of the cleaned sheet."
    cover["A5"] = "The Dashboard sheet reads the Calculations sheet. Those cells are formulas against the CleanData table."
    cover["A6"] = "Pivot tables and slicers are not in this file. Add them in Excel from the CleanData table if you want them."
    cover["A8"] = "Author"
    cover["A8"].font = _font(True, 14, TEAL)
    cover["A9"] = "Chitrang"
    cover.column_dimensions["A"].width = 110
    for row in range(4, 7):
        cover.cell(row, 1).alignment = Alignment(wrap_text=True)

    raw = wb.create_sheet("Raw Data")
    raw_cols = [
        "Row ID",
        "Order ID",
        "Order Date",
        "Ship Mode",
        "Segment",
        "City",
        "State",
        "Region",
        "Category",
        "Sub-Category",
        "Sales",
        "Quantity",
        "Discount",
        "Profit",
    ]
    raw.append(raw_cols)
    for rec in df[raw_cols].itertuples(index=False):
        values = list(rec)
        values[2] = rec[2].date()
        raw.append(values)
    raw_table = Table(displayName="RawOrders", ref=f"A1:{get_column_letter(len(raw_cols))}{raw.max_row}")
    raw_table.tableStyleInfo = TableStyleInfo(name="TableStyleMedium2", showRowStripes=True)
    raw.add_table(raw_table)
    raw.auto_filter.ref = raw_table.ref
    raw.freeze_panes = "A2"

    clean = wb.create_sheet("Cleaned Data")
    clean_cols = raw_cols + ["Year", "Margin"]
    clean.append(clean_cols)
    for index, rec in enumerate(df[raw_cols].itertuples(index=False), start=2):
        values = list(rec)
        values[2] = rec[2].date()
        values.append(int(rec[2].year))
        clean.append(values)
        clean.cell(index, 16, f"=IF(K{index}=0,NA(),N{index}/K{index})")
    clean_table = Table(displayName="CleanData", ref=f"A1:P{clean.max_row}")
    clean_table.tableStyleInfo = TableStyleInfo(name="TableStyleMedium2", showRowStripes=True)
    clean.add_table(clean_table)
    clean.freeze_panes = "A2"
    clean.auto_filter.ref = clean_table.ref

    lists = wb.create_sheet("Lists")
    lists["A1"] = "Year"
    lists["B1"] = "Region"
    lists["C1"] = "Category"
    lists["A2"] = "All"
    lists["B2"] = "All"
    lists["C2"] = "All"
    for i, year in enumerate(sorted(df["Year"].unique()), start=3):
        lists.cell(i, 1, int(year))
    for i, region in enumerate(sorted(df["Region"].unique()), start=3):
        lists.cell(i, 2, region)
    for i, category in enumerate(sorted(df["Category"].unique()), start=3):
        lists.cell(i, 3, category)

    calc = wb.create_sheet("Calculations")
    calc["A1"] = "Filters"
    calc["A1"].font = _font(True, 14, NAVY)
    calc["A2"] = "Year"
    calc["B2"] = "All"
    calc["A3"] = "Region"
    calc["B3"] = "All"
    calc["A4"] = "Category"
    calc["B4"] = "All"
    calc["A6"] = "Sales"
    calc["A7"] = "Profit"
    calc["A8"] = "Margin"
    calc["A9"] = "Quantity"
    calc["B6"] = (
        '=SUMPRODUCT((CleanData[Sales])*'
        '(CleanData[Year]=IF($B$2="All",CleanData[Year],$B$2))*'
        '(($B$3="All")+(CleanData[Region]=$B$3))*'
        '(($B$4="All")+(CleanData[Category]=$B$4)))'
    )
    calc["B7"] = calc["B6"].value.replace("CleanData[Sales]", "CleanData[Profit]")
    calc["B9"] = calc["B6"].value.replace("CleanData[Sales]", "CleanData[Quantity]")
    calc["B8"] = '=IF(B6=0,NA(),B7/B6)'
    calc["B6"].number_format = '#,##0.00'
    calc["B7"].number_format = '#,##0.00'
    calc["B8"].number_format = '0.00%'
    calc["B9"].number_format = '#,##0'
    for cell in ("A2", "A3", "A4", "A6", "A7", "A8", "A9"):
        calc[cell].font = _font(True)
    year_dv = DataValidation(type="list", formula1="=Lists!$A$2:$A$6", allow_blank=False)
    region_dv = DataValidation(type="list", formula1="=Lists!$B$2:$B$6", allow_blank=False)
    category_dv = DataValidation(type="list", formula1="=Lists!$C$2:$C$5", allow_blank=False)
    calc.add_data_validation(year_dv)
    calc.add_data_validation(region_dv)
    calc.add_data_validation(category_dv)
    year_dv.add("B2")
    region_dv.add("B3")
    category_dv.add("B4")

    calc["A12"] = "Region"
    calc["B12"] = "Sales"
    calc["C12"] = "Profit"
    calc["D12"] = "Margin"
    regions = ["Central", "East", "South", "West"]
    for i, region in enumerate(regions):
        row = 13 + i
        calc.cell(row, 1, region)
        calc.cell(row, 2, f'=SUMIF(CleanData[Region],A{row},CleanData[Sales])')
        calc.cell(row, 3, f'=SUMIF(CleanData[Region],A{row},CleanData[Profit])')
        calc.cell(row, 4, f'=IF(B{row}=0,NA(),C{row}/B{row})')
        calc.cell(row, 2).number_format = '#,##0'
        calc.cell(row, 3).number_format = '#,##0'
        calc.cell(row, 4).number_format = '0.00%'
    calc["A18"] = "Category"
    calc["B18"] = "Sales"
    calc["C18"] = "Profit"
    calc["D18"] = "Margin"
    for i, category in enumerate(["Furniture", "Office Supplies", "Technology"]):
        row = 19 + i
        calc.cell(row, 1, category)
        calc.cell(row, 2, f'=SUMIF(CleanData[Category],A{row},CleanData[Sales])')
        calc.cell(row, 3, f'=SUMIF(CleanData[Category],A{row},CleanData[Profit])')
        calc.cell(row, 4, f'=IF(B{row}=0,NA(),C{row}/B{row})')
        calc.cell(row, 2).number_format = '#,##0'
        calc.cell(row, 3).number_format = '#,##0'
        calc.cell(row, 4).number_format = '0.00%'
    calc.conditional_formatting.add("D13:D16", ColorScaleRule(
        start_type="min", start_color="F4C7C3",
        end_type="max", end_color="B7E1CD",
    ))
    for col in "ABCD":
        calc.column_dimensions[col].width = 22

    dash = wb.create_sheet("Dashboard", 0)
    dash.sheet_view.showGridLines = False
    dash["A1"] = "Superstore executive view"
    dash["A1"].font = _font(True, 20, NAVY)
    dash["A2"] = "KPIs follow the year, region, and category chosen on the Calculations sheet."
    dash.merge_cells("A2:F2")
    labels = [("A4", "Sales"), ("C4", "Profit"), ("E4", "Margin"), ("A7", "Quantity")]
    refs = [("B5", "=Calculations!B6"), ("D5", "=Calculations!B7"), ("F5", "=Calculations!B8"), ("B8", "=Calculations!B9")]
    for cell, label in labels:
        dash[cell] = label
        dash[cell].font = _font(True, 12, TEAL)
    for cell, formula in refs:
        dash[cell] = formula
        dash[cell].font = _font(True, 16, NAVY)
    dash["B5"].number_format = '"$"#,##0'
    dash["D5"].number_format = '"$"#,##0'
    dash["F5"].number_format = '0.00%'
    dash["B8"].number_format = '#,##0'
    fill = PatternFill("solid", fgColor=PALE)
    for cell in ("A4", "B5", "C4", "D5", "E4", "F5", "A7", "B8"):
        dash[cell].fill = fill
    thin = Border(
        left=Side(style="thin", color="D5DEE3"),
        right=Side(style="thin", color="D5DEE3"),
        top=Side(style="thin", color="D5DEE3"),
        bottom=Side(style="thin", color="D5DEE3"),
    )
    for cell in ("A4", "B5", "C4", "D5", "E4", "F5", "A7", "B8"):
        dash[cell].border = thin

    chart = BarChart()
    chart.type = "col"
    chart.title = "Profit by region"
    chart.y_axis.title = None
    data = Reference(calc, min_col=3, min_row=12, max_row=16)
    cats = Reference(calc, min_col=1, min_row=13, max_row=16)
    chart.add_data(data, titles_from_data=True)
    chart.set_categories(cats)
    chart.shape = 4
    chart.legend = None
    chart.dataLabels = DataLabelList()
    chart.dataLabels.showVal = False
    chart.width = 15
    chart.height = 8
    dash.add_chart(chart, "A10")
    dash["A26"] = "Change the dropdowns on Calculations. The four KPI cells above are formulas, so they move with that choice."
    dash.column_dimensions["A"].width = 28
    dash.page_setup.orientation = "landscape"
    dash.page_setup.fitToPage = True
    dash.page_setup.fitToWidth = 1
    dash.page_setup.fitToHeight = 1
    dash.sheet_properties.pageSetUpPr.fitToPage = True
    dash.print_title_rows = "1:2"
    dash.oddHeader.left.text = "Superstore sales analytics"
    dash.oddFooter.right.text = "Chitrang"

    for sheet in (raw, clean):
        for col in range(1, 16):
            sheet.column_dimensions[get_column_letter(col)].width = 16
    wb.save(EXCEL)


def _tag():
    return str(uuid.uuid4())


def write_powerbi(df):
    csv_dir = PBI / "csv"
    csv_dir.mkdir(parents=True, exist_ok=True)
    fact = pd.DataFrame(
        {
            "LineID": df["Row ID"].astype(int),
            "OrderID": df["Order ID"],
            "Date": df["Order Date"].dt.strftime("%Y-%m-%d"),
            "Region": df["Region"],
            "Segment": df["Segment"],
            "Category": df["Category"],
            "SubCategory": df["Sub-Category"],
            "State": df["State"],
            "ShipMode": df["Ship Mode"],
            "Sales": df["Sales"].round(2),
            "Quantity": df["Quantity"].astype(int),
            "Discount": df["Discount"].round(4),
            "Profit": df["Profit"].round(2),
        }
    )
    fact.to_csv(csv_dir / "FactSales.csv", index=False)
    dates = pd.date_range(df["Order Date"].min(), df["Order Date"].max(), freq="D")
    dim_date = pd.DataFrame(
        {
            "Date": dates.strftime("%Y-%m-%d"),
            "Year": dates.year,
            "MonthNumber": dates.month,
            "MonthName": dates.strftime("%b"),
            "YearMonth": dates.strftime("%Y-%m"),
        }
    )
    dim_date.to_csv(csv_dir / "DimDate.csv", index=False)
    for name, column in {
        "DimRegion": "Region",
        "DimSegment": "Segment",
        "DimCategory": "Category",
        "DimSubCategory": "Sub-Category",
        "DimState": "State",
        "DimShipMode": "Ship Mode",
    }.items():
        key = "SubCategory" if column == "Sub-Category" else "ShipMode" if column == "Ship Mode" else column
        frame = pd.DataFrame({key: sorted(df[column].dropna().unique())})
        frame.to_csv(csv_dir / f"{name}.csv", index=False)

    measures = """Total Sales = SUM ( FactSales[Sales] )

Total Profit = SUM ( FactSales[Profit] )

Total Quantity = SUM ( FactSales[Quantity] )

Order Count = DISTINCTCOUNT ( FactSales[OrderID] )

Profit Margin = DIVIDE ( [Total Profit], [Total Sales] )

Average Discount = AVERAGE ( FactSales[Discount] )

Average Order Value = DIVIDE ( [Total Sales], [Order Count] )

Sales PY = CALCULATE ( [Total Sales], DATEADD ( DimDate[Date], -1, YEAR ) )

Profit PY = CALCULATE ( [Total Profit], DATEADD ( DimDate[Date], -1, YEAR ) )

Sales YoY = DIVIDE ( [Total Sales] - [Sales PY], [Sales PY] )

Sales MoM =
DIVIDE (
    [Total Sales] - CALCULATE ( [Total Sales], DATEADD ( DimDate[Date], -1, MONTH ) ),
    CALCULATE ( [Total Sales], DATEADD ( DimDate[Date], -1, MONTH ) )
)

Running Sales =
CALCULATE (
    [Total Sales],
    FILTER ( ALL ( DimDate[Date] ), DimDate[Date] <= MAX ( DimDate[Date] ) )
)

Sales Pct of Total =
DIVIDE ( [Total Sales], CALCULATE ( [Total Sales], ALL ( FactSales ) ) )

Profit Rank =
RANKX ( ALL ( DimSubCategory[SubCategory] ), [Total Profit], , DESC, DENSE )

Sales Moving Average 3 =
AVERAGEX (
    DATESINPERIOD ( DimDate[Date], MAX ( DimDate[Date] ), -3, MONTH ),
    [Total Sales]
)
"""
    (PBI / "measures.dax").write_text(measures, encoding="utf-8")
    theme = {
        "name": "Superstore",
        "dataColors": ["#1A5F7A", "#C17F3E", "#1F7A4D", "#B42318", "#4C6A7A", "#8C6A4A"],
        "foreground": "#1C2830",
        "background": "#F4F7F8",
        "tableAccent": "#1A5F7A",
        "textClasses": {"title": {"fontFace": "Calibri", "fontSize": 16}},
    }
    (PBI / "theme.json").write_text(json.dumps(theme, indent=2), encoding="utf-8")
    _write_pbip(csv_dir)
    (PBI / "BUILD_GUIDE.md").write_text(_build_guide(csv_dir), encoding="utf-8")


def _m_csv(csv_dir, filename, types):
    path = str(csv_dir / filename).replace("\\", "/")
    typed = ", ".join(f'{{"{name}", {kind}}}' for name, kind in types)
    return (
        "let\n"
        f'    Source = Csv.Document(File.Contents("{path}"), [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]),\n'
        "    Promote = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),\n"
        f"    Typed = Table.TransformColumnTypes(Promote, {{{typed}}})\n"
        "in\n"
        "    Typed\n"
    )


def _column(name, data_type, source, summarize="none", fmt=None, key=False):
    lines = [
        f"\tcolumn {name}",
        f"\t\tdataType: {data_type}",
        f"\t\tlineageTag: {_tag()}",
        f"\t\tsummarizeBy: {summarize}",
        f"\t\tsourceColumn: {source}",
    ]
    if fmt:
        lines.append(f"\t\tformatString: {fmt}")
    if key:
        lines.append("\t\tisKey")
    return "\n".join(lines)


def _table(name, columns, m_source):
    body = [f"table {name}", f"\tlineageTag: {_tag()}"]
    body.extend(columns)
    body.append(f"\tpartition {name} = m")
    body.append("\t\tmode: import")
    body.append("\t\tsource =")
    for line in m_source.splitlines():
        body.append(f"\t\t\t{line}" if line else "")
    return "\n".join(body) + "\n"


def _write_pbip(csv_dir):
    model = PBI / "Superstore.SemanticModel" / "definition"
    report = PBI / "Superstore.Report" / "definition"
    (model / "tables").mkdir(parents=True, exist_ok=True)
    for page in ("executive", "deepdive", "details"):
        (report / "pages" / page).mkdir(parents=True, exist_ok=True)
    (PBI / "Superstore.pbip").write_text(
        json.dumps(
            {
                "version": "1.0",
                "artifacts": [{"report": {"path": "Superstore.Report"}}],
                "settings": {"enableAutoRecovery": True},
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    (PBI / "Superstore.SemanticModel" / "definition.pbism").write_text(
        json.dumps(
            {
                "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/semanticModel/definitionProperties/1.0.0/schema.json",
                "version": "4.0",
                "settings": {},
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    (model / "database.tmdl").write_text(
        "database Superstore\n\tcompatibilityLevel: 1567\n\tcompatibilityMode: powerBI\n",
        encoding="utf-8",
    )
    tables = [
        "FactSales",
        "DimDate",
        "DimRegion",
        "DimSegment",
        "DimCategory",
        "DimSubCategory",
        "DimState",
        "DimShipMode",
    ]
    (model / "model.tmdl").write_text(
        "model Model\n\tculture: en-US\n\tdefaultPowerBIDataSourceVersion: powerBI_V3\n\tsourceQueryCulture: en-US\n\tdataAccessOptions\n\t\tlegacyRedirects\n\t\treturnErrorValuesAsNull\n\n"
        + "\n".join(f"ref table {name}" for name in tables)
        + "\n",
        encoding="utf-8",
    )
    (model / "tables" / "FactSales.tmdl").write_text(
        _table(
            "FactSales",
            [
                _column("LineID", "int64", "LineID", "none", "'#,0'", True),
                _column("OrderID", "string", "OrderID"),
                _column("Date", "dateTime", "Date", "none", "'yyyy-mm-dd'"),
                _column("Region", "string", "Region"),
                _column("Segment", "string", "Segment"),
                _column("Category", "string", "Category"),
                _column("SubCategory", "string", "SubCategory"),
                _column("State", "string", "State"),
                _column("ShipMode", "string", "ShipMode"),
                _column("Sales", "double", "Sales", "sum", "'#,0.00'"),
                _column("Quantity", "int64", "Quantity", "sum", "'#,0'"),
                _column("Discount", "double", "Discount", "average", "0.00%"),
                _column("Profit", "double", "Profit", "sum", "'#,0.00'"),
                "\tmeasure 'Total Sales' = SUM ( FactSales[Sales] )\n\t\tformatString: '#,0.00'",
                "\tmeasure 'Total Profit' = SUM ( FactSales[Profit] )\n\t\tformatString: '#,0.00'",
                "\tmeasure 'Total Quantity' = SUM ( FactSales[Quantity] )\n\t\tformatString: '#,0'",
                "\tmeasure 'Order Count' = DISTINCTCOUNT ( FactSales[OrderID] )\n\t\tformatString: '#,0'",
                "\tmeasure 'Profit Margin' = DIVIDE ( [Total Profit], [Total Sales] )\n\t\tformatString: 0.00%",
                "\tmeasure 'Average Discount' = AVERAGE ( FactSales[Discount] )\n\t\tformatString: 0.00%",
                "\tmeasure 'Average Order Value' = DIVIDE ( [Total Sales], [Order Count] )\n\t\tformatString: '#,0.00'",
                "\tmeasure 'Sales PY' = CALCULATE ( [Total Sales], DATEADD ( DimDate[Date], -1, YEAR ) )\n\t\tformatString: '#,0.00'",
                "\tmeasure 'Profit PY' = CALCULATE ( [Total Profit], DATEADD ( DimDate[Date], -1, YEAR ) )\n\t\tformatString: '#,0.00'",
                "\tmeasure 'Sales YoY' = DIVIDE ( [Total Sales] - [Sales PY], [Sales PY] )\n\t\tformatString: 0.00%",
                "\tmeasure 'Sales MoM' = DIVIDE ( [Total Sales] - CALCULATE ( [Total Sales], DATEADD ( DimDate[Date], -1, MONTH ) ), CALCULATE ( [Total Sales], DATEADD ( DimDate[Date], -1, MONTH ) ) )\n\t\tformatString: 0.00%",
                "\tmeasure 'Running Sales' = CALCULATE ( [Total Sales], FILTER ( ALL ( DimDate[Date] ), DimDate[Date] <= MAX ( DimDate[Date] ) ) )\n\t\tformatString: '#,0.00'",
                "\tmeasure 'Sales Pct of Total' = DIVIDE ( [Total Sales], CALCULATE ( [Total Sales], ALL ( FactSales ) ) )\n\t\tformatString: 0.00%",
                "\tmeasure 'Profit Rank' = RANKX ( ALL ( DimSubCategory[SubCategory] ), [Total Profit], , DESC, DENSE )\n\t\tformatString: '0'",
                "\tmeasure 'Sales Moving Average 3' = AVERAGEX ( DATESINPERIOD ( DimDate[Date], MAX ( DimDate[Date] ), -3, MONTH ), [Total Sales] )\n\t\tformatString: '#,0.00'",
            ],
            _m_csv(
                csv_dir,
                "FactSales.csv",
                [
                    ("LineID", "Int64.Type"),
                    ("OrderID", "type text"),
                    ("Date", "type date"),
                    ("Region", "type text"),
                    ("Segment", "type text"),
                    ("Category", "type text"),
                    ("SubCategory", "type text"),
                    ("State", "type text"),
                    ("ShipMode", "type text"),
                    ("Sales", "type number"),
                    ("Quantity", "Int64.Type"),
                    ("Discount", "type number"),
                    ("Profit", "type number"),
                ],
            ),
        ),
        encoding="utf-8",
    )
    simple = {
        "DimRegion": ("Region", "Region"),
        "DimSegment": ("Segment", "Segment"),
        "DimCategory": ("Category", "Category"),
        "DimSubCategory": ("SubCategory", "SubCategory"),
        "DimState": ("State", "State"),
        "DimShipMode": ("ShipMode", "ShipMode"),
    }
    for table, (column, filename_col) in simple.items():
        (model / "tables" / f"{table}.tmdl").write_text(
            _table(
                table,
                [_column(column, "string", column, key=True)],
                _m_csv(csv_dir, f"{table}.csv", [(filename_col, "type text")]),
            ),
            encoding="utf-8",
        )
    (model / "tables" / "DimDate.tmdl").write_text(
        _table(
            "DimDate",
            [
                _column("Date", "dateTime", "Date", "none", "'yyyy-mm-dd'", True),
                _column("Year", "int64", "Year", "none", "'0'"),
                _column("MonthNumber", "int64", "MonthNumber", "none", "'0'"),
                _column("MonthName", "string", "MonthName"),
                _column("YearMonth", "string", "YearMonth"),
            ],
            _m_csv(
                csv_dir,
                "DimDate.csv",
                [
                    ("Date", "type date"),
                    ("Year", "Int64.Type"),
                    ("MonthNumber", "Int64.Type"),
                    ("MonthName", "type text"),
                    ("YearMonth", "type text"),
                ],
            ),
        ),
        encoding="utf-8",
    )
    rels = []
    pairs = [
        ("Region", "DimRegion", "Region"),
        ("Segment", "DimSegment", "Segment"),
        ("Category", "DimCategory", "Category"),
        ("SubCategory", "DimSubCategory", "SubCategory"),
        ("State", "DimState", "State"),
        ("ShipMode", "DimShipMode", "ShipMode"),
        ("Date", "DimDate", "Date"),
    ]
    for column, table, dim_col in pairs:
        rels.append(
            f"relationship Fact{column}\n\tfromColumn: FactSales.{column}\n\ttoColumn: {table}.{dim_col}\n"
        )
    (model / "relationships.tmdl").write_text("\n".join(rels), encoding="utf-8")

    (PBI / "Superstore.Report" / "definition.pbir").write_text(
        json.dumps(
            {
                "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definitionProperties/2.0.0/schema.json",
                "version": "4.0",
                "datasetReference": {"byPath": {"path": "../Superstore.SemanticModel"}},
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    (report / "version.json").write_text(json.dumps({"version": "2.0.0"}, indent=2), encoding="utf-8")
    (report / "report.json").write_text(
        json.dumps(
            {
                "themeCollection": {
                    "baseTheme": {
                        "name": "CY24SU10",
                        "reportVersionAtImport": "5.55",
                        "type": "SharedResources",
                    }
                },
                "objects": {},
                "publicCustomVisuals": [],
                "resourcePackages": [],
                "settings": {"useStylableVisualContainerHeader": True},
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    (report / "pages" / "pages.json").write_text(
        json.dumps(
            {
                "pageOrder": ["executive", "deepdive", "details"],
                "activePageName": "executive",
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    titles = {
        "executive": "Executive Summary",
        "deepdive": "Deep Dive",
        "details": "Details",
    }
    for page, title in titles.items():
        (report / "pages" / page / "page.json").write_text(
            json.dumps(
                {
                    "name": page,
                    "displayName": title,
                    "displayOption": "FitToPage",
                    "height": 720,
                    "width": 1280,
                },
                indent=2,
            ),
            encoding="utf-8",
        )


def _build_guide(csv_dir):
    return f"""# Power BI build guide

Status: generated, NOT verified. This folder has no .pbix file. Open `Superstore.pbip` in Power BI Desktop, refresh, and save your own .pbix.

The CSV folder is:

`{csv_dir}`

If Desktop cannot find the files, use Get data, Text/CSV, and pick each file in `powerbi/csv/`.

## Model

Star schema. FactSales is the fact. Relationships, many to one, single direction:

- FactSales.Date to DimDate.Date. Mark DimDate as a date table on Date.
- FactSales.Region to DimRegion.Region
- FactSales.Segment to DimSegment.Segment
- FactSales.Category to DimCategory.Category
- FactSales.SubCategory to DimSubCategory.SubCategory
- FactSales.State to DimState.State
- FactSales.ShipMode to DimShipMode.ShipMode

Paste `measures.dax` into FactSales, or use the measures already written in the TMDL. Import `theme.json`.

## Page 1, Executive Summary

- Cards: Total Sales, Total Profit, Profit Margin, Order Count, Average Order Value, Sales YoY
- Line chart: DimDate.YearMonth on the axis, Total Sales and Total Profit as values
- Bar chart: DimRegion.Region, Total Profit
- Slicers: DimDate.Year, DimRegion.Region, DimSegment.Segment, DimCategory.Category

## Page 2, Deep Dive

- Bar chart: DimSubCategory.SubCategory, Total Profit, sorted ascending so the losses sit at the top
- Bar chart: DimCategory.Category, Profit Margin
- Table: DimState.State, Total Sales, Total Profit, Profit Margin
- Slicer: DimShipMode.ShipMode

## Page 3, Details

- Table: OrderID, Date, Region, Category, SubCategory, State, Sales, Quantity, Discount, Profit
- Slicers carried over from page 1

## Bookmarks

Add two bookmarks after the visuals exist: All years, and 2017 only. The generated report pages are empty canvases with the right names. The visual fields above are the manual fallback.
"""


def main():
    df, meta = load_clean()
    insights = build_insights(df, meta)
    CLEAN.parent.mkdir(parents=True, exist_ok=True)
    write_clean(df)
    write_dashboard_json(df)
    insights["dashboard_rows"] = json.loads(DASH_DATA.read_text(encoding="utf-8")).__len__()
    INSIGHTS.write_text(json.dumps(insights, indent=2), encoding="utf-8")
    write_excel(df)
    write_powerbi(df)
    print(json.dumps({k: insights[k] for k in ("sales", "profit", "margin", "orders", "sales_yoy_2017", "profit_yoy_2017", "model", "worst_subcategories")}, indent=2))


if __name__ == "__main__":
    main()
