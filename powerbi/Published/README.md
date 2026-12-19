# Sales and profitability | Power BI

Author: Chitrang

Open [Superstore.pbix](Superstore.pbix) in Power BI Desktop. The data snapshot is embedded. No refresh or sign-in is required to explore it locally.

Demonstration dataset   /   2014–2017   /   USD. Margin uses total profit divided by total sales.

- **Executive Summary**: filter the four cards and two charts using the three dropdowns. Select a chart mark to cross-filter.
- **Deep Dive**: compare the distributions and use the segment table to inspect the underlying groups.
- **Details**: filter and sort individual records. Filters are local to each page.

## Validation

Saved with Power BI Desktop and reopened as a PBIX. Checked all three page views, the embedded model, and 12 DAX measures against independent aggregations of the analysis records, overall and in each of 5 dimension filters. Filter definitions, DAX queries and expected results are in [checks.json](checks.json). Displayed values can be rounded.

SHA-256: `50e6451717bdbaa1e97753e7fc60cb8e73c879f127a9edfa968c3a378b038dbd`

## Measures and full-sample values

- **Sales**: `SUM(Activity[Line sales])` — 2,297,200.8603
- **Profit**: `SUM(Activity[Line profit])` — 286,397.0217
- **Margin**: `DIVIDE([Profit], [Sales])` — 0.124672
- **Orders**: `DISTINCTCOUNT(Activity[Order number])` — 5,009
- **Order value**: `DIVIDE([Sales], [Orders])` — 458.614666
- **Mean discount**: `AVERAGE(Activity[Discount rate])` — 0.156203
- **Lines**: `COUNTROWS(Activity)` — 9,994
- **Units sold**: `SUM(Activity[Units])` — 37,873
- **Units per order**: `DIVIDE([Units sold], [Orders])` — 7.56099
- **Profit per order**: `DIVIDE([Profit], [Orders])` — 57.176487
- **Median line sales**: `MEDIAN(Activity[Line sales])` — 54.49
- **Order days**: `DISTINCTCOUNT(Activity[Date])` — 1,237

## Editable project

The [Superstore.pbip](Superstore.pbip) here is the source for this report. The original scaffold one directory up is separate. The csv folder is a snapshot. To refresh on another computer, update the local File.Contents paths in Power Query or the source TMDL tables to that folder, then use Home → Refresh. Rebuilding the repository's original analysis does not overwrite this release.
