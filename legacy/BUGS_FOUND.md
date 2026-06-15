# Bugs encontrados em legacy/breach_matcher.py

Peguei esse módulo legado (herdado de outra squad) e fui comparando cada função
com a sua docstring. A docstring é o contrato — em três funções o código fazia
algo diferente do que prometia.

Cada um dos três casos abaixo tem teste em `tests/test_breach_matcher.py`:
quebra com o código antigo e passa depois do ajuste.

## 1. `domain_matches` ignorava maiúsculas na query

A busca por domínio deveria ser case-insensitive. O campo `Domain` até era
normalizado com `.lower()`, mas a query entrava como veio:

```python
domain = (breach.get("Domain") or "").lower()
return query in domain
```

Resultado: `domain_matches({"Domain": "dropbox.com"}, "Dropbox")` devolvia
`False`. Olha que a própria docstring usa exatamente esse exemplo (`"Dropbox"`
casando com `dropbox.com`), então o código contradizia o contrato escrito ao
lado dele.

Na prática isso é chato porque a gente é de cybersec: o analista digita o nome
do jeito natural ("LinkedIn", "Dropbox") e recebe zero resultado para um breach
que está no catálogo. O vazamento simplesmente some da busca por domínio, e é o
tipo de falso negativo que ninguém percebe.

Bastou normalizar a query também:

```python
return query.lower() in domain
```

## 2. `within_breach_date` cortava o último dia da janela

A docstring diz que o intervalo é inclusivo nas duas pontas — inclusive deixa
explícito que `date_to='2019-12-31'` tem que pegar um breach de
`BreachDate='2019-12-31'`. Só que o teste do limite superior usava `>=`:

```python
if date_to and bd >= date_to:
    return False
```

Com `>=`, qualquer breach datado exatamente no dia final caía fora. Ou seja, um
relatório do tipo "tudo de 2019" perdia justamente os registros de 31/12. É uma
subcontagem silenciosa que estraga a análise sem dar nenhum erro.

Troquei por `>` para manter a ponta de cima dentro da janela:

```python
if date_to and bd > date_to:
    return False
```

## 3. `paginate` pulava um item por página (off-by-one)

Esse foi o pior. O slice do Python já é exclusivo no fim, mas o `end` ainda
descontava mais 1:

```python
start = (page - 1) * page_size
end = start + page_size - 1
return items[start:end]
```

Com isso cada página voltava `page_size - 1` itens. Pior que ficar curta: o
último item de cada página não aparecia em lugar nenhum — não estava no fim de
uma página nem no começo da próxima. Pedindo `paginate(list(range(100)), 1, 20)`
você recebia 19 itens (0..18) e o índice 19 desaparecia por completo.

A docstring é clara: `page=1, page_size=20` tem que devolver os índices 0..19.
É o cenário do enunciado — um breach crítico sumindo do índice é, na prática, um
incidente. A correção é só não tirar o `- 1`:

```python
end = start + page_size
return items[start:end]
```
