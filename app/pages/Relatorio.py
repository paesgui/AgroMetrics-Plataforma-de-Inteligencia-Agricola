"""Relatórios SafraClima MS com exportação em PDF."""
from datetime import datetime
from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape

import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st
from marca import ICONE_SVG, LEMA, LOGO, NOME, aplicar_marca, cabecalho
from reportlab.graphics.charts.barcharts import VerticalBarChart
from reportlab.graphics.charts.lineplots import LinePlot
from reportlab.graphics.shapes import Drawing, String
from reportlab.graphics.widgets.markers import makeMarker
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (KeepTogether, Paragraph, SimpleDocTemplate,
                                Spacer, Table, TableStyle)

RAIZ = Path(__file__).resolve().parents[2]
GOLD = RAIZ / "dados_ibge/gold/gold_producao_agricola_municipal.parquet"
CLIMA = RAIZ / "dados_inmet/gold/gold_clima_municipio.parquet"
SOLOS = RAIZ / "dados_geo/ambiental/gold/solos_municipio.parquet"
VERDE, ESCURO = colors.HexColor("#2F6B45"), colors.HexColor("#25302A")
ZEBRA, LINHA = colors.HexColor("#F3F5EF"), colors.HexColor("#C9D1C4")

def numero(v, casas=0):
    if v is None or pd.isna(v):
        return "sem dado"
    t = f"{v:,.{casas}f}"
    return t.replace(",", "_").replace(".", ",").replace("_", ".")


def variacao(atual, anterior):
    if pd.isna(atual) or pd.isna(anterior) or anterior == 0:
        return np.nan
    return 100 * (atual - anterior) / anterior


def frase(atual, anterior, ano):
    v = variacao(atual, anterior)
    if pd.isna(v):
        return f"Não há base para comparar a produção com {ano - 1}."
    if v == 0:
        return f"A produção ficou estável em relação a {ano - 1}."
    return (f"A produção {'subiu' if v > 0 else 'caiu'} "
            f"{numero(abs(v), 1)}% em relação a {ano - 1}.")


def formatar_tabela(df):
    """Converte números em texto no padrão brasileiro."""
    saida = df.copy()
    for col in saida.columns:
        if col in ("Ano", "Safra", "Posição"):
            saida[col] = saida[col].astype(int).astype(str)
        elif pd.api.types.is_numeric_dtype(saida[col]):
            casas = 1 if any(x in col for x in ("%", "°C", "km")) else 0
            saida[col] = saida[col].map(lambda v: numero(v, casas))
        else:
            saida[col] = saida[col].fillna("sem dado").astype(str)
    return saida


# ---------------------------------------------------------------- dados
def carregar():
    df = pd.read_parquet(GOLD)
    df["municipio_codigo"] = df["municipio_codigo"].astype(str)
    df["produto_codigo"] = df["produto_codigo"].astype(str)
    df["municipio"] = df["municipio"].str.replace(" (MS)", "", regex=False)
    clima = None
    if CLIMA.exists():
        clima = pd.read_parquet(CLIMA)
        for c in ("municipio_codigo", "produto_codigo"):
            clima[c] = clima[c].astype(str)
        for c in ("temperatura_max_c", "estacao_temperatura",
                  "distancia_temperatura_km", "umidade_pct",
                  "cobertura_chuva_pct"):
            if c not in clima:
                clima[c] = np.nan
    solo = None
    if SOLOS.exists():
        solos = pd.read_parquet(SOLOS)
        solos["municipio_codigo"] = solos["municipio_codigo"].astype(str)
        # Coluna cujas classes são ordens de solo (LATOSSOLO etc.)
        ordem = solos["classe"].astype(str).str.upper().str.fullmatch(r"\w+SSOLO")
        coluna = ordem.groupby(solos["coluna"]).mean().idxmax()
        solo = solos[solos["coluna"] == coluna]
    return df, clima, solo


def solo_principal(solo):
    p = solo.sort_values("pct").drop_duplicates("municipio_codigo", keep="last")
    return p.assign(classe=p["classe"].astype(str).str.capitalize())


