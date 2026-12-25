
from pathlib import Path
import re
import unicodedata
import traceback

import pandas as pd


# ============================================================
# CONFIGURACOES
# ============================================================

PROJETO = Path(__file__).resolve().parents[1]

PASTA_BRONZE = (
    PROJETO
    / "dados_inmet"
    / "bronze"
    / "extraidos"
)

PASTA_SILVER = (
    PROJETO
    / "dados_inmet"
    / "silver"
)

PASTA_RELATORIOS = (
    PROJETO
    / "dados_inmet"
    / "relatorios"
)

PASTA_RELATORIOS.mkdir(parents=True, exist_ok=True)

ENCODING = "latin1"
SEPARADOR = ";"

# Os metadados ocupam as oito primeiras linhas.
LINHAS_METADADOS = 8

# Padronizacao da radiacao global.
RAD_VARIANTES = [
    "RADIACAO GLOBAL (KJ/m²)",
    "RADIACAO GLOBAL (Kj/m²)",
]

RAD_COLUNA_PADRAO = "RADIACAO GLOBAL (kJ/m²)"


# ============================================================
# FUNCOES DE NORMALIZACAO
# ============================================================

def normalizar_texto(texto):
    """Remove acentos e padroniza texto."""

    texto = str(texto).strip().upper()

    texto = unicodedata.normalize("NFKD", texto)

    texto = "".join(
        caractere
        for caractere in texto
        if not unicodedata.combining(caractere)
    )

    return texto


def normalizar_chave(texto):
    """
    Normaliza rotulos dos metadados.

    Exemplos:
    ESTACAO -> ESTACAO
    ESTAC?O -> ESTACO
    """

    texto = normalizar_texto(texto)

    return re.sub(r"[^A-Z0-9]", "", texto)


def obter_valor_metadado(metadados, chaves):
    """Localiza um metadado usando possiveis variacoes do rotulo."""

    for chave in chaves:
        chave_normalizada = normalizar_chave(chave)

        if chave_normalizada in metadados:
            return metadados[chave_normalizada]

    return None


# ============================================================
# LEITURA DOS METADADOS
# ============================================================

def ler_metadados(arquivo):
    """
    Le os metadados das oito primeiras linhas do CSV.

    Trata variacoes de acentuacao, inclusive ESTAC?O,
    encontradas nos arquivos de 2019.
    """

    metadados = {}

    with open(
        arquivo,
        "r",
        encoding=ENCODING,
        errors="replace"
    ) as f:

        for linha in f.readlines()[:LINHAS_METADADOS]:

            partes = linha.strip().split(";", 1)

            if len(partes) != 2:
                continue

            chave = normalizar_chave(partes[0])
            valor = partes[1].strip()

            metadados[chave] = valor

    regiao = obter_valor_metadado(
        metadados,
        ["REGIAO", "REGIÃO"]
    )

    uf = obter_valor_metadado(
        metadados,
        ["UF"]
    )

    estacao = obter_valor_metadado(
        metadados,
        ["ESTACAO", "ESTAÇÃO", "ESTAC?O"]
    )

    codigo_estacao = obter_valor_metadado(
        metadados,
        ["CODIGO (WMO)", "CÓDIGO (WMO)"]
    )

    latitude = obter_valor_metadado(
        metadados,
        ["LATITUDE"]
    )

    longitude = obter_valor_metadado(
        metadados,
        ["LONGITUDE"]
    )

    altitude = obter_valor_metadado(
        metadados,
        ["ALTITUDE"]
    )

    data_fundacao = obter_valor_metadado(
        metadados,
        [
            "DATA DE FUNDACAO",
            "DATA DE FUNDAÇÃO",
            "DATA DE FUNDACAO (YYYY-MM-DD)"
        ]
    )

    # Tratamento explicito para ESTAC?O.
    if estacao is None:
        for chave, valor in metadados.items():
            if chave in ("ESTACAO", "ESTACO"):
                estacao = valor
                break

    return {
        "regiao": regiao,
        "uf": uf,
        "estacao": estacao,
        "codigo_estacao": codigo_estacao,
        "latitude": latitude,
        "longitude": longitude,
        "altitude_m": altitude,
        "data_fundacao": data_fundacao
    }


