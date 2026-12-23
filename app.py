from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

st.set_page_config(page_title="Cold chain door dashboard", page_icon="❄️", layout="wide")
COLORS = {"Frozen": "#2563eb", "Chilled": "#0d9488"}


@st.cache_data
def load_data():
    df = pd.read_csv(Path(__file__).parent / "data.csv", parse_dates=["time"])
    df["date"] = df["time"].dt.date
    df["temp_rise_c"] = (df["temp_after_c"] - df["temp_before_c"]).round(1)
    # Assumption: a starting temperature below -5 °C means frozen cargo
    df["zone"] = df["temp_before_c"].lt(-5).map({True: "Frozen", False: "Chilled"})
    return df.sort_values("time")


df = load_data()

st.title("Cold chain door openings")
st.caption("Heat lost each time the truck door opens at a delivery stop.")

with st.sidebar:
    st.header("Filters")
    first, last = df["date"].min(), df["date"].max()
    dates = st.date_input("Date range", (first, last), min_value=first, max_value=last)
    zones = st.multiselect("Zone", list(COLORS), default=list(COLORS))
    all_stops = sorted(df["stop"].unique())
    stops = st.multiselect("Stops", all_stops, default=all_stops)

start, end = dates if len(dates) == 2 else (dates[0], dates[0])
view = df[df["date"].between(start, end) & df["zone"].isin(zones) & df["stop"].isin(stops)]
if view.empty:
    st.info("No door openings match these filters. Widen the date range or add a stop.")
    st.stop()

c1, c2, c3, c4 = st.columns(4)
c1.metric("Door openings", len(view))
c2.metric("Total heat loss", f"{view['heat_loss_kwh'].sum():.1f} kWh")
c3.metric("Average door time", f"{view['duration_sec'].mean():.0f} s")
c4.metric("Average temperature rise", f"{view['temp_rise_c'].mean():.1f} °C")

daily = view.groupby(["date", "zone"], as_index=False)["heat_loss_kwh"].sum()
st.subheader("Daily heat loss")
st.plotly_chart(
    px.bar(daily, x="date", y="heat_loss_kwh", color="zone", color_discrete_map=COLORS,
           labels={"date": "", "heat_loss_kwh": "kWh", "zone": "Zone"}),
    width="stretch",
)

left, right = st.columns(2)
with left:
    st.subheader("Heat loss by stop")
    by_stop = view.groupby("stop", as_index=False)["heat_loss_kwh"].sum().sort_values("heat_loss_kwh")
    st.plotly_chart(
        px.bar(by_stop, x="heat_loss_kwh", y="stop", orientation="h",
               labels={"heat_loss_kwh": "kWh", "stop": ""}),
        width="stretch",
    )
with right:
    st.subheader("Door time and temperature rise")
    st.plotly_chart(
        px.scatter(view, x="duration_sec", y="temp_rise_c", color="zone",
                   color_discrete_map=COLORS, hover_data=["stop", "time"],
                   labels={"duration_sec": "Door open (s)", "temp_rise_c": "Rise (°C)", "zone": "Zone"}),
        width="stretch",
    )

st.subheader("All door openings")
table = view.drop(columns="date")
st.dataframe(table, hide_index=True, width="stretch")
st.download_button("Download filtered CSV", table.to_csv(index=False), "door_openings.csv", "text/csv")