def totais(t):
    pares = t.dropna(subset=["quantidade_produzida", "area_colhida"])
    area = pares["area_colhida"].sum()
    return {"Área plantada (ha)": t["area_plantada"].sum(min_count=1),
            "Produção (t)": t["quantidade_produzida"].sum(min_count=1),
            "Rendimento (kg/ha)":
                1000 * pares["quantidade_produzida"].sum() / area
                if area else np.nan}


def comparar_anos(do_ano, antes):
    base = do_ano.merge(
        antes[["municipio_codigo", "quantidade_produzida",
               "rendimento_medio", "area_colhida"]],
        on="municipio_codigo", how="left", suffixes=("", "_antes"))
    base["var_pct"] = [variacao(x, y) for x, y in zip(
        base["quantidade_produzida"], base["quantidade_produzida_antes"])]
    base["dif_rend"] = base["rendimento_medio"] - base["rendimento_medio_antes"]
    return base


# ------------------------------------------------- blocos dos relatórios
# Cada relatório é uma lista de blocos, usada na tela e no PDF.
def ficha(dados, clima, solo, codigo, ano):
    do_ano = dados[dados["ano"] == ano]
    linha = do_ano[do_ano["municipio_codigo"] == codigo]
    if linha.empty:
        return [("texto", "Sem registro para este município no ano.")]
    linha = linha.iloc[0]
    antes = dados[(dados["ano"] == ano - 1)
                  & (dados["municipio_codigo"] == codigo)]
    anterior = antes["quantidade_produzida"].iloc[0] if len(antes) else np.nan
    prod = linha["quantidade_produzida"]
    valor, unidade = linha["valor_producao"], linha["unidade_valor_producao"]
    if unidade == "Mil Reais" and not pd.isna(valor):
        cartao_valor = ("Valor", f"R$ {numero(valor / 1000, 1)} milhões")
    else:
        cartao_valor = (f"Valor ({unidade})", numero(valor))
    resumo = frase(prod, anterior, ano)
    validos = do_ano["quantidade_produzida"].dropna()
    if not pd.isna(prod):
        resumo += (f" Ocupa a {int((validos > prod).sum()) + 1}ª posição entre "
                   f"{len(validos)} municípios com produção informada.")
    hist = dados[(dados["municipio_codigo"] == codigo)
                 & dados["ano"].between(ano - 9, ano)].sort_values("ano")
    hist = hist[["ano", "area_plantada", "quantidade_produzida",
                 "rendimento_medio"]].rename(columns={
                     "ano": "Ano", "area_plantada": "Área plantada (ha)",
                     "quantidade_produzida": "Produção (t)",
                     "rendimento_medio": "Rendimento (kg/ha)"})
    blocos = [
        ("cards", [("Área plantada (ha)", numero(linha["area_plantada"])),
                   ("Produção (t)", numero(prod)),
                   ("Rendimento (kg/ha)", numero(linha["rendimento_medio"])),
                   cartao_valor]),
        ("texto", resumo),
        ("barras", "Produção nos últimos 10 anos (t)", hist, "Ano",
         "Produção (t)"),
        ("tabela", "Histórico", hist),
    ]
    m = None
    if clima is not None:
        m = clima[(clima["municipio_codigo"] == codigo) & (clima["ano"] == ano)
                  & (clima["produto_codigo"] == linha["produto_codigo"])]
    if m is not None and len(m):
        m = m.iloc[0]
        t = pd.DataFrame({
            "Indicador": ["Chuva (mm)", "Temperatura média (°C)",
                          "Temperatura máxima (°C)", "Umidade (%)"],
            "Valor": [numero(m["chuva_mm"]), numero(m["temperatura_c"], 1),
                      numero(m["temperatura_max_c"], 1),
                      numero(m["umidade_pct"], 1)]})
        blocos.append(("tabela", "Clima da safra", t))
        if not pd.isna(m["estacao"]):
            blocos.append(("texto", f"Chuva medida na estação {m['estacao']}, "
                           f"a {numero(m['distancia_km'])} km."))
    else:
        blocos.append(("texto", "Sem clima disponível para esta safra."))
    if solo is not None:
        s = solo[solo["municipio_codigo"] == codigo]
        s = s.sort_values("pct", ascending=False).head(5)
        t = pd.DataFrame({"Classe de solo": s["classe"].str.capitalize(),
                          "Área (%)": s["pct"]})
        blocos.append(("tabela", "Solos do município", t))
    return blocos


