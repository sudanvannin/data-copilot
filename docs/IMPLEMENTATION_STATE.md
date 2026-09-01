# Estado da implementação

## Fase atual

Fase 3 — Ingestão streaming para Parquet, concluída.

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
- [x] Schemas canônicos de reviews, produtos e quarentena definidos.
- [x] Gzip processado em streaming com lotes de até 25.000 registros aceitos.
- [x] Reviews normalizados e particionados por ano em Parquet com Zstandard.
- [x] Produtos normalizados em Parquet com preços textuais recuperáveis.
- [x] Registros inválidos preservados em Parquet de quarentena.
- [x] Manifesto de ingestão com schema, horários e contagens reconciliadas.
- [x] Reexecução completa validada sem acumular arquivos processados.

## Não iniciado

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
- ruff format --check .: passou, 39 arquivos formatados.
- mypy src/data_copilot scripts: passou, 33 arquivos analisados.
- pytest: passou, 18 testes.
- python scripts/check_storage_budget.py: passou.
- Video_Games.jsonl.gz: gzip íntegro, 814.206.092 bytes.
- Video_Games.jsonl.gz SHA-256:
  52d8762c94a5b99d3bccdb31c15cc6c99e05c89f9042cd3753b3b623a44bc193.
- meta_Video_Games.jsonl.gz: gzip íntegro, 103.096.082 bytes.
- meta_Video_Games.jsonl.gz SHA-256:
  ced9696b0874121327a438bfe9d3d01aba45da158e58f94f4920352d75fc1fc9.
- Reviews: 4.624.615 lidos, 4.624.614 aceitos e 1 rejeitado.
- Produtos: 137.269 lidos, 137.260 aceitos e 9 rejeitados.
- Parquet processado: 27 arquivos e 1.120.280.043 bytes.
- Quarentena: 2 arquivos, 10 registros e 28.705 bytes.
- Armazenamento gerenciado: 2.037.615.540 de 20.000.000.000 bytes.
- Nenhum arquivo temporário de download permaneceu em data/raw.
- Nenhum arquivo temporário de ingestão permaneceu em data.

## Observações de dados

- Os 4.624.614 reviews aceitos possuem 4.570.966 identificadores de conteúdo
  distintos; as 53.648 repetições adicionais foram preservadas para que a
  política de deduplicação seja decidida explicitamente na camada analítica.
- A quarentena contém um review com `helpful_vote` negativo e nove produtos sem
  título obrigatório.

## Próxima ação

Após autorização explícita, iniciar somente a Fase 4 — camada analítica DuckDB.
