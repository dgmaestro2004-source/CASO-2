import pandas as pd
import plotly.graph_objects as go
import streamlit as st

st.set_page_config(
    page_title="Dashboard Meteorológico: Madrid vs Londres",
    page_icon="🌤️",
    layout="wide",
)

# Paleta de colores solicitada: Madrid en rojo, Londres en azul
COLORES = {
    "Madrid": {"line": "#E63946", "fill": "rgba(230, 57, 70, 0.20)"},
    "Londres": {"line": "#1D4ED8", "fill": "rgba(29, 78, 216, 0.20)"},
}

MESES = {
    1: "Ene", 2: "Feb", 3: "Mar", 4: "Abr",
    5: "May", 6: "Jun", 7: "Jul", 8: "Ago",
    9: "Sep", 10: "Oct", 11: "Nov", 12: "Dic",
}


@st.cache_data
def cargar_datos():
    df_total = pd.read_parquet("data/df_total.parquet")
    resumen_ciudad = pd.read_parquet("data/resumen_ciudad.parquet")
    resumen_anual = pd.read_parquet("data/resumen_anual.parquet")

    # Construir fecha para el eje temporal
    df_total["fecha"] = pd.to_datetime(
        dict(year=df_total["year"], month=df_total["month"], day=1)
    )
    return df_total, resumen_ciudad, resumen_anual


try:
    df_total, resumen_ciudad, resumen_anual = cargar_datos()
except FileNotFoundError:
    st.error(
        "No se encontraron los ficheros Parquet en la carpeta `data/`. "
        "Ejecuta primero `app.py` para generarlos."
    )
    st.stop()

st.title("🌤️ Dashboard Meteorológico: Madrid vs Londres")
st.caption("Comparativa histórica de temperaturas y precipitaciones a partir de datos limpios y normalizados.")

# Filtro opcional por rango de años en la barra lateral
anio_min = int(df_total["year"].min())
anio_max = int(df_total["year"].max())
rango_anios = st.sidebar.slider(
    "Filtrar rango de años",
    min_value=anio_min,
    max_value=anio_max,
    value=(anio_min, anio_max),
)

df_filtrado = df_total[
    (df_total["year"] >= rango_anios[0]) & (df_total["year"] <= rango_anios[1])
].copy()

# =============================================================================
# 1. RESUMEN INSTANTÁNEO
# =============================================================================
st.header("1. Resumen instantáneo")

col_mad, col_lon = st.columns(2)

for col, ciudad in [(col_mad, "Madrid"), (col_lon, "Londres")]:
    df_c = df_filtrado[df_filtrado["city"] == ciudad]
    temp_media = df_c["metrics.temperature.avg"].mean()
    temp_max_abs = df_c["metrics.temperature.max"].max()
    temp_min_abs = df_c["metrics.temperature.min"].min()
    lluvia_total = df_c["metrics.precipitation.avg"].sum()
    oscilacion_media = df_c["thermal_range"].mean()

    with col:
        st.subheader(f"{'🔴' if ciudad == 'Madrid' else '🔵'} {ciudad}")
        m1, m2, m3 = st.columns(3)
        m1.metric("Temp. media", f"{temp_media:.1f} °C")
        m2.metric("Lluvia total", f"{lluvia_total:.1f} mm")
        m3.metric("Oscilación media", f"{oscilacion_media:.1f} °C")

        m4, m5, m6 = st.columns(3)
        m4.metric("Máxima absoluta", f"{temp_max_abs:.1f} °C")
        m5.metric("Mínima absoluta", f"{temp_min_abs:.1f} °C")
        m6.metric("Registros", f"{len(df_c)}")

st.divider()

# =============================================================================
# 2. GRÁFICO DE EVOLUCIÓN (BANDA DE RANGO)
# =============================================================================
st.header("2. Evolución de temperaturas (Banda de Rango)")

fig_banda = go.Figure()