def resumo_safra(dados, ano):
    do_ano, antes = dados[dados["ano"] == ano], dados[dados["ano"] == ano - 1]
    agora, passado = totais(do_ano), totais(antes)
    cards = []
    for nome, v in agora.items():
        d = variacao(v, passado[nome])
        extra = "" if pd.isna(d) else f" ({'+' if d > 0 else ''}{numero(d, 1)}%)"
        cards.append((nome, numero(v) + extra))
    base = comparar_anos(do_ano, antes)
    top = base.dropna(subset=["quantidade_produzida"]).nlargest(
        10, "quantidade_produzida")
    top = pd.DataFrame({
        "Posição": range(1, len(top) + 1), "Município": top["municipio"].values,
        "Produção (t)": top["quantidade_produzida"].values,
        "Variação (%)": top["var_pct"].values})
    return [("cards", cards),
            ("texto", frase(agora["Produção (t)"], passado["Produção (t)"], ano)),
            ("barras", "Maiores produtores (t)", top, "Município",
             "Produção (t)"),
            ("tabela", "Os 10 maiores produtores", top)]


def destaques(dados, ano):
    base = comparar_anos(dados[dados["ano"] == ano],
                         dados[dados["ano"] == ano - 1])
    base = base[(base["area_colhida"] >= 1000)
                & (base["area_colhida_antes"] >= 1000)].dropna(subset=["dif_rend"])
    if base.empty:
        return [("texto", "Não há dados suficientes para comparar.")]

    def tabela(t):
        return t[["municipio", "rendimento_medio_antes", "rendimento_medio",
                  "dif_rend"]].rename(columns={
                      "municipio": "Município",
                      "rendimento_medio_antes": f"{ano - 1} (kg/ha)",
                      "rendimento_medio": f"{ano} (kg/ha)",
                      "dif_rend": "Diferença (kg/ha)"})

    altas = base[base["dif_rend"] > 0].nlargest(10, "dif_rend")
    quedas = base[base["dif_rend"] < 0].nsmallest(10, "dif_rend")
    return [("texto", "Rendimento comparado ao ano anterior, em municípios com "
             "pelo menos 1.000 ha colhidos nos dois anos."),
            ("tabela", "Maiores altas", tabela(altas)),
            ("tabela", "Maiores quedas", tabela(quedas))]


def comparacao(dados, codigos, ano):
    sel = dados[dados["municipio_codigo"].isin(codigos)]
    t = sel[sel["ano"] == ano][[
        "municipio", "area_plantada", "quantidade_produzida",
        "rendimento_medio"]].rename(columns={
            "municipio": "Município", "area_plantada": "Área plantada (ha)",
            "quantidade_produzida": "Produção (t)",
            "rendimento_medio": "Rendimento (kg/ha)"})
    hist = sel[sel["ano"].between(ano - 9, ano)].pivot_table(
        index="ano", columns="municipio", values="quantidade_produzida")
    hist = hist.reset_index().rename(columns={"ano": "Ano"})
    hist.columns.name = None
    return [("tabela", f"Indicadores em {ano}", t),
            ("barras", "Produção por município (t)", t, "Município",
             "Produção (t)"),
            ("tabela", "Evolução da produção (t)", hist)]


def clima_rendimento(dados, clima, ano):
    if clima is None:
        return [("texto", "Gere a Gold de clima para este relatório.")]
    base = dados.merge(clima[["municipio_codigo", "produto_codigo", "ano",
                              "chuva_mm", "temperatura_c"]],
                       on=["municipio_codigo", "produto_codigo", "ano"])
    base = base.dropna(subset=["chuva_mm", "rendimento_medio"])
    atual = base[base["ano"] == ano]
    if atual.empty:
        return [("texto", "Sem dados de clima e rendimento neste ano.")]
    anos = base.groupby("ano").agg(
        chuva=("chuva_mm", "mean"), rend=("rendimento_medio", "median"),
        n=("municipio_codigo", "nunique")).reset_index()
    anos.columns = ["Ano", "Chuva média (mm)", "Rendimento mediano (kg/ha)",
                    "Municípios"]
    t = atual[["municipio", "chuva_mm", "temperatura_c",
               "rendimento_medio"]].sort_values("chuva_mm").rename(columns={
                   "municipio": "Município", "chuva_mm": "Chuva (mm)",
                   "temperatura_c": "Temperatura (°C)",
                   "rendimento_medio": "Rendimento (kg/ha)"})
    return [("texto", "Associação entre chuva da safra e rendimento. Não "
             "demonstra causa: solo, manejo e pragas também influenciam."),
            ("dispersao", f"Chuva e rendimento em {ano}", t, "Chuva (mm)",
             "Rendimento (kg/ha)"),
            ("tabela", "Comparação entre anos", anos),
            ("tabela", f"Municípios em {ano}", t)]


