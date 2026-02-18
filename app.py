import pandas as pd
import geopandas as gpd
import streamlit as st
import plotly.express as px
from shapely.geometry import Point
import folium
from streamlit_folium import st_folium

st.set_page_config(layout="wide")
st.title("Dashboard de Congestión - TransMilenio")

# -------------------------
# CARGA DE DATOS
# -------------------------
@st.cache_data
def load_data():
    estaciones = pd.read_csv("/content/sample_data/Estaciones_Troncales_de_TRANSMILENIO.csv")
    salidas = pd.read_csv("/content/sample_data/salidasTransmilenio.csv")
    transacciones = pd.read_csv("/content/sample_data/transmilenio.csv")

    return estaciones, salidas, transacciones

estaciones, salidas, transacciones = load_data()

# -------------------------
# PROCESAMIENTO GEOGRÁFICO
# -------------------------
geometry = [Point(xy) for xy in zip(estaciones.X, estaciones.Y)]
gdf = gpd.GeoDataFrame(estaciones, geometry=geometry, crs="EPSG:3116")
gdf = gdf.to_crs(epsg=4326)

# -------------------------
# PROCESAMIENTO FLUJO
# -------------------------
salidas_group = salidas.groupby("Estacion")[["Entradas_E","Salidas_S"]].sum()
salidas_group["total_mov"] = salidas_group["Entradas_E"] + salidas_group["Salidas_S"]

df = estaciones.merge(
    salidas_group,
    left_on="nom_est",
    right_on="Estacion",
    how="left"
)

df["total_mov"] = df["total_mov"].fillna(0)

df["cap_total"] = df["cap_biart"].fillna(0) + df["cap_art"].fillna(0)

df["indice_congestion"] = df.apply(
    lambda row: row["total_mov"]/row["cap_total"]
    if row["cap_total"] > 0 else 0,
    axis=1
)

# -------------------------
# FILTROS
# -------------------------
st.sidebar.header("Filtros")

min_cong = st.sidebar.slider(
    "Filtrar por índice mínimo de congestión",
    0.0, 2.0, 0.0
)

df_filtered = df[df["indice_congestion"] >= min_cong]

# -------------------------
# MAPA DINÁMICO
# -------------------------
st.subheader("Mapa de Congestión")

mapa = folium.Map(location=[4.65, -74.1], zoom_start=11)

def color_scale(x):
    if x < 0.7:
        return "green"
    elif x < 1:
        return "orange"
    else:
        return "red"

for _, row in df_filtered.iterrows():
    folium.CircleMarker(
        location=[
            gdf.loc[gdf.nom_est == row["nom_est"]].geometry.y.values[0],
            gdf.loc[gdf.nom_est == row["nom_est"]].geometry.x.values[0]
        ],
        radius=6,
        color=color_scale(row["indice_congestion"]),
        fill=True,
        popup=f"""
        Estación: {row['nom_est']}<br>
        Movimientos: {row['total_mov']}<br>
        Capacidad: {row['cap_total']}<br>
        Índice: {round(row['indice_congestion'],2)}
        """
    ).add_to(mapa)

st_folium(mapa, width=1200, height=500)

# -------------------------
# TOP ESTACIONES CONGESTIONADAS
# -------------------------
st.subheader("Top 10 Estaciones Más Congestionadas")

top10 = df.sort_values("indice_congestion", ascending=False).head(10)

fig = px.bar(
    top10,
    x="nom_est",
    y="indice_congestion",
    title="Índice de Congestión por Estación"
)

st.plotly_chart(fig, use_container_width=True)

# -------------------------
# CONGESTIÓN POR HORA
# -------------------------
st.subheader("Demanda por Hora")

transacciones["Fecha_Transaccion"] = pd.to_datetime(
    transacciones["Fecha_Transaccion"]
)

transacciones["hora"] = transacciones["Fecha_Transaccion"].dt.hour

hora_group = transacciones.groupby("hora").size().reset_index(name="transacciones")

fig2 = px.line(
    hora_group,
    x="hora",
    y="transacciones",
    markers=True,
    title="Carga del Sistema por Hora"
)

st.plotly_chart(fig2, use_container_width=True)

# -------------------------
# KPIs
# -------------------------
st.subheader("Indicadores Globales")

col1, col2, col3 = st.columns(3)

col1.metric("Promedio Índice Congestión", round(df["indice_congestion"].mean(),2))
col2.metric("Máximo Índice Congestión", round(df["indice_congestion"].max(),2))
col3.metric("Total Movimientos", int(df["total_mov"].sum()))
