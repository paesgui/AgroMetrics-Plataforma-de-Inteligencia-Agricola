# AgroMetrics

Painel de soja e milho nos municípios de Mato Grosso do Sul, com produção, clima e solo.

## Estrutura

```text
agro-ms/
├── extract/      baixa os dados
├── transform/    trata os dados e gera as tabelas Gold
├── validate/     confere a qualidade
├── app/
│   ├── dashboard.py        painel: Produção, Clima e Solo
│   ├── marca.py            logo, cores e menu lateral
│   └── pages/Relatorio.py  relatórios em PDF
└── dados_*/      criadas pelos scripts
```

## Instalação

Requer Python 3.13. Execute os comandos sempre dentro da pasta `agro-ms`.

```powershell
py -3.13 -m pip install -r requirements.txt
py -3.13 -m pip install reportlab openpyxl
```

## Como rodar

Execute na ordem e pare se aparecer erro.

### 1. Produção e mapa (obrigatório)

```powershell
py -3.13 extract/extract_ibge_pam.py
py -3.13 extract/extract_ibge_geo.py
py -3.13 transform/transform_ibge_pam.py
py -3.13 validate/validate_ibge_pam.py
py -3.13 validate/validate_ibge_duplicates.py
py -3.13 transform/build_gold_producao.py
```

### 2. Clima

```powershell
py -3.13 extract/extract_inmet.py
py -3.13 transform/transform_inmet.py
py -3.13 validate/validate_inmet.py
py -3.13 validate/validate_inmet_coverage.py
py -3.13 transform/build_gold_clima.py
```

### 3. Solo (download de cerca de 480 MB)

```powershell
py -3.13 extract/extract_ibge_ambiental.py solos
py -3.13 transform/transform_ibge_ambiental.py solos
py -3.13 transform/build_gold_solo.py
```

### 4. CONAB (opcional)

```powershell
py -3.13 extract/extract_conab.py
```

### 5. Painel

```powershell
py -3.13 -m streamlit run app/dashboard.py
```

Os relatórios ficam em **Relatórios**, no menu lateral.

## Fontes

| Fonte | Dados | Nível |
|---|---|---|
| IBGE PAM (SIDRA) | Área, produção, rendimento e valor, de 1974 a 2025 | Município |
| IBGE Geociências | Limites, áreas, centros e solos | Município |
| INMET | Chuva, temperatura e umidade | Estação |
| CONAB | Levantamento de safras | Estado |

## Tabelas Gold

| Arquivo | Conteúdo |
|---|---|
| `dados_ibge/gold/gold_producao_agricola_municipal.parquet` | Produção por município, cultura e ano |
| `dados_inmet/gold/gold_clima_municipio.parquet` | Clima por município, cultura e safra |
| `dados_geo/ambiental/gold/solos_municipio.parquet` | Percentual de cada solo por município |

## Como ler os dados

- **Safra da soja:** outubro do ano anterior a março. **Milho:** fevereiro a julho (2ª safra), enquanto o IBGE soma todo o milho do ano. São janelas aproximadas.
- **Clima municipal:** vem da estação mais próxima com dados suficientes (mínimo de 80% das horas). Não é uma medição em cada município.
- **Dado ausente** aparece como "sem dado", nunca como zero.
- **Solo predominante** é a classe de maior área no município, não o solo de uma propriedade.
- **Relações** entre clima, solo e rendimento são associações e não demonstram causa.
- **Valor da produção** deve ser lido com a unidade informada. Moedas antigas não são comparáveis.

## Pendências

- Expansão geográfica: ampliar a cobertura de dados dos atuais 79 municípios de Mato Grosso do Sul para os municípios dos demais estados brasileiros.
- Integração nacional de dados: adaptar os pipelines de extração, transformação e validação para trabalhar com dados agrícolas, meteorológicos, geográficos e territoriais de todo o Brasil.
- Escalabilidade da arquitetura: preparar os processos de Engenharia de Dados para suportar o aumento do volume de informações e a inclusão de novas regiões.
- Ampliação dos indicadores: incorporar novos produtos agrícolas, informações territoriais e indicadores que permitam análises em escala nacional.
- Comparação regional: possibilitar comparações entre municípios, estados, regiões e diferentes períodos.
- Monitoramento e alertas: desenvolver indicadores de acompanhamento e alertas para identificar variações relevantes na produção e nas condições climáticas.
- Evolução dos dashboards: ampliar os filtros, mapas e relatórios para permitir análises em diferentes escalas geográficas.