def solo_produtividade(dados, solo, ano):
    if solo is None:
        return [("texto", "Gere a Gold de solo para este relatório.")]
    base = dados[dados["ano"] == ano].merge(
        solo_principal(solo)[["municipio_codigo", "classe"]],
        on="municipio_codigo")
    base = base.dropna(subset=["rendimento_medio"])
    if base.empty:
        return [("texto", "Sem dados neste ano.")]
    t = base.groupby("classe").agg(
        n=("municipio_codigo", "nunique"), med=("rendimento_medio", "median"),
        menor=("rendimento_medio", "min"), maior=("rendimento_medio", "max"))
    t = t.sort_values("med", ascending=False).reset_index()
    t.columns = ["Solo predominante", "Municípios", "Mediana (kg/ha)",
                 "Menor (kg/ha)", "Maior (kg/ha)"]
    return [("texto", "Rendimento municipal agrupado pelo solo predominante. É "
             "uma associação; grupos com poucos municípios pedem cautela."),
            ("barras", "Rendimento mediano por solo (kg/ha)", t,
             "Solo predominante", "Mediana (kg/ha)"),
            ("tabela", "Resumo por solo", t)]


def qualidade(dados, clima, ano):
    do_ano = dados[dados["ano"] == ano]
    total = dados["municipio_codigo"].nunique()
    campos = {"Área plantada": "area_plantada", "Área colhida": "area_colhida",
              "Produção": "quantidade_produzida",
              "Rendimento": "rendimento_medio", "Valor": "valor_producao"}
    t = pd.DataFrame({
        "Indicador (IBGE)": list(campos),
        "Com dado": [do_ano[c].notna().sum() for c in campos.values()]})
    t["Sem dado"] = total - t["Com dado"]
    blocos = [("tabela", f"Cobertura da produção em {ano}", t)]
    if clima is None:
        return blocos + [("texto", "Gold de clima não encontrada.")]
    c = clima[(clima["ano"] == ano) & (clima["produto_codigo"]
              == dados["produto_codigo"].iloc[0])]
    nomes = dados.drop_duplicates("municipio_codigo")[
        ["municipio_codigo", "municipio"]]
    c = nomes.merge(c, on="municipio_codigo", how="left")
    e = c[["municipio", "estacao", "distancia_km", "cobertura_chuva_pct"]]
    e = e.sort_values("distancia_km", ascending=False).rename(columns={
        "municipio": "Município", "estacao": "Estação (chuva)",
        "distancia_km": "Distância (km)",
        "cobertura_chuva_pct": "Cobertura (%)"})
    return blocos + [
        ("texto", f"{int(c['chuva_mm'].notna().sum())} de {total} municípios "
         "têm chuva com cobertura suficiente (mínimo de 80% das horas)."),
        ("tabela", "Estação usada por município", e)]


# ------------------------------------------------------------------ PDF
def estilos():
    base = getSampleStyleSheet()["Normal"]
    normal = ParagraphStyle("n", parent=base, fontSize=9, leading=12,
                            textColor=ESCURO)
    return {"n": normal,
            "h": ParagraphStyle("h", parent=normal, fontName="Helvetica-Bold",
                                fontSize=11.5, leading=15, textColor=VERDE,
                                spaceBefore=8, spaceAfter=5),
            "th": ParagraphStyle("th", parent=normal, fontSize=8, leading=10,
                                 fontName="Helvetica-Bold",
                                 textColor=colors.white),
            "td": ParagraphStyle("td", parent=normal, fontSize=8, leading=10)}


