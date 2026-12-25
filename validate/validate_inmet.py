
from pathlib import Path
import pandas as pd
import numpy as np

# ============================================================
# CONFIGURACOES
# ============================================================

PASTA_SILVER = Path(__file__).resolve().parents[1] / "dados_inmet/silver"
PASTA_RELATORIOS = PASTA_SILVER / "validacao"

PASTA_RELATORIOS.mkdir(parents=True, exist_ok=True)

ARQUIVOS = sorted(PASTA_SILVER.glob("*/*.parquet"))

COLUNAS_METEOROLOGICAS = [
    "precipitacao_mm",
    "pressao_estacao_mb",
    "pressao_max_mb",
    "pressao_min_mb",
    "radiacao_global_kj_m2",
    "temperatura_ar_c",
    "temperatura_orvalho_c",
    "temperatura_max_c",
    "temperatura_min_c",
    "orvalho_max_c",
    "orvalho_min_c",
    "umidade_max_pct",
    "umidade_min_pct",
    "umidade_relativa_pct",
    "vento_direcao_graus",
    "vento_rajada_max_ms",
    "vento_velocidade_ms",
]

COLUNAS_OBRIGATORIAS = [
    "timestamp_utc",
    "ano",
    "codigo_estacao",
    "estacao",
    "uf",
]


# ============================================================
# VALIDACAO DE CADA ARQUIVO
# ============================================================

def converter_timestamp(coluna):
    if pd.api.types.is_numeric_dtype(coluna):
        raise ValueError(
            "Silver antiga (timestamp numérico). "
            "Rode novamente transform/transform_inmet.py"
        )
    return pd.to_datetime(coluna, utc=True, errors="coerce")


def validar_arquivo(arquivo):

    df = pd.read_parquet(arquivo)

    erros = []

    # Verifica colunas obrigatorias

    ausentes = [
        c for c in COLUNAS_OBRIGATORIAS
        if c not in df.columns
    ]

    if ausentes:
        erros.append(
            f"Colunas obrigatorias ausentes: {ausentes}"
        )

    if ausentes:
        return {
            "arquivo": arquivo.name,
            "ano": arquivo.parent.name,
            "codigo_estacao": None,
            "estacao": None,
            "registros": len(df),
            "primeiro_registro": None,
            "ultimo_registro": None,
            "duplicados_timestamp": None,
            "intervalos_maiores_1h": None,
            "horas_ausentes_estimadas": None,
            "timestamp_nulos": None,
            "erro": " | ".join(erros),
        }, None

    # Identificacao

    codigo = df["codigo_estacao"].iloc[0]
    estacao = df["estacao"].iloc[0]

    # Converte timestamp

    df["timestamp_utc"] = converter_timestamp(df["timestamp_utc"])

    nulos_timestamp = int(
        df["timestamp_utc"].isna().sum()
    )

    timestamps_validos = (
        df["timestamp_utc"]
        .dropna()
        .sort_values()
    )

    primeiro = (
        timestamps_validos.min()
        if len(timestamps_validos) else None
    )

    ultimo = (
        timestamps_validos.max()
        if len(timestamps_validos) else None
    )

    # Duplicidade de horario

    duplicados = int(
        df["timestamp_utc"]
        .dropna()
        .duplicated()
        .sum()
    )

    # Intervalos maiores que uma hora

    diferencas = timestamps_validos.diff()

    intervalos_maiores = int(
        (diferencas > pd.Timedelta(hours=1)).sum()
    )

    # Estimativa de horas ausentes.
    # Considera somente intervalos multiplos de uma hora.

    diferencas_horas = (
        diferencas.dt.total_seconds() / 3600
    )

    horas_ausentes = int(
        np.maximum(
            np.floor(diferencas_horas - 1),
            0
        ).sum()
    )

    resultado = {

        "arquivo": arquivo.name,

        "ano": arquivo.parent.name,

        "codigo_estacao": codigo,

        "estacao": estacao,

        "registros": len(df),

        "primeiro_registro": primeiro,

        "ultimo_registro": ultimo,

        "duplicados_timestamp": duplicados,

        "intervalos_maiores_1h": intervalos_maiores,

        "horas_ausentes_estimadas": horas_ausentes,

        "timestamp_nulos": nulos_timestamp,

        "erro": " | ".join(erros) if erros else None,
    }

    # Contagem de nulos por coluna

    nulos = df.isna().sum()

    total_nulos = pd.DataFrame({

        "arquivo": arquivo.name,

        "ano": arquivo.parent.name,

        "codigo_estacao": codigo,

        "coluna": nulos.index,

        "nulos": nulos.values,

        "total_registros": len(df),

    })

    return resultado, total_nulos


# ============================================================
# EXECUCAO
# ============================================================

