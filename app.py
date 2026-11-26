"""Streamlit frontend for the NordicFlow CRM product analytics case.

Run locally:
    streamlit run app.py

The app reads the DuckDB gold layer built by python/build_lakehouse.py and
rebuilds it from the committed source data on first run (Streamlit Cloud safe).
"""
from __future__ import annotations

import sys
from pathlib import Path

import duckdb
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "python"))

import build_lakehouse  # noqa: E402
from config import DB_PATH, MODEL_TABLES  # noqa: E402

st.set_page_config(page_title="NordicFlow Product Analytics", page_icon="📈", layout="wide")
st.title("NordicFlow CRM — Product Analytics")
st.caption("Usage, activation and time-to-value | raw → bronze → silver → gold in DuckDB, served with Streamlit")


@st.cache_resource(show_spinner="Building the DuckDB lakehouse…")
def ensure_lakehouse() -> str:
    if not DB_PATH.exists():
        build_lakehouse.main()
    return str(DB_PATH)


@st.cache_data(show_spinner=False)
def load_tables(db: str) -> dict[str, pd.DataFrame]:
    con = duckdb.connect(db, read_only=True)
    try:
        return {name: con.execute(f'SELECT * FROM "{physical}"').fetchdf()
                for name, physical in MODEL_TABLES.items()}
    finally:
        con.close()


def style(fig: go.Figure, height: int = 330, lines: bool = False) -> go.Figure:
    fig.update_layout(
        template="plotly_white", height=height,
        margin=dict(t=25, r=15, b=45, l=55),
        legend=dict(orientation="h", y=-0.16),
        hovermode="x unified" if lines else None,
    )
    return fig


def show(fig: go.Figure) -> None:
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})


def line_chart(x, series: dict[str, list], title: str, pct: bool = False) -> go.Figure:
    fig = go.Figure()
    for name, y in series.items():
        fig.add_trace(go.Scatter(x=x, y=y, mode="lines+markers", name=name))
    fig.update_layout(title=title)
    if pct:
        fig.update_yaxes(tickformat=".0%")
    return style(fig, lines=True)


def bar_chart(x, y, title: str, horizontal: bool = False, pct: bool = False) -> go.Figure:
    fig = go.Figure(go.Bar(
        x=y if horizontal else x, y=x if horizontal else y,
        orientation="h" if horizontal else "v", text=y, textposition="outside", name="Value"))
    fig.update_layout(title=title)
    if pct:
        fig.update_yaxes(tickformat=".0%")
    return style(fig)


def month_key(series: pd.Series) -> pd.Series:
    return pd.to_datetime(series).dt.to_period("M").astype(str)


def apply_filters(tables: dict[str, pd.DataFrame], year, market, segment, category):
    accounts = tables["dim_accounts"].copy()
    users = tables["dim_users"].copy()
    events = tables["fact_product_events"].copy()
    deals = tables["fact_deals"].copy()
    act = tables["fact_advanced_activation"].copy()
    geo = tables["dim_geography"].copy()

    for df in (accounts, users, events, deals, act):
        if "CreatedDate" in df.columns:
            df["CreatedDate"] = pd.to_datetime(df["CreatedDate"], errors="coerce")
        if "EventDate" in df.columns:
            df["EventDate"] = pd.to_datetime(df["EventDate"], errors="coerce")
    events["EventDate"] = pd.to_datetime(events["EventDate"], errors="coerce")

    if market != "All":
        accounts = accounts[accounts["Market"] == market]
        subset = set(accounts["AccountId"])
        users = users[users["AccountId"].isin(subset)]
        events = events[events["AccountId"].isin(subset)]
        deals = deals[deals["AccountId"].isin(subset)]
        act = act[act["AccountId"].isin(subset)]
    if segment != "All":
        subset = set(accounts.loc[accounts["Segment"] == segment, "AccountId"])
        users = users[users["AccountId"].isin(subset)]
        events = events[events["AccountId"].isin(subset)]
        deals = deals[deals["AccountId"].isin(subset)]
        act = act[act["AccountId"].isin(subset)]
    if category != "All":
        events = events[events["EventCategory"] == category]
    if year != "All":
        events = events[events["EventDate"].dt.year == year]
        deals = deals[deals["CreatedDate"].dt.year == year]
        act = act[act["CreatedDate"].dt.year == year]

    return {"accounts": accounts, "users": users, "events": events,
            "deals": deals, "activation": act, "geography": geo}


