# Plano de Testes - Breach Radar

## Estratégia

A aplicação está dividida em camadas com responsabilidades bem separadas (cliente
HTTP, serviço de sync, repositório de consultas, rotas), e os testes acompanham
essa divisão.

As funções puras (o módulo legado `legacy/breach_matcher.py` e a lógica de
filtragem, tudo sem I/O) ficam cobertas por testes de unidade. Os endpoints são
testados de ponta a ponta com o `TestClient` do FastAPI contra um Postgres de
teste de verdade. Optei por Postgres em vez de SQLite de propósito: os filtros
usam recursos específicos do Postgres (`ILIKE`, `JSONB`, `INSERT ... ON
CONFLICT`), então testar em outro banco daria uma falsa sensação de segurança.

O feed da HIBP nunca é chamado de verdade — todas as requisições HTTP são
interceptadas com `respx`, o que mantém a suite determinística e rodando em CI
sem depender de rede. Cada teste de integração recria o banco (fixture
`prepared_database`) para ficar isolado dos demais; os testes de unidade não
encostam em banco.

O agendamento automático fica desligado durante os testes (`SCHEDULER_ENABLED=false`
no `conftest.py`), para o `TestClient` não disparar o job real no `lifespan`. A
lógica que o job executaria é coberta chamando o orquestrador `run_sync`
diretamente.

A cobertura mínima exigida é 80% (`--cov-fail-under=80` no `pyproject.toml`).

## Casos de teste

### Positivos
- `/sync` popula o banco a partir do feed mockado.
- `/sync` rodado 2x não duplica registros (idempotência via `Name`).
- `/sync` guarda o `ETag` da resposta e o reenvia em `If-None-Match` na chamada
  seguinte.
- Feed responde `304 Not Modified` -> sync devolve `status: "not_modified"` e não
  toca no catálogo.
- Orquestrador `run_sync` testado direto (mesmo caminho usado pelo agendamento),
  sem precisar subir o scheduler.
- Cada filtro isolado retorna o conjunto correto: `domain` (parcial,
  case-insensitive), `name` (exato), `data_class` (case-insensitive em JSONB),
  janelas de `breach_date` e `added_date`, faixa de `pwn_count`, flags booleanas.
- Combinação de filtros com semântica AND.
- Paginação: primeira página, última página (resto), e varredura completa sem
  perder itens.
- Detalhe `/breaches/{name}` para um breach existente.
- Resiliência: com o banco já populado, `GET /breaches` continua respondendo
  mesmo com o feed fora do ar.

### Negativos
- Feed indisponível: timeout, HTTP 500 e JSON malformado -> `/sync` responde 503.
- `name` com caractere inválido (espaço, `;`) -> 400.
- Data fora do formato `YYYY-MM-DD` -> 400.
- `pwn_count` negativo ou não-inteiro -> 400.
- `page`/`page_size` fora dos limites -> 400.
- Detalhe de breach inexistente -> 404.

### Edge cases
- Breach sem `Domain`, sem `DataClasses` e sem `BreachDate` é sincronizado sem
  quebrar (campos viram `None`/lista vazia).
- Janela de datas inclusiva nas duas pontas (cobre o Bug 2 do bug hunt).
- Paginação com página muito além do total -> lista vazia, `total` preservado.
- `page_size` exagerado -> rejeitado pelo limite superior (400).
- Bug hunt: testes dedicados que falham na versão original de
  `breach_matcher.py` e passam após a correção.

## O que não foi testado (e por quê)

Não testo a **chamada real à HIBP**, e isso é proposital: o feed é externo,
muda com frequência e tem rate limit, então bater nele deixaria a suite lenta e
instável. O contrato do mock cobre a integração de forma indireta.

Também deixei de fora a **concorrência em `/sync` simultâneo** — está fora do
escopo de um desafio de 3-4h. O `ON CONFLICT` já evita duplicação; o que sobraria
seria duas syncs sobrescrevendo uma a outra, sem perda de integridade.

Não há teste de **carga/performance** com o catálogo completo (~800+ breaches).
Em compensação, criei preventivamente índices em `domain`, `breach_date`,
`added_date` e `is_verified`.

Também não testo o **disparo por tempo do APScheduler** (esperar o intervalo
real seria lento e instável). O que importa é a lógica executada pelo job, e essa
está coberta via `run_sync`.

E não há testes de **autenticação/autorização** porque a API é de leitura
pública, igual ao feed — não existe camada de auth para exercitar.

## Riscos identificados na aplicação

1. O filtro `data_class` usa SQL específico de Postgres
   (`jsonb_array_elements_text`). Trocar de banco exigiria reescrever esse
   trecho — é uma decisão consciente e isolada no repositório.
2. O `cast(added_date AS DATE)` ignora o índice de `added_date` nesse filtro
   específico, então em catálogos grandes pode ficar lento. Aceitável no volume
   atual.
3. O sync é síncrono e em loop (`/sync` faz upsert registro a registro). Para
   ~800 itens é tranquilo; para volumes bem maiores valeria um `executemany` /
   bulk upsert.
4. A resiliência depende de um sync anterior: se o banco nunca foi populado e o
   feed está fora, `GET /breaches` volta vazio (não há cache para servir). É o
   comportamento esperado, mas fica o registro.
