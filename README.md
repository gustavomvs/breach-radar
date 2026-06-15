# Breach Radar

API que consome o catálogo público de data breaches do
[Have I Been Pwned (HIBP)](https://haveibeenpwned.com/api/v3/breaches) e expõe
consultas com filtros combináveis. Feita com FastAPI e PostgreSQL.

## Stack

- FastAPI para a camada web (já vem com Swagger/OpenAPI em `/docs`).
- PostgreSQL com SQLAlchemy 2.0 para persistência e consultas.
- httpx como cliente HTTP do feed da HIBP.
- Alembic para as migrations versionadas.
- pytest + respx nos testes, sem bater na HIBP de verdade.

## Como rodar

### Opção 1 - Docker (recomendada)

Sobe API + Postgres e aplica as migrations num comando só:

```bash
docker compose up --build
```

- API: http://localhost:8000
- Swagger: http://localhost:8000/docs

Depois, dispare a sincronização para popular o catálogo:

```bash
curl -X POST http://localhost:8000/sync
```

### Opção 2 - Local

Você vai precisar de Python 3.11+ e um PostgreSQL acessível.

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env             # ajuste DATABASE_URL se necessário
alembic upgrade head
uvicorn app.main:app --reload
```

A `DATABASE_URL` é lida do `.env` automaticamente, então não precisa exportar
variável a cada execução.

### Opção 3 - Local no Windows (PowerShell)

Tem uns scripts de conveniência em `scripts/` que cuidam de venv, dependências,
migrations e variáveis:

```powershell
.\scripts\setup.ps1     # cria venv, instala deps, copia .env e aplica migrations
.\scripts\run.ps1       # sobe a API em http://127.0.0.1:8000 (--reload)
.\scripts\test.ps1      # roda a suite completa com cobertura
```

Só lembre de criar o banco de teste uma vez antes de rodar os testes:

```powershell
$env:PGPASSWORD="<senha-do-superusuario>"
& "C:\Program Files\PostgreSQL\16\bin\psql.exe" -U postgres -h localhost `
  -c "CREATE ROLE breach LOGIN PASSWORD 'breach';" `
  -c "CREATE DATABASE breach_radar OWNER breach;" `
  -c "CREATE DATABASE breach_radar_test OWNER breach;"
```

## Endpoints

| Método | Rota               | Descrição                          |
|--------|--------------------|------------------------------------|
| POST   | `/sync`            | Sincroniza com o feed da HIBP      |
| GET    | `/breaches`        | Lista breaches com filtros         |
| GET    | `/breaches/{name}` | Detalhe de um breach               |
| GET    | `/health`          | Healthcheck                        |

### Filtros de `GET /breaches`

Todos opcionais e combináveis (semântica AND):

| Parâmetro | Comportamento |
|-----------|---------------|
| `domain` | match parcial, case-insensitive |
| `name` | match exato; valida slug (`^[A-Za-z0-9.\-]+$`) -> 400 se inválido |
| `data_class` | match case-insensitive em `DataClasses` |
| `breach_date_from` / `breach_date_to` | janela de `BreachDate`, inclusiva |
| `added_date_from` / `added_date_to` | janela de `AddedDate`, inclusiva |
| `min_pwn_count` / `max_pwn_count` | faixa de `PwnCount` (inteiros >= 0) |
| `is_verified` / `is_sensitive` / `is_spam_list` | flags booleanas |
| `page` / `page_size` | paginação (page >= 1, 1 <= page_size <= 100) |

Exemplo:

```bash
curl "http://localhost:8000/breaches?data_class=passwords&min_pwn_count=1000000&page=1&page_size=20"
```

## Como rodar os testes

Os testes precisam de um Postgres de teste. Aponte `TEST_DATABASE_URL` para ele
(o padrão é `postgresql+psycopg2://breach:breach@localhost:5432/breach_radar_test`).

```bash
pip install -r requirements-dev.txt
createdb breach_radar_test        # ou crie via seu Postgres
pytest
```

A cobertura mínima é 80% (definida no `pyproject.toml`). O feed da HIBP é sempre
mockado com `respx`, ou seja, nenhum teste sai para a internet.

## Decisões técnicas

Na paginação fui de `page` / `page_size`, que é o mais direto para quem explora a
API pelo Swagger. Por baixo é um `offset/limit` comum, que dá conta tranquilo do
volume do catálogo (uns 800+ breaches). Um cursor seria mais eficiente para
datasets gigantes com muita escrita, mas aqui seria over-engineering. A resposta
traz `total` e `total_pages` para o cliente navegar.

O `/sync` é idempotente porque usa `INSERT ... ON CONFLICT (name) DO UPDATE` do
Postgres, com `Name` como chave primária. Pode rodar quantas vezes quiser que ele
atualiza o que já existe em vez de duplicar.

Além de poder ser disparado na mão, o sync roda sozinho de tempos em tempos: um
APScheduler sobe junto com a aplicação (no `lifespan`) e chama a sincronização a
cada `SYNC_INTERVAL_MINUTES` (60 por padrão). Dá para desligar com
`SCHEDULER_ENABLED=false` — é justamente o que os testes fazem para não disparar
o job de verdade.

Para não baixar o catálogo inteiro à toa, o consumo do feed é condicional: guardo
o `ETag` da última resposta numa tabela `feed_state` e mando ele de volta em
`If-None-Match`. Quando a HIBP responde `304 Not Modified`, o sync devolve
`status: "not_modified"` e nem encosta no banco. Quando há novidade, faz o upsert
normal e atualiza o ETag.

A leitura (`GET /breaches`) sempre sai do banco local, o que mantém a API de pé
mesmo se a HIBP cair: nesse caso só o `/sync` falha (503) e as consultas seguem
respondendo com o último catálogo sincronizado.

Na validação, o FastAPI devolve 422 por padrão, mas o enunciado pede 400. Então
registrei um handler para `RequestValidationError` que converte para 400 com
mensagem clara, e validei o slug do `name` à parte.

Guardei `DataClasses` em JSONB, mantendo a lista original da HIBP sem quebrar em
tabelas extras. O filtro `data_class` faz o match case-insensitive com
`jsonb_array_elements_text`, e o trade-off está anotado no `TEST_PLAN.md`.

Dois detalhes que custaram alguns minutos de debug: a HIBP devolve 403 sem
`User-Agent`, então mando o header em toda requisição ao feed (dá para trocar via
`HIBP_USER_AGENT`); e os logs saem em JSON estruturado para facilitar a ingestão
em ferramentas de observabilidade.

## Suposições

- O catálogo cabe bem em memória/banco, então não precisei de streaming na
  sincronização.
- `Name` é estável e único (é a chave do breach na HIBP), por isso serve de chave
  primária.
- As janelas de data (`*_from` / `*_to`) são inclusivas nas duas pontas, como
  pede o contrato do enunciado.

## Estrutura do projeto

```
app/
  main.py            # app FastAPI, handler de validacao 400, rotas
  config.py          # settings via env
  database.py        # engine + session
  models.py          # modelo Breach
  schemas.py         # schemas Pydantic
  hibp_client.py     # cliente do feed (User-Agent, ETag/If-None-Match, erros)
  sync_service.py    # mapeamento + upsert idempotente + orquestracao run_sync
  scheduler.py       # APScheduler: sync automatico em intervalo
  repository.py      # montagem dos filtros em SQL
  validation.py      # validacao de slug -> 400
  routers/           # /sync e /breaches
legacy/
  breach_matcher.py  # modulo do bug hunt (corrigido)
  BUGS_FOUND.md      # documentacao dos 3 bugs
migrations/          # migrations versionadas (Alembic)
tests/               # suite de testes
```

## Bug hunt

Os 3 bugs plantados em `legacy/breach_matcher.py` estão documentados em
[`legacy/BUGS_FOUND.md`](legacy/BUGS_FOUND.md), com descrição, reprodução e
impacto. Cada um tem um teste em `tests/test_breach_matcher.py` que quebra na
versão original e passa depois da correção.
