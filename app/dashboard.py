import inspect
import json
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from marca import aplicar_marca

# ============================================================
# CONFIGURAÇÕES
# ============================================================

RAIZ = Path(__file__).resolve().parents[1]
GOLD = RAIZ / "dados_ibge/gold/gold_producao_agricola_municipal.parquet"
GEO = RAIZ / "dados_geo/municipios_ms.geojson"
CLIMA = RAIZ / "dados_inmet/gold/gold_clima_municipio.parquet"
SOLOS = RAIZ / "dados_geo/ambiental/gold/solos_municipio.parquet"
CONAB = RAIZ / "dados_conab/conab_ms_soja_milho.csv"

TEMA_CLARO = {
    "fundo": "#EEF2F7",
    "card": "#FFFFFF",
    "texto": "#1B2A41",
    "texto_secundario": "#596A84",
    "destaque": "#2F6B45",
    "soja": "#A87508",
    "milho": "#C45A28",
    "chuva": "#397BCB",
    "temperatura": "#D96836",
    "grade": "#D8E0EC",
    "mapa": "carto-positron-nolabels",
    "barra": "#286447",
}

TEMA_ESCURO = {
    "fundo": "#1F2937",
    "card": "#2D394B",
    "texto": "#F1F5F9",
    "texto_secundario": "#C3CEDD",
    "destaque": "#86C79B",
    "soja": "#E0B34F",
    "milho": "#F08A55",
    "chuva": "#68A8F0",
    "temperatura": "#FF9466",
    "grade": "#46546A",
    "mapa": "carto-positron-nolabels",
    "barra": "#69B38A",
}

INDICADORES = {
    "Área plantada (ha)": "area_plantada",
    "Área colhida (ha)": "area_colhida",
    "Produção (t)": "quantidade_produzida",
    "Rendimento (kg/ha)": "rendimento_medio",
    "Valor da produção": "valor_producao",
}

# coluna da Gold climática: (rótulo, casas decimais)
VARIAVEIS_CLIMA = {
    "temperatura_c": ("Temperatura média (°C)", 1),
    "temperatura_max_c": ("Temperatura máxima (°C)", 1),
    "chuva_mm": ("Chuva acumulada (mm)", 1),
}


# ============================================================
# FUNÇÕES AUXILIARES
# ============================================================

def formatar(valor, casas=0):
    if valor is None or pd.isna(valor):
        return "Sem dado"
    texto = f"{valor:,.{casas}f}"
    return texto.replace(",", "_").replace(".", ",").replace("_", ".")


def formatar_valor_producao(linha):
    if linha.empty:
        return "Sem dado"
    valor = linha["valor_producao"].iloc[0]
    unidade = linha["unidade_valor_producao"].iloc[0]
    if pd.isna(valor):
        return "Sem dado"
    return f"{formatar(valor)} {unidade}"


@st.cache_data
def carregar_base():
    df = pd.read_parquet(GOLD)
    df["municipio_codigo"] = df["municipio_codigo"].astype(str)
    with open(GEO, encoding="utf-8") as arquivo:
        geojson = json.load(arquivo)
    return df, geojson


@st.cache_data
def carregar_clima():
    if not CLIMA.exists():
        return pd.DataFrame()
    clima = pd.read_parquet(CLIMA)
    clima["municipio_codigo"] = clima["municipio_codigo"].astype(str)
    return clima


@st.cache_data
def carregar_solos():
    if not SOLOS.exists():
        return pd.DataFrame()
    solos = pd.read_parquet(SOLOS)
    solos["municipio_codigo"] = solos["municipio_codigo"].astype(str)
    return solos


