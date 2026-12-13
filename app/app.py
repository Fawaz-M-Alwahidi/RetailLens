"""RetailLens workspace for simulated and privately uploaded sales."""
from hashlib import sha256
from html import escape

import pandas as pd
import plotly.express as px
import streamlit as st
from review import report

from imports import read_upload
from retail import csv_bytes, forecast, inventory, reorder, segments, summaries
from simulator import generate

st.set_page_config(page_title="RetailLens | Sales planning", page_icon="📊", layout="wide")


st.markdown("""
<style>
.block-container{padding-top:4.5rem;max-width:1580px}
[data-testid="stAppViewContainer"]{background:radial-gradient(ellipse at 95% 0%,#10303b 0%,transparent 44%),#09131f}
[data-testid="stSidebar"]{background:#0d1d2b;border-right:1px solid #223849}
[data-testid="stMetric"]{background:linear-gradient(125deg,#152d3e,#10202f);padding:16px;border:1px solid #2b4456;border-radius:14px;min-height:109px}
[data-testid="stMetricValue"]>div{font-size:clamp(18px,1.45vw,25px);font-weight:650;letter-spacing:-.03em;white-space:normal;overflow-wrap:anywhere;text-overflow:clip;line-height:1.3}
[data-testid="stMetricLabel"] p{color:#acc5d6;font-weight:500}
[data-testid="stTabs"] [role="tablist"]{gap:8px;padding:5px;background:#102332;border-radius:12px;overflow-x:auto}
[data-testid="stTabs"] [role="tab"]{padding:0 16px;border-radius:9px;color:#b2c6d5}
[data-testid="stTabs"] [aria-selected="true"]{background:#164740;color:#76f1d8}
[data-baseweb="tab-highlight"]{display:none}
[data-testid="stDownloadButton"] button{background:#14423f;border:1px solid #287568;border-radius:10px;color:#a4f6df}
.rl-head{padding:23px 26px;border-radius:17px;background:linear-gradient(115deg,#112b40,#10413f);border:1px solid #275451;position:relative;overflow:hidden}
.rl-head h1{padding:8px 0;font-size:clamp(24px,3vw,40px);letter-spacing:-.04em;color:white}
.rl-head small{font-weight:700;letter-spacing:.16em;color:#81edd8}
.rl-head span{color:#c2dbe0;font-size:14px}
.rl-head svg{position:absolute;right:0;bottom:0;width:32%;height:100%}
.rl-note{border-top:1px solid #28404f;padding:10px 0;font-size:13px;color:#abc1d2;overflow-wrap:anywhere}
.rl-note strong{display:block;color:#ebf5fb;font-size:15px;margin-top:3px}
@media(max-width:900px){.rl-head svg{display:none}}
</style>""", unsafe_allow_html=True)


@st.cache_resource(show_spinner="Simulating five years of transactions…")
def demo():
    return generate()


def download(label, table, filename):
    st.download_button(label, csv_bytes(table), filename + ".csv", "text/csv")


def analyze(source, years, market):
    mask = source.InvoiceDate.dt.year.between(*years)
    dates = source.InvoiceDate[mask]
    if market:
        mask &= source.Country.eq(market)
    selection = source.loc[mask]
    if selection.empty:
        return None
    start, end = dates.min().normalize(), dates.max().normalize()
    days = (end - start).days + 1
    monthly, products, countries, customers = summaries(selection)
    calendar = pd.date_range(start.to_period("M").start_time, end, freq="MS")
    monthly = monthly.set_index("InvoiceDate").reindex(calendar, fill_value=0).rename_axis("InvoiceDate").reset_index()
    plan = inventory(selection, days, 1, 0)
    extra = [k for k in ["Stock", "Supplier", "Category"] if k in selection]
    if extra:
        latest = selection.sort_values("InvoiceDate", kind="stable").drop_duplicates("Description", keep="last")
        plan = plan.join(latest.set_index("Description")[extra], on="Product")
    profit = selection.Profit.sum() if "Profit" in selection else None
    return (start, end, monthly, products, countries, customers, plan, segments(selection),
            profit, int((selection.Quantity < 0).sum()))


st.sidebar.title("RetailLens")
mode = st.sidebar.radio("Data source", ["Synthetic demo", "Upload file"])
if mode == "Synthetic demo":
    st.session_state.pop("private", None)
    source, token, currency = demo(), "demo", "GBP"
    st.sidebar.caption("1,000,000 simulated lines · 2021–2025 · seed 42")
    download_sample = source.head(100).sort_values(["InvoiceDate", "Invoice"]).rename(columns={
        "InvoiceDate":"Order Date", "Invoice":"Order ID", "Description":"Product Name",
        "Price":"Unit Price", "Revenue":"Sales", "Stock":"Stock Quantity", "Discount":"Discount Rate"
    })[["Order Date", "Order ID", "Customer ID", "Country", "Product ID", "Product Name",
        "Category", "Quantity", "List Price", "Discount Rate", "Unit Price", "Sales",
        "Unit Cost", "Profit", "Supplier", "Stock Quantity"]]
    st.sidebar.download_button("Example CSV", csv_bytes(download_sample), "example.csv")