def tabela_pdf(df, est, largura):
    t = formatar_tabela(df)
    linhas = [[Paragraph(escape(str(c)), est["th"]) for c in t.columns]]
    linhas += [[Paragraph(escape(str(v)), est["td"]) for v in r]
               for r in t.itertuples(index=False)]
    # A primeira coluna de texto ganha mais espaço
    pesos = [2.2 if c in ("Município", "Indicador", "Classe de solo",
                          "Indicador (IBGE)", "Solo predominante",
                          "Estação (chuva)") else 1 for c in t.columns]
    tab = Table(linhas, repeatRows=1,
                colWidths=[largura * p / sum(pesos) for p in pesos])
    tab.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), VERDE),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, ZEBRA]),
        ("GRID", (0, 0), (-1, -1), 0.4, LINHA),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE")]))
    return tab


def barras_pdf(df, x, y, largura):
    d = df.dropna(subset=[y])
    desenho = Drawing(largura, 175)
    g = VerticalBarChart()
    g.x, g.y, g.width, g.height = 48, 52, largura - 56, 112
    g.data = [d[y].astype(float).tolist()]
    g.categoryAxis.categoryNames = [
        str(int(v)) if x == "Ano" else str(v)[:18] for v in d[x]]
    g.categoryAxis.labels.fontSize = 7
    g.categoryAxis.labels.angle = 0 if x == "Ano" else 30
    g.categoryAxis.labels.boxAnchor = "n" if x == "Ano" else "ne"
    g.valueAxis.valueMin = 0
    g.valueAxis.labels.fontSize = 7
    g.valueAxis.labelTextFormat = numero
    g.bars[0].fillColor, g.bars[0].strokeColor = VERDE, None
    desenho.add(g)
    return desenho


def dispersao_pdf(df, x, y, largura):
    desenho = Drawing(largura, 195)
    g = LinePlot()
    g.x, g.y, g.width, g.height = 48, 30, largura - 60, 155
    g.data = [list(zip(df[x].astype(float), df[y].astype(float)))]
    g.joinedLines = 0
    g.lines[0].symbol = makeMarker("FilledCircle", size=4)
    g.lines[0].strokeColor = VERDE
    for eixo in (g.xValueAxis, g.yValueAxis):
        eixo.labels.fontSize = 7
        eixo.labelTextFormat = numero
    desenho.add(g)
    desenho.add(String(largura / 2, 5, x, fontSize=8, textAnchor="middle"))
    desenho.add(String(0, 189, y, fontSize=8))
    return desenho


def logo_pdf(c, x, y, lado):
    """Desenha no PDF a mesma marca usada na tela (grade de 48 x 48)."""
    c.saveState()
    c.translate(x, y + lado)
    c.scale(lado / 48, -lado / 48)  # eixo y para baixo, como no SVG
    borda = c.beginPath()
    borda.roundRect(0, 0, 48, 48, 12)
    c.clipPath(borda, stroke=0, fill=0)
    c.setFillColor(colors.HexColor("#173F35"))
    c.rect(0, 0, 48, 48, fill=1, stroke=0)
    c.setFillColor(colors.HexColor("#E8B33D"))
    c.circle(31, 17, 8, fill=1, stroke=0)
    for cor, inicio, curvas in (
            ("#8FBF6A", (0, 29), [(12, 20, 27, 23, 48, 34), (30, 29, 14, 29, 0, 37)]),
            ("#4E9A5B", (0, 37), [(14, 29, 30, 29, 48, 38), (48, 48, 48, 48, 48, 48)])):
        p = c.beginPath()
        p.moveTo(*inicio)
        p.curveTo(*curvas[0])
        if cor == "#8FBF6A":
            p.lineTo(48, 38)
            p.curveTo(*curvas[1])
        else:
            p.lineTo(48, 48)
            p.lineTo(0, 48)
        p.close()
        c.setFillColor(colors.HexColor(cor))
        c.drawPath(p, fill=1, stroke=0)
    c.restoreState()


