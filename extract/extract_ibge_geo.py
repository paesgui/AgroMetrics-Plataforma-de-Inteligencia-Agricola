"""Baixa municípios e limites territoriais de MS (IBGE)."""
import json
from pathlib import Path

import pandas as pd
import requests

BASE = "https://servicodados.ibge.gov.br/api"
URL_MUNICIPIOS = f"{BASE}/v1/localidades/estados/50/municipios"
URL_MALHA = (f"{BASE}/v3/malhas/estados/50?intrarregiao=municipio"
             "&formato=application/vnd.geo+json&qualidade=intermediaria")
URL_ESTADO = (f"{BASE}/v3/malhas/estados/50"
              "?formato=application/vnd.geo+json&qualidade=intermediaria")
PASTA = Path(__file__).resolve().parents[1] / "dados_geo"


def baixar(url):
    resposta = requests.get(url, timeout=120)
    resposta.raise_for_status()
    return resposta.json()


def metadados(codigo):
    """Área (km²) e ponto central do município."""
    item = baixar(f"{BASE}/v3/malhas/municipios/{codigo}/metadados")[0]
    return {
        "area_km2": float(item["area"]["dimensao"]),
        "latitude": float(item["centroide"]["latitude"]),
        "longitude": float(item["centroide"]["longitude"]),
    }


def executar():
    print("Baixando municípios e limites do IBGE...")
    municipios = baixar(URL_MUNICIPIOS)
    malha = baixar(URL_MALHA)

    linhas = []
    for m in municipios:
        imediata = m.get("regiao-imediata") or {}
        linhas.append({
            "municipio_codigo": str(m["id"]),
            "municipio": m["nome"],
            "regiao_imediata": imediata.get("nome"),
            "regiao_intermediaria":
                (imediata.get("regiao-intermediaria") or {}).get("nome"),
            "uf": "MS",
        })
    print("Baixando área e centro de cada município...")
    for linha in linhas:
        linha.update(metadados(linha["municipio_codigo"]))
    estado = baixar(URL_ESTADO)

    nomes = {x["municipio_codigo"]: x["municipio"] for x in linhas}

    # Junta o nome do município a cada polígono
    codigos = set()
    for feature in malha["features"]:
        codigo = str(feature["properties"]["codarea"])
        codigos.add(codigo)
        feature["properties"]["municipio_codigo"] = codigo
        feature["properties"]["municipio"] = nomes.get(codigo)

    if codigos != set(nomes):
        raise SystemExit(
            f"Lista e mapa não batem: {codigos.symmetric_difference(nomes)}")

    PASTA.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(linhas).to_csv(PASTA / "municipios_ms.csv", index=False,
                                encoding="utf-8-sig")
    with open(PASTA / "municipios_ms.geojson", "w", encoding="utf-8") as f:
        json.dump(malha, f, ensure_ascii=False)
    with open(PASTA / "estado_ms.geojson", "w", encoding="utf-8") as f:
        json.dump(estado, f, ensure_ascii=False)
    print(f"{len(linhas)} municípios salvos em {PASTA}")


if __name__ == "__main__":
    executar()