else:
    file = st.sidebar.file_uploader("Transactions", type=["csv", "xlsx"])
    st.sidebar.caption("First sheet or UTF-8 CSV. Maximum 150 MB. Use anonymized IDs.")
    currency = st.sidebar.selectbox("Currency label", ["GBP", "USD", "EUR", "ILS", "JOD", "SAR", "AED", "Units"])
    if file is None:
        st.session_state.pop("private", None)
        st.session_state.pop("analysis", None)
        st.header("Analyze your sales")
        st.write("Include Date, Product, Quantity and either Sales or Unit Price. Use YYYY-MM-DD.")
        st.code("Date,Product,Quantity,Sales,Customer ID,Country\n2025-01-01,Lamp,2,60,C001,France", language="csv")
        st.stop()
    raw = file.getvalue()
    token = sha256(raw).hexdigest()
    if st.session_state.get("private", (None,))[0] != token:
        st.session_state.pop("analysis", None)
        st.session_state.pop("private", None)
        try:
            st.session_state.private = (token, read_upload(raw, file.name))
        except ValueError as exc:
            st.error(str(exc))
            st.stop()
    source = st.session_state.private[1]
    st.sidebar.caption(f"{len(source):,} rows · net sales take precedence over price")

first, last = int(source.InvoiceDate.dt.year.min()), int(source.InvoiceDate.dt.year.max())
years = (first, last) if first == last else st.sidebar.slider("Years", first, last, (first, last))
market = st.sidebar.selectbox("Market", [None] + sorted(source.Country.unique()),
                              format_func=lambda x: x or "All markets", key="market")
key = (token, years, market)
if st.session_state.get("analysis", (None,))[0] != key:
    with st.spinner("Calculating sales and customer profiles…"):
        st.session_state.analysis = (key, analyze(source, years, market))
result = st.session_state.analysis[1]
if result is None:
    st.info("No sales in this market and year range.")
    st.stop()

start, end, monthly, products, countries, customers, plan, groups, profit, returns = result
days = (end - start).days + 1
full = monthly[(monthly.InvoiceDate >= start) & (monthly.InvoiceDate + pd.offsets.MonthEnd(0) <= end)]
net = monthly.Revenue.sum()
scope = f"{mode}  |  {market or 'All markets'}  |  {start:%d %b %Y} - {end:%d %b %Y}"
st.markdown(f"""
<div class="rl-head">
<small>RETAILLENS &nbsp; / &nbsp; {escape(currency)}</small>
<h1>Sales &amp; replenishment</h1>
<span>{escape(scope)}</span>
<svg viewBox="0 0 360 140" preserveAspectRatio="none" aria-hidden="true">
<path d="M0 143 Q90 140 154 63 T360 32 V150Z" fill="#4ee8ce" opacity=".09"/>
<path d="M0 160 Q118 140 186 76 T360 49 V150Z" fill="#4ee8ce" opacity=".14"/>
<path d="M20 155 Q120 150 210 92 T360 65" fill="none" stroke="#54d4c1" stroke-width="2"/>
</svg></div>""", unsafe_allow_html=True)
metrics = {"Net sales": f"{currency} {net:,.2f}", "Customers": f"{len(customers):,}",
           "Products": f"{len(products):,}", "Markets": str(len(countries))}
if profit is not None:
    metrics["Profit"] = f"{currency} {profit:,.2f}"
for col, (name, value) in zip(st.columns([1.7 if k in ("Net sales", "Profit") else 1 for k in metrics]), metrics.items()):
    col.metric(name, value)

facts = [f"Leading product by net sales — {products.iloc[0].Description} ({currency} {products.iloc[0].Revenue:,.2f})",
         f"Leading market — {countries.iloc[0].Country} · {returns:,} return lines"]
if len(full):
    peak = full.loc[full.Revenue.idxmax()]
    facts.append(f"Peak full month — {peak.InvoiceDate:%B %Y} ({currency} {peak.Revenue:,.2f})")
if len(full) >= 2 and full.Revenue.iloc[-2] > 0:
    facts.append(f"Latest complete month vs previous — {full.Revenue.pct_change().iloc[-1]:+.1%}")
if customers.Revenue.sum() > 0:
    facts.append(f"Top ten share of identified customer revenue — {customers.head(10).Revenue.sum()/customers.Revenue.sum():.3%}")
if len(full) >= 4 and full.Revenue.std() > 0:
    unusual = full[(full.Revenue - full.Revenue.mean()).abs() >= 2 * full.Revenue.std()]
    facts.append(f"Months at least two standard deviations from average — {len(unusual)}")
if len(full) < len(monthly):
    st.info("Partial boundary months count toward totals only. Growth and forecasts use full months.")
st.sidebar.download_button("Download PDF", report(scope, metrics, facts, monthly, products, countries, currency),
                           "sales-review.pdf", "application/pdf")
