import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import streamlit as st
import pandas as pd
from datetime import datetime, timedelta
from src.db import get_session, Tienda, SKU, Inventario, Ticket
from src.db.models import PrioridadEnum, EstatusTicketEnum

st.set_page_config(page_title="Tickets de Soporte", page_icon="🎫", layout="wide")
st.title("🎫 Tickets de Soporte")

session = get_session()
tiendas = session.query(Tienda).order_by(Tienda.nombre).all()
skus = session.query(SKU).order_by(SKU.descripcion).all()

# ── Registrar nuevo ticket ───────────────────────────────────────────────────
with st.expander("➕ Registrar nuevo ticket", expanded=False):
    with st.form("form_ticket"):
        c1, c2, c3 = st.columns(3)
        with c1:
            tienda_sel = st.selectbox("Tienda", [t.nombre for t in tiendas])
        with c2:
            sku_sel = st.selectbox("Hardware afectado", [s.descripcion for s in skus])
        with c3:
            prioridad_sel = st.selectbox("Prioridad", ["P1 – Crítico (1h)", "P2 – Alto (2h)", "P3 – Normal (72h)"])

        descripcion = st.text_area("Descripción del incidente")
        ingeniero = st.text_input("Ingeniero asignado")
        consumio = st.checkbox("¿Se tomó reemplazo del bunker?", value=True)

        submitted = st.form_submit_button("🎫 Abrir ticket")
        if submitted:
            prioridad_map = {
                "P1 – Crítico (1h)": PrioridadEnum.P1,
                "P2 – Alto (2h)": PrioridadEnum.P2,
                "P3 – Normal (72h)": PrioridadEnum.P3,
            }
            tienda_obj = next((t for t in tiendas if t.nombre == tienda_sel), None)
            sku_obj = next((s for s in skus if s.descripcion == sku_sel), None)

            if tienda_obj and sku_obj:
                last = session.query(Ticket).order_by(Ticket.id.desc()).first()
                next_id = (last.id + 1) if last else 1
                folio = f"TKT-{next_id:06d}"

                ticket = Ticket(
                    folio=folio,
                    tienda_id=tienda_obj.id,
                    sku_id=sku_obj.id,
                    prioridad=prioridad_map[prioridad_sel],
                    estatus=EstatusTicketEnum.abierto,
                    fecha_apertura=datetime.utcnow(),
                    descripcion=descripcion,
                    ingeniero=ingeniero,
                    consumio_bunker=1 if consumio else 0,
                )
                session.add(ticket)

                if consumio:
                    inv = (
                        session.query(Inventario)
                        .filter(Inventario.tienda_id == tienda_obj.id, Inventario.sku_id == sku_obj.id)
                        .first()
                    )
                    if inv and inv.cantidad > 0:
                        inv.cantidad -= 1
                        inv.ultima_actualizacion = datetime.utcnow()
                    elif inv and inv.cantidad == 0:
                        st.warning("⚠️ El bunker ya no tiene stock de este SKU. El ticket se registra pero no se pudo descontar.")

                session.commit()
                st.success(f"✅ Ticket {folio} abierto correctamente.")
                st.rerun()

# ── Filtros de búsqueda ──────────────────────────────────────────────────────
st.markdown("---")
st.subheader("Historial de tickets")

fc1, fc2, fc3, fc4 = st.columns(4)
with fc1:
    rango = st.selectbox("Período", ["Últimos 7 días", "Últimos 30 días", "Últimos 90 días", "Todo el historial"])
with fc2:
    tienda_f = st.selectbox("Tienda", ["Todas"] + [t.nombre for t in tiendas], key="f_tienda")
with fc3:
    pri_f = st.selectbox("Prioridad", ["Todas", "P1", "P2", "P3"])
with fc4:
    estatus_f = st.selectbox("Estatus", ["Todos", "Abierto", "En proceso", "Cerrado"])

dias_map = {
    "Últimos 7 días": 7, "Últimos 30 días": 30,
    "Últimos 90 días": 90, "Todo el historial": 99999,
}
since = datetime.utcnow() - timedelta(days=dias_map[rango])

query = (
    session.query(Ticket, Tienda, SKU)
    .join(Tienda, Ticket.tienda_id == Tienda.id)
    .join(SKU, Ticket.sku_id == SKU.id)
    .filter(Ticket.fecha_apertura >= since)
)
if tienda_f != "Todas":
    query = query.filter(Tienda.nombre == tienda_f)
if pri_f != "Todas":
    query = query.filter(Ticket.prioridad == PrioridadEnum(pri_f))
if estatus_f != "Todos":
    estatus_map = {"Abierto": EstatusTicketEnum.abierto, "En proceso": EstatusTicketEnum.en_proceso, "Cerrado": EstatusTicketEnum.cerrado}
    query = query.filter(Ticket.estatus == estatus_map[estatus_f])

tickets = query.order_by(Ticket.fecha_apertura.desc()).limit(500).all()

df = pd.DataFrame([{
    "Folio": tk.folio,
    "Tienda": t.nombre,
    "Hardware": s.descripcion,
    "Prioridad": tk.prioridad.value,
    "Estatus": tk.estatus.value,
    "Abierto": tk.fecha_apertura.strftime("%d/%m/%Y %H:%M"),
    "Cerrado": tk.fecha_cierre.strftime("%d/%m/%Y %H:%M") if tk.fecha_cierre else "—",
    "Ingeniero": tk.ingeniero or "—",
    "Usó bunker": "✅" if tk.consumio_bunker else "❌",
    "_id": tk.id,
} for tk, t, s in tickets])

if df.empty:
    st.info("No hay tickets con los filtros seleccionados.")
else:
    st.caption(f"{len(df)} tickets encontrados")

    def _color_prioridad(val):
        colors = {"P1": "background-color:#ffd6d6", "P2": "background-color:#fff3cd", "P3": ""}
        return colors.get(val, "")

    st.dataframe(df.drop(columns=["_id"]), use_container_width=True, hide_index=True)

# ── Cerrar ticket ────────────────────────────────────────────────────────────
st.markdown("---")
st.subheader("🔒 Cerrar / actualizar ticket")
with st.form("form_cerrar"):
    folio_cerrar = st.text_input("Folio del ticket (ej. TKT-000123)")
    nuevo_estatus = st.selectbox("Nuevo estatus", ["En proceso", "Cerrado"])
    cerrar_btn = st.form_submit_button("Actualizar")
    if cerrar_btn and folio_cerrar:
        tk_obj = session.query(Ticket).filter(Ticket.folio == folio_cerrar).first()
        if tk_obj:
            estatus_map2 = {"En proceso": EstatusTicketEnum.en_proceso, "Cerrado": EstatusTicketEnum.cerrado}
            tk_obj.estatus = estatus_map2[nuevo_estatus]
            if nuevo_estatus == "Cerrado":
                tk_obj.fecha_cierre = datetime.utcnow()
            session.commit()
            st.success(f"✅ Ticket {folio_cerrar} actualizado a '{nuevo_estatus}'.")
            st.rerun()
        else:
            st.error(f"No se encontró el ticket {folio_cerrar}.")

session.close()