def aplicar_estilo(tema):
    """Aplica identidade visual global e componentes do Streamlit."""
    st.markdown(
        f"""
        <style>
        :root {{
            --agro-bg: {tema['fundo']};
            --agro-card: {tema['card']};
            --agro-text: {tema['texto']};
            --agro-muted: {tema['texto_secundario']};
            --agro-accent: {tema['destaque']};
            --agro-border: {tema['grade']};
        }}

        .stApp {{
            background: var(--agro-bg);
            color: var(--agro-text);
        }}
        [data-testid="stHeader"] {{
            background: var(--agro-bg);
        }}
        .block-container {{
            padding-top: 3.8rem;
            padding-bottom: 3rem;
            max-width: 1680px;
        }}
        h1, h2, h3, h4, p, label, .stMarkdown {{
            color: var(--agro-text);
        }}
        h1 {{
            font-size: 2.15rem !important;
            font-weight: 750 !important;
            letter-spacing: -0.04em;
        }}
        h2 {{
            font-size: 1.35rem !important;
            font-weight: 700 !important;
            letter-spacing: -0.02em;
        }}
        [data-testid="stCaptionContainer"] p {{
            color: var(--agro-muted) !important;
        }}
        [data-testid="stMetric"] {{
            background: var(--agro-card);
            border: 1px solid var(--agro-border);
            border-top: 3px solid var(--agro-accent);
            border-radius: 14px;
            padding: 15px 17px;
            box-shadow: 0 4px 14px rgba(0,0,0,0.055);
            min-height: 104px;
        }}
        [data-testid="stMetricLabel"] p {{
            color: var(--agro-muted) !important;
            font-size: 0.82rem;
            font-weight: 600;
        }}
        [data-testid="stMetricValue"] {{
            color: var(--agro-text) !important;
            font-size: 1.65rem;
            font-weight: 750;
        }}
        [data-testid="stMetricDelta"] {{
            background: var(--agro-bg) !important;
            color: var(--agro-muted) !important;
        }}
        div[data-testid="stSelectbox"] > label,
        div[data-testid="stRadio"] > label,
        div[data-testid="stSlider"] > label {{
            font-weight: 650;
        }}
        div[data-testid="stDataFrame"] {{
            border: 1px solid var(--agro-border);
            border-radius: 12px;
            overflow: hidden;
        }}
        /* Botões de troca de painel */
        [data-testid="stButtonGroup"] button {{
            background: var(--agro-card);
            border-color: var(--agro-border);
            min-height: 2.7rem;
            padding: 0.45rem 1.1rem;
        }}
        [data-testid="stButtonGroup"] button p {{
            color: var(--agro-text);
            font-weight: 650;
        }}
        [data-testid="stButtonGroup"] button[data-selected="true"],
        [data-testid="stButtonGroup"] button[kind="segmented_controlActive"] {{
            background: var(--agro-accent) !important;
            border-color: var(--agro-accent) !important;
        }}
        [data-testid="stButtonGroup"] button[data-selected="true"] p,
        [data-testid="stButtonGroup"] button[kind="segmented_controlActive"] p {{
            color: var(--agro-card) !important;
        }}
        /* Filtros acompanham o tema */
        [data-testid="stSelectbox"] [role="group"],
        [data-testid="stSelectbox"] [data-baseweb="select"] > div {{
            background: var(--agro-card);
            border-color: var(--agro-border);
        }}
        [data-testid="stSelectbox"] input,
        [data-testid="stSelectbox"] [data-baseweb="select"] * {{
            color: var(--agro-text);
        }}
        [data-testid="stSelectbox"] svg {{ color: var(--agro-text); }}
        [data-testid="stPlotlyChart"] {{
            border: 1px solid var(--agro-border);
            border-radius: 14px;
            overflow: hidden;
        }}
        .agro-eyebrow {{
            color: var(--agro-accent);
            text-transform: uppercase;
            font-size: 0.72rem;
            letter-spacing: 0.13em;
            font-weight: 800;
            margin-bottom: 0.3rem;
        }}
        .agro-subtitle {{
            color: var(--agro-muted);
            font-size: 0.98rem;
            margin-top: -0.6rem;
            margin-bottom: 1.3rem;
        }}
        .agro-section {{
            padding: 0.2rem 0 0.6rem 0;
        }}
        @media print {{
            [data-testid="stSidebar"], [data-testid="stToolbar"],
            [data-testid="stDecoration"] {{ display: none !important; }}
            .stApp {{ background: #FFFFFF !important; }}
            [data-testid="stMetric"] {{ box-shadow: none; }}
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def estilo_grafico(figura, altura, tema, legenda=True):
    """Padroniza gráficos: eixos legíveis, margens seguras e cores consistentes."""
    figura.update_layout(
        height=altura,
        autosize=True,
        showlegend=legenda,
        margin=dict(l=82, r=28, t=48, b=66),
        paper_bgcolor=tema["card"],
        plot_bgcolor=tema["card"],
        font=dict(color=tema["texto"], family="Arial, sans-serif", size=12),
        title_font=dict(size=16, color=tema["texto"]),
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="left",
            x=0,
            font=dict(color=tema["texto_secundario"]),
        ) if legenda else None,
        hoverlabel=dict(
            bgcolor=tema["card"],
            font_color=tema["texto"],
            bordercolor=tema["grade"],
        ),
    )
    figura.update_xaxes(
        showgrid=False,
        zeroline=False,
        linecolor=tema["grade"],
        tickfont=dict(color=tema["texto_secundario"], size=11),
        automargin=True,
        title_standoff=14,
        ticks="outside",
        ticklen=5,
    )
    figura.update_yaxes(
        showgrid=True,
        gridcolor=tema["grade"],
        gridwidth=1,
        zeroline=False,
        linecolor=tema["grade"],
        tickfont=dict(color=tema["texto_secundario"], size=11),
        automargin=True,
        title_standoff=14,
        ticks="outside",
        ticklen=4,
    )
    return figura


def ao_clicar_no_mapa(chave):
    selecao = st.session_state.get(chave, {}).get("selection", {})
    pontos = selecao.get("points", [])
    if pontos:
        codigo = pontos[0].get("location")
        if codigo:
            st.session_state["municipio"] = str(codigo)


CIDADES_PRINCIPAIS = {
    "Campo Grande", "Dourados", "Três Lagoas", "Corumbá", "Ponta Porã",
    }


@st.cache_data
def centros_municipios(geojson):
    """Ponto (lon, lat) no centro do maior polígono de cada município."""
    centros = {}
    for f in geojson["features"]:
        geometria = f["geometry"]
        poligonos = (
            [geometria["coordinates"]] if geometria["type"] == "Polygon"
            else geometria["coordinates"]
        )
        melhor_area, melhor = 0, None
        for poligono in poligonos:
            anel = poligono[0]
            area = cx = cy = 0.0
            for (x1, y1, *_), (x2, y2, *_) in zip(anel, anel[1:] + anel[:1]):
                cruz = x1 * y2 - x2 * y1
                area += cruz
                cx += (x1 + x2) * cruz
                cy += (y1 + y2) * cruz
            if abs(area) > melhor_area:
                melhor_area = abs(area)
                melhor = (cx / (3 * area), cy / (3 * area))
        if melhor:
            centros[str(f["properties"]["municipio_codigo"])] = melhor
    return centros


# Descrições gerais das ordens de solo (Sistema Brasileiro de Classificação)
DESCRICAO_SOLOS = {
    "LATOSSOLO": "Profundo e bem drenado; em geral pouco<br>fértil, bom para mecanização.",
    "ARGISSOLO": "Mais argila nas camadas de baixo;<br>atenção à erosão.",
    "NEOSSOLO": "Pouco desenvolvido; pode ser<br>raso ou muito arenoso.",
    "PLANOSSOLO": "Camada adensada que dificulta a<br>drenagem; sujeito a encharcamento.",
    "VERTISSOLO": "Muito argiloso; incha quando úmido<br>e racha na seca.",
    "CHERNOSSOLO": "Escuro e com boa fertilidade natural.",
    "GLEISSOLO": "Encharcado boa parte do tempo.",
    "PLINTOSSOLO": "Rico em ferro; drenagem limitada.",
    "NITOSSOLO": "Argiloso e bem estruturado.",
    "CAMBISSOLO": "Ainda em formação; profundidade variável.",
    "LUVISSOLO": "Fértil, com argila acumulada abaixo.",
    "ESPODOSSOLO": "Arenoso e de baixa fertilidade.",
}


def descrever_solo(grupo):
    """Texto do mapa: classe predominante, explicação e demais classes."""
    grupo = grupo.sort_values("pct", ascending=False)
    classe = str(grupo["classe"].iloc[0])
    partes = [f"<b>{classe.capitalize()}</b> em "
              f"{formatar(grupo['pct'].iloc[0], 1)}% da área"]
    explicacao = DESCRICAO_SOLOS.get(classe.split()[0].upper())
    if explicacao:
        partes.append(f"<i>{explicacao}</i>")
    outras = grupo.iloc[1:4]
    if not outras.empty:
        partes.append("<br>Também há:")
        partes += [f"• {str(c).capitalize()}: {formatar(v, 1)}%"
                   for c, v in zip(outras["classe"], outras["pct"])]
    return "<br>".join(partes)


def desenhar_mapa(tabela, coluna, tema, geojson, nomes, titulo,
                  escala=None, discreto=False, detalhes=None, cores=None):
    if tabela.empty:
        st.info("Não há dados disponíveis para os filtros selecionados.")
        return

    # detalhes: {coluna: (rótulo, casas)} exibidos ao passar o mouse.
    # casas=None indica coluna de texto.
    detalhes = detalhes or {coluna: (titulo, 0)}

    def texto_hover(linha):
        partes = []
        for campo, (rotulo, casas) in detalhes.items():
            valor = linha[campo]
            if casas is None:
                texto = "Sem dado" if pd.isna(valor) else str(valor)
            else:
                texto = formatar(valor, casas)
            partes.append(f"{rotulo}: {texto}" if rotulo else texto)
        return "<br>".join(partes)

    tabela = tabela.copy()
    tabela["_hover"] = tabela.apply(texto_hover, axis=1)
    modelo_hover = "<b>%{hovertext}</b><br>%{customdata[0]}<extra></extra>"

    opcoes = {
        "data_frame": tabela,
        "geojson": geojson,
        "locations": "municipio_codigo",
        "featureidkey": "properties.municipio_codigo",
        "color": coluna,
        "hover_name": tabela["municipio_codigo"].map(nomes),
        "custom_data": ["_hover"],
        "map_style": tema["mapa"],
        "center": {"lat": -20.65, "lon": -54.55},
        "zoom": 5.7,
        "opacity": 0.95,
        "labels": {coluna: titulo},
    }

    if escala is not None:
        opcoes["color_continuous_scale"] = escala
    if discreto:
        opcoes["color_discrete_sequence"] = px.colors.qualitative.Safe
    if cores:
        opcoes["color_discrete_map"] = cores

    mapa = px.choropleth_map(**opcoes)
    mapa.update_traces(hovertemplate=modelo_hover)

    # O município escolhido mantém a cor; os demais ficam esmaecidos.
    codigo = st.session_state.get("municipio")
    forte, fraco = 0.95, 0.95
    for camada in mapa.data:
        camada.marker.opacity = [
            forte if str(local) == codigo else fraco
            for local in camada.locations
        ]
        camada.marker.line.color = "#000000"
        camada.marker.line.width = [
            2.0 if str(local) == codigo else 0.5
            for local in camada.locations
        ]
    # Mantém a mesma regra quando a seleção vem de um clique no mapa.
    mapa.update_traces(
        selected=dict(marker=dict(opacity=forte)),
        unselected=dict(marker=dict(opacity=fraco)),
    )
    # Nomes de todos os municípios; o selecionado tem prioridade.
    centros = centros_municipios(geojson)
    visiveis = list(centros)
    visiveis.sort(key=lambda c: c != codigo)
    mapa.add_trace(go.Scattermap(
        lon=[centros[c][0] for c in visiveis],
        lat=[centros[c][1] for c in visiveis],
        mode="text",
        text=[nomes.get(c, "") for c in visiveis],
        textfont=dict(size=8, color="#000000"),
        hoverinfo="skip",
        showlegend=False,
    ))
    mapa.update_layout(
        hoverlabel=dict(bgcolor="#FFFFFF", bordercolor="#000000",
                        font=dict(color="#25302A", size=13), align="left"),
        legend=dict(y=0.9),  # não cobre os botões do mapa
        height=640,
        margin=dict(l=0, r=0, t=5, b=0),
        paper_bgcolor=tema["fundo"],
        font_color=tema["texto"],
        coloraxis_colorbar=dict(
            tickfont=dict(color=tema["texto"], size=11),
            title=dict(font=dict(color=tema["texto"], size=12)),
            thickness=12,
            len=0.78,
            outlinewidth=0,
        ),
    )
    # A chave muda com o município: descarta o clique anterior do mapa.
    chave = f"mapa_{codigo}"
    st.plotly_chart(
        mapa,
        key=chave,
        theme=None,
        use_container_width=True,
        on_select=lambda: ao_clicar_no_mapa(chave),
        selection_mode="points",
    )


def escolher_municipio(codigos, nomes):
    return st.selectbox(
        "Município em destaque",
        codigos,
        format_func=nomes.get,
        key="municipio",
    )


ALTURA_PAINEL = 360
# delta_arrow só existe em versões recentes do Streamlit.
SEM_SETA = (
    {"delta_arrow": "off"}
    if "delta_arrow" in inspect.signature(st.metric).parameters
    else {}
)


def mostrar_grafico(figura, tema):
    figura = estilo_grafico(figura, ALTURA_PAINEL, tema, legenda=False)
    figura.update_layout(margin=dict(l=10, r=16, t=30, b=30), separators=",.")
    st.plotly_chart(
        figura, theme=None, use_container_width=True,
        config={"displayModeBar": False},
    )


def grafico_historico(tabela, coluna, rotulo, cor, tema, casas=0):
    """Série anual com área, média do período e último ano em destaque."""
    dados = tabela.dropna(subset=[coluna]).sort_values("ano")
    if dados.empty:
        st.info("Sem histórico disponível para este município.")
        return
    anos, valores = dados["ano"], dados[coluna]
    textos = [[formatar(v, casas)] for v in valores]
    # Área preenchida só faz sentido quando o eixo começa em zero.
    preencher = "temperatura" not in coluna and "rendimento" not in coluna
    r, g, b = (int(cor[i:i + 2], 16) for i in (1, 3, 5))
    figura = go.Figure(go.Scatter(
        x=anos, y=valores, mode="lines",
        line=dict(color=cor, width=2.5),
        fill="tozeroy" if preencher else None,
        fillcolor=f"rgba({r},{g},{b},0.16)",
        customdata=textos,
        hovertemplate="%{x}: %{customdata[0]}<extra></extra>",
    ))
    figura.add_trace(go.Scatter(
        x=[anos.iloc[-1]], y=[valores.iloc[-1]], mode="markers+text",
        marker=dict(size=10, color=cor, line=dict(width=2, color=tema["card"])),
        text=[textos[-1][0]], textposition="top left",
        textfont=dict(color=tema["texto"], size=12),
        cliponaxis=False, hoverinfo="skip",
    ))
    figura.add_hline(
        y=valores.mean(), line=dict(color=tema["texto_secundario"], dash="dot", width=1),
        annotation_text=f"média: {formatar(valores.mean(), casas)}",
        annotation_position="top left",
        annotation_font=dict(color=tema["texto_secundario"], size=11),
    )
    mostrar_grafico(figura, tema)


def grafico_ranking(tabela, coluna, rotulo, nomes, codigo, tema, casas=0):
    """Top 10 municípios, incluindo o selecionado mesmo fora do Top 10."""
    ordenado = tabela.dropna(subset=[coluna]).sort_values(coluna, ascending=False)
    if ordenado.empty:
        st.info("Sem dados para o ranking.")
        return
    ordenado = ordenado.reset_index(drop=True)
    visiveis = ordenado.index < 10
    visiveis |= ordenado["municipio_codigo"] == codigo
    topo = ordenado[visiveis].iloc[::-1]
    figura = go.Figure(go.Bar(
        x=topo[coluna],
        y=[f"{i + 1}º {nomes[c]}" for i, c in zip(topo.index, topo["municipio_codigo"])],
        orientation="h",
        marker=dict(color=[
            tema["soja"] if c == codigo else tema["barra"]
            for c in topo["municipio_codigo"]
        ]),
        text=[formatar(v, casas) for v in topo[coluna]],
        textposition="outside",
        cliponaxis=False,
        hovertemplate="%{y}<br>" + rotulo + ": %{text}<extra></extra>",
    ))
    figura.update_xaxes(visible=False, range=[0, max(topo[coluna].max() * 1.22, 1)])
    figura = estilo_grafico(figura, ALTURA_PAINEL, tema, legenda=False)
    figura.update_yaxes(showgrid=False, ticks="")
    figura.update_layout(margin=dict(l=10, r=16, t=10, b=10), bargap=0.3)
    st.plotly_chart(
        figura, theme=None, use_container_width=True,
        config={"displayModeBar": False},
    )


def titulo_secao(titulo, descricao=None):
    st.markdown(f'<div class="agro-section"><h2>{titulo}</h2></div>',
                unsafe_allow_html=True)
    if descricao:
        st.caption(descricao)


# ============================================================
# APLICAÇÃO
# ============================================================

st.set_page_config(
    page_title="AgroMetrics | Painel de inteligência agrícola",
    page_icon=str(RAIZ / "app/assets/icone.svg"),
    layout="wide",
    initial_sidebar_state="expanded",
)
aplicar_marca("dashboard")  # logo e menu da aba lateral

if not GOLD.exists() or not GEO.exists():
    st.error(
        "Não encontrei os arquivos essenciais do painel. "
        "Verifique a Gold do IBGE e o GeoJSON dos municípios."
    )
    st.stop()

df, geo = carregar_base()
nomes = {
    str(f["properties"]["municipio_codigo"]): f["properties"]["municipio"]
    for f in geo["features"]
}
codigos = sorted(nomes, key=lambda codigo: nomes[codigo])

if not codigos:
    st.error("O GeoJSON não contém municípios.")
    st.stop()

if st.session_state.get("municipio") not in codigos:
    st.session_state["municipio"] = codigos[0]

# Cabeçalho: título à esquerda, visão e aparência à direita.
ICONES_PAINEL = {"Produção": "🌱", "Clima": "🌦️", "Solo": "🟤"}


def manter_painel():
    """Clicar no botão já ativo o desmarca; aqui o último painel é mantido."""
    if st.session_state["painel"] is None:
        st.session_state["painel"] = st.session_state["ultimo_painel"]


st.session_state.setdefault("painel", "Produção")

topo_titulo, topo_visao, topo_tema = st.columns(
    [2, 1.5, 0.6], vertical_alignment="center"
)
with topo_visao:
    visao = st.segmented_control(
        "Painel",
        list(ICONES_PAINEL),
        format_func=lambda nome: f"{ICONES_PAINEL[nome]} {nome}",
        key="painel",
        on_change=manter_painel,
        label_visibility="collapsed",
    )
    st.session_state["ultimo_painel"] = visao
with topo_tema:
    tema_nome = "Escuro" if st.toggle("🌙 Escuro") else "Claro"

# Linha de filtros (ano e indicador são preenchidos por cada visão).
f_cultura, f_ano, f_indicador, f_municipio = st.columns(4)
with f_cultura:
    cultura = st.selectbox("Cultura", sorted(df["produto"].dropna().unique()))
with f_municipio:
    codigo = escolher_municipio(codigos, nomes)

tema = TEMA_ESCURO if tema_nome == "Escuro" else TEMA_CLARO
aplicar_estilo(tema)

da_cultura = df[df["produto"] == cultura].copy()
if da_cultura.empty:
    st.warning("Não existem registros para a cultura selecionada.")
    st.stop()

cor_cultura = (
    tema["soja"]
    if "Soja" in str(cultura)
    else tema["milho"]
)

with topo_titulo:
    st.markdown('<div class="agro-eyebrow">Inteligência agrícola · Mato Grosso do Sul</div>',
                unsafe_allow_html=True)
    st.title("AgroMetrics")

# ============================================================
# VISÃO: PRODUÇÃO
# ============================================================

if visao == "Produção":
    anos = sorted(da_cultura["ano"].dropna().unique())
    if not anos:
        st.warning("Não há anos disponíveis para a cultura selecionada.")
        st.stop()

    with f_ano:
        ano = st.selectbox("Ano da produção", anos[::-1])
    with f_indicador:
        rotulo = st.selectbox(
            "Indicador do mapa",
            list(INDICADORES),
            index=2,
        )

    coluna = INDICADORES[rotulo]
    do_ano = da_cultura[da_cultura["ano"] == ano].copy()

    # Indicadores estaduais calculados apenas com os dados disponíveis.
    st.caption(f"Visão estadual · {cultura} · Ano {ano}")
    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Produção total", formatar(do_ano["quantidade_produzida"].sum()) + " t")
    k2.metric("Área plantada", formatar(do_ano["area_plantada"].sum()) + " ha")
    k3.metric("Área colhida", formatar(do_ano["area_colhida"].sum()) + " ha")
    rendimento = do_ano["rendimento_medio"].dropna()
    k4.metric(
        "Rendimento médio municipal",
        formatar(rendimento.mean(), 0) + " kg/ha" if not rendimento.empty else "Sem dado",
    )

    mapa_col, painel_col = st.columns([2, 1], gap="medium")

    with mapa_col:
        titulo_secao("Distribuição municipal", f"Mapa por {rotulo.lower()}. Selecione um município no mapa.")
        cores_escala = ["#F3EFD9", "#D5E5B8", "#9FCB91",
                        "#5AA374", "#2C7752", "#0F4A30"]
        # Rendimento é bem distribuído; os demais concentram muitos valores baixos
        posicoes = ([0, 0.2, 0.4, 0.6, 0.8, 1] if coluna == "rendimento_medio"
                    else [0, 0.05, 0.15, 0.35, 0.65, 1])
        escala = [list(par) for par in zip(posicoes, cores_escala)]
        desenhar_mapa(
            do_ano, coluna, tema, geo, nomes, rotulo,
            escala=escala,
        )

    with painel_col:
        linha = do_ano[do_ano["municipio_codigo"] == codigo]
        st.markdown(f"### {nomes[codigo]}")
        st.caption(f"{cultura} · {ano}")

        metricas = [
            ("Produção", "quantidade_produzida", " t"),
            ("Área plantada", "area_plantada", " ha"),
            ("Área colhida", "area_colhida", " ha"),
            ("Rendimento", "rendimento_medio", " kg/ha"),
        ]
        m1, m2 = st.columns(2)
        for i, (rotulo_m, campo, unidade) in enumerate(metricas):
            valor = linha[campo].iloc[0] if not linha.empty else None
            (m1 if i % 2 == 0 else m2).metric(
                rotulo_m,
                formatar(valor) + unidade if valor is not None and pd.notna(valor) else "Sem dado",
            )

        if not linha.empty and "unidade_valor_producao" in linha:
            st.caption(
                "Unidade monetária do valor da produção: "
                f"{linha['unidade_valor_producao'].iloc[0]}. "
                "Valores monetários históricos devem ser comparados com cautela."
            )

    hist_col, rank_col, conab_col = st.columns(3, gap="medium")
    with hist_col:
        st.markdown("#### Histórico do município")
        historico = da_cultura[da_cultura["municipio_codigo"] == codigo]
        grafico_historico(historico, coluna, rotulo, cor_cultura, tema)

    with rank_col:
        st.markdown("#### Top 10 municípios")
        grafico_ranking(do_ano, coluna, rotulo, nomes, codigo, tema)
    with conab_col:
        st.markdown("#### Estimativas CONAB (estado)")
        if CONAB.exists():
            conab = pd.read_csv(CONAB)
            produto_conab = "SOJA" if "Soja" in str(cultura) else "MILHO"
            conab = conab[conab["produto"] == produto_conab]
            if not conab.empty:
                ultimo = conab.sort_values("id_levantamento").drop_duplicates(
                    ["ano_agricola", "safra"], keep="last"
                )
                total = ultimo.groupby("ano_agricola", as_index=False)[
                    ["area_plantada_mil_ha", "producao_mil_t"]
                ].sum()
                figura = go.Figure(go.Bar(
                    x=total["ano_agricola"],
                    y=total["producao_mil_t"],
                    marker_color=cor_cultura,
                    customdata=[
                        [formatar(p, 1), formatar(a, 1)]
                        for p, a in zip(total["producao_mil_t"], total["area_plantada_mil_ha"])
                    ],
                    hovertemplate=(
                        "Safra %{x}<br>Produção: %{customdata[0]} mil t"
                        "<br>Área: %{customdata[1]} mil ha<extra></extra>"
                    ),
                ))
                figura.update_xaxes(type="category", tickangle=-45)
                figura.update_yaxes(title_text="Produção (mil t)")
                mostrar_grafico(figura, tema)
            else:
                st.info("Não há estimativas da CONAB para essa cultura.")
        else:
            st.info("Arquivo da CONAB não encontrado.")

# ============================================================
# VISÃO: CLIMA
# ============================================================

elif visao == "Clima":
    clima = carregar_clima()
    if clima.empty:
        st.info(
            "Ainda não encontrei a Gold climática. "
            "Gere dados_inmet/gold/gold_clima_municipio.parquet."
        )
        st.stop()

    if "produto_codigo" in clima and "produto_codigo" in da_cultura:
        clima = clima[
            clima["produto_codigo"].astype(str)
            == str(da_cultura["produto_codigo"].iloc[0])
        ]

    # Aceita nomes comuns para a temperatura máxima na Gold.
    for nome_alternativo in ["temperatura_maxima_c", "temperatura_max", "temp_max_c"]:
        if "temperatura_max_c" not in clima and nome_alternativo in clima:
            clima = clima.rename(columns={nome_alternativo: "temperatura_max_c"})

    colunas_clima = [c for c in VARIAVEIS_CLIMA if c in clima.columns]
    if not colunas_clima:
        st.error("A Gold climática não possui temperatura nem chuva.")
        st.stop()
    if "temperatura_max_c" not in colunas_clima:
        st.caption(
            "A Gold climática ainda não tem a coluna temperatura_max_c, "
            "por isso a temperatura máxima não aparece."
        )

    anos_clima = sorted(clima["ano"].dropna().unique(), reverse=True)
    with f_ano:
        ano = st.selectbox("Ano / safra", anos_clima)

    do_ano = clima[clima["ano"] == ano].copy()
    indicador_clima = f_indicador.selectbox(
        "Indicador climático",
        colunas_clima,
        format_func=lambda c: VARIAVEIS_CLIMA[c][0],
    )
    rotulo_clima = VARIAVEIS_CLIMA[indicador_clima][0]
    eh_temperatura = indicador_clima.startswith("temperatura")
    cor_clima = (
        tema["temperatura"]
        if eh_temperatura
        else tema["chuva"]
    )

    posicao = anos_clima.index(ano)
    ano_anterior = anos_clima[posicao + 1] if posicao + 1 < len(anos_clima) else None
    anterior = clima[clima["ano"] == ano_anterior]

    def variacao(campo, unidade):
        """Diferença da média estadual em relação ao ano anterior."""
        if ano_anterior is None or campo not in clima:
            return None
        diferenca = do_ano[campo].mean() - anterior[campo].mean()
        if pd.isna(diferenca):
            return None
        sinal = "+" if round(diferenca, 1) >= 0 else "-"
        return f"{sinal}{formatar(abs(diferenca), 1)} {unidade} vs {ano_anterior}"

    def extremo(campo, maior, unidade):
        """(município, valor) do maior ou menor registro do ano."""
        dados = do_ano.dropna(subset=[campo]) if campo in do_ano else do_ano.iloc[0:0]
        if dados.empty:
            return "Sem dado", None
        linha_e = dados.loc[dados[campo].idxmax() if maior else dados[campo].idxmin()]
        return (
            nomes.get(linha_e["municipio_codigo"], "Sem nome"),
            f"{formatar(linha_e[campo], 1)} {unidade}",
        )

    def cartao(coluna_st, rotulo, valor, delta):
        coluna_st.metric(rotulo, valor, delta, delta_color="off", **SEM_SETA)

    estacoes = (
        f" · {do_ano['estacao_temperatura'].nunique()} estações"
        if "estacao_temperatura" in do_ano else ""
    )
    st.caption(
        f"Visão climática · {cultura} · {ano} · "
        f"{do_ano[indicador_clima].notna().sum()} municípios com dado{estacoes}"
    )
    k1, k2, k3, k4 = st.columns(4)
    for col_k, campo, rotulo_k, unidade in [
        (k1, "temperatura_c", "Temperatura média do estado", "°C"),
        (k2, "chuva_mm", "Chuva média por município", "mm"),
    ]:
        media = do_ano[campo].mean() if campo in do_ano else None
        valor = formatar(media, 1)
        if valor != "Sem dado":
            valor = f"{valor} {unidade}"
        cartao(col_k, rotulo_k, valor, variacao(campo, unidade))
    # Sem a coluna de máxima, mostra o município de maior temperatura média.
    campo_quente = (
        "temperatura_max_c" if "temperatura_max_c" in do_ano else "temperatura_c"
    )
    rotulo_quente = (
        "Maior temperatura máxima" if campo_quente == "temperatura_max_c"
        else "Maior temperatura média"
    )
    cartao(k3, rotulo_quente, *extremo(campo_quente, True, "°C"))
    cartao(k4, "Menor chuva acumulada", *extremo("chuva_mm", False, "mm"))

    mapa_col, painel_col = st.columns([2, 1], gap="medium")
    with mapa_col:
        titulo_secao("Distribuição climática", "Valores municipais estimados a partir da estação associada.")
        paleta_clima = (
            ["#FBD3BF", "#EF9B72", "#D96836", "#8D351D"]
            if eh_temperatura
            else ["#C9DEFA", "#9ABCE8", "#397BCB", "#173C73"]
        )
        mapa_df = do_ano.dropna(subset=[indicador_clima])
        desenhar_mapa(
            mapa_df, indicador_clima, tema, geo, nomes, rotulo_clima,
            escala=paleta_clima,
            detalhes={c: VARIAVEIS_CLIMA[c] for c in colunas_clima},
        )
        st.caption(
            "Atribuição por estação mais próxima: municípios vizinhos podem "
            "compartilhar a mesma estação. O mapa não representa uma medição "
            "direta em cada município."
        )

    with painel_col:
        linha = do_ano[do_ano["municipio_codigo"] == codigo]
        st.markdown(f"### {nomes[codigo]}")
        st.caption(f"{cultura} · {ano}")
        if linha.empty:
            st.info("Sem informação climática para este município nesta safra.")
        else:
            c = linha.iloc[0]
            for campo, (rotulo, casas) in VARIAVEIS_CLIMA.items():
                if campo not in do_ano:
                    continue
                valor = c.get(campo)
                diferenca = valor - do_ano[campo].mean() if pd.notna(valor) else None
                texto_dif = None
                if diferenca is not None and pd.notna(diferenca):
                    sinal = "+" if round(diferenca, 1) >= 0 else "-"
                    texto_dif = f"{sinal}{formatar(abs(diferenca), casas)} vs média do estado"
                st.metric(
                    rotulo, formatar(valor, casas), texto_dif,
                    delta_color="off", **SEM_SETA,
                )
            if "estacao_temperatura" in c.index:
                distancia = c.get("distancia_temperatura_km")
                texto_distancia = (
                    f", a {distancia:.1f} km"
                    if distancia is not None and pd.notna(distancia)
                    else ""
                )
                st.caption(
                    f"Estação de referência: {c['estacao_temperatura']}"
                    f"{texto_distancia}."
                )


    hist_col, rank_col = st.columns(2, gap="medium")
    with hist_col:
        st.markdown("#### Histórico climático")
        historico = clima[clima["municipio_codigo"] == codigo]
        grafico_historico(historico, indicador_clima, rotulo_clima, cor_clima, tema, 1)

    with rank_col:
        st.markdown(f"#### Top 10 · {rotulo_clima}")
        grafico_ranking(do_ano, indicador_clima, rotulo_clima, nomes, codigo, tema, 1)

# ============================================================
# VISÃO: SOLO
# ============================================================

else:
    solos = carregar_solos()
    if solos.empty:
        st.info(
            "Ainda não encontrei a Gold de solos. Verifique a extração, "
            "transformação e geração da Gold ambiental."
        )
        st.stop()

    opcoes_solo = sorted(
        solos["coluna"].dropna().unique(),
        key=lambda c: ("ordem" not in c.lower(), "leg" not in c.lower(), c),
    )
    with f_ano:
        campo = st.selectbox("Classificação do solo", opcoes_solo)

    solos_campo = solos[solos["coluna"] == campo].copy()
    principal = (
        solos_campo.sort_values("pct")
        .drop_duplicates("municipio_codigo", keep="last")
    )

    nome_campo = campo.replace("leg_", "").replace("_", " ").capitalize()
    total_municipios = principal["municipio_codigo"].nunique()
    contagem = principal["classe"].value_counts()
    do_municipio = solos_campo[
        solos_campo["municipio_codigo"] == codigo
    ].sort_values("pct", ascending=False)

    paleta_solo = [
        "#1D9BF0", "#E5484D", "#E8A800", "#2E9E5B", "#8E6CEF",
        "#F2791B", "#14A89A", "#D6409F", "#7CA82B", "#6B7A90",
    ]
    ordem_classes = solos_campo.groupby("classe")["pct"].sum().sort_values(ascending=False).index
    cores_solo = {c: paleta_solo[i % len(paleta_solo)] for i, c in enumerate(ordem_classes)}

    st.caption(
        f"Caracterização territorial · {nome_campo} · "
        f"{total_municipios} municípios · {solos_campo['classe'].nunique()} classes"
    )
    k1, k2, k3, k4 = st.columns(4)
    if do_municipio.empty:
        classe_local = None
        k1.metric(f"Principal em {nomes[codigo]}", "Sem dado")
        k2.metric("Municípios com o mesmo principal", "Sem dado")
        k3.metric("Classes no município", "Sem dado")
    else:
        classe_local = do_municipio["classe"].iloc[0]
        iguais = int(contagem.get(classe_local, 0))
        k1.metric(
            f"Principal em {nomes[codigo]}", str(classe_local).capitalize(),
            f"{formatar(do_municipio['pct'].iloc[0], 1)}% da área",
            delta_color="off", **SEM_SETA,
        )
        k2.metric(
            "Municípios com o mesmo principal", f"{iguais} de {total_municipios}",
            f"{formatar(100 * iguais / total_municipios, 0)}% dos municípios",
            delta_color="off", **SEM_SETA,
        )
        k3.metric("Classes no município", str(do_municipio["classe"].nunique()))
    k4.metric(
        "Predomina em mais municípios", str(contagem.index[0]).capitalize(),
        f"{contagem.iloc[0]} municípios",
        delta_color="off", **SEM_SETA,
    )

    mapa_col, painel_col = st.columns([2, 1], gap="medium")
    with mapa_col:
        titulo_secao("Distribuição das classes de solo", "A cor representa a classe predominante em cada município.")
        descricoes = {cod: descrever_solo(g) for cod, g
                      in solos_campo.groupby("municipio_codigo")}
        principal = principal.assign(
            descricao=principal["municipio_codigo"].map(descricoes))
        desenhar_mapa(
            principal, "classe", tema, geo, nomes, "Classe predominante",
            discreto=True,
            cores=cores_solo,
            detalhes={
                "descricao": ("", None),
            },
        )

    with painel_col:
        composicao = do_municipio.head(8)

        st.markdown(f"### {nomes[codigo]}")
        st.caption(f"Composição · {nome_campo}")
        if composicao.empty:
            st.info("Não há composição de solo disponível para este município.")
        else:
            fatias = composicao[["classe", "pct"]]
            rosca = go.Figure(go.Pie(
                labels=[str(c).capitalize() for c in fatias["classe"]],
                values=fatias["pct"],
                hole=0.68,
                sort=False,
                direction="clockwise",
                marker=dict(
                    colors=[cores_solo[c] for c in fatias["classe"]],
                    line=dict(color=tema["card"], width=2),
                ),
                textinfo="none",
                customdata=[[formatar(v, 1)] for v in fatias["pct"]],
                hovertemplate="%{label}: %{customdata[0]}%<extra></extra>",
                domain=dict(x=[0, 1], y=[0.4, 1]),
            ))
            rosca.add_annotation(
                x=0.5, y=0.7, showarrow=False,
                text=f"<b>{formatar(fatias['pct'].iloc[0], 1)}%</b><br>"
                     f"{str(fatias['classe'].iloc[0]).capitalize()}",
                font=dict(size=16, color=tema["texto"]),
            )
            # Lista das classes com o percentual, abaixo da rosca.
            for n, (classe, pct) in enumerate(fatias.itertuples(index=False)):
                y = 0.33 - n * 0.043
                rosca.add_annotation(
                    x=0.02, y=y, xanchor="left", showarrow=False,
                    text=f"<span style='color:{cores_solo[classe]}'>■</span> "
                         f"{str(classe).capitalize()}",
                )
                rosca.add_annotation(
                    x=0.98, y=y, xanchor="right", showarrow=False,
                    text=f"{formatar(pct, 1)}%",
                )
            rosca.update_layout(
                height=590,
                margin=dict(l=12, r=12, t=16, b=8),
                showlegend=False,
                paper_bgcolor=tema["card"],
                font=dict(color=tema["texto"], size=12),
            )
            st.plotly_chart(
                rosca, theme=None, use_container_width=True,
                config={"displayModeBar": False},
            )

    contagem_col, lista_col = st.columns(2, gap="medium")
    with contagem_col:
        st.markdown("#### Municípios por solo predominante")
        rotulos = [str(c).capitalize() for c in contagem.index]
        figura = go.Figure(go.Bar(
            x=rotulos,
            y=contagem.values,
            marker=dict(
                color=[cores_solo[c] for c in contagem.index],
                line=dict(
                    color=tema["texto"],
                    width=[3 if c == classe_local else 0 for c in contagem.index],
                ),
            ),
            text=contagem.values,
            textposition="outside",
            cliponaxis=False,
            hovertemplate="%{x}: %{y} municípios<extra></extra>",
        ))
        figura.update_yaxes(visible=False, range=[0, contagem.max() * 1.18])
        mostrar_grafico(figura, tema)
    with lista_col:
        if classe_local is not None:
            st.markdown(f"#### Top 10 · área de {str(classe_local).capitalize()}")
            da_classe = solos_campo[solos_campo["classe"] == classe_local]
            da_classe = da_classe.groupby("municipio_codigo", as_index=False)["pct"].sum()
            grafico_ranking(da_classe, "pct", "% da área", nomes, codigo, tema, 1)

# Rodapé.
st.divider()
rodape_esquerda, rodape_direita = st.columns([3, 1])
with rodape_esquerda:
    st.caption("Fontes: IBGE · INMET · CONAB · Dados ambientais.")
with rodape_direita:
    st.caption("AgroMetrics · Painel municipal")
