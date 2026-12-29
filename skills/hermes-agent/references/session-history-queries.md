# Achar o que ficou numa sessão antiga (SQL no `state.db`)

Quando o usuário pede "retoma aquela conversa sobre X" e `session_search(query=...)` volta vazio, a
busca FTS não é a última palavra: ela casa pelo vocabulário indexado, e o assunto pode ter sido
tratado com outras palavras. O caminho que resolve é consultar o banco direto.

## Abrir sem travar a sessão em curso

```python
c = sqlite3.connect("file:C:/Users/<user>/AppData/Local/hermes/state.db?mode=ro", uri=True)
```

`mode=ro` evita disputar lock com o processo do Hermes. Para saber o que já está indexado:
`SELECT count(*) FROM messages_fts` (os triggers repovoam no INSERT; não é preciso `rebuild`).

## Schema — o nome das colunas engana

- `messages`: `id`, `session_id`, `role` (`user`/`assistant`/`tool`), `timestamp` (**epoch float**,
  ex. `1796879059.3` — filtre com `time.time()-dias*86400`; comparar com `datetime('now','-30 days')`
  casa 100% das linhas, porque em SQLite número < texto é sempre verdadeiro. Mesma armadilha
  derrubou uma poda por idade: ver `state-db-e-performance.md` §4), `content`, além de campos de tool call.
- `sessions`: a chave é **`id`** (e `session_key`) — **não existe `sessions.session_id`**. Um
  `JOIN sessions s ON s.session_id = m.session_id` morre com `no such column: s.session_id`; o
  título sai por `select title from sessions where id = ?`.
- Artefatos de tool aparecem como `role='tool'` com JSON no `content`: buscar por nome de arquivo,
  endereço ou comando dentro do conteúdo rende mais que buscar pela própria fala.

## Receitas

Onde o assunto vive (agrupa por sessão, mais recente primeiro):

```sql
select session_id, count(*) n, max(timestamp) ts
from messages where content like '%termo%'
group by session_id order by ts desc limit 12
```

Mensagens candidatas com dois termos (E lógico, tamanho mínimo para cortar ruído):

```sql
select id, session_id, role, timestamp, length(content), content from messages
where content like '%termo A%' and content like '%termo B%' and length(content) > 1200
order by timestamp desc
```

Procurar um rascunho que você redigiu (marcadores de formalidade em vez do assunto):

```sql
select id, session_id, timestamp, length(content) from messages
where content like '%Prezad%' and content like '%<destinatário>%'
```

Depois de achar a sessão, o miolo sai por `session_search(session_id=..., around_message_id=...)`
ou por um `select ... where session_id = ? and length(content) > 800 order by id` — imprimir uma
sessão longa inteira estoura o contexto.

## Antes de concluir "não existe"

1. Repetir com outro vocabulário (nome do sistema, do processo, do arquivo, do destinatário).
2. Procurar pelo **artefato**, não pela conversa: nome de arquivo, e-mail, número de documento
   dentro de `role='tool'`.
3. Procurar fora do histórico: Drive montado (`find`), pasta `data/` do Hermes, `Downloads` — e
   lembrar que **`data/` não viaja no backup entre máquinas** (skill `hermes-backup-gdrive`), então
   um artefato produzido no trabalho pode simplesmente não existir na outra instalação.
4. Dizer o que foi varrido (termos, tabelas, pastas) e onde o artefato provavelmente está, em vez de
   inventar conteúdo plausível. Depois oferecer a alternativa real: reconstruir o documento a partir
   das evidências que existem.

## Armadilha da sessão paralela

Sessão lida "a partir de outra aba" aparece no banco com `session_id` próprio e pode ter sido aberta
só para executar uma tarefa (título tipo "Seguir com tarefa X"). Não presumir que o título descreve
o assunto procurado: confirmar pelas mensagens.
