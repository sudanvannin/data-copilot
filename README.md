# Data Copilot

Copiloto local de dados para a categoria Video Games do Amazon Reviews 2023.

O projeto combinará Text-to-SQL, DuckDB, Parquet, embeddings de produtos e consultas híbridas, mantendo o armazenamento local abaixo de aproximadamente 20 GB.

## Estado

O repositório concluiu a Fase 2: download controlado. A Fase 3 ainda não foi
iniciada e depende de autorização explícita.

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
