import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import streamlit as st
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
from datetime import datetime, timedelta
from src.db import get_session, Tienda, SKU, Inventario
from src.forecast import forecast_sku

st.set_page_config(page_title="Pronóstico de Stock", page_icon="📈", layout="wide")
st.title("📈 Pronóstico de Stock por Bunker")
st.caption("Modelo: Proceso de Poisson para demanda diaria + Simulación Monte Carlo (1,000 iteraciones)")

session = get_session()
tiendas = session.query(Tienda).order_by(Tienda.nombre).all()
skus = session.query(SKU).order_by(SKU.descripcion).all()

# ── Selector ─────────────────────────────────────────────────────────────────
c1, c2, c3 = st.columns(3)
with c1:
    tienda_sel = st.selectbox("Tienda / Bunker", [t.nombre for t in tiendas])
with c2:
    sku_sel = st.selectbox("Hardware (SKU)", [s.descripcion for s in skus])
with c3:
    horizonte = st.slider("Horizonte de pronóstico (días)", min_value=7, max_value=30, value=14)

tienda_obj = next((t for t in tiendas if t.nombre == tienda_sel), None)
sku_obj = next((s for s in skus if s.descripcion == sku_sel), None)

if not tienda_obj or not sku_obj:
    st.stop()

with st.spinner("Calculando pronóstico..."):
    result = forecast_sku(
        session,
        tienda_id=tienda_obj.id,
        sku_id=sku_obj.id,
        horizon_days=horizonte,
        n_simulations=1000,
    )

if not result:
    st.error("No se encontraron datos de inventario para esta combinación.")
    st.stop()

# ── Métricas ─────────────────────────────────────────────────────────────────
m1, m2, m3, m4 = st.columns(4)
m1.metric("Stock actual", result["current_stock"])
m2.metric("Reposición en camino", result["pending_replenishment"])
m3.metric(
    "Probabilidad de desabasto",
    f"{result['stockout_probability']*100:.1f}%",
    delta="riesgo alto" if result["stockout_probability"] > 0.3 else "riesgo bajo",
    delta_color="inverse" if result["stockout_probability"] > 0.3 else "normal",
)
m4.metric("Cantidad recomendada a ordenar", result["recommended_order_qty"])

if result["days_until_stockout_p50"] is not None:
    st.warning(
        f"⚠️ En el escenario mediano, el bunker podría quedarse sin stock en "
        f"**{result['days_until_stockout_p50']} días**."
    )
else:
    st.success("✅ No se proyecta desabasto dentro del horizonte de pronóstico.")

st.markdown("---")

# ── Gráfica de pronóstico ─────────────────────────────────────────────────────
dates = [datetime.utcnow().date() + timedelta(days=i) for i in range(horizonte)]
dates_str = [d.strftime("%d/%m") for d in dates]

fig = go.Figure()

fig.add_trace(go.Scatter(
    x=dates_str, y=result["daily_p90"],
    name="Escenario optimista (P90)",
    line=dict(color="rgba(42,157,143,0.3)", width=0),
    mode="lines",
    showlegend=True,
))
fig.add_trace(go.Scatter(
    x=dates_str, y=result["daily_p10"],
    name="Rango de incertidumbre",
    fill="tonexty",
    fillcolor="rgba(42,157,143,0.15)",
    line=dict(color="rgba(42,157,143,0.3)", width=0),
    mode="lines",
))
fig.add_trace(go.Scatter(
    x=dates_str, y=result["daily_mean"],
    name="Proyección media",
    line=dict(color="#E63946", width=2.5),
    mode="lines+markers",
    marker=dict(size=5),
))
fig.add_hline(
    y=result["min_stock"],
    line_dash="dash",
    line_color="#F4A261",
    annotation_text=f"Stock mínimo ({result['min_stock']})",
    annotation_position="bottom right",
)
fig.add_hline(y=0, line_dash="dot", line_color="#888")

fig.update_layout(
    title=f"Proyección de stock: {sku_sel} · Bunker {tienda_sel}",
    xaxis_title="Fecha",
    yaxis_title="Unidades en bunker",
    height=420,
    hovermode="x unified",
    legend=dict(orientation="h", yanchor="bottom", y=1.02),
)
st.plotly_chart(fig, use_container_width=True)

# ── Tabla diaria ──────────────────────────────────────────────────────────────
st.subheader("Detalle diario del pronóstico")
df_detail = pd.DataFrame({
    "Fecha": [d.strftime("%d/%m/%Y") for d in dates],
    "Proyección media": [round(v, 1) for v in result["daily_mean"]],
    "Escenario pesimista (P10)": [round(v, 1) for v in result["daily_p10"]],
    "Escenario optimista (P90)": [round(v, 1) for v in result["daily_p90"]],
})
df_detail["Alerta"] = df_detail["Proyección media"].apply(
    lambda v: "🔴 Desabasto" if v == 0 else ("🟡 Bajo" if v <= result["min_stock"] else "🟢 OK")
)
st.dataframe(df_detail, use_container_width=True, hide_index=True)

# ── Historial de demanda ──────────────────────────────────────────────────────
from sqlalchemy import func
from src.db.models import Ticket

st.subheader("Historial de consumo del bunker (últimos 90 días)")
hist = (
    session.query(
        func.date(Ticket.fecha_apertura).label("dia"),
        func.sum(Ticket.consumio_bunker).label("consumo"),
    )
    .filter(
        Ticket.tienda_id == tienda_obj.id,
        Ticket.sku_id == sku_obj.id,
        Ticket.fecha_apertura >= datetime.utcnow() - timedelta(days=90),
    )
    .group_by(func.date(Ticket.fecha_apertura))
    .order_by(func.date(Ticket.fecha_apertura))
    .all()
)
if hist:
    df_hist = pd.DataFrame([(r.dia, int(r.consumo or 0)) for r in hist], columns=["Fecha", "Consumo"])
    df_hist["Fecha"] = pd.to_datetime(df_hist["Fecha"])
    fig_hist = px.bar(df_hist, x="Fecha", y="Consumo", color_discrete_sequence=["#E63946"])
    fig_hist.update_layout(height=250)
    st.plotly_chart(fig_hist, use_container_width=True)
    st.caption(f"Tasa de demanda diaria promedio: **{result['lambda_daily']:.4f} unidades/día** "
               f"({result['lambda_daily']*30:.2f} unidades/mes estimadas)")
else:
    st.info("Sin historial de consumo registrado para esta combinación.")

session.close()
