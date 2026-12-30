# RetailLens

RetailLens helps a retailer review sales, identify purchasing patterns and estimate when products need replenishment. Run the dashboard with a reproducible simulated store or upload your own transaction ledger. The demo generates its records locally on first use.

## Start on Windows

With Python 3.11 installed, double-click Start-RetailLens.cmd. It switches to the project drive, prepares the local environment and starts Streamlit. Keep the window open while using the dashboard.

In Command Prompt (CMD), use cd /d "F:\Python Learning\Real Projects\RetailLens" to switch drives. Adjust the path if you moved the folder.

For manual setup, open PowerShell in the project folder and run the following commands.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app/app.py
```

Open the URL printed by Streamlit. The first run generates a million rows and fits the customer model. Allow time for this step.

## Try the dashboard

1. Select **Synthetic demo**. Compare November and December with earlier months. Choose France and narrow the year range to see the KPIs, PDF report and rankings update.
2. Open **Forecast**. Compare predicted and observed monthly sales and download up to twelve months of projections.
3. In **Customers**, compare average days since purchase, distinct invoice counts and spend across four K-means groups. Select a cluster to export members.
4. In **Stock planner**, search for lamp and increase supplier lead time. Filter to products below the reorder point. The threshold is average positive units per calendar day multiplied by lead time plus buffer days, rounded up.
5. Download **Example CSV**, switch to **Upload file** and try the sample. Its short time range illustrates how insufficient history is handled.

## Bring your own sales

Use a UTF-8 comma-separated CSV or the first sheet of an XLSX workbook. Upload one currency at a time. The currency selector changes labels only. Files are processed in the Streamlit session without writing an upload to the project. Use anonymous customer IDs. The input limits are 150 MB, one million rows and 200 MB of expanded workbook contents. Every supplied numeric column (Quantity, Sales, Unit Price, Profit or Stock) must contain finite numbers in every row; omit unused optional numeric columns rather than leaving blank cells.

```csv
Order Date,Order ID,Customer ID,Country,Product Name,Quantity,Sales,Profit,Stock
2025-01-01,A001,C101,France,Desk lamp,2,60,20,15
2025-01-17,A002,C102,France,Travel mug,1,12,4,32
2025-01-31,A001,C101,France,Desk lamp,-1,-30,-10,16
```

| Field | Interpretation |
| --- | --- |
| Date or Order Date | Use YYYY-MM-DD without a timezone |
| Product or Product Name | Use a consistent label per item. Product ID is a fallback |
| Quantity or Qty | Nonzero signed units. Returns need negative quantities and sales |
| Sales or Unit Price | Net sales take precedence. If omitted, quantity × unit price is used |
| Order ID | Optional column. If omitted, each row is treated as a separate order; if supplied, every row must have a nonblank ID. |
| Customer ID | Optional. Missing IDs are excluded from profiles |
| Country | Optional. Missing markets appear as Unknown |
| Profit, Stock, Supplier, Category | Optional. Stock uses the last observed product snapshot |

## Simulated store and evaluation

The seed-42 simulation covers January 2021 through December 2025. It creates 960,000 single-product orders and 40,000 linked full returns across 50,000 customers, 3,000 products, six markets and 60 suppliers. Order frequency varies by season, weekend and year. Discounts affect paid prices. Profit deducts unit costs only.

The complete demo produces **GBP 152,956,008.12** in net sales and **GBP 64,462,399.27** in gross profit. These are fictional figures.

The first twelve months initialize the comparison. For each of the next 48 months, the model uses only earlier observations. Errors below are in GBP, rounded to two decimals.

| One-month forecast | MAE | RMSE |
| --- | ---: | ---: |
| Same month last year | 221,487.38 | 232,289.76 |
| Previous month | 350,964.02 | 639,057.01 |
| Linear regression on month index | 521,912.95 | 667,314.15 |

The seasonal baseline had the smallest error on these simulated data. The generator explicitly includes seasonal peaks. Real files receive a fresh evaluation. With 7–17 complete months the evaluation starts after six months and omits the seasonal baseline.

## Implementation

| File | Responsibility |
| --- | --- |
| app/app.py | Streamlit controls, Plotly figures, CSV downloads and ReportLab summary |
| app/simulator.py | Seeded NumPy and pandas transaction generator |
| app/imports.py | Column normalization, Excel reading with openpyxl and validation |
| app/retail.py | Aggregation, scikit-learn regression, standardized K-means and inventory rules |
| notebooks/01 through 07 | Data checks, Matplotlib exploration, features, segmentation, forecasts, replenishment and exports |
| test_retail.py | unittest and Streamlit AppTest regression suite |

### Verify and export

```powershell
.\.venv\Scripts\python.exe -m unittest -v
.\.venv\Scripts\python.exe app/simulator.py
```

The second command optionally writes data/synthetic.csv. The dashboard does not require this file. For the optional notebook workflow, open notebooks/ in Jupyter with the same Python dependencies and run 01–07 in order. Notebook 01 generates its own input. Derived CSVs under data/processed/ are excluded from Git.

## Limits

- Boundary months without the first or last calendar day are excluded from forecasts and growth. Internal gaps count as zero sales. Check coverage before interpreting a sparse file.
- Customers need at least four distinct purchase profiles for clustering. Group IDs vary with filters. Recency uses the last observed transaction in the selection.
- Demo stock is a fixed catalog snapshot shared across markets. It does not simulate historical balances. Volume labels use 3,000 and 10,000 purchased units per selection. Review incoming orders and supplier constraints separately.
- Maps may need an internet connection for geographic boundaries. Unrecognized countries remain in rankings. PDF text uses a standard Latin font.

## Developer and maintainer

**Fawaz Mohammed Alwahidi** · [Fawaz-M-Alwahidi](https://github.com/Fawaz-M-Alwahidi)


