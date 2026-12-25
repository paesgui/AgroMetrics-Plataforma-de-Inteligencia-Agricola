
from pathlib import Path
import pandas as pd


# ============================================================
# CONFIGURACOES
# ============================================================

PASTA_PROJETO = Path(__file__).resolve().parents[1]

PASTA_SILVER = (
    PASTA_PROJETO
    / "dados_inmet"
    / "silver"
)

PASTA_VALIDACAO = (
    PASTA_SILVER
    / "validacao"
)

PASTA_VALIDACAO.mkdir(
    parents=True,
    exist_ok=True
)

ARQUIVOS = sorted(
    arquivo
    for arquivo in PASTA_SILVER.rglob("*.parquet")
    if PASTA_VALIDACAO not in arquivo.parents
)


# ============================================================
# CONVERSAO DO TIMESTAMP
# ============================================================

def converter_timestamp(coluna):
    if pd.api.types.is_numeric_dtype(coluna):
        raise ValueError(
            "Silver antiga (timestamp numérico). "
            "Rode novamente transform/transform_inmet.py"
        )
    return pd.to_datetime(coluna, utc=True, errors="coerce")


    return pd.to_datetime(
        valores,
        unit="us",
        origin="unix",
        utc=True,
        errors="coerce"
    )


# ============================================================
# VALIDAR UM ARQUIVO
# ============================================================

def validar_arquivo(arquivo):

    df = pd.read_parquet(
        arquivo,
        columns=[
            "timestamp_utc",
            "codigo_estacao",
            "estacao",
            "ano"
        ]
    )

    if df.empty:
        raise ValueError("Arquivo vazio.")

    # Guarda a quantidade original de registros
    total_registros = len(df)

    # Conversao correta para datetime UTC
    df["timestamp_utc"] = converter_timestamp(
        df["timestamp_utc"]
    )

    timestamps_invalidos = int(
        df["timestamp_utc"].isna().sum()
    )

    df = df.dropna(
        subset=["timestamp_utc"]
    )

    if df.empty:
        raise ValueError(
            "Nenhum timestamp valido encontrado."
        )

    # Identificacao do ano
    anos = df["ano"].dropna().unique()

    if len(anos) != 1:
        raise ValueError(
            f"Ano inconsistente no arquivo: {anos}"
        )

    ano = int(anos[0])

    # Identificacao da estacao
    codigos = df["codigo_estacao"].dropna().unique()

    if len(codigos) != 1:
        raise ValueError(
            f"Codigo de estacao inconsistente: {codigos}"
        )

    codigo = codigos[0]

    nomes = df["estacao"].dropna().unique()

    estacao = (
        nomes[0]
        if len(nomes) > 0
        else "NAO IDENTIFICADA"
    )

    # ========================================================
    # CALENDARIO ESPERADO
    # ========================================================

    inicio_ano = pd.Timestamp(
        year=ano,
        month=1,
        day=1,
        hour=0,
        tz="UTC"
    )

    fim_ano = pd.Timestamp(
        year=ano,
        month=12,
        day=31,
        hour=23,
        tz="UTC"
    )

    calendario = pd.date_range(
        start=inicio_ano,
        end=fim_ano,
        freq="h"
    )

    horas_esperadas = len(calendario)

    # ========================================================
    # HORARIOS OBSERVADOS
    # ========================================================

    timestamps = pd.DatetimeIndex(
        df["timestamp_utc"]
    )

    observados = timestamps.unique().sort_values()

    duplicidades = (
        len(timestamps) - len(observados)
    )

    # Horarios dentro do ano
    observados_no_ano = observados[
        (observados >= inicio_ano)
        & (observados <= fim_ano)
    ]

    # Horarios fora do ano
    fora_do_ano = observados.difference(
        calendario
    )

    # Horarios esperados que nao foram encontrados
    ausentes = calendario.difference(
        observados_no_ano
    )

    horas_registradas = len(observados_no_ano)

    horas_ausentes = len(ausentes)

    # ========================================================
    # INDICADORES
    # ========================================================

    cobertura = (
        horas_registradas
        / horas_esperadas
    ) * 100

    primeiro = observados.min()

    ultimo = observados.max()

    dias_registrados = (
        observados_no_ano
        .floor("D")
        .nunique()
    )

    dias_esperados = (
        calendario
        .floor("D")
        .nunique()
    )

    ano_completo = (
        horas_ausentes == 0
        and len(fora_do_ano) == 0
        and duplicidades == 0
        and timestamps_invalidos == 0
    )

    return {

        "ano": ano,

        "codigo_estacao": codigo,

        "estacao": estacao,

        "arquivo": arquivo.name,

        "primeiro_registro": primeiro,

        "ultimo_registro": ultimo,

        "total_registros": total_registros,

        "timestamps_invalidos": timestamps_invalidos,

        "horas_registradas": horas_registradas,

        "horas_esperadas": horas_esperadas,

        "horas_ausentes": horas_ausentes,

        "horas_fora_do_ano": len(fora_do_ano),

        "duplicidades": duplicidades,

        "dias_registrados": dias_registrados,

        "dias_esperados": dias_esperados,

        "cobertura_pct": round(
            cobertura,
            2
        ),

        "ano_completo": ano_completo,

        "primeira_hora_ausente": (
            ausentes.min()
            if len(ausentes) > 0
            else None
        ),

        "ultima_hora_ausente": (
            ausentes.max()
            if len(ausentes) > 0
            else None
        )
    }


