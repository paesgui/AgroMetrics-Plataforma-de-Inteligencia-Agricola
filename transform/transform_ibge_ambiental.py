"""Recorta os temas ambientais para Mato Grosso do Sul."""
import sys
import zipfile
from pathlib import Path

import geopandas as gpd

GEO = Path(__file__).resolve().parents[1] / "dados_geo"
BRONZE = GEO / "ambiental" / "bronze"
SILVER = GEO / "ambiental" / "silver"


def maior_shapefile(caminho):
    with zipfile.ZipFile(caminho) as z:
        shapes = [i for i in z.infolist()
                  if i.filename.lower().endswith(".shp")]
    if not shapes:
        raise ValueError("nenhum .shp dentro do ZIP")
    return max(shapes, key=lambda i: i.file_size).filename


def recortar(caminho, estado):
    origem = f"zip://{caminho.as_posix()}!{maior_shapefile(caminho)}"
    # bbox lê só a região de MS, o que economiza memória
    df = gpd.read_file(origem, bbox=estado)
    if df.crs is None:
        df = df.set_crs(4674)  # SIRGAS 2000, padrão do IBGE
    df.geometry = df.geometry.make_valid()
    return gpd.clip(df, estado.to_crs(df.crs))


def executar():
    contorno = GEO / "estado_ms.geojson"
    arquivos = [a for a in sorted(BRONZE.glob("*.zip"))
                if not sys.argv[1:] or a.stem in sys.argv[1:]]
    if not contorno.exists() or not arquivos:
        raise SystemExit("Rode primeiro o 1_extract.bat.")

    estado = gpd.read_file(contorno)
    SILVER.mkdir(parents=True, exist_ok=True)
    falhas = []

    for caminho in arquivos:
        tema = caminho.stem
        print(f"\n{tema}: recortando...")
        try:
            df = recortar(caminho, estado)
            if df.empty:
                raise ValueError("recorte vazio")
            df.to_parquet(SILVER / f"{tema}_ms.parquet", index=False)
            # Amostra para escolher as colunas de classificação
            df.drop(columns="geometry").head(20).to_csv(
                SILVER / f"{tema}_amostra.csv", index=False,
                encoding="utf-8-sig")
            print(f"{tema}: {len(df)} feições. Colunas: {list(df.columns)}")
        except Exception as erro:
            print(f"{tema}: ERRO: {erro}")
            falhas.append(tema)

    if falhas:
        raise SystemExit(f"Temas com erro: {falhas}")


if __name__ == "__main__":
    executar()
