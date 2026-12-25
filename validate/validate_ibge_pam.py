
import pandas as pd
from pathlib import Path

# ============================================================
# CONFIGURAÇÕES
# ============================================================

PASTA_SILVER = Path(__file__).resolve().parents[1] / "dados_ibge/silver"

ARQUIVOS = sorted(
    PASTA_SILVER.glob("pam_ms_parte_*.parquet")
)

COLUNAS_ESPERADAS = [
    "nivel_territorial_codigo",
    "nivel_territorial",
    "metadado_codigo",
    "metadado_nome",
    "valor_original",
    "municipio_codigo",
    "municipio",
    "variavel_codigo",
    "variavel",
    "ano_codigo",
    "ano",
    "produto_codigo",
    "produto",
    "valor_numerico",
    "status_valor"
]

# ============================================================
# CONTADORES
# ============================================================

total_registros = 0
total_nulos = {}
total_status = {}
municipios = set()
produtos = set()
variaveis = set()
anos = set()

erros = []

print("=" * 65)
print("VALIDAÇÃO DA CAMADA SILVER")
print("=" * 65)

# ============================================================
# VERIFICAR ARQUIVOS
# ============================================================

if not ARQUIVOS:
    raise FileNotFoundError(
        "Nenhum arquivo Parquet encontrado na pasta Silver."
    )

print(f"\nArquivos encontrados: {len(ARQUIVOS)}")

# ============================================================
# LER E VALIDAR CADA ARQUIVO
# ============================================================

for arquivo in ARQUIVOS:

    print(f"\nValidando: {arquivo.name}")

    try:
        df = pd.read_parquet(arquivo)

        total_registros += len(df)

        # Verificar colunas
        colunas_faltantes = [
            coluna
            for coluna in COLUNAS_ESPERADAS
            if coluna not in df.columns
        ]

        if colunas_faltantes:
            erros.append(
                f"{arquivo.name}: colunas ausentes "
                f"{colunas_faltantes}"
            )

        # Verificar valores nulos
        nulos = df.isna().sum()

        for coluna, quantidade in nulos.items():
            total_nulos[coluna] = (
                total_nulos.get(coluna, 0) + quantidade
            )

        # Contabilizar status
        status = df["status_valor"].value_counts()

        for nome, quantidade in status.items():
            total_status[nome] = (
                total_status.get(nome, 0) + quantidade
            )

        # Coletar dimensões
        municipios.update(
            df["municipio"].dropna().unique()
        )

        produtos.update(
            df["produto"].dropna().unique()
        )

        variaveis.update(
            df["variavel"].dropna().unique()
        )

        anos.update(
            df["ano"].dropna().astype(int).unique()
        )

        print(f"Registros: {len(df):,}")
        print("Leitura: OK")

    except Exception as erro:
        erros.append(
            f"{arquivo.name}: erro de leitura - {erro}"
        )

# ============================================================
# RELATÓRIO FINAL
# ============================================================

print("\n")
print("=" * 65)
print("RELATÓRIO DE VALIDAÇÃO")
print("=" * 65)

print(f"\nTotal de arquivos: {len(ARQUIVOS)}")
print(f"Total de registros: {total_registros:,}")

print("\nDIMENSÕES DA BASE")
print(f"Municípios: {len(municipios)}")
print(f"Produtos: {len(produtos)}")
print(f"Variáveis: {len(variaveis)}")
print(f"Anos: {len(anos)}")

if anos:
    print(f"Período: {min(anos)} até {max(anos)}")

print("\nSTATUS DOS VALORES")

for nome, quantidade in sorted(total_status.items()):
    print(f"{nome:20} {quantidade:>12,}")

print("\nVALORES NULOS POR COLUNA")

for coluna, quantidade in sorted(total_nulos.items()):
    if quantidade > 0:
        print(f"{coluna:30} {quantidade:>12,}")

print("\nVERIFICAÇÃO DE COLUNAS")

if erros:
    for erro in erros:
        print(f"ERRO: {erro}")
else:
    print("Todos os arquivos foram lidos sem erros.")

print("\nVERIFICAÇÃO FINAL")

if total_registros == 2_826_304:
    print("Quantidade de registros: OK")
else:
    print("ATENÇÃO: quantidade diferente da extração original.")

if len(municipios) == 79:
    print("Municípios: OK")
else:
    print("ATENÇÃO: quantidade de municípios diferente de 79.")

if len(variaveis) == 8:
    print("Variáveis: OK")
else:
    print("ATENÇÃO: quantidade de variáveis diferente de 8.")

if not erros:
    print("\nValidação de leitura concluída.")
else:
    print("\nForam encontrados problemas. Verifique os erros.")

print("=" * 65)
