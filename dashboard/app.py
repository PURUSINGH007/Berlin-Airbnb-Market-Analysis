import pandas as pd
import numpy as np
import streamlit as st
import plotly.express as px


# ---------------------------------------------------------
# PAGE CONFIGURATION
# ---------------------------------------------------------

st.set_page_config(
    page_title="Berlin Airbnb Dashboard",
    page_icon="🏠",
    layout="wide",
    initial_sidebar_state="expanded"
)


# ---------------------------------------------------------
# LOAD AND CLEAN DATA
# ---------------------------------------------------------

@st.cache_data
def load_data():
    file_path = "data/Airbnb Berlin.csv"

    df = pd.read_csv(file_path, low_memory=False)

    # Clean price
    df["Price"] = (
        df["Price"]
        .astype(str)
        .str.replace(r"[$€,]", "", regex=True)
        .str.strip()
    )

    df["Price"] = pd.to_numeric(
        df["Price"],
        errors="coerce"
    )

    # Convert date columns
    date_columns = [
        "Host Since",
        "First Review",
        "Last Review",
        "review_date"
    ]

    for col in date_columns:
        df[col] = pd.to_datetime(
            df[col],
            errors="coerce"
        )

    # Create listing-level dataset
    listings = (
        df.drop_duplicates(subset="Listing ID")
        .copy()
    )

    # Remove rows missing essential values
    listings = listings.dropna(
        subset=[
            "Price",
            "Room Type",
            "Property Type",
            "Overall Rating",
            "Bedrooms",
            "Bathrooms",
            "Latitude",
            "Longitude"
        ]
    )

    # Remove price outliers using IQR
    q1 = listings["Price"].quantile(0.25)
    q3 = listings["Price"].quantile(0.75)
    iqr = q3 - q1

    lower_limit = q1 - 1.5 * iqr
    upper_limit = q3 + 1.5 * iqr

    listings = listings[
        listings["Price"].between(
            lower_limit,
            upper_limit
        )
    ].copy()

    # Host experience
    reference_date = listings[
        "Last Review"
    ].max()

    listings["Host Experience (Years)"] = (
        (
            reference_date -
            listings["Host Since"]
        ).dt.days / 365.25
    ).round(1)

    return df, listings


reviews_df, listings = load_data()


# ---------------------------------------------------------
# SIDEBAR FILTERS
# ---------------------------------------------------------

st.sidebar.title("Dashboard Filters")

room_types = sorted(
    listings["Room Type"]
    .dropna()
    .unique()
)

selected_room_types = st.sidebar.multiselect(
    "Select room type",
    options=room_types,
    default=room_types
)

neighbourhoods = sorted(
    listings["neighbourhood"]
    .dropna()
    .unique()
)

selected_neighbourhoods = st.sidebar.multiselect(
    "Select neighbourhood",
    options=neighbourhoods,
    default=neighbourhoods
)

minimum_price = int(listings["Price"].min())
maximum_price = int(listings["Price"].max())

selected_price = st.sidebar.slider(
    "Select nightly price range (€)",
    min_value=minimum_price,
    max_value=maximum_price,
    value=(minimum_price, maximum_price)
)


# ---------------------------------------------------------
# APPLY FILTERS
# ---------------------------------------------------------

filtered = listings[
    listings["Room Type"].isin(
        selected_room_types
    )
    &
    listings["neighbourhood"].isin(
        selected_neighbourhoods
    )
    &
    listings["Price"].between(
        selected_price[0],
        selected_price[1]
    )
].copy()


# ---------------------------------------------------------
# DASHBOARD HEADER
# ---------------------------------------------------------

st.title("🏠 Berlin Airbnb Market Dashboard")

st.write(
    """
    Explore Airbnb pricing, neighbourhood patterns, property
    characteristics, host performance and guest ratings across Berlin.
    """
)


# ---------------------------------------------------------
# KPI CARDS
# ---------------------------------------------------------

