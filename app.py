import streamlit as st
import pandas as pd
import plotly.express as px

from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL

st.set_page_config(
    page_title="Earthquake Monitoring",
    page_icon="🌍",
    layout="wide"
)

st.title("🌍 Global Earthquake Monitoring Dashboard")
st.caption(
    "USGS API → PySpark → Supabase PostgreSQL → Streamlit Cloud"
)


@st.cache_resource
def get_engine():
    cfg = st.secrets["database"]

    url = URL.create(
        drivername="postgresql+psycopg2",
        username=cfg["user"],
        password=cfg["password"],
        host=cfg["host"],
        port=int(cfg["port"]),
        database=cfg["dbname"],
        query={"sslmode": "require"}
    )

    return create_engine(url, pool_pre_ping=True)


@st.cache_data(ttl=60)
def load_data():
    engine = get_engine()

    with engine.connect() as conn:
        df_clean = pd.read_sql(
            text("""
                SELECT * FROM public.earthquakes_clean
                ORDER BY event_time DESC
            """),
            conn
        )

        df_summary = pd.read_sql(
            text("""
                SELECT * FROM public.earthquakes_summary
                ORDER BY total_events DESC
            """),
            conn
        )

    return df_clean, df_summary


if st.button("🔄 Refresh Data from Supabase"):
    load_data.clear()

df_clean, df_summary = load_data()

# Filter sidebar
st.sidebar.header("Filter Data")

min_mag = st.sidebar.slider(
    "Minimum Magnitude", 0.0, 8.0, 2.0, 0.5
)

magnitude_options = [
    "Minor", "Light", "Moderate", "Strong"
]

selected_categories = st.sidebar.multiselect(
    "Magnitude Category",
    magnitude_options,
    default=magnitude_options
)

search_place = st.sidebar.text_input(
    "Search Location (e.g., Alaska, Japan)"
)

# Kategori magnitudo
df_clean["magnitude_category"] = pd.cut(
    df_clean["magnitude"],
    bins=[-float("inf"), 3.0, 4.0, 5.0, float("inf")],
    labels=["Minor", "Light", "Moderate", "Strong"],
    right=False
)

# Filter data
filtered = df_clean[
    (df_clean["magnitude"] >= min_mag) &
    (df_clean["magnitude_category"].isin(selected_categories))
].copy()

if search_place:
    filtered = filtered[
        filtered["place"].str.contains(
            search_place,
            case=False,
            na=False
        )
    ]

# KPI
c1, c2, c3, c4 = st.columns(4)

c1.metric("Total Events", len(filtered))

c2.metric(
    "Average Magnitude",
    f"{filtered['magnitude'].mean():.2f}"
    if len(filtered) else "0.00"
)

c3.metric(
    "Max Magnitude",
    f"{filtered['magnitude'].max():.2f}"
    if len(filtered) else "0.00"
)

c4.metric(
    "Tsunami Alerts",
    int(filtered["tsunami"].fillna(0).sum())
    if len(filtered) else 0
)

# Grafik magnitudo
col_left, col_right = st.columns([1, 1.3])

with col_left:
    st.subheader("Events by Magnitude Category")

    fig_bar = px.bar(
        df_summary,
        x="magnitude_category",
        y="total_events",
        color="magnitude_category",
        text="total_events"
    )

    st.plotly_chart(
        fig_bar,
        use_container_width=True
    )

# Peta gempa
with col_right:
    st.subheader("Earthquake Epicenter Map")

    if len(filtered) > 0:
        st.map(
            filtered.rename(
                columns={
                    "latitude": "lat",
                    "longitude": "lon"
                }
            )
        )
    else:
        st.info("No earthquake data available.")

# Grafik distribusi kedalaman
st.subheader("Earthquake Depth Distribution")

depth_data = filtered.dropna(
    subset=["depth_km", "magnitude"]
)

if len(depth_data) > 0:
    fig_depth = px.histogram(
        depth_data,
        x="depth_km",
        color="magnitude_category",
        nbins=30,
        title="Distribution of Earthquake Depth",
        labels={
            "depth_km": "Depth (km)",
            "count": "Number of Events"
        }
    )

    st.plotly_chart(
        fig_depth,
        use_container_width=True
    )
else:
    st.info("No depth data available.")

# Tabel data
st.subheader("Cleaned Earthquake Records")

st.dataframe(
    filtered,
    use_container_width=True
)