def gerar_pdf(titulo, subtitulo, blocos):
    saida, est = BytesIO(), estilos()
    emitido = datetime.now().strftime("%d/%m/%Y %H:%M")

    def pagina(c, doc):
        larg, alt = A4
        c.saveState()
        if LOGO.exists():
            c.drawImage(str(LOGO), 15 * mm, alt - 22 * mm, 16 * mm, 16 * mm,
                        preserveAspectRatio=True, mask="auto")
        else:
            logo_pdf(c, 15 * mm, alt - 22 * mm, 16 * mm)
        c.setFillColor(ESCURO)
        c.setFont("Helvetica-Bold", 15)
        c.drawString(35 * mm, alt - 12 * mm, NOME)
        c.setFont("Helvetica", 8)
        c.drawString(35 * mm, alt - 17 * mm,
                     LEMA)
        c.setFont("Helvetica-Bold", 10)
        c.drawRightString(larg - 15 * mm, alt - 12 * mm, titulo)
        c.setFont("Helvetica", 8)
        c.drawRightString(larg - 15 * mm, alt - 17 * mm, subtitulo)
        c.setStrokeColor(VERDE)
        c.setLineWidth(1.2)
        c.line(15 * mm, alt - 25 * mm, larg - 15 * mm, alt - 25 * mm)
        c.setFont("Helvetica", 7)
        c.drawString(15 * mm, 10 * mm, "Fontes: IBGE (PAM e Geociências) e "
                     f"INMET. Emitido em {emitido}.")
        c.drawRightString(larg - 15 * mm, 10 * mm, f"Página {doc.page}")
        c.restoreState()

    doc = SimpleDocTemplate(saida, pagesize=A4, leftMargin=15 * mm,
                            rightMargin=15 * mm, topMargin=30 * mm,
                            bottomMargin=17 * mm, title=titulo)
    largura, itens = doc.width, []
    for bloco in blocos:
        tipo = bloco[0]
        if tipo == "texto":
            itens += [Paragraph(escape(bloco[1]), est["n"]), Spacer(1, 5)]
        elif tipo == "cards":
            linhas = [[Paragraph(escape(n), est["td"]) for n, _ in bloco[1]],
                      [Paragraph(f"<b>{escape(v)}</b>", est["n"])
                       for _, v in bloco[1]]]
            t = Table(linhas, colWidths=[largura / len(bloco[1])] * len(bloco[1]))
            t.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, -1), ZEBRA),
                ("LINEABOVE", (0, 0), (-1, 0), 2, VERDE),
                ("INNERGRID", (0, 0), (-1, -1), 0, ZEBRA),
                ("LINEBEFORE", (1, 0), (-1, -1), 3, colors.white)]))
            itens += [t, Spacer(1, 8)]
        elif tipo == "tabela" and len(bloco[2]):
            itens += [Paragraph(escape(bloco[1]), est["h"]),
                      tabela_pdf(bloco[2], est, largura)]
        elif tipo in ("barras", "dispersao") and len(bloco[2]):
            desenhar = barras_pdf if tipo == "barras" else dispersao_pdf
            itens.append(KeepTogether([
                Paragraph(escape(bloco[1]), est["h"]),
                desenhar(bloco[2], bloco[3], bloco[4], largura)]))
    doc.build(itens, onFirstPage=pagina, onLaterPages=pagina)
    return saida.getvalue()


# ----------------------------------------------------------------- tela
def grafico(tipo, df, x, y):
    if tipo == "barras":
        fig = px.bar(df, x=x, y=y, color_discrete_sequence=["#2F6B45"])
    else:
        fig = px.scatter(df, x=x, y=y, hover_name="Município",
                         color_discrete_sequence=["#2F6B45"])
        fig.update_traces(marker_size=9)
    if x == "Ano":
        fig.update_xaxes(dtick=1)
    fig.update_layout(separators=",.", margin=dict(l=0, r=0, t=10, b=0))
    return fig