# ============================================================
# EXECUCAO PRINCIPAL
# ============================================================

def main():

    print("=" * 70)
    print("VALIDACAO DA COBERTURA TEMPORAL - INMET")
    print("=" * 70)

    print("\nPasta do projeto:", PASTA_PROJETO)
    print("Pasta Silver:", PASTA_SILVER)
    print("Arquivos encontrados:", len(ARQUIVOS))

    if not ARQUIVOS:

        print("\nERRO: Nenhum Parquet encontrado.")

        return

    resultados = []
    erros = []

    # ========================================================
    # PROCESSAMENTO
    # ========================================================

    for i, arquivo in enumerate(
        ARQUIVOS,
        start=1
    ):

        print(
            f"[{i}/{len(ARQUIVOS)}] {arquivo.name}"
        )

        try:

            resultado = validar_arquivo(
                arquivo
            )

            resultados.append(resultado)

        except Exception as erro:

            print("ERRO:", erro)

            erros.append({

                "arquivo": arquivo.name,

                "caminho": str(arquivo),

                "erro": str(erro)

            })

    print("\nArquivos processados:", len(resultados))
    print("Arquivos com erro:", len(erros))

    if not resultados:

        print("\nNenhum arquivo validado com sucesso.")

        return

    df = pd.DataFrame(resultados)

    # ========================================================
    # RELATORIO POR ESTACAO
    # ========================================================

    df.to_csv(
        PASTA_VALIDACAO
        / "cobertura_por_estacao.csv",
        index=False,
        encoding="utf-8-sig"
    )

    # ========================================================
    # RESUMO ANUAL
    # ========================================================

    resumo = (
        df.groupby("ano", as_index=False)
        .agg(

            arquivos=("arquivo", "count"),

            estacoes=("codigo_estacao", "nunique"),

            horas_registradas=(
                "horas_registradas",
                "sum"
            ),

            horas_esperadas=(
                "horas_esperadas",
                "sum"
            ),

            horas_ausentes=(
                "horas_ausentes",
                "sum"
            ),

            horas_fora_do_ano=(
                "horas_fora_do_ano",
                "sum"
            ),

            duplicidades=(
                "duplicidades",
                "sum"
            ),

            timestamps_invalidos=(
                "timestamps_invalidos",
                "sum"
            ),

            arquivos_completos=(
                "ano_completo",
                "sum"
            )
        )
    )

    resumo["cobertura_total_pct"] = (
        resumo["horas_registradas"]
        / resumo["horas_esperadas"]
        * 100
    ).round(2)

    resumo.to_csv(
        PASTA_VALIDACAO
        / "cobertura_resumo_anual.csv",
        index=False,
        encoding="utf-8-sig"
    )

    # ========================================================
    # ESTACOES INCOMPLETAS
    # ========================================================

    incompletos = df[
        df["ano_completo"] == False
    ].copy()

    incompletos.to_csv(
        PASTA_VALIDACAO
        / "estacoes_anos_incompletos.csv",
        index=False,
        encoding="utf-8-sig"
    )

    # ========================================================
    # RELATORIO DE ERROS
    # ========================================================

    if erros:

        pd.DataFrame(erros).to_csv(
            PASTA_VALIDACAO
            / "erros_validacao.csv",
            index=False,
            encoding="utf-8-sig"
        )

    # ========================================================
    # RESULTADO FINAL
    # ========================================================

    print("\n")

    print("=" * 70)
    print("RESULTADO DA VALIDACAO")
    print("=" * 70)

    print("Arquivos encontrados:", len(ARQUIVOS))

    print("Arquivos validados:", len(resultados))

    print("Arquivos com erro:", len(erros))

    print(
        "Arquivos com ano completo:",
        int(df["ano_completo"].sum())
    )

    print(
        "Arquivos com ano incompleto:",
        len(incompletos)
    )

    print("\nRESUMO POR ANO:\n")

    print(
        resumo.to_string(index=False)
    )

    print("\nRelatorios salvos em:")
    print(PASTA_VALIDACAO)


if __name__ == "__main__":

    main()