def summarize(d: dict[str, pd.DataFrame]) -> dict:
    events, deals, accounts, act = d["events"], d["deals"], d["accounts"], d["activation"]
    active = set(events["AccountId"].dropna())
    snapshot = events["EventDate"].max() if len(events) else None
    last14 = set(events.loc[events["EventDate"] >= snapshot - pd.Timedelta(days=14), "AccountId"]) if snapshot is not None else set()
    last30 = set(events.loc[events["EventDate"] >= snapshot - pd.Timedelta(days=30), "AccountId"]) if snapshot is not None else set()
    activated_dax = int(act["IsActivatedDax"].fillna(False).sum()) if len(act) else 0
    activated_strict = int(act["IsActivated"].fillna(False).sum()) if len(act) else 0
    total_accounts = accounts["AccountId"].nunique()
    return {
        "accounts": accounts["AccountId"].nunique(),
        "events": len(events),
        "users": events["UserId"].nunique(),
        "deals": len(deals),
        "won_rate": float(deals["IsWon"].fillna(False).mean()) if len(deals) else 0.0,
        "active_accounts": len(active),
        "last14": len(last14), "last30": len(last30),
        "inactive": max(accounts["AccountId"].nunique() - len(last14), 0),
        "activated": activated_strict,
        "activated_dax": activated_dax,
        "activation_rate": activated_strict / total_accounts if total_accounts else 0.0,
        "activation_rate_dax": activated_dax / total_accounts if total_accounts else 0.0,
        "ttv": float(act["TimeToValueDax"].dropna().mean()) if len(act) else 0.0,
        "events_per_active": len(events) / len(active) if active else 0.0,
    }


def overview(d, s) -> None:
    if d["events"].empty:
        st.info("No events for the selected filters."); return
    e, deals, accounts = d["events"], d["deals"], d["accounts"]
    em = e.groupby(month_key(e["EventDate"])).size()
    dm = deals.groupby(month_key(deals["CreatedDate"])).size()
    months = sorted(set(em.index) | set(dm.index))
    c1, c2 = st.columns(2)
    with c1:
        show(line_chart(months, {"Product events": [int(em.get(m, 0)) for m in months]}, "Product events over time"))
    with c2:
        show(line_chart(months, {"Deals created": [int(dm.get(m, 0)) for m in months]}, "Deals created over time"))
    by_market = (e.merge(accounts[["AccountId", "Market"]], on="AccountId", how="left")
                  .groupby("Market").agg(Events=("EventId", "size"), Users=("UserId", "nunique")))
    show(bar_chart(by_market.index.tolist(), by_market["Events"].tolist(), "Product events by market"))


def usage(d, s) -> None:
    e = d["events"]
    if e.empty:
        st.info("No events for the selected filters."); return
    m = e.groupby(month_key(e["EventDate"])).agg(
        Events=("EventId", "size"), Users=("UserId", "nunique"), Accounts=("AccountId", "nunique"))
    show(line_chart(m.index.tolist(), {"Events": m["Events"].tolist(),
                                       "Unique users": m["Users"].tolist()},
                    "Events and unique users over time"))
    cats = e["EventCategory"].value_counts()
    features = e.loc[e["FeatureName"].notna() & (e["FeatureName"] != ""), "FeatureName"].value_counts()
    c1, c2 = st.columns(2)
    with c1:
        show(bar_chart(cats.index.tolist(), cats.values.tolist(), "Events by category"))
    with c2:
        show(bar_chart(features.index.tolist(), features.values.tolist(), "Events by core feature"))
    with st.expander("Usage by market"):
        joined = e.merge(d["accounts"][["AccountId", "Market", "Segment"]], on="AccountId", how="left")
        st.dataframe(joined.groupby(["Market", "Segment"]).agg(
            Events=("EventId", "size"), Users=("UserId", "nunique"),
            Accounts=("AccountId", "nunique")).reset_index(), hide_index=True)


def activation(d, s) -> None:
    act, accounts = d["activation"], d["accounts"]
    if act.empty:
        st.info("No activation data for the selected filters."); return
    act = act.merge(accounts[["AccountId", "Market", "Segment"]], on="AccountId", how="left")
    m = act.groupby(month_key(act["CreatedDate"])).agg(
        Accounts=("AccountId", "size"), Activated=("IsActivatedDax", "sum"),
        TTV=("TimeToValueDax", "mean"))
    m["Rate"] = m["Activated"] / m["Accounts"]
    c1, c2 = st.columns(2)
    with c1:
        show(line_chart(m.index.tolist(), {"Activated accounts": m["Activated"].tolist()},
                        "Activated accounts by signup month"))
    with c2:
        show(bar_chart(m.index.tolist(), m["Rate"].round(4).tolist(),
                       "Activation rate by signup month", pct=True))
    by_market = act.groupby("Market").agg(
        Accounts=("AccountId", "size"), Activated=("IsActivatedDax", "sum"),
        TTV=("TimeToValueDax", "mean"))
    by_market["Rate"] = by_market["Activated"] / by_market["Accounts"]
    with st.expander("Activation detail by market"):
        st.dataframe(by_market.reset_index(), hide_index=True)


