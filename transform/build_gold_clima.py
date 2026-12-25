"""Clima por município, cultura e safra, usando a estação INMET mais próxima."""
import re
import unicodedata
from pathlib import Path

import numpy as np
import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
SILVER = RAIZ / "dados_inmet" / "silver"
SAIDA = RAIZ / "dados_inmet" / "gold" / "gold_clima_municipio.parquet"
MUNICIPIOS = RAIZ / "dados_geo" / "municipios_ms.csv"
COBERTURA_MINIMA = 0.80

# Janelas aproximadas: (mês inicial, mês final), terminando no ano do IBGE
SAFRAS = {"40124": (10, 3),   # soja: outubro do ano anterior a março
          "40122": (2, 7)}    # milho 2ª safra: fevereiro a julho
VARIAVEIS = {"chuva": "PRECIPITACAO TOTAL",
             "temperatura": "TEMPERATURA DO AR - BULBO SECO",
             "umidade": "UMIDADE RELATIVA DO AR, HORARIA",
             "temperatura_max": "TEMPERATURA MAXIMA NA HORA"}


def sem_acento(texto):
    texto = unicodedata.normalize("NFKD", str(texto))
    return texto.encode("ascii", "ignore").decode().upper().strip()


def ler_estacao_ano(caminho):
    df = pd.read_parquet(caminho)
    base = pd.DataFrame({
        "quando": pd.to_datetime(df["timestamp_utc"], utc=True),
        "codigo": df["codigo_estacao"],
        "estacao": df["estacao"],
        "lat": df["latitude"],
        "lon": df["longitude"],
    })
    for nome, prefixo in VARIAVEIS.items():
        if nome == "temperatura_max":
            # Aceita variações de grafia e acentos corrompidos no cabeçalho
            colunas = [c for c in df.columns if re.match(
                r"TEMPERATURA M.{0,3}XIMA", sem_acento(c))]
        else:
            colunas = [c for c in df.columns
                       if sem_acento(c).startswith(prefixo)]
        if colunas:
            serie = df[colunas].bfill(axis=1).iloc[:, 0]
            base[nome] = pd.to_numeric(serie, errors="coerce")
        else:
            base[nome] = np.nan
    base.loc[base["chuva"] < 0, "chuva"] = np.nan
    # Descarta picos impossíveis para MS antes de calcular a máxima
    base.loc[~base["temperatura_max"].between(-10, 50), "temperatura_max"] = np.nan
    return base.dropna(subset=["quando"])


def resumir_safras(horas):
    linhas = []
    for produto, (mes_ini, mes_fim) in SAFRAS.items():
        for ano in range(horas["quando"].dt.year.min(),
                         horas["quando"].dt.year.max() + 1):
            inicio = pd.Timestamp(
                year=ano - 1 if mes_ini > mes_fim else ano,
                month=mes_ini, day=1, tz="UTC")
            fim = (pd.Timestamp(year=ano, month=mes_fim, day=1, tz="UTC")
                   + pd.offsets.MonthBegin(1))
            janela = horas[(horas["quando"] >= inicio)
                           & (horas["quando"] < fim)]
            esperado = (fim - inicio) / pd.Timedelta(hours=1)

            for codigo, g in janela.groupby("codigo"):
                g = g.drop_duplicates("quando")
                cobertura = g[list(VARIAVEIS)].count() / esperado
                # Sem cobertura suficiente o valor fica vazio, nunca zero
                ok = cobertura >= COBERTURA_MINIMA
                linhas.append({
                    "produto_codigo": produto, "ano": ano, "codigo": codigo,
                    "estacao": g["estacao"].iloc[-1],
                    "lat": g["lat"].iloc[-1], "lon": g["lon"].iloc[-1],
                    "chuva_mm": g["chuva"].sum() if ok["chuva"] else np.nan,
                    "temperatura_c":
                        g["temperatura"].mean() if ok["temperatura"] else np.nan,
                    "temperatura_max_c": g["temperatura_max"].max()
                        if ok["temperatura_max"] else np.nan,
                    "umidade_pct":
                        g["umidade"].mean() if ok["umidade"] else np.nan,
                    "cobertura_chuva_pct": 100 * cobertura["chuva"],
                })
    return pd.DataFrame(linhas)


def distancia_km(lat1, lon1, lat2, lon2):
    lat1, lon1, lat2, lon2 = map(np.radians, (lat1, lon1, lat2, lon2))
    a = (np.sin((lat2 - lat1) / 2) ** 2
         + np.cos(lat1) * np.cos(lat2) * np.sin((lon2 - lon1) / 2) ** 2)
    return 2 * 6371 * np.arcsin(np.sqrt(a))


def ligar_municipios(safras, municipios):
    # Chuva e temperatura escolhem cada uma a sua estação mais próxima
    chaves = ["municipio_codigo", "produto_codigo", "ano"]
    chuva = mais_proxima(safras, municipios, "chuva_mm")
    temp = mais_proxima(safras, municipios, "temperatura_c")
    temp = temp[chaves + ["temperatura_c", "temperatura_max_c", "estacao", "distancia_km"]].rename(
        columns={"estacao": "estacao_temperatura",
                 "distancia_km": "distancia_temperatura_km"})
    return chuva.drop(columns=["temperatura_c", "temperatura_max_c"]).merge(temp, on=chaves,
                                                     how="outer")


def mais_proxima(safras, municipios, variavel):
    validas = safras.dropna(subset=[variavel, "lat", "lon"])
    pares = validas.merge(
        municipios[["municipio_codigo", "latitude", "longitude"]], how="cross")
    pares["distancia_km"] = distancia_km(
        pares["latitude"], pares["longitude"], pares["lat"], pares["lon"])
    melhor = pares.sort_values("distancia_km").drop_duplicates(
        ["municipio_codigo", "produto_codigo", "ano"])
    return melhor.drop(columns=["latitude", "longitude", "lat", "lon"])


def executar():
    arquivos = sorted(SILVER.rglob("*.parquet"))
    if not arquivos or not MUNICIPIOS.exists():
        raise SystemExit("Faltam a Silver do INMET ou o municipios_ms.csv.")
    municipios = pd.read_csv(MUNICIPIOS, dtype={"municipio_codigo": str})
    if "latitude" not in municipios:
        raise SystemExit("Atualize e rode o extract_ibge_geo.py.")

    print(f"Lendo {len(arquivos)} arquivos do INMET...")
    horas = pd.concat(map(ler_estacao_ano, arquivos), ignore_index=True)
    gold = ligar_municipios(resumir_safras(horas), municipios)
    SAIDA.parent.mkdir(parents=True, exist_ok=True)
    gold.to_parquet(SAIDA, index=False)
    print(f"{len(gold)} registros salvos em {SAIDA}")
    total = gold["temperatura_max_c"].notna().sum()
    print(f"Registros com temperatura máxima: {total}")


if __name__ == "__main__":
    executar()