overview, explore, predict, audience, stock = st.tabs(["Overview", "Rankings", "Forecast", "Customers", "Stock planner"])
with overview:
    left, right = st.columns([1.85, 1], border=True)
    trend = px.line(monthly, x="InvoiceDate", y="Revenue", markers=True,
                              title=f"Monthly net sales · {currency}", color_discrete_sequence=["#50dfc4"])
    trend.update_traces(fill="tozeroy", fillcolor="rgba(80,223,196,.09)", marker_size=5,
                        hovertemplate="%{x|%b %Y}<br>%{y:,.2f}<extra></extra>")
    trend.update_layout(height=480, margin=dict(l=12,r=12,t=60,b=12),
                        xaxis_title=None, yaxis_title=None, hovermode="x unified")
    left.plotly_chart(trend)
    with right:
        st.subheader("Highlights")
        for fact in facts:
            label, _, value = fact.partition(" — ")
            st.markdown(f'<div class="rl-note">{escape(label)}<strong>{escape(value)}</strong></div>',
                        unsafe_allow_html=True)
    if len(full) > 1:
        growth = full.copy()
        growth["Growth %"] = full.Revenue.pct_change().where(full.Revenue.shift() > 0)*100
        st.plotly_chart(px.bar(growth, x="InvoiceDate", y="Growth %", title="Monthly growth"))
    if not countries.Country.eq("Unknown").all():
        codes = {"United Kingdom":"GBR", "France":"FRA", "Germany":"DEU", "Canada":"CAN",
                 "Spain":"ESP", "Italy":"ITA", "USA":"USA", "United States":"USA"}
        geo = countries.copy()
        geo["ISO"] = geo.Country.astype(str).map(codes)
        known = geo.ISO.notna().all()
        st.plotly_chart(px.choropleth(geo, locations="ISO" if known else "Country",
                                      locationmode="ISO-3" if known else "country names", hover_name="Country",
                                      color="Revenue", color_continuous_scale="Teal", title="Sales by market"))
        st.caption("Unmatched market names remain available in Rankings.")
    download("Monthly CSV", monthly, "monthly")

with explore:
    for name, table in [("Description", products), ("Country", countries), ("Customer ID", customers)]:
        if table.empty:
            st.info(f"No {name} records")
            continue
        top = table.head(10).copy()
        top[name] = top[name].astype(str)
        st.plotly_chart(px.bar(top, x="Revenue", y=name, orientation="h",
                               title=f"Top ten · {name}").update_yaxes(autorange="reversed", type="category"))
        with st.expander(f"Browse by {name}"):
            st.dataframe(table, hide_index=True)
            download(name + " CSV", table, name.replace(" ", "-"))

with predict:
    if len(full) < 7:
        st.info("Select seven or more full months to evaluate projections.")
    else:
        horizon = st.slider("Months ahead", 1, 12, 6)
        scores, history, future = forecast(full, horizon)
        st.subheader(f"Lowest one-step MAE · {scores.MAE.idxmin()}")
        st.caption(f"{len(history)} expanding-window predictions in {currency}. Zero sales assumed for missing months.")
        st.dataframe(scores.round(2))
        st.line_chart(pd.concat([full.rename(columns={"InvoiceDate":"Month", "Revenue":"Actual"}),
                                 future]).set_index("Month"))
        with st.expander("Actuals and estimates"):
            st.dataframe(history)
            st.dataframe(future)
        download("Forecast CSV", future, "forecast")

with audience:
    if groups is None:
        st.info("Clustering needs customer IDs and four distinct purchase profiles.")
    else:
        st.caption("K-means groups paid purchases by recency in days, order count and spend. IDs change with filters.")
        profiles = groups.groupby("Cluster").mean()
        profiles["Customers"] = groups.Cluster.value_counts()
        st.dataframe(profiles.round(2))
        cluster = st.selectbox("Cluster", profiles.index.tolist())
        members = groups[groups.Cluster == cluster].sort_values("Monetary", ascending=False).reset_index()
        st.dataframe(members)
        download("Cluster CSV", members, "customers")

with stock:
    a, b, c = st.columns(3)
    lead = a.number_input("Lead time in days", 1, 90, 7)
    buffer = b.number_input("Buffer days", 0, 60, 3)
    query = c.text_input("Product search")
    view = reorder(plan, days, lead, buffer)
    if "Stock" in view:
        view["Below point"] = view.Stock < view["Reorder point"]
        if st.checkbox("Only below reorder point"):
            view = view[view["Below point"]]
    view = view[view.Product.str.contains(query.strip(), case=False, regex=False, na=False)]
    st.caption(f"Reorder point uses average purchased units over {days} days × {lead + buffer} days, rounded up. "
               "Stock is a snapshot. Volume labels use 3,000 and 10,000 units per selection.")
    st.dataframe(view, hide_index=True)
    download("Inventory CSV", view, "inventory")

st.caption("RetailLens · Fawaz Mohammed Alwahidi")
