import duckdb
from pathlib import Path

# ============================================================
# CONFIGURAÇÕES
# ============================================================

PASTA_SILVER = Path(__file__).resolve().parents[1] / "dados_ibge/silver"

PADRAO_PARQUET = str(
    PASTA_SILVER / "pam_ms_parte_*.parquet"
)

# Dimensões que identificam uma observação na tabela SIDRA.
CHAVE = [
    "nivel_territorial_codigo",
    "metadado_codigo",
    "municipio_codigo",
    "variavel_codigo",
    "ano_codigo",
    "produto_codigo"
]

# ============================================================
# EXECUÇÃO
# ============================================================

print("=" * 65)
print("ANÁLISE DE DUPLICIDADES - CAMADA SILVER")
print("=" * 65)

if not list(PASTA_SILVER.glob("pam_ms_parte_*.parquet")):
    raise FileNotFoundError("Arquivos Parquet não encontrados.")

con = duckdb.connect()

arquivo_sql = PADRAO_PARQUET.replace("\\", "/")

# Total de registros
total = con.execute(f"""
    SELECT COUNT(*)
    FROM read_parquet('{arquivo_sql}')
""").fetchone()[0]

# Quantidade de combinações únicas da chave
unicos = con.execute(f"""
    SELECT COUNT(*)
    FROM (
        SELECT DISTINCT
            nivel_territorial_codigo,
            metadado_codigo,
            municipio_codigo,
            variavel_codigo,
            ano_codigo,
            produto_codigo
        FROM read_parquet('{arquivo_sql}')
    )
""").fetchone()[0]

# Grupos duplicados
duplicados = con.execute(f"""
    SELECT
        nivel_territorial_codigo,
        metadado_codigo,
        municipio_codigo,
        variavel_codigo,
        ano_codigo,
        produto_codigo,
        COUNT(*) AS quantidade
    FROM read_parquet('{arquivo_sql}')
    GROUP BY
        nivel_territorial_codigo,
        metadado_codigo,
        municipio_codigo,
        variavel_codigo,
        ano_codigo,
        produto_codigo
    HAVING COUNT(*) > 1
    ORDER BY quantidade DESC
""").fetchdf()

# ============================================================
# RELATÓRIO
# ============================================================

print(f"\nTotal de registros: {total:,}")
print(f"Combinações únicas: {unicos:,}")
print(f"Grupos duplicados: {len(duplicados):,}")
print(f"Registros excedentes: {total - unicos:,}")

if len(duplicados) == 0:
    print("\nRESULTADO: nenhuma duplicidade encontrada.")
else:
    print("\nATENÇÃO: foram encontradas duplicidades.")
    print("\nPRIMEIROS 20 GRUPOS:")
    print(duplicados.head(20).to_string(index=False))

con.close()

print("\nAnálise concluída.")
print("=" * 65)
