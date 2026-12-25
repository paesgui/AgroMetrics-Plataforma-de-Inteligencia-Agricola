"""Identidade visual do SafraMS, usada por todas as páginas."""
import re
from pathlib import Path
from xml.sax.saxutils import escape

import streamlit as st

LOGO = Path(__file__).resolve().parent / "logo.png"  # opcional
NOME = "AgroMetrics"
LEMA = "Produção, clima e solo de Mato Grosso do Sul"

# Logotipo: sol sobre duas faixas de lavoura
MARCA = (
    '<rect width="48" height="48" rx="12" fill="#173F35"/>'
    '<circle cx="31" cy="17" r="8" fill="#E8B33D"/>'
    '<path d="M0 29 C12 20 27 23 48 34 L48 38 C30 29 14 29 0 37 Z" fill="#8FBF6A"/>'
    '<path d="M0 37 C14 29 30 29 48 38 L48 40 Q45 48 36 48 L12 48 Q0 48 0 36 Z" '
    'fill="#4E9A5B"/>')
LOGO_SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" width="250" height="48" '
    'viewBox="0 0 250 48">' + MARCA +
    '<text x="58" y="31" font-family="Segoe UI, Arial, sans-serif" font-size="22" '
    'font-weight="700" fill="#FFFFFF">SafraMS</text></svg>')
ICONE_SVG = ('<svg xmlns="http://www.w3.org/2000/svg" width="48" height="48" '
             'viewBox="0 0 48 48">' + MARCA + '</svg>')


CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Sora:wght@500;700&display=swap');
h1, h2, h3 { font-family: 'Sora', 'Segoe UI', sans-serif; }
.block-container { padding-top: 4rem; max-width: 1200px; }
.topo { background: #173F35; border-radius: 16px; overflow: hidden; }
.topo div { padding: 1.5rem 1.75rem .5rem; }
.topo h1 { color: #FFFFFF; font-size: 1.9rem; margin: 0; padding: 0; }
.topo p { color: #D5E5D0; margin: .4rem 0 0; }
.topo svg { display: block; width: 100%; height: 34px; }
[data-testid="stMetric"] { background: #FFFFFF; border: 1px solid #DCE3D6;
    border-top: 4px solid #2F6B45; border-radius: 10px; padding: .9rem 1rem; }
[data-testid="stMetricValue"] { font-size: 1.45rem; }
[data-testid="stSidebar"] { background: #173F35; }
[data-testid="stSidebar"] h3, [data-testid="stSidebar"] label p,
[data-testid="stSidebar"] [data-testid="stSidebarCollapseButton"] span {
    color: #D5E5D0; }
[data-testid="stSidebar"] h3 { font-size: .95rem; padding: .6rem 0 0; }
[data-testid="stSidebar"] .stButton button { justify-content: flex-start;
    background: transparent; border: 0; color: #FFFFFF; min-height: 2.5rem; }
[data-testid="stSidebar"] .stButton button > div { justify-content: flex-start; }
[data-testid="stSidebar"] .stButton button:hover { background: #24564A;
    color: #FFFFFF; }
[data-testid="stSidebar"] .stButton button:focus-visible {
    outline: 2px solid #FFFFFF; }
[data-testid="stSidebar"] .stButton button[kind="primary"] {
    background: #E8B33D; color: #173F35; font-weight: 700; }
[data-testid="stSidebar"] hr { border-color: #3B6A5C; }
[data-testid="stSidebarNav"] { display: none; }
[data-testid="stSidebar"] [data-testid="stPageLink"] a { border-radius: 8px; }
[data-testid="stSidebar"] [data-testid="stPageLink"] a * { color: #FFFFFF; }
[data-testid="stSidebar"] [data-testid="stPageLink"] a:hover { background: #24564A; }
[data-testid="stSidebar"] .st-key-pagina_atual a { background: #2F6B45;
    box-shadow: inset 4px 0 0 #E8B33D; }
</style>
"""
# Faixa ondulada do cabeçalho, repetindo as linhas do logotipo
FAIXA = ('<svg viewBox="0 0 1200 34" preserveAspectRatio="none">'
         '<path d="M0 22 C300 -6 700 6 1200 26 L1200 34 L0 34 Z" fill="#8FBF6A"/>'
         '<path d="M0 34 C350 4 800 12 1200 34 Z" fill="#E8B33D"/></svg>')


def cabecalho(titulo, subtitulo):
    st.markdown(f'<div class="topo"><div><h1>{escape(titulo)}</h1>'
                f'<p>{escape(subtitulo)}</p></div>{FAIXA}</div>',
                unsafe_allow_html=True)


def css_lateral():
    """Somente as regras de CSS da aba lateral."""
    regras = re.findall(r'[^{}]+\{[^{}]*\}', CSS.split("</style>")[0].split(";700&display=swap');")[1])
    lateral = [r for r in regras if 'stSidebar' in r or 'pagina_atual' in r]
    return "<style>" + "".join(lateral) + "</style>"


def aplicar_marca(atual):
    """Logo, cores e menu de páginas. atual: "dashboard" ou "relatorio"."""
    logo = str(LOGO) if LOGO.exists() else None
    st.logo(logo or LOGO_SVG, size="large", icon_image=logo or ICONE_SVG)
    # O dashboard tem estilo próprio: nele, só a aba lateral muda
    css = CSS if atual == "relatorio" else css_lateral()
    st.markdown(css, unsafe_allow_html=True)
    paginas = [
        ("dashboard", "dashboard.py", "Painel", "dashboard"),
        ("relatorio", "pages/Relatorio.py", "Relatórios", "description")]
    with st.sidebar:
        for chave, arquivo, rotulo, icone in paginas:
            caixa = (st.container(key="pagina_atual") if chave == atual
                     else st.container())
            with caixa:
                st.page_link(arquivo, label=rotulo,
                             icon=f":material/{icone}:")
        st.divider()