def mostrar(blocos):
    for b in blocos:
        if b[0] == "texto":
            st.write(b[1])
        elif b[0] == "cards":
            for col, (nome, valor) in zip(st.columns(len(b[1])), b[1]):
                delta = None
                if valor.endswith("%)"):  # separa a variação do valor
                    valor, delta = valor[:-1].rsplit(" (", 1)
                col.metric(nome, valor, delta)
        elif b[0] == "tabela" and len(b[2]):
            st.subheader(b[1])
            st.dataframe(formatar_tabela(b[2]), hide_index=True)
        elif b[0] in ("barras", "dispersao") and len(b[2]):
            st.subheader(b[1])
            st.plotly_chart(grafico(b[0], b[2], b[3], b[4]))


st.set_page_config(page_title=f"Relatórios | {NOME}", layout="wide",
                   page_icon=str(LOGO) if LOGO.exists() else ICONE_SVG)
aplicar_marca("relatorio")
if not GOLD.exists():
    st.error("Gere primeiro a Gold de produção (2_transform_ibge.bat).")
    st.stop()
df, clima, solo = carregar()

# Grupo do menu: {nome do relatório: (ícone, dica ao passar o mouse)}
MENU = {
    "Produção": {
        "Ficha do município": ("location_on", "Tudo sobre uma cidade"),
        "Resumo da safra": ("agriculture", "Totais e maiores produtores"),
        "Destaques e quedas": ("trending_up", "Quem mais subiu e caiu"),
        "Comparação entre municípios": ("compare_arrows", "Duas ou três cidades"),
    },
    "Clima e solo": {
        "Clima e rendimento": ("rainy", "Chuva e produtividade"),
        "Solo e produtividade": ("landscape", "Rendimento por tipo de solo"),
    },
    "Dados": {
        "Qualidade dos dados": ("fact_check", "O que há e o que falta"),
    },
}
TIPOS = [nome for itens in MENU.values() for nome in itens]


def escolher(nome):
    st.session_state["relatorio"] = nome


tipo = st.session_state.get("relatorio", TIPOS[0])

with st.sidebar:
    for grupo, itens in MENU.items():
        st.subheader(grupo)
        for nome, (icone, dica) in itens.items():
            st.button(nome, key=f"menu_{nome}", help=dica,
                      icon=f":material/{icone}:", use_container_width=True,
                      type="primary" if nome == tipo else "secondary",
                      on_click=escolher, args=(nome,))
    st.divider()
    cultura = st.selectbox("Cultura",
                           sorted(df["produto"].unique(), reverse=True))
    dados = df[df["produto"] == cultura]
    ano = int(st.selectbox("Ano", sorted(dados["ano"].unique(), reverse=True)))

nomes = dict(zip(dados["municipio_codigo"], dados["municipio"]))
codigos = sorted(nomes, key=nomes.get)
subtitulo = f"{cultura} · {ano}"
topo = st.container()  # preenchido depois que o município for escolhido

if tipo == TIPOS[0]:
    codigo = st.selectbox("Município", codigos, format_func=nomes.get)
    blocos = ficha(dados, clima, solo, codigo, ano)
    subtitulo = f"{nomes[codigo]} · {subtitulo}"
elif tipo == TIPOS[3]:
    escolhidos = st.multiselect("Municípios (2 ou 3)", codigos,
                                format_func=nomes.get, max_selections=3)
    blocos = (comparacao(dados, escolhidos, ano)
              if len(escolhidos) >= 2 else None)
elif tipo == TIPOS[1]:
    blocos = resumo_safra(dados, ano)
elif tipo == TIPOS[2]:
    blocos = destaques(dados, ano)
elif tipo == TIPOS[4]:
    blocos = clima_rendimento(dados, clima, ano)
elif tipo == TIPOS[5]:
    blocos = solo_produtividade(dados, solo, ano)
else:
    blocos = qualidade(dados, clima, ano)

with topo:
    cabecalho(tipo, subtitulo)
if blocos is None:
    st.info("Escolha pelo menos dois municípios.")
    st.stop()

mostrar(blocos)

# Emissão do PDF no fim da página
st.divider()
st.download_button(
    "Emitir PDF", gerar_pdf(tipo, subtitulo, blocos),
    file_name=f"safraclima_{tipo.split()[0].lower()}_{ano}.pdf",
    mime="application/pdf", type="primary", icon=":material/picture_as_pdf:",
    use_container_width=True)
st.caption("Fontes: IBGE (PAM e Geociências) e INMET.")
