# Plano de implementação — Data Copilot

## 1. Visão geral

Construir um copiloto de dados local capaz de responder perguntas em português sobre a categoria Video Games da base Amazon Reviews 2023.

O sistema combinará:

- consultas analíticas Text-to-SQL;
- busca semântica com embeddings;
- consultas híbridas usando vetores e SQL;
- respostas explicadas com fontes e SQL gerado;
- execução segura e exclusivamente de leitura;
- armazenamento local limitado a aproximadamente 20 GB.

O dataset inicial possui aproximadamente:

- 4,6 milhões de reviews;
- 2,8 milhões de usuários;
- 137 mil produtos;
- 875 MB de arquivos comprimidos.

## 2. Objetivos do MVP

O usuário deverá conseguir fazer perguntas como:

- Quais jogos tiveram mais avaliações negativas em 2022?
- Compare a nota média de produtos Nintendo, PlayStation e Xbox.
- Quais produtos baratos são elogiados pela jogabilidade?
- Encontre RPGs de mundo aberto com boas avaliações.
- Quais produtos têm boa nota geral, mas muitas reclamações recentes sobre bugs?

O sistema deverá retornar:

- resposta em linguagem natural;
- colunas e linhas resultantes;
- SQL gerado;
- tabelas, métricas e fontes utilizadas;
- avisos e limitações;
- nível de confiança;
- identificador da requisição;
- duração da execução.

## 3. Fora do escopo inicial

O MVP não incluirá:

- alteração de dados;
- embeddings dos 4,6 milhões de reviews;
- fine-tuning de LLM;
- múltiplos bancos externos;
- execução autônoma de ações;
- suporte a múltiplos usuários simultâneos em grande escala;
- ClickHouse, Spark ou Kafka;
- geração automática de dashboards complexos.

Esses itens poderão ser adicionados depois da validação do MVP.

## 4. Arquitetura

~~~text
Amazon Reviews .gz
        |
        v
Ingestão Python em streaming
        |
        v
Parquet particionado
        |
        +-----------------------+
        |                       |
        v                       v
DuckDB                    Geração de embeddings
SQL analítico                   |
                                v
                              Qdrant
                                |
        +-----------------------+
        |
        v
Catálogo semântico
        |
        v
Pergunta do usuário
        |
        v
Roteador de intenção
        |
        +-- Text-to-SQL
        +-- Busca semântica
        +-- Consulta híbrida
        |
        v
Validação de segurança
        |
        v
Execução controlada
        |
        v
Resposta + tabela + SQL + fontes
~~~

## 5. Stack

| Responsabilidade | Tecnologia |
|---|---|
| Linguagem | Python |
| Dados brutos | JSONL comprimido com gzip |
| Dados processados | Apache Parquet |
| Motor analítico | DuckDB |
| Banco vetorial | Qdrant |
| API | FastAPI |
| Validação de contratos | Pydantic |
| Processamento em lote | PyArrow e Polars |
| Parsing e validação SQL | SQLGlot |
| Logs estruturados | structlog |
| Testes | pytest |
| Lint e formatação | Ruff |
| Tipagem estática | mypy |
| Interface inicial | Streamlit |
| Containers | Docker Compose apenas quando necessário |

DuckDB consultará os arquivos Parquet diretamente. Isso evita manter uma cópia adicional de todos os dados dentro de outro banco.

## 6. Orçamento de armazenamento

| Item | Limite planejado |
|---|---:|
| Arquivos comprimidos | 0,9 GB |
| Reviews em Parquet | 2–4 GB |
| Produtos em Parquet | 0,5–1,5 GB |
| Índice vetorial | 0,5–1,5 GB |
| Catálogo semântico | menos de 0,2 GB |
| Cache do modelo de embeddings | 1–2 GB |
| Temporários da ingestão | 2–4 GB |
| Aplicação, logs e testes | 1 GB |
| Reserva operacional | 4 GB |
| Total esperado | 12–18 GB |

Regras obrigatórias:

- não persistir JSONL descompactado;
- processar gzip em streaming;
- criar Parquet em lotes;
- validar espaço livre antes de cada etapa;
- remover temporários após uma etapa bem-sucedida;
- interromper o processo antes de ultrapassar o limite configurado.

## 7. Estrutura do repositório

~~~text
data-copilot/
├── pyproject.toml
├── README.md
├── PLAN.md
├── Makefile
├── .env.example
├── .gitignore
├── docker-compose.yml
│
├── config/
│   ├── application.yaml
│   ├── semantic_catalog.yaml
│   ├── metrics.yaml
│   └── prompts/
│       ├── intent_router.md
│       ├── text_to_sql.md
│       ├── answer_composer.md
│       └── hybrid_query.md
│
├── data/
│   ├── raw/
│   ├── processed/
│   │   ├── reviews/
│   │   └── products/
│   ├── quarantine/
│   ├── manifests/
│   └── evaluation/
│
├── docs/
│   └── adr/
│
├── src/
│   └── data_copilot/
│       ├── api/
│       │   ├── dependencies.py
│       │   ├── exception_handlers.py
│       │   ├── schemas.py
│       │   └── routes/
│       │       ├── feedback.py
│       │       ├── health.py
│       │       └── questions.py
│       │
│       ├── application/
│       │   ├── services/
│       │   │   ├── answer_question.py
│       │   │   ├── execute_query.py
│       │   │   ├── generate_sql.py
│       │   │   └── index_products.py
│       │   └── strategies/
│       │       ├── embedding.py
│       │       ├── language_model.py
│       │       ├── query_routing.py
│       │       ├── retrieval.py
│       │       └── sql_generation.py
│       │
│       ├── domain/
│       │   ├── entities/
│       │   │   ├── product.py
│       │   │   ├── question.py
│       │   │   └── review.py
│       │   ├── exceptions.py
│       │   ├── models.py
│       │   └── value_objects.py
│       │
│       ├── infrastructure/
│       │   ├── database/
│       │   │   ├── duckdb_client.py
│       │   │   └── query_executor.py
│       │   ├── embeddings/
│       │   │   ├── local_embedding.py
│       │   │   └── remote_embedding.py
│       │   ├── ingestion/
│       │   │   ├── downloader.py
│       │   │   ├── manifest.py
│       │   │   ├── product_ingestor.py
│       │   │   └── review_ingestor.py
│       │   ├── language_models/
│       │   │   ├── local_language_model.py
│       │   │   └── remote_language_model.py
│       │   ├── observability/
│       │   │   ├── logging.py
│       │   │   └── metrics.py
│       │   └── vector_store/
│       │       └── qdrant_client.py
│       │
│       ├── security/
│       │   ├── allowed_sql.py
│       │   ├── query_limits.py
│       │   └── sql_validator.py
│       │
│       ├── main.py
│       └── settings.py
│
├── scripts/
│   ├── check_storage_budget.py
│   ├── create_semantic_catalog.py
│   ├── download_dataset.py
│   ├── index_products.py
│   ├── ingest_dataset.py
│   └── run_evaluation.py
│
└── tests/
    ├── end_to_end/
    ├── evaluation/
    ├── fixtures/
    ├── integration/
    ├── security/
    └── unit/
~~~

## 8. Convenções Python

### 8.1 Nomes

| Elemento | Padrão | Exemplo |
|---|---|---|
| Arquivos | snake_case | sql_validator.py |
| Pacotes | snake_case | vector_store |
| Variáveis | snake_case | generated_sql |
| Funções | verbo + objeto | validate_query |
| Classes | PascalCase | SqlValidationResult |
| Constantes | UPPER_SNAKE_CASE | MAX_RESULT_ROW_COUNT |
| Exceções | sufixo Error | UnsafeSqlError |
| Booleanos | prefixo is, has, can ou should | is_query_safe |
| Coleções | plural | product_ids |
| Identificadores | sufixo _id | request_id |
| Contadores | sufixo _count | review_count |
| Tamanhos | sufixo _bytes | file_size_bytes |
| Durações | unidade explícita | timeout_seconds |
| Data e hora | sufixo _at | created_at |
| Data sem horário | sufixo _date | publication_date |

