---
name: hermes-custo-latencia
description: "Use when lento ou caro: medir e cortar tokens por chamada."
---

# Custo e latência do Hermes

Latência e gasto por turno = (system prompt + tool schemas + histórico) x nº de idas ao provedor.
O histórico domina, porque é reenviado inteiro a cada chamada.

## Medir (sempre antes de mexer)

```bash
hermes prompt-size                 # bytes do system prompt e de cada tool schema
hermes -z "ok" --usage-file C:/Users/<user>/AppData/Local/Temp/u.json   # tokens reais de 1 chamada
```

`cache_read_tokens` alto = prompt caching funcionando (DeepSeek desconta ~90%); o custo cai, a latência de ler o prefixo não desaparece.
Histórico por chamada, por sessão (state.db, somente leitura):

```python
sqlite3.connect('file:<hermes_home>/state.db?mode=ro', uri=True)
# select substr(title,1,30),api_call_count,input_tokens,cache_read_tokens from sessions
#   where api_call_count>5 order by rowid desc limit 12   -> ctx/call = (input+cache_read)/calls
```

Referência medida nesta máquina (dez/2026): piso fixo = 28,4 KB de system prompt + 33 KB de tool schemas = **18,5k tokens por chamada**; sessões saudáveis ficam em 25-45k tokens/chamada, sessões longas chegam a 84k.

## Alavancas (ordem de impacto)

1. **Sessão curta**: `/new` por tarefa. Nada supera isso.
2. **Teto de contexto**: `compression.threshold_tokens` (absoluto, em tokens). O `threshold` 0.5 é elevado a 0.75 em modelos <512K, então sem teto absoluto a sessão cresce até ~96k num modelo de 128K.
   `hermes config set compression.threshold_tokens 45000`
3. **Poda determinística de tool results antigos** (sem chamada de LLM):
   `hermes config set compression.proactive_prune_tokens 40000`
4. **Compactar ao retomar thread parada**: `hermes config set compression.idle_compact_after_seconds 1800`
5. **Menos iterações**: um script por tarefa (enumerar + agir + verificar na mesma execução); leitura paralela em vez de sequencial. Cada tool call = uma ida completa ao provedor.
6. **Tool schemas**: `hermes prompt-size` lista por toolset; desligar toolset não usado economiza ~1k tokens/chamada por tool grande (delegation 4,5 KB, browser-use 3,5 KB). Ganho marginal, só depois dos itens acima.

## Portal Nous: estimar != faturar

- A tabela local (endpoint_model_metadata.json, de `GET <base>/v1/models`) já traz o preço certo do alias
  `~deepseek/deepseek-flash-latest`: prompt $0,02/M, output $0,10/M, **cache read $0,018/M = 90% do prompt**.
  Ou seja, prompt caching quase não desconta nesse SKU; o desconto de 90% do DeepSeek não se aplica.
- Para carga com 90% de cache-hit, o alias ganha do snapshot oficial: `deepseek-v4.1-flash-1017`
  tem cache barato ($0,0027/M) mas prompt $0,135/M (6,7x) e output $0,54/M (5,4x) → ~40% mais caro.
- O SKU `:batch` (cache $0,001/M) responde **404 no /chat/completions** — não é trocável por config.
- A resposta do Portal traz `usage.cost` (e `cost_details.source`) — custo por request. O Hermes grava
  `actual_cost_usd=0` e usa estimativa; para conferir a fatura, usar a tabela do Portal (Usage › 30D Spend).
- `state.db` cobre só esta máquina e o loop principal é subcontado (usa `session_model_usage`, não `sessions`):
  ele somou ~$3 num período em que o Portal cobrou $21. Checar antes de concluir "gasto é X" e citar a fonte.
- Divergência entre `state.db` local e Portal = outra máquina com o **mesmo login** (OAuth device code): sem
  filtro por chave na API, a conta soma tudo. Para datar a entrada, abrir `auth.json` do ZIP do outro host e
  ler `providers.nous.obtained_at` (epoch) — foi o que provou o gasto de dez/2026 vir do host de trabalho.
  O ZIP costuma ser anterior ao pico; estado (`state.db`) de lá não pode confirmar o consumo posterior.

## Pitfalls

- `estimated_cost_usd` do `state.db` é estimativa da tabela local, não fatura: em modelo com muito cache-read (deepseek v4.1-flash, sessão de ~100M de cache-read) pode errar por ~9x para baixo. Confirme o total no console do provedor (Nous Portal: `30D Spend`, ver skill `llm-api-usage-audit`).
- `compression.token_cap` não é chave reconhecida: use `threshold_tokens`.
- Mudança de config vale a partir da próxima sessão/compactação, não no meio do turno.
- Poda e compressão quebram o prefixo do prompt cache; por isso `proactive_prune_min_reclaim_tokens` (4096) existe, não zerar.
- `--usage-file` precisa de caminho nativo Windows (`C:/...`), não `/tmp/...`.
- Não concluir gasto mensal só pelo `state.db`: cruzar com o Portal (saldo e Spend dos últimos 30 dias). Divergência de 2x a 7x aparece quando há outra máquina, Cloud ou Tool use na mesma conta.
- Compactação é lossy: baixar o teto demais perde detalhe de tarefa longa. Abaixo de ~30k só em tarefa curta.
