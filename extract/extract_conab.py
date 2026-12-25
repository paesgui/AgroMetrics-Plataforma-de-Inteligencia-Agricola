"""Baixa o levantamento de safras da CONAB e filtra soja e milho em MS.
Atenção: a CONAB publica por ESTADO, não por município."""
from io import StringIO
from pathlib import Path

import pandas as pd
import requests

URL = ("https://portaldeinformacoes.conab.gov.br/downloads/arquivos/"
       "LevantamentoGraos.txt")
PASTA = Path(__file__).resolve().parents[1] / "dados_conab"


def tratar(conteudo):
    try:
        texto = conteudo.decode("utf-8-sig")
    except UnicodeDecodeError:
        texto = conteudo.decode("latin1")

    df = pd.read_csv(StringIO(texto), sep=";", dtype=str)
    df.columns = df.columns.str.strip()
    for coluna in df.columns:
        df[coluna] = df[coluna].str.strip()

    df = df[(df["uf"] == "MS") & df["produto"].isin(["SOJA", "MILHO"])].copy()
    if df.empty:
        raise SystemExit("Nenhum dado de soja/milho em MS. O arquivo mudou?")

    for coluna in ["area_plantada_mil_ha", "producao_mil_t",
                   "produtividade_mil_ha_mil_t"]:
        df[coluna] = pd.to_numeric(df[coluna].str.replace(",", "."),
                                   errors="coerce")

    df["id_levantamento"] = pd.to_numeric(df["id_levantamento"])
    return df.sort_values(["ano_agricola", "produto", "safra",
                           "id_levantamento"])


def executar():
    print("Baixando levantamento de grãos da CONAB...")
    resposta = requests.get(URL, timeout=300)
    resposta.raise_for_status()

    (PASTA / "bronze").mkdir(parents=True, exist_ok=True)
    (PASTA / "bronze" / "LevantamentoGraos.txt").write_bytes(resposta.content)

    df = tratar(resposta.content)
    saida = PASTA / "conab_ms_soja_milho.csv"
    df.to_csv(saida, index=False, encoding="utf-8-sig")
    print(f"{len(df)} registros salvos em {saida}")


if __name__ == "__main__":
    executar()