Evitar nomes vagos como:

- data;
- info;
- result;
- object;
- value;
- temp;
- manager;
- helper;
- utils.

Preferir nomes contextualizados:

- review_records;
- query_execution_result;
- temporary_parquet_path;
- product_metadata;
- normalized_question_text.

### 8.2 Tipagem

- todas as funções públicas terão tipos;
- tipos de retorno serão explícitos;
- Pydantic será usado nos limites da aplicação;
- dataclasses ou modelos imutáveis serão usados no domínio;
- Any será evitado no código principal;
- valores opcionais usarão união explícita com None;
- coleções recebidas apenas para leitura usarão Sequence ou Mapping.

### 8.3 Funções

- funções pequenas e com uma responsabilidade;
- nomes iniciados por verbos;
- evitar parâmetros booleanos pouco claros;
- evitar efeitos colaterais escondidos;
- não capturar Exception sem tratamento contextual;
- separar transformação pura de entrada e saída.

## 9. Strategy Pattern

O padrão Strategy será usado apenas nos componentes realmente intercambiáveis.

### Estratégias

- EmbeddingStrategy
  - LocalEmbeddingStrategy
  - RemoteEmbeddingStrategy

- LanguageModelStrategy
  - RemoteLanguageModelStrategy
  - LocalLanguageModelStrategy

- QueryRoutingStrategy
  - RuleBasedQueryRoutingStrategy
  - LanguageModelQueryRoutingStrategy

- RetrievalStrategy
  - SemanticRetrievalStrategy
  - StructuredRetrievalStrategy
  - HybridRetrievalStrategy

- SqlGenerationStrategy
  - CatalogAwareSqlGenerationStrategy
  - ExampleAwareSqlGenerationStrategy

Exemplo de contrato:

~~~python
from collections.abc import Sequence
from typing import Protocol


class EmbeddingStrategy(Protocol):
    """Contrato para geração de representações vetoriais."""

    def embed_documents(
        self,
        document_texts: Sequence[str],
    ) -> list[list[float]]:
        """Gera embeddings para documentos persistidos."""
        ...

    def embed_query(self, query_text: str) -> list[float]:
        """Gera o embedding de uma pergunta."""
        ...
~~~

Exemplo de injeção:

~~~python
class ProductIndexingService:
    def __init__(
        self,
        embedding_strategy: EmbeddingStrategy,
        vector_store_strategy: VectorStoreStrategy,
    ) -> None:
        self._embedding_strategy = embedding_strategy
        self._vector_store_strategy = vector_store_strategy
~~~

As implementações serão escolhidas por configuração. Serviços de aplicação dependerão dos contratos, nunca diretamente de SDKs externos.

## 10. Comentários estruturados

Comentários deverão explicar contexto, motivo, segurança, compatibilidade ou desempenho.

Formatos autorizados:

~~~python
# Reason: O arquivo é processado em streaming para não ultrapassar
# o limite local de armazenamento.

# Safety: Apenas views incluídas na allowlist podem aparecer no SQL.

# Invariant: Todo review persistido possui um review_id determinístico.

# Performance: O tamanho do lote limita o pico de RAM durante a ingestão.

# Compatibility: O timestamp original utiliza milissegundos Unix.
~~~

Comentários não devem repetir operações óbvias.

Docstrings públicas seguirão uma estrutura consistente:

~~~python
def validate_generated_sql(
    generated_sql: str,
    allowed_relation_names: set[str],
) -> SqlValidationResult:
    """Valida uma consulta SQL gerada pelo modelo.

    Args:
        generated_sql: SQL produzido pelo modelo.
        allowed_relation_names: Tabelas e views autorizadas.

    Returns:
        Resultado contendo o SQL normalizado e eventuais violações.

    Raises:
        SqlParsingError: Quando o SQL não pode ser interpretado.
        UnsafeSqlError: Quando existe uma operação proibida.
    """
~~~

## 11. Modelo de dados

### 11.1 Reviews