# ============================================================
# CONVERSAO DOS METADADOS
# ============================================================

def converter_numero(valor):
    """Converte numeros com virgula decimal."""

    if valor is None:
        return None

    texto = str(valor).strip()

    if texto == "":
        return None

    texto = texto.replace(",", ".")

    try:
        return float(texto)
    except (ValueError, TypeError):
        return None


def converter_data_fundacao(valor):
    """Interpreta datas de fundacao em formatos diferentes."""

    if valor is None or str(valor).strip() == "":
        return pd.NaT

    return pd.to_datetime(
        valor,
        format="mixed",
        dayfirst=True,
        errors="coerce"
    )


def converter_metadados(metadados):
    """Converte os campos numericos e a data de fundacao."""

    metadados["latitude"] = converter_numero(
        metadados["latitude"]
    )

    metadados["longitude"] = converter_numero(
        metadados["longitude"]
    )

    metadados["altitude_m"] = converter_numero(
        metadados["altitude_m"]
    )

    metadados["data_fundacao"] = converter_data_fundacao(
        metadados["data_fundacao"]
    )

    return metadados


# ============================================================
# IDENTIFICACAO DE COLUNAS
# ============================================================

def identificar_coluna(colunas, nomes_possiveis):
    """Encontra uma coluna sem depender de acentos ou maiusculas."""

    mapa = {
        normalizar_chave(coluna): coluna
        for coluna in colunas
    }

    for nome in nomes_possiveis:
        chave = normalizar_chave(nome)

        if chave in mapa:
            return mapa[chave]

    return None


# ============================================================
# PADRONIZACAO DA RADIACAO GLOBAL
# ============================================================

def padronizar_radiacao_global(df):
    """
    Converte as duas grafias conhecidas para um unico nome.

    Nome canonico:
    RADIACAO GLOBAL (kJ/m²)

    Se as duas variantes estiverem presentes simultaneamente,
    interrompe o processamento para evitar perda de dados.
    """

    presentes = [
        coluna
        for coluna in RAD_VARIANTES
        if coluna in df.columns
    ]

    ja_padronizada = RAD_COLUNA_PADRAO in df.columns

    # Protecao contra colunas duplicadas ou conflitantes.
    if len(presentes) > 1:
        raise ValueError(
            "As duas grafias da radiacao global foram "
            "encontradas no mesmo arquivo. "
            "E necessaria uma investigacao antes da unificacao."
        )

    if ja_padronizada and presentes:
        raise ValueError(
            "O arquivo apresenta a coluna padronizada e "
            "uma variante original simultaneamente."
        )

    if ja_padronizada:
        return df, RAD_COLUNA_PADRAO

    if presentes:
        coluna_original = presentes[0]

        df = df.rename(
            columns={
                coluna_original: RAD_COLUNA_PADRAO
            }
        )

        return df, coluna_original

    return df, None


# ============================================================
# NORMALIZACAO DE DATA E HORA
# ============================================================

def normalizar_hora(valor):
    """
    Padroniza os formatos:
    00:00
    0000
    0000 UTC
    0100 UTC

    Resultado:
    00:00
    01:00
    """

    if pd.isna(valor):
        return None

    hora = str(valor).strip().upper()

    hora = hora.replace("UTC", "").strip()

    # Formato HH:MM
    if ":" in hora:

        partes = hora.split(":")

        if len(partes) != 2:
            return None

        try:
            horas = int(partes[0])
            minutos = int(partes[1])
        except ValueError:
            return None

    else:

        # Formato HHMM
        hora = re.sub(r"\D", "", hora)

        if len(hora) == 3:
            hora = hora.zfill(4)

        if len(hora) != 4:
            return None

        horas = int(hora[:2])
        minutos = int(hora[2:])

    if not (0 <= horas <= 23):
        return None

    if not (0 <= minutos <= 59):
        return None

    return f"{horas:02d}:{minutos:02d}"