def health(d, s) -> None:
    act, accounts, events = d["activation"], d["accounts"], d["events"]
    if events.empty:
        st.info("No events for the selected filters."); return
    m = events.groupby(month_key(events["EventDate"]))["AccountId"].nunique()
    show(line_chart(m.index.tolist(), {"Active accounts": m.tolist()}, "Active accounts over time"))
    joined = act.merge(accounts[["AccountId", "Market", "Segment"]], on="AccountId", how="left")
    funnel = {
        "Accounts created": len(joined),
        "Core event (14d)": int((joined["CoreEventsInFirst14Days"] > 0).sum()),
        "Deal created (14d)": int((joined["DealsInFirst14Days"] > 0).sum()),
        "Activated (either)": int(joined["IsActivatedDax"].sum()),
        "Activated (both)": int(joined["IsActivated"].sum()),
    }
    show(bar_chart(list(funnel), list(funnel.values()), "Activation funnel", horizontal=True))
    active_ids = set(events["AccountId"].dropna())
    at_risk = joined[(~joined["IsActivatedDax"].fillna(False)) & joined["AccountId"].isin(active_ids)]
    table = at_risk[["AccountId", "Market", "Segment", "CreatedDate",
                     "CoreEventsInFirst14Days", "DealsInFirst14Days"]].head(200)
    with st.expander(f"At-risk accounts (active but not activated): {len(at_risk)}"):
        st.dataframe(table, hide_index=True, height=420)


def main() -> None:
    db = ensure_lakehouse()
    tables = load_tables(db)
    accounts = tables["dim_accounts"]
    years = ["All"] + sorted({d.year for d in pd.to_datetime(accounts["CreatedDate"], errors="coerce").dropna()})
    markets = ["All"] + sorted(accounts["Market"].dropna().unique().tolist())
    segments = ["All"] + sorted(accounts["Segment"].dropna().unique().tolist())
    categories = ["All"] + sorted(tables["fact_product_events"]["EventCategory"].dropna().unique().tolist())

    with st.sidebar:
        st.header("Filters")
        year = st.selectbox("Year", years)
        market = st.selectbox("Market", markets)
        segment = st.selectbox("Segment", segments)
        category = st.selectbox("Event category", categories)
        st.divider()
        page = st.radio("Report page", ["Executive Overview", "Product Usage & Adoption",
                                        "Activation & Time-to-Value", "Activation Funnel & Health"])
        st.caption("Data is rebuilt from data/source/ on first run.")

    d = apply_filters(tables, year, market, segment, category)
    s = summarize(d)

    cards = st.columns(4)
    cards[0].metric("Accounts", f"{s['accounts']:,}", border=True)
    cards[1].metric("Product events", f"{s['events']:,}", help=f"{s['users']:,} unique users", border=True)
    cards[2].metric("Deals created", f"{s['deals']:,}", help=f"{s['won_rate']:.1%} won", border=True)
    cards[3].metric("Activation rate", f"{s['activation_rate']:.1%}",
                    help=f"{s['activated']:,} accounts meet the strict 14-day activation rule", border=True)
    st.write("")

    if page == "Executive Overview":
        overview(d, s)
    elif page == "Product Usage & Adoption":
        st.caption(f"Active accounts: {s['active_accounts']:,} · Events per active account: {s['events_per_active']:.1f}")
        usage(d, s)
    elif page == "Activation & Time-to-Value":
        st.caption(
            f"Strict: {s['activated']:,} accounts ({s['activation_rate']:.1%}) · "
            f"Dashboard: {s['activated_dax']:,} ({s['activation_rate_dax']:.1%}) · "
            f"Average time to value: {s['ttv']:.1f} days"
        )
        activation(d, s)
    else:
        st.caption(f"Active L14: {s['last14']:,} · Active L30: {s['last30']:,} · Inactive: {s['inactive']:,}")
        health(d, s)


if __name__ == "__main__":
    main()
