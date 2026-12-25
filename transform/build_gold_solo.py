"""Calcula a participação de cada classe de solo em cada município."""
from pathlib import Path

import geopandas as gpd
import pandas as pd

GEO = Path(__file__).resolve().parents[1] / "dados_geo"
SOLOS = GEO / "ambiental" / "silver" / "solos_ms.parquet"
SAIDA = GEO / "ambiental" / "gold" / "solos_municipio.parquet"
# Projeção de Albers (áreas iguais) para a América do Sul
ALBERS = ("+proj=aea +lat_1=-5 +lat_2=-42 +lat_0=-32 +lon_0=-60 "
          "+ellps=GRS80 +units=m +no_defs")


def executar():
    municipios_geo = GEO / "municipios_ms.geojson"
    if not SOLOS.exists() or not municipios_geo.exists():
        raise SystemExit("Faltam solos_ms.parquet ou municipios_ms.geojson.")

    solos = gpd.read_parquet(SOLOS).to_crs(ALBERS)
    municipios = gpd.read_file(municipios_geo).to_crs(ALBERS)
    solos.geometry = solos.geometry.make_valid()
    municipios.geometry = municipios.geometry.make_valid()

    print("Cruzando solos com municípios (pode demorar)...")
    pedacos = gpd.overlay(municipios[["municipio_codigo", "geometry"]], solos,
                          how="intersection", keep_geom_type=True)
    pedacos["area"] = pedacos.area

    # Colunas de texto que servem como classificação
    colunas = [c for c in solos.columns
               if c != "geometry"
               and not pd.api.types.is_numeric_dtype(solos[c])
               and 1 < solos[c].nunique() <= 300]
    partes = []
    for coluna in colunas:
        t = pedacos.assign(classe=pedacos[coluna].fillna("Sem classificação"))
        t = t.groupby(["municipio_codigo", "classe"], as_index=False)["area"].sum()
        t["pct"] = 100 * t["area"] / t.groupby("municipio_codigo")["area"].transform("sum")
        partes.append(t.assign(coluna=coluna))
    if not partes:
        raise SystemExit(f"Nenhuma coluna de classe: {list(solos.columns)}")

    SAIDA.parent.mkdir(parents=True, exist_ok=True)
    pd.concat(partes, ignore_index=True).to_parquet(SAIDA, index=False)
    print(f"Salvo em {SAIDA}. Colunas disponíveis: {colunas}")


if __name__ == "__main__":
    executar()