def criar_timestamp(df):
    """
    Cria timestamp UTC sem deslocamento de horario.

    Aceita datas:
    YYYY-MM-DD
    YYYY/MM/DD

    Aceita horarios:
    HH:MM
    HHMM UTC
    """

    coluna_data = identificar_coluna(
        df.columns,
        [
            "DATA (YYYY-MM-DD)",
            "DATA",
            "Data"
        ]
    )

    coluna_hora = identificar_coluna(
        df.columns,
        [
            "HORA (UTC)",
            "HORA UTC",
            "Hora UTC",
            "HORA"
        ]
    )

    if coluna_data is None:
        raise ValueError("Coluna de data nao encontrada.")

    if coluna_hora is None:
        raise ValueError("Coluna de hora UTC nao encontrada.")

    # Preserva os valores originais antes da conversao.
    df["data"] = pd.to_datetime(
        df[coluna_data].astype(str).str.strip(),
        format="mixed",
        errors="coerce"
    )

    df["hora_utc"] = df[coluna_hora].apply(
        normalizar_hora
    )

    data_texto = df["data"].dt.strftime("%Y-%m-%d")

    timestamp = pd.to_datetime(
        data_texto + " " + df["hora_utc"].fillna(""),
        format="%Y-%m-%d %H:%M",
        errors="coerce",
        utc=True
    )

    # Mantem a representacao em microssegundos Unix,
    # conforme o codigo original.
    # Salva como data/hora real (UTC), sem converter para número
    df["timestamp_utc"] = timestamp

    return df


# ============================================================
# LEITURA DO CSV METEOROLOGICO
# ============================================================

def ler_dados_csv(arquivo):

    df = pd.read_csv(
        arquivo,
        sep=SEPARADOR,
        skiprows=LINHAS_METADADOS,
        encoding=ENCODING,
        decimal=",",
        low_memory=False
    )

    # Remove espacos dos nomes das colunas.
    df.columns = [
        str(coluna).strip()
        for coluna in df.columns
    ]

    # Remove colunas totalmente vazias, como Unnamed: 19.
    colunas_vazias = [
        coluna
        for coluna in df.columns
        if (
            coluna.lower().startswith("unnamed")
            and df[coluna].isna().all()
        )
    ]

    df = df.drop(columns=colunas_vazias)

    return df


# ============================================================
# TRATAMENTO DOS VALORES METEOROLOGICOS
# ============================================================

def tratar_valores(df):

    coluna_data = identificar_coluna(
        df.columns,
        ["DATA (YYYY-MM-DD)", "DATA", "Data"]
    )

    coluna_hora = identificar_coluna(
        df.columns,
        ["HORA (UTC)", "HORA UTC", "Hora UTC", "HORA"]
    )

    colunas_protegidas = {
        coluna_data,
        coluna_hora,
        "data",
        "hora_utc",
        "timestamp_utc"
    }

    for coluna in df.columns:

        if coluna in colunas_protegidas:
            continue

        # Converte valores meteorologicos para numerico.
        valores = (
            df[coluna]
            .astype("string")
            .str.strip()
            .str.replace(",", ".", regex=False)
        )

        convertidos = pd.to_numeric(
            valores,
            errors="coerce"
        )

        # So substitui a coluna quando existem valores numericos.
        if convertidos.notna().any():
            df[coluna] = convertidos

            # -9999 representa ausencia de medicao.
            df[coluna] = df[coluna].replace(
                -9999,
                pd.NA
            )

    return df


# ============================================================
# IDENTIFICACAO DO ANO E CODIGO DA ESTACAO
# ============================================================

