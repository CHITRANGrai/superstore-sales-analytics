# Power BI build guide

Status: generated, NOT verified. This folder has no .pbix file. Open `Superstore.pbip` in Power BI Desktop, refresh, and save your own .pbix.

The CSV folder is:

`C:\Users\angry\Downloads\analytics-portfolio\superstore-sales-analytics\powerbi\csv`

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
