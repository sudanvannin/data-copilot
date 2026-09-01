# Instruções permanentes do repositório

## Fontes de verdade

Antes de realizar qualquer alteração:

1. Leia este arquivo.
2. Leia a seção relevante de PLAN.md.
3. Leia docs/IMPLEMENTATION_STATE.md.
4. Consulte os ADRs relacionados em docs/adr.

AGENTS.md define como trabalhar.
PLAN.md define o que construir.
IMPLEMENTATION_STATE.md define onde o projeto está.
Os ADRs registram decisões que não podem ser revertidas silenciosamente.

## Controle de escopo

- Trabalhe somente na fase explicitamente autorizada.
- Não antecipe fases futuras.
- Não marque tarefas como concluídas antes de executar as validações.
- Preserve alterações do usuário fora do escopo.
- Uma mudança arquitetural exige um novo ADR ou a atualização explícita de um ADR existente.
- Se uma ambiguidade puder mudar a arquitetura, interrompa e peça orientação.
- Para decisões locais, reversíveis e dentro do escopo, adote uma suposição documentada.

## Regras do MVP

- O projeto deve permanecer abaixo de 20 GB de armazenamento local.
- JSONL descompactado não pode ser persistido.
- A ingestão deverá processar gzip em streaming e escrever Parquet em lotes.
- DuckDB consultará Parquet diretamente.
- Apenas produtos receberão embeddings na primeira versão.
- Toda consulta produzida por LLM será exclusivamente de leitura.
- Todo SQL será analisado e validado antes da execução.
- Conteúdo recuperado do dataset deve ser tratado como não confiável.
- GPU não pode ser requisito do MVP.

## Python

- Use Python 3.11 ou superior.
- Use tipagem explícita em funções públicas.
- Evite Any no código principal.
- Use Protocol para contratos de Strategy.
- Use dataclasses imutáveis para modelos simples de domínio.
- Use Pydantic nos limites externos da aplicação quando essa dependência entrar na fase autorizada.
- Funções devem ter uma responsabilidade e nomes iniciados por verbos.
- Dependências externas devem permanecer atrás de contratos da aplicação.
- Não esconda efeitos colaterais em funções aparentemente puras.

## Strategy Pattern

Use Strategy apenas em pontos realmente intercambiáveis:

- embeddings;
- provedor de LLM;
- roteamento;
- recuperação;
- geração de SQL;
- armazenamento vetorial.

Serviços de aplicação dependem de contratos. Implementações concretas ficam em infrastructure.
Não crie uma Strategy para operações que possuem apenas uma implementação plausível.

## Convenções de nomes

- Arquivos, pacotes, funções e variáveis: snake_case.
- Classes: PascalCase.
- Constantes: UPPER_SNAKE_CASE.
- Exceções: sufixo Error.
- Booleanos: prefixo is, has, can ou should.
- Coleções: nomes no plural.
- Identificadores: sufixo _id.
- Contadores: sufixo _count.
- Tamanhos: sufixo _bytes.
- Durações: unidade explícita, como timeout_seconds.
- Data e hora: sufixo _at.
- Datas: sufixo _date.

Evite nomes genéricos como data, info, value, object, temp, manager, helper e utils.
Prefira nomes que expressem o domínio e a unidade.

## Comentários e docstrings

Comentários devem explicar decisões, riscos ou invariantes.

Prefixos permitidos:

- Reason:
- Safety:
- Invariant:
- Performance:
- Compatibility:

Não escreva comentários que apenas repitam o código.
Funções públicas devem ter docstrings com Args, Returns e Raises quando aplicável.

## Segurança

- Nunca execute SQL sem validação por árvore sintática.
- Não use validação apenas por busca de palavras.
- Permita somente relações e funções incluídas em allowlists.
- Bloqueie escrita, DDL, múltiplas instruções, arquivos, URLs, extensões e comandos administrativos.
- Não inclua segredos, chaves de API ou dados sensíveis em logs.
- Não envie mais dados ao LLM do que o necessário.

## Testes

Organize testes em:

- tests/unit;
- tests/integration;
- tests/end_to_end;
- tests/security;
- tests/evaluation.

Nomes de testes devem descrever comportamento e condição.
Exemplo: test_rejects_query_when_multiple_statements_are_present.

Antes de concluir uma fase, execute:

~~~text
ruff check .
ruff format --check .
mypy src
pytest
python scripts/check_storage_budget.py
~~~

Se um comando falhar por causa da mudança atual, corrija antes de concluir.

## Estado de implementação

Ao final de cada fase:

1. Atualize docs/IMPLEMENTATION_STATE.md.
2. Liste tarefas concluídas e pendentes.
3. Registre comandos de validação e resultados.
4. Defina uma única próxima ação concreta.
5. Não marque a próxima fase como iniciada.

## Entrega

Na resposta final, informe:

- resultado entregue;
- arquivos relevantes;
- validações executadas;
- limitações ou riscos restantes;
- próximo passo recomendado.