for ciudad in ["Madrid", "Londres"]:
    df_c = df_filtrado[df_filtrado["city"] == ciudad].sort_values("fecha")
    color_linea = COLORES[ciudad]["line"]
    color_relleno = COLORES[ciudad]["fill"]

    # Límite superior (máxima)
    fig_banda.add_trace(
        go.Scatter(
            x=df_c["fecha"],
            y=df_c["metrics.temperature.max"],
            mode="lines",
            line=dict(width=0.8, color=color_linea),
            name=f"{ciudad} (Máx)",
            legendgroup=ciudad,
            showlegend=False,
            hovertemplate="%{y:.1f} °C<extra>" + ciudad + " Máx</extra>",
        )
    )

    # Límite inferior (mínima) con relleno hasta la curva superior
    fig_banda.add_trace(
        go.Scatter(
            x=df_c["fecha"],
            y=df_c["metrics.temperature.min"],
            mode="lines",
            line=dict(width=0.8, color=color_linea),
            fill="tonexty",
            fillcolor=color_relleno,
            name=f"{ciudad} (Rango Máx–Mín)",
            legendgroup=ciudad,
            hovertemplate="%{y:.1f} °C<extra>" + ciudad + " Mín</extra>",
        )
    )

    # Línea central (media)
    fig_banda.add_trace(
        go.Scatter(
            x=df_c["fecha"],
            y=df_c["metrics.temperature.avg"],
            mode="lines",
            line=dict(width=2.5, color=color_linea),
            name=f"{ciudad} (Media)",
            legendgroup=ciudad,
            hovertemplate="%{y:.1f} °C<extra>" + ciudad + " Media</extra>",
        )
    )

fig_banda.update_layout(
    xaxis_title="Fecha",
    yaxis_title="Temperatura (°C)",
    hovermode="x unified",
    template="plotly_white",
    height=500,
    legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
)

st.plotly_chart(fig_banda, use_container_width=True)

# Interpretación dinámica del gráfico 2
osc_mad = df_filtrado.loc[df_filtrado["city"] == "Madrid", "thermal_range"].mean()
osc_lon = df_filtrado.loc[df_filtrado["city"] == "Londres", "thermal_range"].mean()
max_mad = df_filtrado.loc[df_filtrado["city"] == "Madrid", "metrics.temperature.max"].max()
max_lon = df_filtrado.loc[df_filtrado["city"] == "Londres", "metrics.temperature.max"].max()
min_mad = df_filtrado.loc[df_filtrado["city"] == "Madrid", "metrics.temperature.min"].min()
min_lon = df_filtrado.loc[df_filtrado["city"] == "Londres", "metrics.temperature.min"].min()

st.markdown(
    f"""
**Interpretación de resultados:**
- **Estacionalidad y amplitud:** En el periodo {rango_anios[0]}–{rango_anios[1]}, **Madrid** presenta un clima más extremo y continentalizado, alcanzando una máxima absoluta de **{max_mad:.1f} °C** y una mínima de **{min_mad:.1f} °C**. **Londres**, con influencia oceánica, mantiene una banda térmica más estable (entre **{min_lon:.1f} °C** y **{max_lon:.1f} °C**).
- **Oscilación térmica:** El grosor medio de la banda (diferencia entre máxima y mínima mensual) es de **{osc_mad:.1f} °C** en Madrid frente a **{osc_lon:.1f} °C** en Londres, lo que confirma variaciones térmicas más pronunciadas en la capital española.
- **Tendencia estacional:** Ambas curvas muestran ciclos anuales sincronizados, pero las crestas veraniegas de Madrid superan de forma consistente a las de Londres, mientras que en invierno ambas bandas se acercan.
"""
)

st.divider()

# =============================================================================
# 3. GRÁFICO DE RADAR (PERFIL CLIMÁTICO DE LOS 12 MESES)
# =============================================================================
st.header("3. Perfil climático mensual (Gráfico de Radar)")

perfil_mensual = (
    df_filtrado.groupby(["city", "month"], as_index=False)
    .agg(
        temp_media=("metrics.temperature.avg", "mean"),
        precip_media=("metrics.precipitation.avg", "mean"),
    )
    .sort_values(["city", "month"])
)
perfil_mensual["mes_nombre"] = perfil_mensual["month"].map(MESES)


