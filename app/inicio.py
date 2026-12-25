"""Entrada do SafraMS: logo, menu e estilo comum às páginas."""
from pathlib import Path

import streamlit as st

APP = Path(__file__).resolve().parent

st.logo(str(APP / "assets/logo.svg"), icon_image=str(APP / "assets/icone.svg"),
        size="large")

st.markdown("""<style>
[data-testid="stSidebar"] {background:#17352A !important; border-right:0 !important;}
[data-testid="stSidebar"] * {color:#EAF2EC !important;}
[data-testid="stSidebarNav"] a {
    border-radius:10px; padding:9px 12px; margin:3px 8px;
    border-left:4px solid transparent;}
[data-testid="stSidebarNav"] a:hover {background:#234A3A;}
[data-testid="stSidebarNav"] a[aria-current="page"] {
    background:#2F6B45; border-left-color:#E8C547;}
[data-testid="stSidebarNav"] a span {font-size:0.98rem; font-weight:600;}
[data-testid="stMetric"] {transition:transform .15s, box-shadow .15s;}
[data-testid="stMetric"]:hover {
    transform:translateY(-2px); box-shadow:0 8px 20px rgba(23,53,42,.12);}
.stDownloadButton button {border-radius:10px; font-weight:600;}
</style>""", unsafe_allow_html=True)

relatorio = next(APP.glob("pages/*Relatorio.py"))
menu = st.navigation({
    "Menu": [
        st.Page("dashboard.py", title="Painel",
                icon=":material/map:", default=True),
        st.Page(f"pages/{relatorio.name}", title="Relatórios",
                icon=":material/description:", url_path="relatorios"),
    ]
})
with st.sidebar:
    st.caption("Soja e milho em Mato Grosso do Sul")
    st.caption("Fontes: IBGE, INMET e CONAB")
menu.run()