total_listings = filtered["Listing ID"].nunique()

average_price = filtered["Price"].mean()

median_price = filtered["Price"].median()

average_rating = filtered["Overall Rating"].mean()

superhost_share = (
    filtered["Is Superhost"]
    .eq("t")
    .mean() * 100
)

col1, col2, col3, col4, col5 = st.columns(5)

col1.metric(
    "Total Listings",
    f"{total_listings:,}"
)

col2.metric(
    "Average Price",
    f"€{average_price:,.0f}"
)

col3.metric(
    "Median Price",
    f"€{median_price:,.0f}"
)

col4.metric(
    "Average Rating",
    f"{average_rating:.1f}/100"
)

col5.metric(
    "Superhost Share",
    f"{superhost_share:.1f}%"
)


st.divider()


# ---------------------------------------------------------
# FIRST DASHBOARD VISUALS
# ---------------------------------------------------------

left_column, right_column = st.columns(2)

with left_column:

    room_price = (
        filtered.groupby(
            "Room Type",
            as_index=False
        )
        .agg(
            Median_Price=("Price", "median"),
            Listing_Count=("Listing ID", "count")
        )
        .sort_values(
            "Median_Price",
            ascending=False
        )
    )

    fig_room = px.bar(
        room_price,
        x="Room Type",
        y="Median_Price",
        text="Median_Price",
        title="Median Price by Room Type"
    )

    fig_room.update_traces(
        texttemplate="€%{text:.0f}",
        textposition="outside"
    )

    fig_room.update_layout(
        template="plotly_white",
        showlegend=False,
        xaxis_title="Room Type",
        yaxis_title="Median Nightly Price (€)"
    )

    st.plotly_chart(
        fig_room,
        width="stretch"
    )


with right_column:

    neighbourhood_price = (
        filtered.groupby(
            "neighbourhood",
            as_index=False
        )
        .agg(
            Average_Price=("Price", "mean"),
            Listing_Count=("Listing ID", "count")
        )
    )

    neighbourhood_price = (
        neighbourhood_price[
            neighbourhood_price[
                "Listing_Count"
            ] >= 20
        ]
        .nlargest(
            10,
            "Average_Price"
        )
        .sort_values(
            "Average_Price",
            ascending=True
        )
    )

    fig_neighbourhood = px.bar(
        neighbourhood_price,
        x="Average_Price",
        y="neighbourhood",
        orientation="h",
        text="Average_Price",
        title="Highest-Priced Neighbourhoods"
    )

    fig_neighbourhood.update_traces(
        texttemplate="€%{text:.0f}",
        textposition="outside"
    )

    fig_neighbourhood.update_layout(
        template="plotly_white",
        showlegend=False,
        xaxis_title="Average Nightly Price (€)",
        yaxis_title=""
    )

    st.plotly_chart(
        fig_neighbourhood,
        width="stretch"
    )
st.divider()

