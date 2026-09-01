# Estado da implementação

## Fase atual

Fase 2 — Download controlado, concluída.

## Concluído

- [x] Repositório inicial criado.
- [x] PLAN.md incorporado ao repositório.
- [x] AGENTS.md criado com regras persistentes.
- [x] ADR inicial de arquitetura criado.
- [x] Estrutura base de diretórios criada.
- [x] Configuração inicial do projeto Python criada.
- [x] Logging estruturado em JSON implementado e integrado ao CLI.
- [x] Contratos Strategy iniciais criados.
- [x] Testes unitários da fundação criados.
- [x] Repositório Git inicializado na branch main.
- [x] Validações da fundação executadas.
- [x] Downloader com retomada e intervalos paralelos implementado.
- [x] Verificação de espaço e orçamento implementada.
- [x] Reviews de Video Games baixados e validados.
- [x] Metadados de Video Games baixados e validados.
- [x] Manifesto com URLs, tamanhos e SHA-256 criado.
- [x] Falha parcial e retomada de intervalo cobertas por teste automatizado.

## Não iniciado

- [ ] Ingestão em streaming.
- [ ] Camada Parquet.
- [ ] Views DuckDB.
- [ ] Catálogo semântico.
- [ ] Embeddings.
- [ ] Text-to-SQL.
- [ ] API.

## Decisões vigentes

- DuckDB consultará Parquet diretamente.
- JSONL descompactado não será persistido.
- Apenas produtos receberão embeddings inicialmente.
- O limite local é de aproximadamente 20 GB.
- Strategy será usado somente em componentes intercambiáveis.
- Consultas geradas serão exclusivamente de leitura.

## Validações da fase

- ruff check .: passou.
- ruff format --check .: passou, 33 arquivos formatados.
- mypy src/data_copilot scripts: passou, 29 arquivos analisados.
- pytest: passou, 13 testes.
- python scripts/check_storage_budget.py: passou.
- Video_Games.jsonl.gz: gzip íntegro, 814.206.092 bytes.
- Video_Games.jsonl.gz SHA-256:
  52d8762c94a5b99d3bccdb31c15cc6c99e05c89f9042cd3753b3b623a44bc193.
- meta_Video_Games.jsonl.gz: gzip íntegro, 103.096.082 bytes.
- meta_Video_Games.jsonl.gz SHA-256:
  ced9696b0874121327a438bfe9d3d01aba45da158e58f94f4920352d75fc1fc9.
- Armazenamento gerenciado: 917.303.297 de 20.000.000.000 bytes.
- Nenhum arquivo temporário de download permaneceu em data/raw.

## Próxima ação

Após autorização explícita, iniciar somente a Fase 3 — ingestão streaming para Parquet.
