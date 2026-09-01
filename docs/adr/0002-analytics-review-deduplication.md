# ADR 0002 — Deduplicação de reviews na camada analítica

## Status

Aceito.

## Contexto

A ingestão preserva 4.624.614 linhas válidas de reviews. A chave determinística
`review_id` identifica 4.570.966 reviews distintos, com 53.648 linhas adicionais
distribuídas em 45.196 grupos duplicados.

A auditoria de todos os campos canônicos encontrou somente dois grupos com
variação de conteúdo. Em ambos, a única diferença é uma contagem mais recente de
`helpful_vote_count`. As demais repetições são cópias idênticas.

Contar todas as linhas na camada analítica distorceria métricas de volume, taxa e
nota média. Remover registros do Parquet de origem destruiria a rastreabilidade da
coleta.

## Decisão

- Preservar integralmente os Parquet canônicos produzidos pela ingestão.
- Expor uma única linha por `review_id` em `analytics_reviews`.
- Selecionar primeiro a observação com maior `helpful_vote_count`.
- Usar uma ordenação determinística pelos demais identificadores para desempate.
- Calcular métricas oficiais somente sobre `analytics_reviews`.
- Manter a diferença entre linhas de origem e reviews analíticos em validações e
  manifestos.

## Consequências positivas

- Métricas não contam cópias repetidas como novos reviews.
- Atualizações de votos úteis preservam o maior valor observado.
- A origem permanece auditável e pode ser reprocessada com outra política.
- A regra é reproduzível em uma view DuckDB sem criar outra cópia física.

## Consequências negativas

- Contagens analíticas diferem das contagens aceitas pela ingestão.
- A view precisa executar uma janela de deduplicação ao ser consultada.
- Novos tipos de conflito exigirão reavaliar esta política.

## Alternativas rejeitadas

### Contar todas as linhas aceitas

Rejeitado porque as 53.648 repetições inflariam as métricas oficiais.

### Apagar duplicatas durante a ingestão

Rejeitado porque reduziria a rastreabilidade e exigiria estado global durante o
pipeline streaming.

### Selecionar uma linha arbitrária

Rejeitado porque descartaria atualizações legítimas de votos úteis e produziria
resultados dependentes da ordem física dos arquivos.