tab1, tab2, tab3, tab4 = st.tabs(
    [
        "Pricing Analysis",
        "Hosts & Ratings",
        "Neighbourhood Value",
        "Interactive Map"
    ]
)
with tab1:

    st.subheader("Pricing Analysis")

    col1, col2 = st.columns(2)

    with col1:

        property_price = (
            filtered
            .groupby("Property Type", as_index=False)
            .agg(
                Average_Price=("Price", "mean"),
                Listing_Count=("Listing ID", "count")
            )
        )

        property_price = (
            property_price[
                property_price["Listing_Count"] >= 20
            ]
            .nlargest(12, "Average_Price")
            .sort_values("Average_Price")
        )

        fig_property = px.bar(
            property_price,
            x="Average_Price",
            y="Property Type",
            orientation="h",
            text="Average_Price",
            title="Highest-Priced Property Types"
        )

        fig_property.update_traces(
            texttemplate="€%{text:.0f}",
            textposition="outside"
        )

        fig_property.update_layout(
            template="plotly_white",
            showlegend=False,
            xaxis_title="Average Nightly Price (€)",
            yaxis_title=""
        )

        st.plotly_chart(
            fig_property,
            width="stretch"
        )

    with col2:

        bedroom_price = (
            filtered
            .groupby("Bedrooms", as_index=False)
            .agg(
                Average_Price=("Price", "mean"),
                Listing_Count=("Listing ID", "count")
            )
        )

        bedroom_price = bedroom_price[
            bedroom_price["Listing_Count"] >= 20
        ]

        fig_bedrooms = px.line(
            bedroom_price,
            x="Bedrooms",
            y="Average_Price",
            markers=True,
            text="Average_Price",
            title="Price Increases with Bedroom Count"
        )

        fig_bedrooms.update_traces(
            texttemplate="€%{text:.0f}",
            textposition="top center"
        )

        fig_bedrooms.update_layout(
            template="plotly_white",
            xaxis_title="Number of Bedrooms",
            yaxis_title="Average Nightly Price (€)"
        )

        fig_bedrooms.update_xaxes(dtick=1)

        st.plotly_chart(
            fig_bedrooms,
            width="stretch"
        )

    fig_price_distribution = px.histogram(
        filtered,
        x="Price",
        color="Room Type",
        nbins=40,
        barmode="overlay",
        opacity=0.7,
        title="Price Distribution by Room Type"
    )

    fig_price_distribution.update_layout(
        template="plotly_white",
        xaxis_title="Nightly Price (€)",
        yaxis_title="Number of Listings",
        legend_title="Room Type"
    )

    st.plotly_chart(
        fig_price_distribution,
        width="stretch"
    )
with tab2:

    st.subheader("Hosts and Guest Ratings")

    host_data = filtered.copy()

    host_data["Host Type"] = host_data[
        "Is Superhost"
    ].map({
        "t": "Superhost",
        "f": "Regular Host"
    })

    col1, col2 = st.columns(2)

    with col1:

        superhost_summary = (
            host_data
            .dropna(subset=["Host Type"])
            .groupby("Host Type", as_index=False)
            .agg(
                Average_Price=("Price", "mean"),
                Listing_Count=("Listing ID", "count")
            )
        )

        fig_superhost_price = px.bar(
            superhost_summary,
            x="Host Type",
            y="Average_Price",
            text="Average_Price",
            title="Average Price by Host Type"
        )

        fig_superhost_price.update_traces(
            texttemplate="€%{text:.0f}",
            textposition="outside"
        )

        fig_superhost_price.update_layout(
            template="plotly_white",
            showlegend=False,
            xaxis_title="",
            yaxis_title="Average Nightly Price (€)"
        )

        st.plotly_chart(
            fig_superhost_price,
            width="stretch"
        )

    with col2:

        superhost_rating = (
            host_data
            .dropna(subset=["Host Type"])
            .groupby("Host Type", as_index=False)
            .agg(
                Average_Rating=("Overall Rating", "mean"),
                Listing_Count=("Listing ID", "count")
            )
        )

        fig_superhost_rating = px.bar(
            superhost_rating,
            x="Host Type",
            y="Average_Rating",
            text="Average_Rating",
            title="Average Guest Rating by Host Type"
        )

        fig_superhost_rating.update_traces(
            texttemplate="%{text:.1f}",
            textposition="outside"
        )

        fig_superhost_rating.update_layout(
            template="plotly_white",
            showlegend=False,
            xaxis_title="",
            yaxis_title="Average Rating"
        )

        fig_superhost_rating.update_yaxes(
            range=[
                max(
                    0,
                    superhost_rating[
                        "Average_Rating"
                    ].min() - 2
                ),
                100
            ]
        )

        st.plotly_chart(
            fig_superhost_rating,
            width="stretch"
        )

    experience_rating = (
        host_data
        .dropna(
            subset=[
                "Host Experience (Years)",
                "Overall Rating"
            ]
        )
        .groupby(
            "Host Experience (Years)",
            as_index=False
        )
        .agg(
            Average_Rating=("Overall Rating", "mean"),
            Listing_Count=("Listing ID", "count")
        )
    )

    experience_rating = experience_rating[
        experience_rating["Listing_Count"] >= 20
    ]

    fig_experience = px.scatter(
        experience_rating,
        x="Host Experience (Years)",
        y="Average_Rating",
        size="Listing_Count",
        hover_data=["Listing_Count"],
        title="Host Experience and Guest Ratings"
    )

    fig_experience.update_layout(
        template="plotly_white",
        xaxis_title="Host Experience (Years)",
        yaxis_title="Average Guest Rating"
    )

    st.plotly_chart(
        fig_experience,
        width="stretch"
    )
