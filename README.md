# Superstore sales analytics

Author: Chitrang

## Problem

A national office-products business needs to see where profit is made and where discount destroys it, before the next range review. The question is not "what were total sales?" The question is which region, category, and discount band to change.

## Dataset

Tableau Sample - Superstore, a public demonstration file. This copy was downloaded from a public gist mirror of that sample:

https://gist.githubusercontent.com/SharmaAshwini/8bd642f6c46792a9c40c8ccad60391e9

Tableau publishes the file for learning. It is not the ledger of a real company. 9,994 line items, 3 January 2014 through 30 December 2017. No rows were dropped. Customer names are omitted from the cleaned file.

## Methodology

- Parse order and ship dates day-first.
- Check duplicate row ids, missing sales, and ship dates before the order date.
- Aggregate sales, profit, orders, and margin by year, region, category, sub-category, and discount band.
- Fit a line-level linear model of profit on discount, quantity, category, and region, with a 75/25 holdout (`random_state` 42).

## Key insights

Every figure below comes from `docs/insights.json`, which `src/prepare.py` writes from the CSV.

- Sales $2,297,200.86. Profit $286,397.02. Margin 12.47%. Orders 5,009. Average order value $458.61.
- 2017 sales $733,215.26, up 20.36% on 2016. 2017 profit $93,439.27, up 14.24% on 2016.
- Furniture margin 2.49% on $741,999.80 of sales. Office Supplies 17.04%. Technology 17.40%.
- Tables lose $17,725.48. Bookcases lose $3,472.56. Supplies lose $1,189.10. Copiers are the strongest sub-category, at $55,617.82 profit.
- No discount: 29.51% margin. 0-20%: 11.91%. 20-40%: -15.30%. Above 40%: -77.40%.
- West margin 14.94%. Central margin 7.92%.
- The holdout R-squared is 0.06. The discount coefficient is about -$243.94 per full point of discount. The fit is too weak to set a price. The band table is the evidence.

## Business impact

Review the discount given on tables and bookcases, starting in the Central region, before the next range review. 2017 grew, and profit grew more slowly than sales. The loss sits in a few sub-categories and in discounts above 20%, not in the company-wide total.

## Screenshots

![Executive page](docs/screenshots/executive.png)

![Deep dive](docs/screenshots/drill.png)

![Details](docs/screenshots/details.png)

## How to run

```powershell
cd superstore-sales-analytics
python -m pip install -r requirements.txt
python src/prepare.py
python -m jupyter nbconvert --to notebook --execute notebooks/analysis.ipynb --inplace
python -m http.server 8765 --directory dashboard
```

Open http://127.0.0.1:8765

## Tech stack

Python, pandas, NumPy, scikit-learn, openpyxl, Plotly.js, Excel, Power BI project files.

## Live demo

https://superstore-sales-analytics-seven.vercel.app

## Excel and Power BI

- Excel: `excel/superstore-sales-analytics.xlsx`. The Dashboard KPIs are formulas against the Calculations sheet. Margin on each cleaned row is a formula. Pivot tables and slicers are not generated. Add them in Excel from the CleanData table if you want them.
- Power BI: [Download Superstore.pbix](https://github.com/CHITRANGrai/superstore-sales-analytics/raw/refs/heads/master/powerbi/Published/Superstore.pbix) · [Editable project and validation](powerbi/Published/README.md). Three interactive pages, reopened and tested in Power BI Desktop.

## License

MIT. Copyright (c) 2026 Chitrang.
