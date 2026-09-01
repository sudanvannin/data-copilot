# Estado da implementação

## Fase atual

Fase 4 — Camada analítica DuckDB, concluída.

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
- [x] Seis views DuckDB estáveis criadas diretamente sobre os Parquet.
- [x] Política determinística de deduplicação documentada no ADR 0002.
- [x] Onze métricas oficiais implementadas e documentadas com fórmulas.
- [x] Filtros de ano e produto implementados com parâmetros SQL.
- [x] Seis consultas de referência aprovadas e limitadas por nome.
- [x] Métricas oficiais reconciliadas campo a campo com snapshots de referência.
- [x] Manifesto local de validação analítica criado atomicamente.
- [x] Views, métricas, filtros, allowlist e falhas cobertos por testes automatizados.

## Não iniciado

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
- Reviews repetidos permanecem no Parquet e são deduplicados somente em
  `analytics_reviews`.
- Entre observações de um mesmo `review_id`, prevalece o maior
  `helpful_vote_count`, com desempate determinístico.

## Validações da fase

- `ruff check .`: passou.
- `ruff format --check .`: passou, 46 arquivos formatados.
- `mypy src`: passou, 33 arquivos analisados.
- `pytest`: passou, 25 testes.
- `python scripts/check_storage_budget.py`: passou.
- `python -u scripts/validate_analytics.py`: passou sobre a base completa.
- Linhas de reviews na origem: 4.624.614.
- Reviews analíticos e identificadores distintos: 4.570.966.
- Linhas repetidas reconciliadas: 53.648.
- Produtos e identificadores distintos: 137.260.
- Reviews reconciliados pelas métricas mensais: 4.570.966.
- Métricas oficiais: nota média 4,0483; 18,1295% negativos; 74,5159%
  positivos; 86,1223% de compras verificadas; 5.618.640 votos úteis.
- Produtos com preço: 61.991; preço médio 45,7259.
- Consultas de referência: 1 snapshot oficial, 5 notas, 26 anos, 20 produtos
  líderes, 1 cobertura de preços e 297 competências mensais.
- Consulta analítica oficial de reviews: 7,56 segundos na validação integral.
- Consulta de reconciliação mais abrangente: 17,72 segundos.
- Armazenamento gerenciado: 2.037.618.112 de 20.000.000.000 bytes.

### Validações preservadas da ingestão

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
- Há 436 reviews analíticos sem produto correspondente no catálogo, equivalentes
  a aproximadamente 0,0095% dos reviews. Eles permanecem disponíveis em
  `analytics_reviews` e não entram em agregações ancoradas no catálogo de
  produtos.

## Próxima ação

Após autorização explícita, iniciar somente a Fase 5 — catálogo semântico.