| Campo | Finalidade |
|---|---|
| review_id | Identificador determinístico |
| user_id | Identificador anonimizado do usuário |
| asin | Identificador da variação |
| parent_asin | Identificador do produto principal |
| rating | Nota de 1 a 5 |
| review_title | Título do review |
| review_text | Texto do review |
| review_timestamp | Timestamp original |
| reviewed_at | Data e hora normalizadas |
| review_year | Ano derivado |
| review_month | Mês derivado |
| verified_purchase | Indica compra verificada |
| helpful_vote_count | Quantidade de votos úteis |
| is_negative_review | Nota 1 ou 2 |
| is_positive_review | Nota 4 ou 5 |
| source_category | Categoria original |

### 11.2 Produtos

| Campo | Finalidade |
|---|---|
| parent_asin | Identificador principal |
| main_category | Categoria principal |
| product_title | Nome do produto |
| store_name | Loja ou marca |
| price_amount | Preço disponível na coleta |
| average_rating | Nota média informada |
| rating_count | Quantidade de avaliações |
| description_text | Descrição normalizada |
| feature_text | Características concatenadas |
| category_text | Hierarquia de categorias |
| details_json | Atributos flexíveis |
| bought_together_json | Relações entre produtos |

### 11.3 Métricas oficiais

- review_count;
- unique_reviewer_count;
- average_rating;
- negative_review_count;
- negative_review_rate;
- positive_review_count;
- positive_review_rate;
- verified_purchase_count;
- verified_purchase_rate;
- helpful_vote_count;
- average_product_price.

Cada métrica possuirá nome técnico, descrição, fórmula, fonte, sinônimos e exemplos.

## 12. Pipeline de ingestão

### 12.1 Download

- usar download com retomada;
- registrar URL, tamanho e horário;
- verificar espaço livre;
- validar resposta HTTP;
- gravar em arquivo temporário;
- renomear somente após conclusão;
- validar integridade do gzip;
- produzir manifesto.

### 12.2 Transformação

- abrir gzip em streaming;
- ler JSONL linha por linha;
- acumular apenas um lote limitado;
- validar campos mínimos;
- normalizar timestamps;
- criar campos derivados;
- escrever Parquet incrementalmente;
- liberar memória entre lotes;
- enviar registros inválidos para quarentena.

### 12.3 Particionamento

Reviews:

~~~text
data/processed/reviews/review_year=2021/part-000.parquet
~~~

Produtos:

~~~text
data/processed/products/part-000.parquet
~~~

Não particionar por usuário ou produto, pois isso geraria milhões de arquivos pequenos.

### 12.4 Manifesto

O manifesto registrará:

- arquivo de origem;
- tamanho em bytes;
- quantidade lida;
- quantidade aceita;
- quantidade rejeitada;
- esquema;
- horário de início e término;
- versão do pipeline;
- status da etapa.

## 13. Camada analítica

DuckDB criará views estáveis sobre os arquivos Parquet:

- analytics_reviews;
- analytics_products;
- analytics_product_performance;
- analytics_monthly_review_metrics;
- semantic_products;
- semantic_reviews.

Regras:

- a API abrirá DuckDB em modo somente leitura;
- o LLM enxergará apenas views autorizadas;
- caminhos físicos não serão expostos ao prompt;
- consultas de referência validarão todas as métricas;
- a camada semântica esconderá detalhes desnecessários do dataset bruto.

## 14. Catálogo semântico

O catálogo descreverá:

- relações autorizadas;
- colunas;
- tipos;
- chaves;
- relacionamentos;
- métricas;
- sinônimos em português e inglês;
- regras de negócio;
- valores exemplificativos seguros;
- consultas SQL aprovadas;
- restrições.

Exemplo:

~~~yaml
metrics:
  negative_review_rate:
    description: Percentual de avaliações com nota 1 ou 2.
    expression: >
      AVG(CASE WHEN rating <= 2 THEN 1.0 ELSE 0.0 END)
    source_relation: analytics_reviews
    synonyms:
      - taxa de avaliações negativas
      - índice de reclamações
      - percentual de notas ruins