def identificar_ano(arquivo):

    correspondencia = re.search(
        r"_(\d{2}-\d{2}-\d{4})_A_",
        arquivo.name
    )

    if correspondencia:
        return int(
            correspondencia.group(1)[-4:]
        )

    correspondencia = re.search(
        r"_(\d{4})\.CSV$",
        arquivo.name,
        re.IGNORECASE
    )

    if correspondencia:
        return int(correspondencia.group(1))

    raise ValueError(
        f"Nao foi possivel identificar o ano: {arquivo.name}"
    )


def identificar_codigo_arquivo(arquivo):

    correspondencia = re.search(
        r"_([AS]\d{3})_",
        arquivo.name,
        re.IGNORECASE
    )

    if correspondencia:
        return correspondencia.group(1).upper()

    return None


# ============================================================
# PROCESSAMENTO DE UM ARQUIVO
# ============================================================

def processar_arquivo(arquivo):

    ano = identificar_ano(arquivo)

    metadados = ler_metadados(arquivo)

    metadados = converter_metadados(metadados)

    # Usa o codigo do arquivo como seguranca caso
    # o metadado CODIGO (WMO) nao seja identificado.
    if not metadados["codigo_estacao"]:
        metadados["codigo_estacao"] = identificar_codigo_arquivo(
            arquivo
        )

    if not metadados["codigo_estacao"]:
        raise ValueError(
            "Codigo WMO da estacao ausente."
        )

    if (
        metadados["estacao"] is None
        or str(metadados["estacao"]).strip() == ""
    ):
        raise ValueError(
            "Nome da estacao ausente nos metadados."
        )

    df = ler_dados_csv(arquivo)

    # Padroniza a radiacao antes de tratar os valores.
    df, grafia_radiacao_origem = padronizar_radiacao_global(df)

    df = criar_timestamp(df)

    df = tratar_valores(df)

    # Metadados sao adicionados a todas as linhas.
    for coluna, valor in metadados.items():
        df[coluna] = valor

    df["ano"] = ano

    df["arquivo_origem"] = arquivo.name

    # Organiza as colunas principais no inicio.
    colunas_principais = [
        "timestamp_utc",
        "ano",
        "codigo_estacao",
        "estacao",
        "uf",
        "latitude",
        "longitude",
        "altitude_m",
        "data",
        "hora_utc",
        "arquivo_origem"
    ]

    colunas_existentes = [
        coluna
        for coluna in colunas_principais
        if coluna in df.columns
    ]

    demais_colunas = [
        coluna
        for coluna in df.columns
        if coluna not in colunas_existentes
    ]

    df = df[
        colunas_existentes + demais_colunas
    ]

    # Caminho de saida por ano e estacao.
    pasta_saida = (
        PASTA_SILVER
        / str(ano)
    )

    pasta_saida.mkdir(
        parents=True,
        exist_ok=True
    )

    codigo = metadados["codigo_estacao"]

    arquivo_saida = (
        pasta_saida
        / f"estacao_{codigo}_{ano}.parquet"
    )

    df.to_parquet(
        arquivo_saida,
        index=False,
        compression="snappy"
    )

    resultado = {
        "ano": ano,
        "codigo_estacao": codigo,
        "estacao": metadados["estacao"],
        "arquivo_origem": arquivo.name,
        "arquivo_saida": str(arquivo_saida),
        "registros": len(df),
        "timestamps_nulos": int(
            df["timestamp_utc"].isna().sum()
        ),
        "radiacao_global_padronizada": (
            RAD_COLUNA_PADRAO in df.columns
        ),
        "grafia_radiacao_origem": (
            grafia_radiacao_origem
            if grafia_radiacao_origem is not None
            else "AUSENTE"
        ),
        "latitude_ausente": metadados["latitude"] is None,
        "longitude_ausente": metadados["longitude"] is None,
        "altitude_ausente": metadados["altitude_m"] is None,
        "nome_ausente": False
    }

    return resultado


# ============================================================
# EXECUCAO PRINCIPAL
# ============================================================

