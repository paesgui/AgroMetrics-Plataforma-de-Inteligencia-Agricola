
import requests
import pandas as pd
import json
import time
from pathlib import Path

# ==========================================
# CONFIGURAÇÕES
# ==========================================

TABELA = 5457
ANO_INICIAL = 1974
ANO_FINAL = 2025

URL_LOCALIDADES = (
    "https://servicodados.ibge.gov.br/api/v1/"
    "localidades/estados/50/municipios"
)

URL_SIDRA = "https://apisidra.ibge.gov.br/values"

RAIZ = Path(__file__).resolve().parents[1]
PASTA = RAIZ / "dados_ibge"
BRONZE = PASTA / "bronze"

BRONZE.mkdir(parents=True, exist_ok=True)

sessao = requests.Session()


# ==========================================
# 1. BUSCAR MUNICÍPIOS DE MS
# ==========================================

def buscar_municipios():

    print("Buscando municípios de Mato Grosso do Sul...")

    resposta = sessao.get(URL_LOCALIDADES, timeout=60)
    resposta.raise_for_status()

    municipios = resposta.json()

    codigos = [str(municipio["id"]) for municipio in municipios]

    print(f"Municípios encontrados: {len(codigos)}")

    return codigos


# ==========================================
# 2. EXTRAIR DADOS DO SIDRA
# ==========================================

def extrair_dados(ano, codigos):

    localidades = ",".join(codigos)

    url = (
        f"{URL_SIDRA}/t/{TABELA}/"
        f"n6/{localidades}/"
        f"v/all/"
        f"p/{ano}/"
        f"c782/all"
    )

    print(f"\nExtraindo ano {ano}...")

    resposta = sessao.get(url, timeout=180)

    resposta.raise_for_status()

    dados = resposta.json()

    if len(dados) <= 1:
        print(f"Sem registros para {ano}.")
        return None

    # Guarda resposta original
    arquivo_json = BRONZE / f"pam_ms_{ano}.json"

    with open(arquivo_json, "w", encoding="utf-8") as arquivo:
        json.dump(dados, arquivo, ensure_ascii=False)

    # Transforma em DataFrame
    df = pd.DataFrame(dados[1:], columns=dados[0])

    print(f"Registros encontrados: {len(df)}")

    return df


# ==========================================
# 3. EXECUTAR EXTRAÇÃO HISTÓRICA
# ==========================================

def executar():

    codigos = buscar_municipios()

    resultados = []
    falhas = []

    for ano in range(ANO_INICIAL, ANO_FINAL + 1):

        for tentativa in range(1, 4):
            try:
                df = extrair_dados(ano, codigos)
                if df is not None:
                    resultados.append(df)
                break

            except (requests.RequestException, ValueError) as erro:
                print(f"Falha em {ano} (tentativa {tentativa}/3): {erro}")
                time.sleep(5 * tentativa)
        else:
            falhas.append(ano)

        time.sleep(0.5)

    # Não sobrescreve o CSV com um histórico incompleto
    if falhas:
        raise SystemExit(
            f"Extração incompleta. Anos com falha: {falhas}. "
            "Rode novamente."
        )

    # ======================================
    # 4. CONSOLIDAR RESULTADOS
    # ======================================

    if resultados:

        df_final = pd.concat(resultados, ignore_index=True)

        arquivo_final = PASTA / "producao_agricola_ms_completa.csv"

        temporario = arquivo_final.with_suffix(".tmp")

        df_final.to_csv(
            temporario,
            index=False,
            encoding="utf-8-sig"
        )
        temporario.replace(arquivo_final)

        print("\n================================")
        print("EXTRAÇÃO FINALIZADA")
        print("================================")
        print(f"Total de registros: {len(df_final)}")
        print(f"Total de colunas: {len(df_final.columns)}")
        print(f"Arquivo: {arquivo_final}")

    else:
        print("Nenhum dado foi extraído.")


if __name__ == "__main__":
    executar()