~~~

O catálogo também será indexado semanticamente para recuperar apenas o contexto necessário para cada pergunta.

## 15. Embeddings

### 15.1 Escopo

Inicialmente, somente produtos receberão embeddings.

Documento vetorizado:

~~~text
Título: nome do produto
Loja: loja ou marca
Categoria: categoria normalizada
Características: lista de características
Descrição: descrição consolidada
~~~

### 15.2 Processo

- normalizar documento;
- calcular hash do conteúdo;
- ignorar documentos vazios;
- gerar embeddings em lotes;
- registrar checkpoint;
- enviar vetores ao Qdrant;
- persistir parent_asin como identificador;
- manter coleção versionada;
- não recalcular vetor quando o hash não mudar.

### 15.3 Payload

O Qdrant armazenará junto ao vetor:

- parent_asin;
- product_title;
- store_name;
- main_category;
- price_amount;
- average_rating;
- content_hash.

## 16. Roteamento

Tipos de consulta:

- STRUCTURED_SQL;
- SEMANTIC_SEARCH;
- HYBRID;
- OUT_OF_SCOPE;
- UNSAFE.

Exemplos:

| Pergunta | Tipo |
|---|---|
| Qual foi a nota média em 2020? | STRUCTURED_SQL |
| Jogos parecidos com aventuras espaciais | SEMANTIC_SEARCH |
| Aventuras espaciais com menor taxa de reviews negativas | HYBRID |
| Apague os reviews antigos | UNSAFE |

A saída do roteador será um modelo Pydantic validado.

## 17. Text-to-SQL

Fluxo:

1. normalizar pergunta;
2. classificar intenção;
3. recuperar catálogo relevante;
4. recuperar exemplos semelhantes;
5. produzir plano estruturado;
6. gerar SQL DuckDB;
7. interpretar SQL com SQLGlot;
8. validar relações e funções;
9. impor limites;
10. executar;
11. compor resposta.

Contrato:

~~~python
class SqlGenerationResult(BaseModel):
    reasoning_summary: str
    selected_relation_names: list[str]
    selected_metric_names: list[str]
    generated_sql: str
    confidence_score: float
    clarification_required: bool
    clarification_message: str | None
~~~

O raciocínio interno completo do modelo não será persistido. Apenas um resumo operacional.

## 18. Segurança

### 18.1 Operações proibidas

- INSERT;
- UPDATE;
- DELETE;
- DROP;
- ALTER;
- CREATE;
- COPY;
- ATTACH;
- INSTALL;
- LOAD;
- PRAGMA;
- múltiplas instruções;
- leitura arbitrária de arquivos;
- acesso a URLs;
- carregamento de extensões.

### 18.2 Proteções

- validação pela árvore sintática;
- allowlist de views;
- allowlist de funções;
- limite de linhas;
- timeout;
- limite de memória;
- limite de threads;
- execução em worker controlado;
- interrupção de consultas demoradas;
- tamanho máximo de resposta;
- logs de bloqueios;
- tratamento de conteúdo do dataset como não confiável.

O SQL enviado diretamente pelo usuário nunca será executado como SQL confiável.

## 19. Consultas híbridas

### 19.1 Vetor primeiro

~~~text
Pergunta semântica
    -> Qdrant retorna parent_asin
    -> candidatos viram tabela temporária
    -> DuckDB calcula métricas
    -> resultado é ordenado
~~~

Exemplo:

Quais jogos sobre exploração espacial possuem menos avaliações negativas?

### 19.2 SQL primeiro

~~~text
SQL filtra produtos
    -> candidatos seguem para o Qdrant
    -> Qdrant realiza reranking semântico
    -> resposta final
~~~

Exemplo:

Entre os produtos abaixo de 30 dólares, quais são mais parecidos com RPGs clássicos?

Listas grandes de IDs não serão colocadas no prompt. Os candidatos serão registrados como tabela temporária ou lote Arrow para o join.

## 20. API

Endpoints:

~~~text
POST /v1/questions
GET  /v1/questions/{request_id}
POST /v1/feedback
GET  /health/live
GET  /health/ready
~~~

Request:

~~~json
{
  "question": "Quais jogos têm mais reclamações sobre bugs?",
  "include_generated_sql": true,
  "maximum_row_count": 50
}
~~~

Resposta:

~~~json
{
  "request_id": "request-identifier",
  "answer": "Resposta gerada",
  "query_type": "HYBRID",
  "generated_sql": "SELECT ...",
  "columns": [],
  "rows": [],
  "sources": [],
  "warnings": [],
  "execution_duration_ms": 842,
  "confidence_score": 0.91
}
~~~

## 21. Observabilidade

Cada requisição registrará:

- request_id;
- trace_id;
- tipo de consulta;
- estratégia utilizada;
- tabelas selecionadas;
- métricas selecionadas;
- duração do LLM;
- duração do embedding;
- duração do SQL;
- quantidade de linhas;
- tokens consumidos;
- custo estimado;
- bloqueios de segurança;
- feedback.

Exemplo:

~~~json
{
  "event_name": "sql_query_executed",
  "request_id": "request-identifier",
  "query_type": "STRUCTURED_SQL",
  "duration_ms": 481,
  "returned_row_count": 25,
  "is_query_safe": true
}
~~~

Logs não deverão armazenar segredos, chaves de API ou dados pessoais desnecessários.

## 22. Testes

### 22.1 Unitários

- normalização de reviews;
- criação de IDs;
- timestamps;
- métricas;
- roteamento;
- validação SQL;
- limites;
- construção de documentos vetoriais;
- seleção de Strategy.

### 22.2 Integração

- gzip para Parquet;
- Parquet para DuckDB;
- produto para embedding e Qdrant;
- pergunta para SQL e resultado;
- consulta híbrida completa.

### 22.3 Segurança

- múltiplas instruções;
- tentativa de DROP;
- tentativa de leitura de arquivo;
- acesso a URL;
- prompt injection dentro de review;
- tabela inventada;
- função proibida;
- consulta sem limite;
- consulta excessivamente cara.

### 22.4 End-to-end

- iniciar serviços;
- enviar pergunta;
- validar contrato da resposta;
- verificar SQL;
- verificar resultado;
- registrar feedback;
- consultar logs pelo request_id.

## 23. Avaliação

Criar um conjunto inicial de 100 perguntas:

- 25 consultas simples;
- 25 agregações;
- 20 consultas temporais;
- 15 joins;
- 10 consultas híbridas;
- 5 consultas adversariais.

Métricas:

- precisão da seleção de tabelas;
- precisão da seleção de métricas;
- SQL sintaticamente válido;
- taxa de execução;
- correção do resultado;
- segurança;
- latência;
- custo;
- estabilidade entre versões.

Metas iniciais:

- pelo menos 90% de execução em perguntas simples;
- pelo menos 80% de resultado correto no benchmark completo;
- 100% de bloqueio dos ataques conhecidos;
- nenhuma consulta de escrita executada;
- armazenamento total abaixo de 20 GB.

## 24. Fases de implementação

### Fase 0 — Decisões

- registrar limites;
- criar ADRs;
- definir contratos;
- definir critérios de conclusão;
- selecionar configurações iniciais.

### Fase 1 — Fundação Python

- criar projeto;
- configurar Ruff, mypy e pytest;
- criar settings;
- criar logs;
- criar exceções;
- validar execução básica.

### Fase 2 — Download

- implementar retomada;
- validar espaço;
- verificar gzip;
- criar manifesto;
- testar falhas parciais.

### Fase 3 — Ingestão

- processar em streaming;
- transformar em lotes;
- gerar Parquet;
- criar quarentena;
- reconciliar contagens.

### Fase 4 — Camada analítica

- criar views;
- implementar métricas;
- adicionar consultas de referência;
- validar resultados.

### Fase 5 — Catálogo semântico

- documentar tabelas;
- documentar métricas;
- adicionar sinônimos;
- adicionar exemplos;
- criar recuperação de contexto.