def crear_radar(df_perfil, columna, titulo, unidad):
    fig = go.Figure()
    for ciudad in ["Madrid", "Londres"]:
        df_c = df_perfil[df_perfil["city"] == ciudad]
        if df_c.empty:
            continue
        # Cerrar el polígono repitiendo el primer mes al final
        valores = df_c[columna].tolist() + [df_c[columna].iloc[0]]
        etiquetas = df_c["mes_nombre"].tolist() + [df_c["mes_nombre"].iloc[0]]

        fig.add_trace(
            go.Scatterpolar(
                r=valores,
                theta=etiquetas,
                fill="toself",
                fillcolor=COLORES[ciudad]["fill"],
                line=dict(color=COLORES[ciudad]["line"], width=2.5),
                name=ciudad,
                hovertemplate=f"%{{theta}}: %{{r:.1f}} {unidad}<extra>{ciudad}</extra>",
            )
        )

    fig.update_layout(
        title=titulo,
        polar=dict(
            angularaxis=dict(direction="clockwise", rotation=90),
            radialaxis=dict(visible=True, ticksuffix=f" {unidad}"),
        ),
        template="plotly_white",
        height=460,
        legend=dict(orientation="h", yanchor="bottom", y=-0.15, xanchor="center", x=0.5),
    )
    return fig


col_r1, col_r2 = st.columns(2)
with col_r1:
    fig_radar_temp = crear_radar(
        perfil_mensual, "temp_media", "Temperatura media mensual (°C)", "°C"
    )
    st.plotly_chart(fig_radar_temp, use_container_width=True)

with col_r2:
    fig_radar_rain = crear_radar(
        perfil_mensual, "precip_media", "Precipitación media mensual (mm)", "mm"
    )
    st.plotly_chart(fig_radar_rain, use_container_width=True)

# Interpretación dinámica del gráfico 3
p_mad = perfil_mensual[perfil_mensual["city"] == "Madrid"]
p_lon = perfil_mensual[perfil_mensual["city"] == "Londres"]

mes_cal_mad = p_mad.loc[p_mad["temp_media"].idxmax()]
mes_frio_mad = p_mad.loc[p_mad["temp_media"].idxmin()]
mes_seco_mad = p_mad.loc[p_mad["precip_media"].idxmin()]
mes_lluv_mad = p_mad.loc[p_mad["precip_media"].idxmax()]

mes_cal_lon = p_lon.loc[p_lon["temp_media"].idxmax()]
mes_lluv_lon = p_lon.loc[p_lon["precip_media"].idxmax()]
mes_seco_lon = p_lon.loc[p_lon["precip_media"].idxmin()]

st.markdown(
    f"""
**Interpretación de resultados:**
- **Perfil de temperatura:** El polígono de **Madrid** se expande claramente hacia los meses de verano (máximo en **{mes_cal_mad['mes_nombre']}** con **{mes_cal_mad['temp_media']:.1f} °C** y mínimo en **{mes_frio_mad['mes_nombre']}** con **{mes_frio_mad['temp_media']:.1f} °C**), mientras que **Londres** describe una figura más compacta y homogénea (máximo en **{mes_cal_lon['mes_nombre']}** con **{mes_cal_lon['temp_media']:.1f} °C**).
- **Perfil de precipitación:** **Londres** muestra una distribución de lluvias mucho más uniforme a lo largo de todo el año (entre **{mes_seco_lon['precip_media']:.1f} mm** en {mes_seco_lon['mes_nombre']} y **{mes_lluv_lon['precip_media']:.1f} mm** en {mes_lluv_lon['mes_nombre']}). En contraste, **Madrid** exhibe una marcada sequía estival (mínimo en **{mes_seco_mad['mes_nombre']}** con **{mes_seco_mad['precip_media']:.1f} mm** frente a **{mes_lluv_mad['precip_media']:.1f} mm** en **{mes_lluv_mad['mes_nombre']}**).
- **Conclusión climática:** La superposición de ambos radares refleja dos patrones opuestos en verano: Madrid combina sus temperaturas más altas con la menor lluvia (alto riesgo de estrés térmico), mientras Londres mantiene temperaturas moderadas acompañadas de precipitaciones regulares.
"""
)
