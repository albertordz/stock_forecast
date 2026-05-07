import sys, os
sys.path.insert(0, os.path.dirname(__file__))

import streamlit as st
from src.db import init_db
from src.data.seed import seed

st.set_page_config(
    page_title="Gestión de Bunkers – Región Norte",
    page_icon="📦",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Initialize DB and seed once per session
if "db_ready" not in st.session_state:
    init_db()
    seed()
    st.session_state["db_ready"] = True

st.sidebar.title("📦 Bunkers Norte")
st.sidebar.caption("Región Norte de México · 2 Estados · 14 Tiendas")
st.sidebar.markdown("---")

pages = {
    "🏠 Panel Principal": "pages/1_panel.py",
    "📋 Inventario Bunkers": "pages/2_inventario.py",
    "🎫 Tickets de Soporte": "pages/3_tickets.py",
    "📈 Pronóstico": "pages/4_pronostico.py",
    "🚨 Alertas": "pages/5_alertas.py",
}

st.sidebar.markdown("### Navegación")
for name in pages:
    st.sidebar.markdown(f"- {name}")

st.title("📦 Sistema de Gestión de Bunkers – Región Norte")
st.markdown("""
Bienvenido al sistema de inventario y pronóstico de stock operativo para la red de tiendas
en la región norte de México (Tamaulipas y Nuevo León).

### Módulos disponibles

| Módulo | Descripción |
|--------|-------------|
| 🏠 **Panel Principal** | KPIs de inventario, alertas críticas y resumen de actividad |
| 📋 **Inventario Bunkers** | Consulta y actualización del stock por tienda y SKU |
| 🎫 **Tickets de Soporte** | Registro y seguimiento de incidentes de hardware |
| 📈 **Pronóstico** | Proyección Poisson + Monte Carlo a 14-30 días |
| 🚨 **Alertas** | Bunkers en riesgo de desabasto y recomendaciones de orden |

> Usa la barra lateral para navegar entre módulos.
""")

st.info("💡 El sistema se alimenta con datos históricos sintéticos de 6 meses. "
        "Los ingenieros pueden registrar tickets y movimientos de inventario en tiempo real.")