def main():

    print("=" * 75)
    print("TRANSFORMACAO INMET - CAMADA SILVER")
    print("=" * 75)

    print(
        "\nPADRONIZACAO DA RADIACAO GLOBAL:"
    )

    print(
        f"Nome canonico: {RAD_COLUNA_PADRAO}"
    )

    print(
        f"Variantes reconhecidas: {RAD_VARIANTES}"
    )

    PASTA_SILVER.mkdir(
        parents=True,
        exist_ok=True
    )

    PASTA_RELATORIOS.mkdir(
        parents=True,
        exist_ok=True
    )

    arquivos = sorted(
        PASTA_BRONZE.rglob("*.CSV")
    )

    print(f"\nArquivos encontrados: {len(arquivos)}")

    resultados = []
    erros = []

    for indice, arquivo in enumerate(arquivos, start=1):

        print(
            f"\n[{indice}/{len(arquivos)}] "
            f"Processando: {arquivo.name}"
        )

        try:

            resultado = processar_arquivo(arquivo)

            resultados.append(resultado)

            print(
                f"OK | {resultado['codigo_estacao']} "
                f"| {resultado['estacao']} "
                f"| {resultado['registros']} registros "
                f"| Radiacao: {resultado['grafia_radiacao_origem']}"
            )

        except Exception as erro:

            print(f"ERRO: {erro}")

            erros.append({
                "arquivo": arquivo.name,
                "erro": str(erro),
                "detalhes": traceback.format_exc()
            })

    # --------------------------------------------------------
    # RELATORIOS
    # --------------------------------------------------------

    df_resultados = pd.DataFrame(resultados)

    df_erros = pd.DataFrame(erros)

    if not df_resultados.empty:

        df_resultados.to_csv(
            PASTA_RELATORIOS / "inmet_silver_processamento.csv",
            index=False,
            sep=";",
            encoding="utf-8-sig"
        )

    if not df_erros.empty:

        df_erros.to_csv(
            PASTA_RELATORIOS / "inmet_silver_erros.csv",
            index=False,
            sep=";",
            encoding="utf-8-sig"
        )

    # --------------------------------------------------------
    # RESUMO FINAL
    # --------------------------------------------------------

    print("\n" + "=" * 75)
    print("RESUMO DA TRANSFORMACAO")
    print("=" * 75)

    total_registros = (
        int(df_resultados["registros"].sum())
        if not df_resultados.empty
        else 0
    )

    estacoes = (
        df_resultados["codigo_estacao"].nunique()
        if not df_resultados.empty
        else 0
    )

    print(f"Arquivos encontrados: {len(arquivos)}")
    print(f"Arquivos processados: {len(resultados)}")
    print(f"Arquivos com erro: {len(erros)}")
    print(f"Total de registros: {total_registros}")
    print(f"Estacoes distintas: {estacoes}")

    if not df_resultados.empty:

        print("\nPADRONIZACAO DA RADIACAO:")

        print(
            "Arquivos com radiacao padronizada: "
            f"{int(df_resultados['radiacao_global_padronizada'].sum())}"
        )

        print(
            "\nGrafias originais encontradas:"
        )

        print(
            df_resultados["grafia_radiacao_origem"]
            .value_counts()
            .to_string()
        )

        print("\nMETADADOS AUSENTES:")

        for coluna in [
            "nome_ausente",
            "latitude_ausente",
            "longitude_ausente",
            "altitude_ausente"
        ]:

            quantidade = int(
                df_resultados[coluna].sum()
            )

            print(f"{coluna}: {quantidade}")

        print("\nREGISTROS POR ANO:")

        print(
            df_resultados.groupby("ano")["registros"]
            .sum()
            .to_string()
        )

    if erros:

        print("\nARQUIVOS COM ERRO:")

        for erro in erros:
            print(
                f"{erro['arquivo']}: {erro['erro']}"
            )

    print("\nTransformacao finalizada.")


if __name__ == "__main__":
    main()
