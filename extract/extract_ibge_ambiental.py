"""Baixa os temas ambientais do IBGE Geociências (cerca de 1,4 GB)."""
import sys
import time
import zipfile
from pathlib import Path

import requests

BASE = "https://geoftp.ibge.gov.br/informacoes_ambientais"
ARQUIVOS = {
    "biomas": f"{BASE}/estudos_ambientais/biomas/vetores/Biomas_250mil.zip",
    "solos": f"{BASE}/pedologia/vetores/escala_250_mil/versao_2023/pedo_area.zip",
    "relevo": f"{BASE}/geomorfologia/vetores/escala_250_mil/versao_2023/geom_area.zip",
    "vegetacao": f"{BASE}/vegetacao/vetores/escala_250_mil/versao_2023/vege_area.zip",
    "cobertura_uso": (
        f"{BASE}/cobertura_e_uso_da_terra/monitoramento/grade_estatistica/"
        "serie_revisada_2022/vetores_compactados/UFs/"
        "Cobertura_uso_terra_MS_serie_revisada_20240718.zip"),
}
PASTA = (Path(__file__).resolve().parents[1]
         / "dados_geo" / "ambiental" / "bronze")


def baixar(tema, url):
    destino = PASTA / f"{tema}.zip"
    if destino.exists() and zipfile.is_zipfile(destino):
        print(f"{tema}: já baixado.")
        return True

    parcial = PASTA / f"{tema}.zip.part"
    for tentativa in range(1, 4):
        try:
            print(f"{tema}: baixando (tentativa {tentativa}/3)...")
            with requests.get(url, stream=True, timeout=(60, 600)) as r:
                r.raise_for_status()
                with open(parcial, "wb") as arquivo:
                    for bloco in r.iter_content(1024 * 1024):
                        arquivo.write(bloco)
            if not zipfile.is_zipfile(parcial):
                raise ValueError("o arquivo recebido não é um ZIP válido")
            parcial.replace(destino)
            print(f"{tema}: {destino.stat().st_size / 1e6:.0f} MB")
            return True
        except (requests.RequestException, ValueError) as erro:
            print(f"{tema}: falha: {erro}")
            parcial.unlink(missing_ok=True)
            time.sleep(10 * tentativa)
    return False


def executar():
    PASTA.mkdir(parents=True, exist_ok=True)
    temas = sys.argv[1:] or list(ARQUIVOS)
    falhas = [t for t in temas if not baixar(t, ARQUIVOS[t])]
    if falhas:
        raise SystemExit(f"Temas que falharam: {falhas}. Rode novamente.")


if __name__ == "__main__":
    executar()