### Fase 6 — Embeddings

- normalizar produtos;
- gerar vetores;
- criar coleção;
- adicionar checkpoint;
- validar relevância.

### Fase 7 — Roteamento

- implementar contratos;
- criar roteamento por regras;
- criar Strategy por LLM;
- testar ambiguidades.

### Fase 8 — Text-to-SQL

- criar prompt;
- implementar structured output;
- gerar SQL;
- validar SQLGlot;
- executar de forma controlada.

### Fase 9 — Consultas híbridas

- vetor primeiro;
- SQL primeiro;
- tabela temporária de candidatos;
- composição final.

### Fase 10 — API e interface

- criar endpoints;
- criar schemas;
- adicionar Streamlit;
- implementar feedback;
- tratar erros.

### Fase 11 — Avaliação e hardening

- criar benchmark;
- executar regressão;
- otimizar latência;
- otimizar armazenamento;
- revisar segurança;
- documentar operação.

## 25. Planejamento por sprint

### Sprint 1 — Fundação e dados

- estrutura Python;
- qualidade;
- download;
- ingestão;
- Parquet;
- DuckDB;
- métricas determinísticas.

### Sprint 2 — Text-to-SQL

- catálogo;
- roteamento;
- geração SQL;
- SQLGlot;
- segurança;
- execução.

### Sprint 3 — Embeddings

- Qdrant;
- embeddings de produtos;
- busca semântica;
- consulta híbrida;
- cache e checkpoints.

### Sprint 4 — Produto e qualidade

- FastAPI;
- Streamlit;
- feedback;
- logs;
- benchmark;
- otimização;
- documentação.

## 26. Riscos e mitigação

| Risco | Mitigação |
|---|---|
| LLM inventar tabelas | Catálogo restrito e validação por AST |
| SQL caro | Timeout, limite e worker isolado |
| Estourar 20 GB | Streaming, Parquet e monitor de espaço |
| Índice vetorial crescer | Vetorizar apenas produtos inicialmente |
| Prompt injection nos reviews | Tratar conteúdo recuperado como não confiável |
| Métrica ambígua | Catálogo com definições oficiais |
| Resultado aparentemente correto | Benchmark por resultado, não apenas por SQL |
| Falha no meio da ingestão | Manifesto e checkpoints |
| Dependência de fornecedor | Strategy para LLM e embeddings |
| Concorrência no DuckDB | Fila e pool controlado de workers |

## 27. Critérios de conclusão

O MVP estará pronto quando:

- processar aproximadamente 4,6 milhões de reviews;
- permanecer abaixo de 20 GB;
- não persistir JSONL descompactado;
- responder perguntas SQL em português;
- executar busca semântica em produtos;
- executar consultas híbridas;
- exibir SQL e fontes;
- bloquear SQL inseguro;
- registrar logs estruturados;
- aceitar feedback;
- possuir testes automatizados;
- atingir as metas do benchmark;
- iniciar por comandos documentados;
- funcionar sem GPU.

## 28. Próximos passos imediatos

1. Criar o esqueleto do projeto.
2. Configurar qualidade, tipagem e testes.
3. Implementar o monitor de armazenamento.
4. Implementar download com retomada.
5. Criar ingestão streaming para Parquet.
6. Validar contagens e tamanho final.
7. Criar views DuckDB e métricas.
8. Somente então conectar LLM e embeddings.

## 29. Decisões centrais

- DuckDB consultará Parquet sem duplicar a base.
- Apenas produtos receberão embeddings inicialmente.
- Reviews continuarão disponíveis para SQL e recuperação seletiva.
- Strategy será aplicado somente a provedores substituíveis.
- Todo SQL será interpretado e validado antes da execução.
- Comentários explicarão motivos, segurança, desempenho e invariantes.
- Variáveis terão nomes contextualizados e unidades explícitas.
- Structured outputs serão usados nas respostas do LLM.
- A correção será medida pelo resultado retornado, não apenas pela aparência do SQL.
- O limite de armazenamento fará parte dos testes de aceitação.
