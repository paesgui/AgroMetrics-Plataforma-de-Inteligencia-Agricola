
import duckdb
from pathlib import Path
import time

# ============================================================
# CONFIGURAÇÕES
# ============================================================

PASTA_SILVER = Path(__file__).resolve().parents[1] / "dados_ibge/silver"
PASTA_GOLD = Path(__file__).resolve().parents[1] / "dados_ibge/gold"

ARQUIVOS_SILVER = str(
    PASTA_SILVER / "pam_ms_parte_*.parquet"
).replace("\\", "/")

ARQUIVO_GOLD = (
    PASTA_GOLD / "gold_producao_agricola_municipal.parquet"
)

PASTA_GOLD.mkdir(parents=True, exist_ok=True)

inicio = time.time()

# ============================================================
# CÓDIGOS DOS PRODUTOS E INDICADORES
# ============================================================

PRODUTOS = ["40124", "40122"]

VARIAVEIS = [
    "214",   # Quantidade produzida
    "112",   # Rendimento médio
    "215",   # Valor da produção
    "216",   # Área colhida
    "8331"   # Área plantada
]

# ============================================================
# CONEXÃO DUCKDB
# ============================================================

con = duckdb.connect()

print("=" * 65)
print("GERAÇÃO DA CAMADA GOLD")
print("=" * 65)

# ============================================================
# CONSULTA E TRANSFORMAÇÃO
# ============================================================

consulta = f"""
    SELECT

        municipio_codigo,
        municipio,
        CAST(ano AS INTEGER) AS ano,
        produto_codigo,
        produto,

        -- Quantidade produzida
        MAX(
            CASE
                WHEN variavel_codigo = '214'
                THEN valor_numerico
            END
        ) AS quantidade_produzida,

        MAX(
            CASE
                WHEN variavel_codigo = '214'
                THEN status_valor
            END
        ) AS status_quantidade_produzida,

        -- Rendimento médio
        MAX(
            CASE
                WHEN variavel_codigo = '112'
                THEN valor_numerico
            END
        ) AS rendimento_medio,

        MAX(
            CASE
                WHEN variavel_codigo = '112'
                THEN status_valor
            END
        ) AS status_rendimento_medio,

        -- Valor da produção
        MAX(
            CASE
                WHEN variavel_codigo = '215'
                THEN valor_numerico
            END
        ) AS valor_producao,

        MAX(
            CASE
                WHEN variavel_codigo = '215'
                THEN metadado_nome
            END
        ) AS unidade_valor_producao,

        MAX(
            CASE
                WHEN variavel_codigo = '215'
                THEN status_valor
            END
        ) AS status_valor_producao,

        -- Área colhida
        MAX(
            CASE
                WHEN variavel_codigo = '216'
                THEN valor_numerico
            END
        ) AS area_colhida,

        MAX(
            CASE
                WHEN variavel_codigo = '216'
                THEN status_valor
            END
        ) AS status_area_colhida,

        -- Área plantada
        MAX(
            CASE
                WHEN variavel_codigo = '8331'
                THEN valor_numerico
            END
        ) AS area_plantada,

        MAX(
            CASE
                WHEN variavel_codigo = '8331'
                THEN status_valor
            END
        ) AS status_area_plantada

    FROM read_parquet('{ARQUIVOS_SILVER}')

    WHERE
        produto_codigo IN ('40124', '40122')
        AND variavel_codigo IN (
            '214',
            '112',
            '215',
            '216',
            '8331'
        )

    GROUP BY
        municipio_codigo,
        municipio,
        ano,
        produto_codigo,
        produto
"""

# ============================================================
# GERAR PARQUET GOLD
# ============================================================

print("\nTransformando dados...")

con.execute(f"""
    COPY (
        {consulta}
    )
    TO '{str(ARQUIVO_GOLD).replace("\\", "/")}'
    (
        FORMAT PARQUET,
        COMPRESSION ZSTD
    )
""")

# ============================================================
# VALIDAR RESULTADO
# ============================================================

print("\nValidando tabela Gold...")

resumo = con.execute(f"""
    SELECT
        COUNT(*) AS total_registros,
        COUNT(DISTINCT municipio_codigo) AS municipios,
        COUNT(DISTINCT produto_codigo) AS produtos,
        COUNT(DISTINCT ano) AS anos,
        MIN(ano) AS primeiro_ano,
        MAX(ano) AS ultimo_ano
    FROM read_parquet(
        '{str(ARQUIVO_GOLD).replace("\\", "/")}'
    )
""").fetchdf()

print("\nRESUMO DA GOLD")
print(resumo.to_string(index=False))

print("\nEXEMPLOS DE REGISTROS - 2025")

exemplos = con.execute(f"""
    SELECT *
    FROM read_parquet(
        '{str(ARQUIVO_GOLD).replace("\\", "/")}'
    )
    WHERE ano = 2025
    ORDER BY municipio, produto
    LIMIT 10
""").fetchdf()

print(exemplos.to_string(index=False))

# ============================================================
# CONFERÊNCIA DE DUPLICIDADES
# ============================================================

duplicidades = con.execute(f"""
    SELECT COUNT(*)
    FROM (
        SELECT
            municipio_codigo,
            ano,
            produto_codigo,
            COUNT(*) AS quantidade
        FROM read_parquet(
            '{str(ARQUIVO_GOLD).replace("\\", "/")}'
        )
        GROUP BY
            municipio_codigo,
            ano,
            produto_codigo
        HAVING COUNT(*) > 1
    )
""").fetchone()[0]

print("\nDUPLICIDADES")
print(f"Grupos duplicados: {duplicidades}")

# ============================================================
# FINALIZAÇÃO
# ============================================================

con.close()

tempo = time.time() - inicio

print("\n" + "=" * 65)
print("CAMADA GOLD CONCLUÍDA")
print("=" * 65)

print(f"Arquivo gerado: {ARQUIVO_GOLD}")
print(f"Tempo de execução: {tempo:.2f} segundos")

if duplicidades == 0:
    print("Validação de duplicidades: OK")
else:
    print("ATENÇÃO: foram encontradas duplicidades.")

print("=" * 65)