with tab3:

    st.subheader("Neighbourhood Value Analysis")

    value_data = (
        filtered
        .groupby("neighbourhood", as_index=False)
        .agg(
            Average_Price=("Price", "mean"),
            Average_Rating=("Overall Rating", "mean"),
            Listing_Count=("Listing ID", "count")
        )
    )

    value_data = value_data[
        value_data["Listing_Count"] >= 20
    ].copy()

    fig_value = px.scatter(
        value_data,
        x="Average_Price",
        y="Average_Rating",
        size="Listing_Count",
        color="Average_Rating",
        hover_name="neighbourhood",
        hover_data={
            "Average_Price": ":.2f",
            "Average_Rating": ":.2f",
            "Listing_Count": True
        },
        title="Neighbourhoods Combining Price and Guest Satisfaction"
    )

    fig_value.update_layout(
        template="plotly_white",
        xaxis_title="Average Nightly Price (€)",
        yaxis_title="Average Guest Rating"
    )

    st.plotly_chart(
        fig_value,
        width="stretch"
    )

    value_data["Value Score"] = (
        value_data["Average_Rating"] /
        value_data["Average_Price"]
    ) * 100

    best_value = (
        value_data
        .nlargest(10, "Value Score")
        .sort_values("Value Score")
    )

    fig_value_ranking = px.bar(
        best_value,
        x="Value Score",
        y="neighbourhood",
        orientation="h",
        text="Value Score",
        title="Top Neighbourhoods by Value Score"
    )

    fig_value_ranking.update_traces(
        texttemplate="%{text:.1f}",
        textposition="outside"
    )

    fig_value_ranking.update_layout(
        template="plotly_white",
        showlegend=False,
        xaxis_title="Rating-to-Price Value Score",
        yaxis_title=""
    )

    st.plotly_chart(
        fig_value_ranking,
        width="stretch"
    )
with tab4:

    st.subheader("Geographic Distribution of Berlin Listings")

    map_sample = filtered[
        [
            "Latitude",
            "Longitude",
            "Listing Name",
            "Price",
            "Room Type",
            "Property Type",
            "Overall Rating",
            "neighbourhood"
        ]
    ].dropna().copy()

    max_map_points = min(
        5000,
        len(map_sample)
    )

    if len(map_sample) > max_map_points:
        map_sample = map_sample.sample(
            n=max_map_points,
            random_state=42
        )

    fig_map = px.scatter_mapbox(
        map_sample,
        lat="Latitude",
        lon="Longitude",
        color="Price",
        size="Price",
        hover_name="Listing Name",
        hover_data={
            "neighbourhood": True,
            "Room Type": True,
            "Property Type": True,
            "Price": ":.0f",
            "Overall Rating": ":.1f",
            "Latitude": False,
            "Longitude": False
        },
        zoom=9.5,
        height=720,
        color_continuous_scale="Viridis",
        title="Airbnb Price Distribution Across Berlin"
    )

    fig_map.update_layout(
        mapbox_style="open-street-map",
        margin=dict(l=0, r=0, t=60, b=0)
    )

    st.plotly_chart(
        fig_map,
        width="stretch"
    )

    st.caption(
        "The map displays up to 5,000 listings to maintain dashboard performance."
    )

