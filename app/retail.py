"""Transaction aggregation and time-ordered retail analysis."""


import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.linear_model import LinearRegression
from sklearn.preprocessing import StandardScaler

def summaries(df):
    monthly = df.groupby(pd.Grouper(key="InvoiceDate", freq="MS")).Revenue.sum().reset_index()
    def ranked(key):
        return df.groupby(key, observed=True).Revenue.sum().sort_values(ascending=False).reset_index()
    return monthly, ranked("Description"), ranked("Country"), ranked("Customer ID")


def forecast(monthly, horizon=6):
    """Expanding-window evaluation with six or twelve initial observations."""
    dates = monthly.InvoiceDate
    y = monthly.Revenue.to_numpy(dtype=float)
    if len(y) < 7 or not np.isfinite(y).all() or not 1 <= horizon <= 12:
        raise ValueError("Need seven finite observations and a horizon of 1–12 months")
    if not dates.dt.to_period("M").astype(int).diff().dropna().eq(1).all():
        raise ValueError("Expected consecutive months")
    x = np.arange(len(y) + horizon).reshape(-1, 1)
    model = LinearRegression()
    first = 12 if len(y) >= 18 else 6
    history = pd.DataFrame({"Month": dates.iloc[first:], "Actual": y[first:], "Last month": y[first-1:-1]})
    history["Linear trend"] = [
        model.fit(x[:i], y[:i]).predict(x[i:i+1])[0] for i in range(first, len(y))
    ]
    if first == 12:
        history["Last year"] = y[:-12]
    errors = history.drop(columns=["Month", "Actual"]).sub(history.Actual, axis=0)
    scores = pd.DataFrame({"MAE": errors.abs().mean(), "RMSE": np.sqrt(errors.pow(2).mean())})
    future = pd.DataFrame({
        "Month": pd.date_range(dates.iloc[-1] + pd.offsets.MonthBegin(), periods=horizon, freq="MS"),
        "Last month": y[-1],
        "Linear trend": model.fit(x[:len(y)], y).predict(x[len(y):]),
    })
    if first == 12:
        future["Last year"] = y[-12:][:horizon]
    return scores, history, future


def segments(df):
    sales = df.loc[(df.Quantity > 0) & (df.Price > 0)]
    rfm = sales.groupby("Customer ID").agg(Frequency=("Invoice", "nunique"),
                                           Monetary=("Revenue", "sum"),
                                           Last=("InvoiceDate", "max"))
    rfm["Recency"] = (df.InvoiceDate.max().normalize() - rfm.pop("Last").dt.normalize()).dt.days
    if len(rfm.drop_duplicates()) < 4:
        return None
    scaled = StandardScaler().fit_transform(rfm[["Recency", "Frequency", "Monetary"]])
    rfm["Cluster"] = KMeans(n_clusters=4, random_state=42, n_init=10).fit_predict(scaled)
    return rfm


def inventory(df, days, lead, buffer):
    if days < 1 or lead < 1 or buffer < 0:
        raise ValueError("Invalid coverage or lead time")
    sales = df[(df.Quantity > 0) & (df.Price > 0)]
    units = sales.groupby("Description", observed=True).Quantity.sum().sort_values(ascending=False)
    plan = units.rename("UnitsSold").rename_axis("Product").reset_index()
    plan["Recommendation"] = np.select(
        [units > 10000, units > 3000], ["Increase Stock", "Maintain Stock"], "Reduce Stock")
    return reorder(plan, days, lead, buffer)


def reorder(plan, days, lead, buffer):
    plan = plan.copy()
    plan["Reorder point"] = np.ceil(plan.UnitsSold * (lead + buffer) / days).astype(int)
    return plan


def csv_bytes(frame):
    safe = frame.copy()
    for name in safe.select_dtypes(include=["object", "string", "category"]):
        safe[name] = safe[name].astype("string").str.replace(r"^(?=\s*[=+@-])", "'", regex=True)
    return safe.to_csv(index=False, date_format="%Y-%m-%d", float_format="%.2f", lineterminator="\r\n").encode("utf-8-sig")

