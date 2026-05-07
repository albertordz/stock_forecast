import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import streamlit as st
import pandas as pd
import plotly.express as px
from datetime import datetime, timedelta
from src.db import get_session, Tienda, SKU, Inventario, Orden, Estado
from src.db.models import EstatusOrdenEnum
from src.forecast import forecast_all

st.set_page_config(page_title="Alertas y Órdenes", page_icon="🚨", layout="wide")
st.title("🚨 Alertas de Desabasto y Gestión de Órdenes")

session = get_session()

# ── Calcular alertas usando pronóstico ───────────────────────────────────────
st.info("Calculando pronóstico para todos los bunkers... esto puede tomar unos segundos.")
with st.spinner("Ejecutando simulación Monte Carlo..."):
    df_forecast = forecast_all(session, horizon_days=14, n_simulations=300)

tiendas_map = {t.id: t for t in session.query(Tienda).all()}
skus_map = {s.id: s for s in session.query(SKU).all()}

df_forecast["Tienda"] = df_forecast["tienda_id"].map(lambda x: tiendas_map[x].nombre if x in tiendas_map else x)
df_forecast["Ciudad"] = df_forecast["tienda_id"].map(lambda x: tiendas_map[x].ciudad if x in tiendas_map else x)
df_forecast["Estado"] = df_forecast["tienda_id"].map(
    lambda x: tiendas_map[x].estado.nombre if x in tiendas_map else x
)
df_forecast["Hardware"] = df_forecast["sku_id"].map(lambda x: skus_map[x].descripcion if x in skus_map else x)
df_forecast["Fabricante"] = df_forecast["sku_id"].map(lambda x: skus_map[x].fabricante if x in skus_map else x)

# ── KPIs de alerta ───────────────────────────────────────────────────────────
n_criticos = (df_forecast["stock_actual"] == 0).sum()
n_riesgo_alto = ((df_forecast["prob_desabasto"] > 0.5) & (df_forecast["stock_actual"] > 0)).sum()
n_riesgo_medio = ((df_forecast["prob_desabasto"].between(0.2, 0.5))).sum()
n_ordenes_pendientes = session.query(Orden).filter(
    Orden.estatus.in_([EstatusOrdenEnum.pendiente, EstatusOrdenEnum.en_transito])
).count()

c1, c2, c3, c4 = st.columns(4)
c1.metric("🔴 Sin stock ahora", n_criticos)
c2.metric("🟠 Riesgo alto (>50%)", n_riesgo_alto)
c3.metric("🟡 Riesgo medio (20-50%)", n_riesgo_medio)
c4.metric("📦 Órdenes activas", n_ordenes_pendientes)

st.markdown("---")

# ── Tabla de alertas ─────────────────────────────────────────────────────────
st.subheader("Resumen de riesgo por bunker y SKU (horizonte 14 días)")

df_alerta = df_forecast[df_forecast["prob_desabasto"] > 0.1].copy()
df_alerta = df_alerta.sort_values("prob_desabasto", ascending=False)

df_display = df_alerta[[
    "Estado", "Tienda", "Hardware", "Fabricante",
    "stock_actual", "stock_minimo", "reposicion_pendiente",
    "demanda_diaria_avg", "prob_desabasto", "dias_hasta_desabasto",
    "cant_recomendada_orden",
]].rename(columns={
    "stock_actual": "Stock Actual",
    "stock_minimo": "Stock Mínimo",
    "reposicion_pendiente": "En camino",
    "demanda_diaria_avg": "Demanda/día",
    "prob_desabasto": "Prob. Desabasto",
    "dias_hasta_desabasto": "Días hasta desabasto",
    "cant_recomendada_orden": "Orden recomendada",
})

def _nivel_riesgo(prob):
    if prob >= 0.5:
        return "🔴 Alto"
    elif prob >= 0.2:
        return "🟡 Medio"
    return "🟢 Bajo"

df_display["Riesgo"] = df_display["Prob. Desabasto"].apply(_nivel_riesgo)
df_display["Prob. Desabasto"] = df_display["Prob. Desabasto"].apply(lambda x: f"{x*100:.1f}%")
df_display["Demanda/día"] = df_display["Demanda/día"].apply(lambda x: f"{x:.3f}")

if df_display.empty:
    st.success("✅ Ningún bunker presenta riesgo de desabasto en los próximos 14 días.")
else:
    st.dataframe(df_display, use_container_width=True, hide_index=True)

# ── Mapa de calor por estado/tienda ──────────────────────────────────────────
st.markdown("---")
st.subheader("Mapa de calor: Probabilidad de desabasto por tienda")

df_heat = df_forecast.groupby("Tienda")["prob_desabasto"].mean().reset_index()
df_heat = df_heat.sort_values("prob_desabasto", ascending=False)
df_heat["Prob. Desabasto (%)"] = df_heat["prob_desabasto"] * 100

