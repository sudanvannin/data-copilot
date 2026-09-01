# Data Copilot

Copiloto local de dados para a categoria Video Games do Amazon Reviews 2023.

O projeto combinará Text-to-SQL, DuckDB, Parquet, embeddings de produtos e consultas híbridas, mantendo o armazenamento local abaixo de aproximadamente 20 GB.

## Estado

O repositório concluiu a Fase 3: ingestão streaming para Parquet. A Fase 4 ainda
não foi iniciada e depende de autorização explícita.

Consulte:

- PLAN.md para arquitetura e roadmap;
- AGENTS.md para regras permanentes;
- docs/IMPLEMENTATION_STATE.md para o progresso atual;
- docs/adr para decisões arquiteturais.

## Preparação do ambiente

~~~powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
~~~

## Validações

~~~powershell
ruff check .
ruff format --check .
mypy src
pytest
python scripts/check_storage_budget.py
~~~

## Execução básica

Após instalar o projeto, execute:

~~~powershell
data-copilot
~~~

A aplicação escreve eventos estruturados em JSON no `stdout`.

## Limites atuais

- não iniciar ingestão sem autorização da Fase 3;
- não persistir JSONL descompactado;
- não criar embeddings de reviews;
- não executar SQL gerado por LLM sem validação.

## Dataset local

Os arquivos da categoria Video Games foram baixados em data/raw:

- Video_Games.jsonl.gz: 814.206.092 bytes;
- meta_Video_Games.jsonl.gz: 103.096.082 bytes.

O manifesto local está em data/manifests/download_manifest.json.

Para verificar ou retomar o download:

~~~powershell
python -u scripts\download_dataset.py
~~~

O downloader verifica espaço livre, respeita o orçamento de 20 GB, usa
intervalos retomáveis, valida o gzip completo, calcula SHA-256 e grava o
manifesto atomicamente.

## Ingestão local

Para transformar os gzip em Parquet com lotes limitados:

~~~powershell
python -u scripts\ingest_dataset.py
~~~

Resultados locais da execução validada:

- 4.624.614 reviews aceitos e particionados por ano;
- 137.260 produtos aceitos;
- 10 registros inválidos preservados em Parquet de quarentena;
- 27 arquivos Parquet processados, ocupando aproximadamente 1,12 GB;
- manifesto em `data/manifests/ingestion_manifest.json`.

Os dados processados, a quarentena e os manifestos locais permanecem fora do
Git. O pipeline reconcilia as contagens e publica cada Parquet somente depois
de fechar seu arquivo temporário.
