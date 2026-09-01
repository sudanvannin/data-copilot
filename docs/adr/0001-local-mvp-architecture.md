# ADR 0001 — Arquitetura local do MVP

## Status

Aceito.

## Contexto

O projeto precisa processar milhões de reviews localmente sem ultrapassar aproximadamente 20 GB de armazenamento e sem exigir GPU.

## Decisão

- Armazenar dados processados em Parquet.
- Consultar Parquet diretamente com DuckDB.
- Usar Qdrant apenas quando a fase de embeddings for iniciada.
- Gerar embeddings somente para produtos no MVP.
- Processar arquivos gzip em streaming.
- Usar FastAPI como limite HTTP.
- Isolar provedores por contratos Strategy.
- Validar todo SQL gerado antes da execução.

## Consequências positivas

- Menor duplicação de dados.
- Ambiente local simples.
- Migração futura possível para um motor distribuído.
- Dependências externas substituíveis.
- Custos de embeddings controlados.

## Consequências negativas

- Concorrência inicial limitada.
- Consultas muito pesadas precisarão de limites.
- Algumas capacidades distribuídas ficarão para fases futuras.

## Alternativas rejeitadas

### ClickHouse no MVP

Rejeitado inicialmente para reduzir consumo operacional e duplicação de armazenamento.

### Embeddings de todos os reviews

Rejeitado porque o índice vetorial ultrapassaria o orçamento local.

### JSONL descompactado persistente

Rejeitado porque consumiria espaço sem agregar valor após a conversão.