fig = px.bar(
    df_heat, x="Tienda", y="Prob. Desabasto (%)",
    color="Prob. Desabasto (%)",
    color_continuous_scale=["#2A9D8F", "#F4A261", "#E63946"],
    range_color=[0, 60],
)
fig.update_layout(height=350, xaxis_tickangle=-30)
st.plotly_chart(fig, use_container_width=True)

# ── Gestión de órdenes ───────────────────────────────────────────────────────
st.markdown("---")
st.subheader("📦 Registrar orden de reposición al almacén Monterrey")

with st.form("form_orden"):
    tiendas = session.query(Tienda).order_by(Tienda.nombre).all()
    skus_all = session.query(SKU).order_by(SKU.descripcion).all()

    oc1, oc2 = st.columns(2)
    with oc1:
        tienda_ord = st.selectbox("Tienda destino (bunker)", [t.nombre for t in tiendas])
    with oc2:
        sku_ord = st.selectbox("Hardware a reponer", [s.descripcion for s in skus_all])

    oc3, oc4 = st.columns(2)
    with oc3:
        cantidad_ord = st.number_input("Cantidad a solicitar", min_value=1, value=2, step=1)
    with oc4:
        dias_envio = st.selectbox("Tiempo de envío estimado (días)", [1, 2, 3])

    orden_btn = st.form_submit_button("📤 Solicitar al almacén Monterrey")
    if orden_btn:
        tienda_obj = next((t for t in tiendas if t.nombre == tienda_ord), None)
        sku_obj = next((s for s in skus_all if s.descripcion == sku_ord), None)
        if tienda_obj and sku_obj:
            last_ord = session.query(Orden).order_by(Orden.id.desc()).first()
            next_id = (last_ord.id + 1) if last_ord else 1
            folio = f"ORD-{next_id:06d}"
            orden = Orden(
                folio_orden=folio,
                tienda_id=tienda_obj.id,
                sku_id=sku_obj.id,
                cantidad_solicitada=cantidad_ord,
                cantidad_recibida=0,
                estatus=EstatusOrdenEnum.pendiente,
                fecha_solicitud=datetime.utcnow(),
                fecha_estimada_entrega=datetime.utcnow() + timedelta(days=dias_envio),
                dias_envio=dias_envio,
            )
            session.add(orden)
            session.commit()
            st.success(f"✅ Orden {folio} creada. Entrega estimada en {dias_envio} día(s).")
            st.rerun()

# ── Órdenes activas ───────────────────────────────────────────────────────────
st.markdown("---")
st.subheader("Órdenes en tránsito / pendientes")

ordenes_activas = (
    session.query(Orden, Tienda, SKU)
    .join(Tienda, Orden.tienda_id == Tienda.id)
    .join(SKU, Orden.sku_id == SKU.id)
    .filter(Orden.estatus.in_([EstatusOrdenEnum.pendiente, EstatusOrdenEnum.en_transito]))
    .order_by(Orden.fecha_solicitud.desc())
    .all()
)

if ordenes_activas:
    df_ord = pd.DataFrame([{
        "Folio": o.folio_orden,
        "Tienda": t.nombre,
        "Hardware": s.descripcion,
        "Solicitado": o.cantidad_solicitada,
        "Estatus": o.estatus.value,
        "Fecha solicitud": o.fecha_solicitud.strftime("%d/%m/%Y"),
        "Entrega estimada": o.fecha_estimada_entrega.strftime("%d/%m/%Y") if o.fecha_estimada_entrega else "—",
        "_id": o.id,
    } for o, t, s in ordenes_activas])
    st.dataframe(df_ord.drop(columns=["_id"]), use_container_width=True, hide_index=True)

    st.subheader("✅ Confirmar recepción de orden")
    with st.form("form_recepcion"):
        folio_recibir = st.text_input("Folio de la orden (ej. ORD-000123)")
        recibir_btn = st.form_submit_button("Marcar como entregada")
        if recibir_btn and folio_recibir:
            ord_obj = session.query(Orden).filter(Orden.folio_orden == folio_recibir).first()
            if ord_obj:
                ord_obj.estatus = EstatusOrdenEnum.entregado
                ord_obj.cantidad_recibida = ord_obj.cantidad_solicitada
                ord_obj.fecha_entrega_real = datetime.utcnow()
                inv = (
                    session.query(Inventario)
                    .filter(Inventario.tienda_id == ord_obj.tienda_id, Inventario.sku_id == ord_obj.sku_id)
                    .first()
                )
                if inv:
                    inv.cantidad += ord_obj.cantidad_solicitada
                    inv.ultima_actualizacion = datetime.utcnow()
                session.commit()
                st.success(f"✅ Orden {folio_recibir} recibida. Inventario del bunker actualizado.")
                st.rerun()
            else:
                st.error("Folio no encontrado.")
else:
    st.info("No hay órdenes activas en este momento.")

session.close()
