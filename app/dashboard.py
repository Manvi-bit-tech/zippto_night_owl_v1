import json
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

st.set_page_config(
    page_title="Zippto Night Owl Dashboard",
    page_icon="🦉",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ---------------------------------------------------------------------------
# 1. Data Loading & Cleaning (M1 Logic)
# ---------------------------------------------------------------------------
@st.cache_data
def load_data():
    with open("data/cost_sheet.json", "r") as f:
        cs = json.load(f)

    orders = pd.read_csv("data/orders.csv")
    cost_rider = pd.read_csv("data/cost_rider_by_hour.csv")
    stores = pd.read_csv("data/stores.csv")
    exp = pd.read_csv("data/experiment_assignment.csv")

    # Deduplicate & remove test orders
    df = orders.drop_duplicates().drop_duplicates(subset=["order_id"], keep="first").copy()
    df = df[~df["is_test"]].copy()

    # Standardize city names
    # city_map = {
    #     "Bengaluru": "Bengaluru", "bengaluru": "Bengaluru", "Bangalore": "Bengaluru", "BLR": "Bengaluru",
    #     "Mumbai": "Mumbai", "Bombay": "Mumbai", "mumbai": "Mumbai",
    #     "Gurugram": "Gurugram", "Gurgaon": "Gurugram", "gurugram": "Gurugram",
    #     "Hyderabad": "Hyderabad", "hyderabad": "Hyderabad", "Hyd": "Hyderabad",
    # }
    # df["city_clean"] = df["city"].map(city_map)
    city_map = {
        "bengaluru": "Bengaluru", "bangalore": "Bengaluru", "blr": "Bengaluru",
        "mumbai": "Mumbai", "bombay": "Mumbai",
        "gurugram": "Gurugram", "gurgaon": "Gurugram",
        "hyderabad": "Hyderabad", "hyd": "Hyderabad",
    }
    df["city_clean"] = (df["city"].astype(str).str.strip().str.lower().map(city_map).fillna(df["city"].astype(str).str.strip()))

    # Standardize timestamps to IST (+05:30)
    is_utc = df["source_system"] == "legacy_pos"
    ts_ist = pd.Series(pd.NaT, index=df.index, dtype="datetime64[ns]")
    ts_ist.loc[is_utc] = (
        pd.to_datetime(df.loc[is_utc, "created_at"], utc=True)
        .dt.tz_convert("Asia/Kolkata")
        .dt.tz_localize(None)
    )
    ts_ist.loc[~is_utc] = pd.to_datetime(df.loc[~is_utc, "created_at"])
    df["created_at_ist"] = ts_ist
    df["date_ist"] = df["created_at_ist"].dt.date
    df["hour_ist"] = df["created_at_ist"].dt.hour

    # Hour bands
    def hour_band(h):
        if 0 <= h < 4:
            return "Night (00-04)"
        elif 4 <= h < 10:
            return "Morning (04-10)"
        elif 10 <= h < 16:
            return "Afternoon (10-16)"
        elif 16 <= h < 20:
            return "Evening (16-20)"
        return "Late Eve (20-24)"

    df["hour_band"] = df["hour_ist"].apply(hour_band)
    df["is_night"] = (df["hour_ist"] >= 0) & (df["hour_ist"] < 4)

    # Weeks relative to launch (2026-09-28)
    launch_date = pd.to_datetime("2026-09-28").date()
    df["is_post"] = df["date_ist"] >= launch_date
    days_diff = (pd.to_datetime(df["date_ist"]) - pd.to_datetime(launch_date)).dt.days
    df["week_num"] = np.where(days_diff >= 0, (days_diff // 7) + 1, (days_diff // 7))
    df["week_label"] = np.where(
        df["week_num"] > 0,
        "Post W" + df["week_num"].astype(int).astype(str),
        "Pre W" + (df["week_num"].astype(int) + 9).astype(str),
    )

    # Delivered orders for KPIs & economics
    deliv = df[df["status"] == "DELIVERED"].copy()
    deliv = deliv.merge(cost_rider, left_on="hour_ist", right_on="hour", how="left")
    deliv = deliv.merge(stores[["store_id", "night_enabled"]], on="store_id", how="left")
    deliv = deliv.merge(exp[["customer_id", "experiment_group"]], on="customer_id", how="left")

    gm_rate = cs["gross_margin_on_goods"]
    pack_cost = cs["packaging_cost_per_order"]
    night_store_cost = cs["night_store_cost_per_store_per_night_inr"]

    deliv["net_revenue"] = gm_rate * (deliv["gmv"] - deliv["discount"]) + deliv["delivery_fee"]
    deliv["cm1"] = deliv["net_revenue"] - deliv["rider_cost_per_order"] - pack_cost
    deliv["on_time"] = deliv["delivered_minutes"] <= deliv["promised_minutes"]

    # Allocate night store cost across that store-night's delivered orders
    is_night_store = deliv["is_night"] & (deliv["night_enabled"] == True)
    deliv["store_night_orders"] = (
        deliv[is_night_store].groupby(["store_id", "date_ist"])["order_id"].transform("count")
    )
    deliv["night_store_cost_alloc"] = np.where(
        is_night_store, night_store_cost / deliv["store_night_orders"], 0.0
    )
    deliv["cm2"] = deliv["cm1"] - deliv["night_store_cost_alloc"]

    return deliv, exp, stores, cs


deliv, exp, stores, cs = load_data()

# ---------------------------------------------------------------------------
# 2. Sidebar Filters
# ---------------------------------------------------------------------------
st.sidebar.title("🦉 Zippto Night Owl")
st.sidebar.caption("Filter across City, Hour Band, Week, and Experiment Group")

all_cities = sorted(deliv["city_clean"].dropna().unique())
sel_cities = st.sidebar.multiselect("City", all_cities, default=all_cities)

band_order = [
    "Night (00-04)",
    "Morning (04-10)",
    "Afternoon (10-16)",
    "Evening (16-20)",
    "Late Eve (20-24)",
]
sel_bands = st.sidebar.multiselect("Hour Band", band_order, default=band_order)

week_options = sorted(deliv["week_label"].unique(), key=lambda x: (0 if "Pre" in x else 1, int(x.split("W")[1])))
sel_weeks = st.sidebar.multiselect("Week", week_options, default=[w for w in week_options if "Post" in w])

exp_groups = sorted(deliv["experiment_group"].dropna().unique())
sel_groups = st.sidebar.multiselect("Experiment Group", exp_groups, default=exp_groups)

# Filtered dataframe
fdf = deliv[
    deliv["city_clean"].isin(sel_cities)
    & deliv["hour_band"].isin(sel_bands)
    & deliv["week_label"].isin(sel_weeks)
    & deliv["experiment_group"].isin(sel_groups)
].copy()

# ---------------------------------------------------------------------------
# 3. Header & Top KPI Cards
# ---------------------------------------------------------------------------
st.title("Zippto Night Owl — Unit Economics & Experiment Dashboard")
st.markdown(
    "Analyzing **delivered orders (IST)** across 4 cities, comparing **midnight–4 AM** economics "
    "and the **free delivery vs. control** A/B test."
)

if fdf.empty:
    st.warning("No orders match the current filter selection. Adjust the sidebar filters.")
    st.stop()

total_orders = len(fdf)
total_gmv = fdf["gmv"].sum()
aov = fdf["gmv"].mean()
cm1_per_ord = fdf["cm1"].mean()
cm2_per_ord = fdf["cm2"].mean()
on_time_pct = fdf["on_time"].mean() * 100
cust_counts = fdf.groupby("customer_id")["order_id"].count()
repeat_rate = (cust_counts >= 2).mean() * 100

k1, k2, k3, k4, k5, k6 = st.columns(6)
k1.metric("Orders", f"{total_orders:,}")
k2.metric("GMV", f"₹{total_gmv / 1e6:.2f}M")
k3.metric("AOV", f"₹{aov:,.0f}")
k4.metric("CM2 / Order", f"₹{cm2_per_ord:,.2f}", delta=f"CM1: ₹{cm1_per_ord:,.2f}")
k5.metric("Repeat Rate", f"{repeat_rate:.1f}%")
k6.metric("On-Time %", f"{on_time_pct:.1f}%")

st.divider()

# ---------------------------------------------------------------------------
# 4. Tabs: Unit Economics | City × Hour Heatmap | Experiment & Novelty | Raw Drill-down
# ---------------------------------------------------------------------------
tab1, tab2, tab3, tab4, tab5 = st.tabs([
    "💰 Unit Economics Waterfall",
    "🗺️ City × Hour Heatmap",
    "🧪 Experiment & Novelty Effect",
    "🔎 Data Drill-Down",
    "💬 Ask the Data"
])

with tab1:
    st.subheader("Per-Order Contribution Margin Waterfall")
    avg_gm = (cs["gross_margin_on_goods"] * (fdf["gmv"] - fdf["discount"])).mean()
    avg_fee = fdf["delivery_fee"].mean()
    avg_rider = -fdf["rider_cost_per_order"].mean()
    avg_pack = -cs["packaging_cost_per_order"]
    avg_night_store = -fdf["night_store_cost_alloc"].mean()
    final_cm2 = avg_gm + avg_fee + avg_rider + avg_pack + avg_night_store

    fig_wf = go.Figure(
        go.Waterfall(
            orientation="v",
            measure=["relative", "relative", "relative", "relative", "relative", "total"],
            x=[
                "Gross Margin (22%)",
                "Delivery Fee",
                "Rider Cost",
                "Packaging",
                "Night Store Alloc",
                "CM2 / Order",
            ],
            y=[avg_gm, avg_fee, avg_rider, avg_pack, avg_night_store, final_cm2],
            text=[
                f"₹{avg_gm:.1f}",
                f"₹{avg_fee:.1f}",
                f"₹{avg_rider:.1f}",
                f"₹{avg_pack:.1f}",
                f"₹{avg_night_store:.1f}",
                f"₹{final_cm2:.1f}",
            ],
            textposition="outside",
            connector={"line": {"color": "rgb(120, 120, 120)"}},
            decreasing={"marker": {"color": "#EF553B"}},
            increasing={"marker": {"color": "#00CC96"}},
            totals={"marker": {"color": "#636EFA"}},
        )
    )
    y_min = min(0, final_cm2 * 1.35)
    y_max = (avg_gm + avg_fee) * 1.18
    # fig_wf.update_layout(height=420, yaxis_title="INR per Order")
    fig_wf.update_layout(
        height=440,
        yaxis_title="INR per Order",
        margin=dict(t=45, b=40),
        yaxis_range=[y_min, y_max],
    )
    st.plotly_chart(fig_wf, use_container_width=True)

    st.markdown("**Breakdown by City**")
    city_tbl = (
        fdf.groupby("city_clean")
        .agg(
            Orders=("order_id", "count"),
            GMV=("gmv", "sum"),
            AOV=("gmv", "mean"),
            Net_Rev=("net_revenue", "mean"),
            CM1_per_Ord=("cm1", "mean"),
            CM2_per_Ord=("cm2", "mean"),
            On_Time_Pct=("on_time", lambda x: x.mean() * 100),
        )
        .round(2)
        .sort_values("CM2_per_Ord", ascending=False)
    )
    st.dataframe(city_tbl, use_container_width=True)

with tab2:
    st.subheader("CM2 per Order: City × Hour Band")
    piv = fdf.pivot_table(
        index="city_clean", columns="hour_band", values="cm2", aggfunc="mean"
    )
    cols_present = [b for b in band_order if b in piv.columns]
    piv = piv[cols_present]
    fig_hm = px.imshow(
        piv,
        text_auto=".1f",
        aspect="auto",
        color_continuous_scale="RdYlGn",
        labels=dict(x="Hour Band (IST)", y="City", color="CM2 / Order (₹)"),
    )
    fig_hm.update_layout(height=400)
    st.plotly_chart(fig_hm, use_container_width=True)

with tab3:
    st.subheader("Experiment Readout & Week-over-Week Novelty Effect (Night 00–04 IST)")
    night_post = deliv[deliv["is_post"] & deliv["is_night"] & deliv["city_clean"].isin(sel_cities)].copy()
    if night_post.empty:
        st.info("No post-launch night orders in the selected cities.")
    else:
        n_treat = (exp["experiment_group"] == "free_delivery").sum()
        n_ctrl = (exp["experiment_group"] == "control").sum()
        wow = (
            night_post.groupby(["week_num", "experiment_group"])
            .agg(orders=("order_id", "count"), cm1_per_ord=("cm1", "mean"), cm2_per_ord=("cm2", "mean"))
            .reset_index()
        )
        wow_rows = []
        for w in sorted(wow["week_num"].unique()):
            wt = wow[(wow["week_num"] == w) & (wow["experiment_group"] == "free_delivery")]
            wc = wow[(wow["week_num"] == w) & (wow["experiment_group"] == "control")]
            if len(wt) and len(wc):
                to, co = wt["orders"].values[0], wc["orders"].values[0]
                lift = ((to / n_treat) - (co / n_ctrl)) / (co / n_ctrl) * 100
                wow_rows.append(
                    {
                        "Week": f"W{int(w)}",
                        "Treat Orders": to,
                        "Ctrl Orders": co,
                        "Order Lift (%)": round(lift, 2),
                        "Treat CM1/Ord": round(wt["cm1_per_ord"].values[0], 2),
                        "Ctrl CM1/Ord": round(wc["cm1_per_ord"].values[0], 2),
                    }
                )
        wow_df = pd.DataFrame(wow_rows)
        fig_nov = px.line(
            wow_df,
            x="Week",
            y="Order Lift (%)",
            markers=True,
            title="Normalized Night Order Lift % (Free Delivery vs. Control)",
        )
        fig_nov.add_hline(y=0, line_dash="dash", line_color="red")
        fig_nov.update_layout(height=380)
        st.plotly_chart(fig_nov, use_container_width=True)
        st.dataframe(wow_df, use_container_width=True)

with tab4:
    st.subheader("Drill-Down: City → Store → Orders")

    def summarise(data, by):
        t = data.groupby(by).agg(
            Orders=("order_id", "count"),
            GMV=("gmv", "sum"),
            AOV=("gmv", "mean"),
            CM2_per_Order=("cm2", "mean"),
            On_Time_Pct=("on_time", "mean"),
        )
        per_customer = data.groupby([by, "customer_id"]).size()
        t["Repeat_Rate_Pct"] = per_customer.ge(2).groupby(level=0).mean() * 100
        t["On_Time_Pct"] *= 100
        return t.round(2).sort_values("CM2_per_Order")

    st.markdown("**1. Cities**")
    st.dataframe(summarise(fdf, "city_clean"), use_container_width=True)

    city = st.selectbox("Choose a city", sorted(fdf["city_clean"].unique()))
    city_df = fdf[fdf["city_clean"] == city]
    st.markdown(f"**2. Stores in {city}**")
    st.dataframe(summarise(city_df, "store_id"), use_container_width=True)

    store = st.selectbox("Choose a store", sorted(city_df["store_id"].unique()))
    store_df = city_df[city_df["store_id"] == store].sort_values("created_at_ist", ascending=False)
    st.markdown(f"**3. Latest 100 of {len(store_df):,} orders at {store}**")
    show_cols = ["order_id", "created_at_ist", "hour_band", "experiment_group",
                 "gmv", "discount", "delivery_fee", "cm1", "cm2", "on_time"]
    st.dataframe(store_df[show_cols].head(100), use_container_width=True)

with tab5:
    st.subheader("Ask the Data (Instant Local Q&A)")
    st.caption(
        "Try: 'total orders', 'aov', 'cm2 by city', 'night vs day', "
        "'on time', 'repeat rate', or 'worst city'"
    )
    user_q = st.text_input("Ask a question about the filtered data:")
    if user_q:
        q = user_q.lower()
        if "cm2 by city" in q or "margin by city" in q:
            res = fdf.groupby("city_clean")[["cm1", "cm2"]].mean().round(2).sort_values("cm2")
            st.dataframe(res, use_container_width=True)
        elif "worst city" in q or "most negative" in q:
            s = fdf.groupby("city_clean")["cm2"].mean().sort_values()
            st.success(f"Most negative CM2/order city in current filter: **{s.index[0]}** (₹{s.iloc[0]:.2f}/order)")
        elif "night vs day" in q or "day vs night" in q:
            res = fdf.groupby("is_night").agg(
                Orders=("order_id", "count"),
                AOV=("gmv", "mean"),
                CM1=("cm1", "mean"),
                CM2=("cm2", "mean"),
                On_Time_Pct=("on_time", lambda x: x.mean() * 100),
            ).round(2)
            res.index = ["Day" if not i else "Night" for i in res.index]
            st.dataframe(res, use_container_width=True)
        elif "aov" in q:
            st.info(f"Filtered AOV: **₹{fdf['gmv'].mean():,.2f}**")
        elif "on time" in q or "on-time" in q:
            st.info(f"Filtered On-Time %: **{fdf['on_time'].mean() * 100:.2f}%**")
        elif "repeat" in q:
            rr = (fdf.groupby("customer_id")["order_id"].count() >= 2).mean() * 100
            st.info(f"Filtered Repeat Rate: **{rr:.2f}%**")
        elif "orders" in q or "count" in q:
            st.info(f"Filtered Delivered Orders: **{len(fdf):,}**")
        else:
            st.warning("Try asking about: total orders, AOV, CM2 by city, night vs day, worst city, on-time %, or repeat rate.")