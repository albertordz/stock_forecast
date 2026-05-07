import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import streamlit as st
import pandas as pd
from datetime import datetime
from src.db import get_session, Tienda, SKU, Inventario, Estado

st.set_page_config(page_title="Inventario Bunkers", page_icon="📋", layout="wide")
st.title("📋 Inventario por Bunker")

session = get_session()

tiendas = session.query(Tienda).order_by(Tienda.nombre).all()
skus = session.query(SKU).order_by(SKU.descripcion).all()
estados = session.query(Estado).order_by(Estado.nombre).all()

# ── Filtros ──────────────────────────────────────────────────────────────────
col1, col2, col3 = st.columns(3)
with col1:
    estado_sel = st.selectbox("Estado", ["Todos"] + [e.nombre for e in estados])
with col2:
    tiendas_filtradas = [t for t in tiendas if estado_sel == "Todos" or t.estado.nombre == estado_sel]
    tienda_sel = st.selectbox("Tienda / Bunker", ["Todas"] + [t.nombre for t in tiendas_filtradas])
with col3:
    cats = sorted(set(s.categoria for s in skus))
    cat_sel = st.selectbox("Categoría", ["Todas"] + cats)

solo_critico = st.checkbox("Mostrar solo ítems con stock bajo o crítico")

# ── Query ────────────────────────────────────────────────────────────────────
query = (
    session.query(Inventario, Tienda, SKU)
    .join(Tienda, Inventario.tienda_id == Tienda.id)
    .join(SKU, Inventario.sku_id == SKU.id)
)
if estado_sel != "Todos":
    query = query.join(Estado, Tienda.estado_id == Estado.id).filter(Estado.nombre == estado_sel)
if tienda_sel != "Todas":
    query = query.filter(Tienda.nombre == tienda_sel)
if cat_sel != "Todas":
    query = query.filter(SKU.categoria == cat_sel)
if solo_critico:
    query = query.filter(Inventario.cantidad <= Inventario.stock_minimo)

rows = query.order_by(Tienda.nombre, SKU.descripcion).all()

df = pd.DataFrame([{
    "Tienda": t.nombre,
    "Ciudad": t.ciudad,
    "SKU": s.descripcion,
    "Fabricante": s.fabricante,
    "Modelo": s.modelo,
    "Categoría": s.categoria,
    "Stock Actual": i.cantidad,
    "Stock Mínimo": i.stock_minimo,
    "Última Actualización": i.ultima_actualizacion.strftime("%d/%m/%Y %H:%M") if i.ultima_actualizacion else "",
    "_tienda_id": i.tienda_id,
    "_sku_id": i.sku_id,
} for i, t, s in rows])

if df.empty:
    st.info("No hay registros con los filtros seleccionados.")
else:
    def _estado_stock(row):
        if row["Stock Actual"] == 0:
            return "🔴 Sin stock"
        elif row["Stock Actual"] <= row["Stock Mínimo"]:
            return "🟡 Stock bajo"
        else:
            return "🟢 Normal"

    df["Estado"] = df.apply(_estado_stock, axis=1)
    st.caption(f"{len(df)} registros encontrados")
    st.dataframe(
        df.drop(columns=["_tienda_id", "_sku_id"]),
        use_container_width=True,
        hide_index=True,
        column_config={
            "Stock Actual": st.column_config.NumberColumn(format="%d"),
            "Stock Mínimo": st.column_config.NumberColumn(format="%d"),
        }
    )

st.markdown("---")
st.subheader("✏️ Ajustar stock manualmente")
st.caption("Úsalo para registrar devoluciones, ajustes de inventario físico u otros movimientos.")

with st.form("form_ajuste"):
    c1, c2 = st.columns(2)
    with c1:
        tienda_edit = st.selectbox("Tienda", [t.nombre for t in tiendas], key="edit_tienda")
    with c2:
        sku_edit = st.selectbox("SKU", [s.descripcion for s in skus], key="edit_sku")
    nueva_cantidad = st.number_input("Nueva cantidad en bunker", min_value=0, step=1)
    motivo = st.text_input("Motivo del ajuste")
    submitted = st.form_submit_button("💾 Guardar ajuste")

    if submitted:
        tienda_obj = next((t for t in tiendas if t.nombre == tienda_edit), None)
        sku_obj = next((s for s in skus if s.descripcion == sku_edit), None)
        if tienda_obj and sku_obj:
            inv_obj = (
                session.query(Inventario)
                .filter(Inventario.tienda_id == tienda_obj.id, Inventario.sku_id == sku_obj.id)
                .first()
            )
            if inv_obj:
                inv_obj.cantidad = nueva_cantidad
                inv_obj.ultima_actualizacion = datetime.utcnow()
                session.commit()
                st.success(f"✅ Stock actualizado: {sku_edit} en {tienda_edit} → {nueva_cantidad} unidades.")
                st.rerun()
            else:
                st.error("No se encontró el registro de inventario.")

session.close()
