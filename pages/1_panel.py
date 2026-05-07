import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from datetime import datetime, timedelta
from src.db import get_session, Tienda, SKU, Inventario, Ticket, Orden, Estado
from src.db.models import EstatusOrdenEnum

st.set_page_config(page_title="Panel Principal", page_icon="🏠", layout="wide")
st.title("🏠 Panel Principal")
st.caption(f"Actualizado: {datetime.now().strftime('%d/%m/%Y %H:%M')}")

session = get_session()

# ── KPIs ─────────────────────────────────────────────────────────────────────
total_tiendas = session.query(Tienda).count()
total_skus = session.query(SKU).count()
total_tickets_mes = (
    session.query(Ticket)
    .filter(Ticket.fecha_apertura >= datetime.utcnow() - timedelta(days=30))
    .count()
)
inventario_bajo = (
    session.query(Inventario)
    .filter(Inventario.cantidad <= Inventario.stock_minimo)
    .count()
)
ordenes_pendientes = (
    session.query(Orden)
    .filter(Orden.estatus.in_([EstatusOrdenEnum.pendiente, EstatusOrdenEnum.en_transito]))
    .count()
)

col1, col2, col3, col4, col5 = st.columns(5)
col1.metric("Tiendas activas", total_tiendas)
col2.metric("SKUs registrados", total_skus)
col3.metric("Tickets (últimos 30d)", total_tickets_mes)
col4.metric("Bunkers con stock bajo", inventario_bajo, delta=f"{inventario_bajo} alertas", delta_color="inverse")
col5.metric("Órdenes pendientes", ordenes_pendientes)

st.markdown("---")

# ── Tickets por prioridad (últimos 30 días) ──────────────────────────────────
col_a, col_b = st.columns(2)

with col_a:
    st.subheader("Tickets por prioridad (últimos 30 días)")
    rows = (
        session.query(Ticket.prioridad, session.query(Ticket).filter(
            Ticket.prioridad == Ticket.prioridad,
            Ticket.fecha_apertura >= datetime.utcnow() - timedelta(days=30)
        ).count())
        .all()
    )

    from sqlalchemy import func
    prioridad_data = (
        session.query(Ticket.prioridad, func.count(Ticket.id).label("total"))
        .filter(Ticket.fecha_apertura >= datetime.utcnow() - timedelta(days=30))
        .group_by(Ticket.prioridad)
        .all()
    )
    df_pri = pd.DataFrame([(r.prioridad.value, r.total) for r in prioridad_data], columns=["Prioridad", "Tickets"])
    color_map = {"P1": "#E63946", "P2": "#F4A261", "P3": "#2A9D8F"}
    fig = px.bar(df_pri, x="Prioridad", y="Tickets", color="Prioridad",
                 color_discrete_map=color_map, text="Tickets")
    fig.update_traces(textposition="outside")
    fig.update_layout(showlegend=False, height=300)
    st.plotly_chart(fig, use_container_width=True)

with col_b:
    st.subheader("Tickets por estado (últimos 30 días)")
    estado_data = (
        session.query(Tienda.nombre, func.count(Ticket.id).label("total"))
        .join(Ticket, Ticket.tienda_id == Tienda.id)
        .filter(Ticket.fecha_apertura >= datetime.utcnow() - timedelta(days=30))
        .group_by(Tienda.nombre)
        .order_by(func.count(Ticket.id).desc())
        .limit(10)
        .all()
    )
    df_est = pd.DataFrame([(r.nombre, r.total) for r in estado_data], columns=["Tienda", "Tickets"])
    fig2 = px.bar(df_est, x="Tickets", y="Tienda", orientation="h",
                  color="Tickets", color_continuous_scale="Reds")
    fig2.update_layout(height=300, showlegend=False)
    st.plotly_chart(fig2, use_container_width=True)

# ── Tendencia diaria de tickets (últimos 60 días) ────────────────────────────
st.subheader("Tendencia diaria de incidentes (últimos 60 días)")
from sqlalchemy import cast, Date
ticket_trend = (
    session.query(
        func.date(Ticket.fecha_apertura).label("dia"),
        func.count(Ticket.id).label("total")
    )
    .filter(Ticket.fecha_apertura >= datetime.utcnow() - timedelta(days=60))
    .group_by(func.date(Ticket.fecha_apertura))
    .order_by(func.date(Ticket.fecha_apertura))
    .all()
)
df_trend = pd.DataFrame([(r.dia, r.total) for r in ticket_trend], columns=["Fecha", "Tickets"])
if not df_trend.empty:
    df_trend["Fecha"] = pd.to_datetime(df_trend["Fecha"])
    fig3 = px.area(df_trend, x="Fecha", y="Tickets", line_shape="spline",
                   color_discrete_sequence=["#E63946"])
    fig3.update_layout(height=250)
    st.plotly_chart(fig3, use_container_width=True)

# ── Inventario crítico ───────────────────────────────────────────────────────
st.subheader("🚨 Inventario en estado crítico")
inv_critico = (
    session.query(Inventario, Tienda, SKU)
    .join(Tienda, Inventario.tienda_id == Tienda.id)
    .join(SKU, Inventario.sku_id == SKU.id)
    .filter(Inventario.cantidad <= Inventario.stock_minimo)
    .order_by(Inventario.cantidad)
    .limit(20)
    .all()
)
if inv_critico:
    df_crit = pd.DataFrame([{
        "Tienda": t.nombre,
        "SKU": s.descripcion,
        "Fabricante": s.fabricante,
        "Stock Actual": i.cantidad,
        "Stock Mínimo": i.stock_minimo,
        "Estado": "🔴 Crítico" if i.cantidad == 0 else "🟡 Bajo",
    } for i, t, s in inv_critico])
    st.dataframe(df_crit, use_container_width=True, hide_index=True)
else:
    st.success("✅ Todos los bunkers tienen stock por encima del mínimo.")

session.close()
