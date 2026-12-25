
import pandas as pd
from pathlib import Path
from collections import Counter
import time

# ============================================================
# CONFIGURAÇÕES
# ============================================================

ARQUIVO_ENTRADA = Path(__file__).resolve().parents[1] / "dados_ibge/producao_agricola_ms_completa.csv"

PASTA_SAIDA = Path(__file__).resolve().parents[1] / "dados_ibge/silver"

TAMANHO_BLOCO = 100_000

# ============================================================
# RENOMEAÇÃO DAS COLUNAS
# ============================================================

RENOMEAR_COLUNAS = {
    "NC": "nivel_territorial_codigo",
    "NN": "nivel_territorial",
    "MC": "metadado_codigo",
    "MN": "metadado_nome",
    "V": "valor_original",
    "D1C": "municipio_codigo",
    "D1N": "municipio",
    "D2C": "variavel_codigo",
    "D2N": "variavel",
    "D3C": "ano_codigo",
    "D3N": "ano",
    "D4C": "produto_codigo",
    "D4N": "produto"
}

# ============================================================
# VERIFICAÇÕES INICIAIS
# ============================================================

inicio = time.time()

print("=" * 65)
print("TRANSFORMAÇÃO DA BASE AGRÍCOLA - CAMADA SILVER")
print("=" * 65)

if not ARQUIVO_ENTRADA.exists():
    raise FileNotFoundError(
        f"Arquivo de entrada não encontrado: {ARQUIVO_ENTRADA}"
    )

PASTA_SAIDA.mkdir(parents=True, exist_ok=True)

# Remove arquivos antigos gerados por este mesmo processo.
# Isso evita que arquivos de execuções anteriores permaneçam na pasta.
for arquivo in PASTA_SAIDA.glob("pam_ms_parte_*.parquet"):
    arquivo.unlink()

# ============================================================
# CONTADORES
# ============================================================

total_registros = 0
total_arquivos = 0

contagem_status = Counter()

# ============================================================
# PROCESSAMENTO EM BLOCOS
# ============================================================

try:

    leitor = pd.read_csv(
        ARQUIVO_ENTRADA,
        chunksize=TAMANHO_BLOCO,
        dtype=str,
        encoding="utf-8"
    )

    for numero_bloco, df in enumerate(leitor, start=1):

        print(f"\nProcessando bloco {numero_bloco}...")

        # ----------------------------------------------------
        # 1. RENOMEAR COLUNAS
        # ----------------------------------------------------

        df = df.rename(columns=RENOMEAR_COLUNAS)

        # ----------------------------------------------------
        # 2. LIMPAR VALOR ORIGINAL
        # ----------------------------------------------------

        df["valor_original"] = (
            df["valor_original"]
            .fillna("")
            .str.strip()
        )

        valores = df["valor_original"]

        # ----------------------------------------------------
        # 3. TRATAR MARCADORES DO IBGE
        # ----------------------------------------------------

        # O marcador "-" representa zero.
        # Os marcadores ".." e "..." permanecem sem valor numérico.

        valores_para_conversao = valores.replace({
            "-": "0"
        })

        # ----------------------------------------------------
        # 4. CONVERTER PARA NÚMERO
        # ----------------------------------------------------

        df["valor_numerico"] = pd.to_numeric(
            valores_para_conversao,
            errors="coerce"
        )

        # ----------------------------------------------------
        # 5. CLASSIFICAR OS VALORES
        # ----------------------------------------------------

        df["status_valor"] = "outro_simbolo"

        # Valores numéricos válidos
        df.loc[
            df["valor_numerico"].notna(),
            "status_valor"
        ] = "disponivel"

        # Marcador de zero
        df.loc[
            valores == "-",
            "status_valor"
        ] = "zero"

        # Dado não aplicável
        df.loc[
            valores == "..",
            "status_valor"
        ] = "nao_aplicavel"

        # Dado desconhecido ou não disponível
        df.loc[
            valores == "...",
            "status_valor"
        ] = "indisponivel"

        # Valores vazios
        df.loc[
            valores == "",
            "status_valor"
        ] = "vazio"

        # ----------------------------------------------------
        # 6. PADRONIZAR TIPOS
        # ----------------------------------------------------

        df["ano"] = pd.to_numeric(
            df["ano"],
            errors="coerce"
        ).astype("Int64")

        colunas_codigo = [
            "nivel_territorial_codigo",
            "metadado_codigo",
            "municipio_codigo",
            "variavel_codigo",
            "ano_codigo",
            "produto_codigo"
        ]

        for coluna in colunas_codigo:
            if coluna in df.columns:
                df[coluna] = df[coluna].astype("string")

        # ----------------------------------------------------
        # 7. CONTABILIZAR STATUS
        # ----------------------------------------------------

        contagem_status.update(
            df["status_valor"].value_counts().to_dict()
        )

        total_registros += len(df)

        # ----------------------------------------------------
        # 8. SALVAR PARQUET
        # ----------------------------------------------------

        nome_arquivo = (
            f"pam_ms_parte_{numero_bloco:03d}.parquet"
        )

        caminho_saida = PASTA_SAIDA / nome_arquivo

        df.to_parquet(
            caminho_saida,
            index=False,
            engine="pyarrow",
            compression="snappy"
        )

        total_arquivos += 1

        print(f"Registros processados: {len(df):,}")
        print(f"Arquivo salvo: {caminho_saida}")

except Exception as erro:

    print("\nERRO DURANTE A TRANSFORMAÇÃO:")
    print(erro)
    raise

# ============================================================
# RELATÓRIO FINAL
# ============================================================

tempo_total = time.time() - inicio

print("\n")
print("=" * 65)
print("RELATÓRIO FINAL - CAMADA SILVER")
print("=" * 65)

print(f"\nTotal de registros: {total_registros:,}")
print(f"Arquivos Parquet gerados: {total_arquivos}")

print("\nCLASSIFICAÇÃO DOS VALORES:")

ordem_status = [
    "disponivel",
    "zero",
    "nao_aplicavel",
    "indisponivel",
    "vazio",
    "outro_simbolo"
]

for status in ordem_status:

    quantidade = contagem_status.get(status, 0)

    percentual = (
        quantidade / total_registros * 100
        if total_registros > 0
        else 0
    )

    print(
        f"{status:20} "
        f"{quantidade:>12,} "
        f"({percentual:6.2f}%)"
    )

print("\nCONFERÊNCIA:")

total_classificado = sum(contagem_status.values())

print(f"Registros processados: {total_registros:,}")
print(f"Registros classificados: {total_classificado:,}")

if total_registros == total_classificado:
    print("Resultado: OK - todos os registros foram classificados.")
else:
    print("ATENÇÃO: divergência na quantidade de registros.")

print(f"\nTempo de execução: {tempo_total:.2f} segundos")

print("\nTransformação da camada Silver concluída!")
print("=" * 65)