def main():

    print("=" * 70)
    print("VALIDACAO DA CAMADA SILVER - INMET")
    print("=" * 70)

    print(
        f"\nArquivos Parquet encontrados: {len(ARQUIVOS)}"
    )

    resultados = []
    nulos_arquivos = []

    for i, arquivo in enumerate(ARQUIVOS, start=1):

        print(
            f"\n[{i}/{len(ARQUIVOS)}] {arquivo.name}"
        )

        try:

            resultado, nulos = validar_arquivo(arquivo)

            resultados.append(resultado)

            if nulos is not None:
                nulos_arquivos.append(nulos)

            print(
                "Registros:",
                resultado["registros"],
                "| Estacao:",
                resultado["codigo_estacao"],
                "| Duplicados:",
                resultado["duplicados_timestamp"]
            )

        except Exception as erro:

            print("ERRO:", erro)

            resultados.append({

                "arquivo": arquivo.name,

                "ano": arquivo.parent.name,

                "codigo_estacao": None,

                "estacao": None,

                "registros": 0,

                "primeiro_registro": None,

                "ultimo_registro": None,

                "duplicados_timestamp": None,

                "intervalos_maiores_1h": None,

                "horas_ausentes_estimadas": None,

                "timestamp_nulos": None,

                "erro": str(erro),
            })

    # ========================================================
    # RELATORIO POR ARQUIVO
    # ========================================================

    df_resultados = pd.DataFrame(resultados)

    df_resultados.to_csv(
        PASTA_RELATORIOS / "validacao_por_arquivo.csv",
        index=False,
        encoding="utf-8-sig"
    )

    # ========================================================
    # RELATORIO DE NULOS
    # ========================================================

    if nulos_arquivos:

        df_nulos = pd.concat(
            nulos_arquivos,
            ignore_index=True
        )

        df_nulos.to_csv(
            PASTA_RELATORIOS / "nulos_por_arquivo.csv",
            index=False,
            encoding="utf-8-sig"
        )

        resumo_nulos = (
            df_nulos
            .groupby("coluna", as_index=False)
            .agg(
                total_nulos=("nulos", "sum"),
                total_registros=("total_registros", "sum")
            )
        )

        resumo_nulos["percentual_nulos"] = (
            resumo_nulos["total_nulos"]
            / resumo_nulos["total_registros"]
            * 100
        )

        resumo_nulos.to_csv(
            PASTA_RELATORIOS / "resumo_nulos.csv",
            index=False,
            encoding="utf-8-sig"
        )

    # ========================================================
    # RESUMO ANUAL
    # ========================================================

    resumo_anual = (
        df_resultados
        .groupby("ano", as_index=False)
        .agg(
            arquivos=("arquivo", "count"),
            registros=("registros", "sum"),
            estacoes=("codigo_estacao", "nunique"),
            duplicados=("duplicados_timestamp", "sum"),
            intervalos_maiores_1h=(
                "intervalos_maiores_1h", "sum"
            ),
            horas_ausentes=(
                "horas_ausentes_estimadas", "sum"
            ),
            timestamps_nulos=("timestamp_nulos", "sum")
        )
    )

    resumo_anual.to_csv(
        PASTA_RELATORIOS / "resumo_anual.csv",
        index=False,
        encoding="utf-8-sig"
    )

    # ========================================================
    # RESUMO GERAL
    # ========================================================

    total_registros = int(
        df_resultados["registros"].sum()
    )

    total_duplicados = int(
        df_resultados["duplicados_timestamp"]
        .fillna(0).sum()
    )

    total_intervalos = int(
        df_resultados["intervalos_maiores_1h"]
        .fillna(0).sum()
    )

    total_horas_ausentes = int(
        df_resultados["horas_ausentes_estimadas"]
        .fillna(0).sum()
    )

    total_timestamps_nulos = int(
        df_resultados["timestamp_nulos"]
        .fillna(0).sum()
    )

    print("\n")
    print("=" * 70)
    print("RESUMO GERAL DA VALIDACAO")
    print("=" * 70)

    print("Arquivos encontrados:", len(ARQUIVOS))

    print("Arquivos validados:", len(df_resultados))

    print("Total de registros:", total_registros)

    print(
        "Estações distintas:",
        df_resultados["codigo_estacao"].nunique()
    )

    print("Timestamps duplicados:", total_duplicados)

    print("Intervalos maiores que 1 hora:", total_intervalos)

    print("Horas ausentes estimadas:", total_horas_ausentes)

    print("Timestamps nulos:", total_timestamps_nulos)

    print("\nRESUMO POR ANO:")

    print(resumo_anual.to_string(index=False))

    print("\nRELATORIOS SALVOS EM:")

    print(PASTA_RELATORIOS)

    print("\nValidacao finalizada.")


if __name__ == "__main__":
    main()
