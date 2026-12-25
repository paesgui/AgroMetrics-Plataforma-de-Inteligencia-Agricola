
import requests
import zipfile
import time

from pathlib import Path
from requests.exceptions import (
    Timeout,
    ConnectionError,
    RequestException
)

# ==========================================================
# CONFIGURAÇÕES
# ==========================================================

ANO_INICIAL = 2015
ANO_FINAL = 2025

MAX_TENTATIVAS = 5

TIMEOUT_CONEXAO = 60
TIMEOUT_LEITURA = 600

URL_BASE = (
    "https://portal.inmet.gov.br/"
    "uploads/dadoshistoricos"
)

RAIZ = Path(__file__).resolve().parents[1]
PASTA_BRONZE = RAIZ / "dados_inmet" / "bronze"
PASTA_EXTRAIDOS = PASTA_BRONZE / "extraidos"

PASTA_BRONZE.mkdir(parents=True, exist_ok=True)
PASTA_EXTRAIDOS.mkdir(parents=True, exist_ok=True)

# ==========================================================
# FUNÇÃO DE DOWNLOAD COM RETENTATIVAS
# ==========================================================

def baixar_arquivo(ano):

    url = f"{URL_BASE}/{ano}.zip"

    arquivo_zip = PASTA_BRONZE / f"inmet_{ano}.zip"

    temporario = PASTA_BRONZE / f"inmet_{ano}.zip.part"

    # Reutilizar ZIP existente somente se for válido
    if arquivo_zip.exists():

        if zipfile.is_zipfile(arquivo_zip):

            print("ZIP já existe e é válido.")
            return arquivo_zip

        print("ZIP existente inválido. Será baixado novamente.")
        arquivo_zip.unlink()

    for tentativa in range(1, MAX_TENTATIVAS + 1):

        try:

            print(
                f"\nDownload {ano} - "
                f"Tentativa {tentativa}/{MAX_TENTATIVAS}"
            )

            with requests.get(
                url,
                timeout=(
                    TIMEOUT_CONEXAO,
                    TIMEOUT_LEITURA
                ),
                stream=True
            ) as resposta:

                resposta.raise_for_status()

                with open(temporario, "wb") as arquivo:

                    for bloco in resposta.iter_content(
                        chunk_size=1024 * 1024
                    ):

                        if bloco:
                            arquivo.write(bloco)

            # Validar arquivo baixado
            if not zipfile.is_zipfile(temporario):

                raise ValueError(
                    "O arquivo baixado não é um ZIP válido."
                )

            # Promover temporário para arquivo definitivo
            temporario.replace(arquivo_zip)

            tamanho = arquivo_zip.stat().st_size / (1024 * 1024)

            print(f"Download concluído: {tamanho:.2f} MB")

            return arquivo_zip

        except (
            Timeout,
            ConnectionError,
            RequestException,
            ValueError
        ) as erro:

            print(f"Falha no download: {erro}")

            if temporario.exists():
                temporario.unlink()

            if tentativa < MAX_TENTATIVAS:

                espera = tentativa * 30

                print(
                    f"Nova tentativa em {espera} segundos..."
                )

                time.sleep(espera)

            else:

                print(
                    f"Não foi possível baixar o ano {ano}."
                )

    return None


# ==========================================================
# EXTRAÇÃO DOS ARQUIVOS DE MS
# ==========================================================

total_arquivos = 0
anos_concluidos = []
anos_com_erro = []

print("=" * 65)
print("EXTRAÇÃO HISTÓRICA DO INMET - MATO GROSSO DO SUL")
print("=" * 65)

for ano in range(ANO_INICIAL, ANO_FINAL + 1):

    print("\n" + "=" * 65)
    print(f"PROCESSANDO ANO: {ano}")
    print("=" * 65)

    try:

        arquivo_zip = baixar_arquivo(ano)

        if arquivo_zip is None:
            anos_com_erro.append(ano)
            continue

        pasta_ano = PASTA_EXTRAIDOS / str(ano)
        pasta_ano.mkdir(parents=True, exist_ok=True)

        with zipfile.ZipFile(arquivo_zip, "r") as zip_file:

            arquivos_ms = [
                nome
                for nome in zip_file.namelist()
                if nome.upper().endswith(".CSV")
                and "_MS_" in nome.upper()
            ]

            print(
                f"Estações de MS encontradas: "
                f"{len(arquivos_ms)}"
            )

            extraidos_ano = 0

            for nome in arquivos_ms:

                destino = pasta_ano / Path(nome).name

                # Evita extrair novamente arquivos existentes
                if destino.exists() and destino.stat().st_size > 0:
                    continue

                temporario_csv = Path(str(destino) + ".part")

                with zip_file.open(nome) as origem:

                    with open(temporario_csv, "wb") as saida:

                        while True:

                            bloco = origem.read(1024 * 1024)

                            if not bloco:
                                break

                            saida.write(bloco)

                temporario_csv.replace(destino)

                extraidos_ano += 1

            total_arquivos += extraidos_ano

            print(
                f"Novos arquivos extraídos: {extraidos_ano}"
            )

            print(
                f"Arquivos CSV de MS no pacote: "
                f"{len(arquivos_ms)}"
            )

        anos_concluidos.append(ano)

    except Exception as erro:

        print(f"ERRO no processamento de {ano}: {erro}")
        anos_com_erro.append(ano)


# ==========================================================
# RESUMO
# ==========================================================

print("\n" + "=" * 65)
print("RESUMO DA EXTRAÇÃO")
print("=" * 65)

print(f"Período: {ANO_INICIAL} a {ANO_FINAL}")
print(f"Anos concluídos: {len(anos_concluidos)}")
print(f"Anos com erro: {len(anos_com_erro)}")
print(f"Novos CSVs extraídos: {total_arquivos}")

print("\nAnos concluídos:")
print(anos_concluidos)

print("\nAnos com erro:")
print(anos_com_erro)

print("\nProcessamento finalizado!")

if anos_com_erro:
    raise SystemExit(1)
