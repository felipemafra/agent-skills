# Custo real de token e comparação entre provedores

Para "quanto eu gasto", "DeepSeek ou Gemini sai mais barato no MEU uso", "estima a conta
mensal". A resposta boa é medida, não tabela de preço solta.

## 1. Fonte dos dados: `state.db` → `session_model_usage`

Colunas reais: `session_id, model, billing_provider, task, api_call_count, input_tokens,
cache_read_tokens, cache_write_tokens, output_tokens, reasoning_tokens, estimated_cost_usd,
actual_cost_usd, cost_status, cost_source, first_seen, last_seen`.

Abrir **read-only**, sempre — o gateway escreve no banco durante a sessão:

```python
c = sqlite3.connect('file:state.db?mode=ro', uri=True)
```

`estimated_cost_usd` vem de snapshot de preço (`cost_source='official_docs_snapshot'`) e é a
âncora de calibração: recalcular `miss*P_miss + hit*P_hit + out*P_out` com a tabela vigente e
comparar com essa coluna. Se bate, o modelo de conta está certo e pode projetar outro
provedor. Se não bate, o preço mudou ou o snapshot não inclui cache — refazer a coleta.

Script pronto: `scripts/token_usage_profile.py` (volumes mensais por modelo, taxa de hit,
share de pico, estimativa de re-injeção de CoT).

## 2. O que projeta bem e o que engana

- **Janela**: `30 / (max(last_seen) - min(first_seen) em dias)`. Sessão interativa é
  irregular; use janela de ≥10 dias antes de extrapolar para o mês.
- **Prompts dominam**: em uso agêntico longo, `cache_read_tokens` fica ~2 ordens de grandeza
  acima de `input_tokens`. Taxa de hit de 99% significa que quase todo o token faturável é
  contexto cacheado — o preço de **cache hit** é o que decide o vencedor, não o preço de input.
- **Sempre apresentar duas colunas**: com cache e **sem cache** (piso de risco). Um provedor
  com cache caro mas input barato vira caro quando o cache não acerta; a coluna sem cache é o
  tamanho do estrago, não hipótese remota.
- **`reasoning_tokens` é subconjunto de `output_tokens`** — confirmar com
  `count(reasoning_tokens > output_tokens)` = 0 antes de somar. Raciocínio é faturado a preço
  de saída nos dois provedores; o custo do pensamento é `reasoning * P_out`.
- **Re-injeção do CoT**: com `tools` na requisição, DeepSeek manda reenviar `reasoning_content`
  de todos os turnos anteriores (entra no contexto); Gemini devolve thought signatures. Portanto
  o raciocínio é cobrado duas vezes — ao gerar (saída) e ao reler (prompt). Estimar por sessão
  `sum R_s*(calls_s-1)/2` e **declarar como estimativa**: se o harness não reenvia o CoT, o item
  é zero. Em sessões longas (80+ chamadas) isso chega a ~1/3 do prompt cacheado.
- **Pico/off-peak**: distribuição de `messages.timestamp` com `role='assistant'` serve de proxy
  do volume. Classificar pela janela do provedor **em UTC e com filtro de dia útil** — sem o
  filtro, horas de fim de semana aparecem como pico e inflam a estimativa.

## 3. Coleta de preço — onde os docs mentem

- **DeepSeek**: `web_extract` em `/quick_start/pricing` devolve a página "Your First API Call",
  sem a tabela. A tabela está em **`/quick_start/pricing.md`**. Ler as notas de rodapé: pico é
  `01:00–04:00` e `06:00–10:00` UTC, seg–sex, excluindo feriado chinês; off-peak é metade.
- **Gemini**: a página de preços devolve só o menu no `web_extract`. Abrir com browser e ler
  `document.body.innerText` filtrando linhas com `\$` — é o que entrega as tabelas por modelo.
- **Preço com data de validade**: promoção com "até <data>" e depois dobra é comum (Gemini 4
  Carbon, Flash 3.8 em 01/01/2027). Cotar de novo a cada pedido e dizer na resposta até quando
  o número vale — decisão baseada em preço promocional expira com ele.
- **Teto de esforço muda por modelo**: Gemini 4 e 3.8 Flash **não aceitam** `thinking_level:
  minimal` (piso `low`); DeepSeek aceita desligar (`thinking: {type: disabled}`) e colapsa
  `medium`/`xhigh` em `high`. Isso é argumento de custo, não detalhe de API.
- **Medido na API (8 tarefas curtas, 1 amostra cada, mesmos prompts em 4 níveis):** na DeepSeek o
  `reasoning_effort` é decorativo entre `low` e `high` — Flash 1.379 vs 1.369 tokens de raciocínio
  (0,7%), Pro 2.396 vs 2.765 (−13%); por tarefa o `low` às vezes pensa **mais** que o `high`. `max`
  é real: Flash +35% de raciocínio sem ganho de acerto; Pro +83% e **2 de 8 tarefas estouraram
  `max_tokens` pensando e voltaram vazias**. Só `none` muda o custo de verdade (−100% de raciocínio,
  −31% de conta). Acurácia: Flash `none` errou 2 de 8 em cálculo encadeado/orçamento; `low`/`high`
  e qualquer nível da Pro acertaram 8 de 8. Conclusão operacional: ligado/desligado por tarefa;
  nível é ruído. Script: `cache/scratch/bench_effort.py` (mesmo prompt, várias combinações, grava
  JSON e recalcula).
- **Gemini fatura thought tokens mesmo truncado**: `max_output_tokens` cortando no meio do
  raciocínio devolve resposta vazia e cobra o pensamento gerado. Baixar `thinking_level` é o
  caminho para economizar; apertar max tokens, não.

## 3b. Armadilhas ao medir acurácia (custaram 3 rodadas)

- **Parse é a maior fonte de falso negativo.** Extrair "o último número" do texto erra com
  `R$ 1.192.380,00` (ponto de milhar), `23,5%` e `ANSWER=R$ ...`. Peça linha final
  `ANSWER=<valor>`, capture **a linha inteira** depois do `=`, remova `R$`/`%`/`\\`, elimine ponto
  de milhar com `re.sub(r"(?<=\d)\.(?=\d{3}\b)", "")` e só então converta.
- **Resposta vazia é truncamento, não erro de conteúdo.** `completion_tokens` no teto + texto vazio =
  o modelo gastou tudo pensando. Conte como falha de formato e reporte separado; foi assim que a
  Pro `high` "errou" 2 de 8 sem nunca ter respondido.
- **Efeito teto:** tarefa determinística de resposta curta satura — 8 combinações deram 8/8, e a
  tabela não distingue modelo, comitê nem esforço. Antes de concluir "X é melhor", verificar se o
  conjunto tem itens em que o passe único **falha**; se todos acertam, o teste só mede custo.
- **Votação só ajuda onde há instabilidade.** Rode a mesma combinação 3x e compare as respostas entre
  si: se são idênticas, o comitê não acrescenta nada àquela tarefa (medido: 3 repetições, 8/8
  idênticas em Flash `none`). Comitê é mitigação de variância, não ganho de profundidade.

## 4. Formato da resposta que ele quer

Tabela de preço por 1M (miss/hit/saída) + tabela de custo mensal no perfil medido + 3–4
conclusões com o mecanismo (por que o cache decide, onde o raciocínio pesa, o que expira).
Dizer o que é medido e o que é premissa; sem narrar a coleta. Fechar com uma recomendação de
modelo por faixa de trabalho, não com enquete.

## 5. Auditoria de rotina: `bin/hermes_custo.py`

Script próprio (viaja no ZIP de backup) que lê `session_model_usage` e imprime custo por
modelo/task, cache hit, **tokens de entrada por chamada**, top sessões e `--simular <modelo>`
(custo se toda a carga rodasse em outro modelo).

```bash
HERMES_HOME='C:/Users/<user>/AppData/Local/hermes' python bin/hermes_custo.py --sessions 8 --simular deepseek-flash
```

Diagnóstico medido em 12/2026 (20.509 chamadas, $34,06 acumulados) — os três padrões que se
repetem e valem checar primeiro:

1. **Modelo caro em volume pequeno domina a conta.** 367 chamadas (1,8%) em `gemini-3.6-flash`
   responderam por **33,6%** do gasto ($11,45), porque entrada/saída custam 5×/6,25× a Flash da
   DeepSeek. Uma sessão de $9,85 tinha menos tokens que outra de $1,76. Antes de caçar "desperdício",
   olhar a coluna de modelo: quase sempre é o desvio pontual, não o grosso.
2. **Contexto médio por chamada é o número que importa** (aqui: 142 mil tokens, 98,7% de cache hit).
   Cache hit alto não é economia garantida — 2,9 bi de tokens cacheados ainda custam ~$8,6. Cortar
   contexto médio pela metade economiza ~18% do total; trocar de modelo economiza mais.
3. **O revisor de fundo custa ~10%** e por padrão usa **75% da janela** como orçamento de entrada
   (`agent/background_review.py::_context_derived_review_input_budget`). Em janela de 1 M isso
   autoriza revisão de 60 M tokens. Capar:
   `hermes config set auxiliary.background_review.max_input_tokens 80000`
   (o CLI avisa "not a recognized config key" — é lacuna da lista de chaves; o runtime lê
   `task["max_input_tokens"]` e o valor aparece em `_review_input_token_budget()`).

Alavancas de compressão que já vêm ligadas aqui: `compression.threshold 0.35`,
`threshold_tokens 200000` (teto absoluto, vence o menor dos dois), `protect_last_n 10` e
`proactive_prune_tokens 60000` (poda determinística de resultado velho de ferramenta, **sem**
chamada de LLM — `agent/context_compressor_prune.py`). `proactive_prune_tokens: 0` desliga.

Erro de economia que eu mesmo cometi e que aparece no padrão de uso: imprimir arquivo grande no
contexto para extrair poucas linhas (76 KB de `models_dev_cache.json` para ler 8 registros).
Filtrar dentro do `execute_code`/`terminal` e imprimir só o resultado — nunca o dump.

## 6. Migrar a inferência de chave própria para o Nous Portal

Pedido típico: "quando acabar o crédito na plataforma X, passa a rodar no Portal". Duas coisas
precisam ser verdade antes de mexer no `config.yaml`: existe saldo/plano no Portal, e o id de modelo
escolhido é o barato.

**Saldo e créditos.** DeepSeek expõe `GET https://api.deepseek.com/user/balance` com
`Authorization: Bearer $DEEPSEEK_API_KEY` → `balance_infos[].total_balance` (USD). Ler a chave do
`.env` e nunca imprimir. O Portal **não tem endpoint público** de saldo/plano (`/api/me`,
`/api/credits`, `/v1/me` → 404/429): perguntar ao usuário ou ler na tela dele. O saldo muda
enquanto se trabalha — reler antes de decidir em vez de reaproveitar a primeira leitura.

**O id de modelo decide o preço, não o nome.** No catálogo do Portal há vários "flash" da DeepSeek
com o mesmo comportamento e cache-read muito diferente (por 1 M tokens):

| id | prompt | saída | **cache-read** |
|---|---|---|---|
| `~deepseek/deepseek-flash-latest` (alias que redireciona) | $0,026 | $0,26 | **$0,0013** |
| `deepseek/deepseek-v4-flash` (snapshot fixo) | $0,09 | $0,18 | **$0,018** |

Em uso agêntico o cache-read fica ~2 ordens de grandeza acima da saída: o mesmo perfil de 36 dias
(2,9 bi de cache-read) custa $8,60 no alias e $58,38 no snapshot. **Escolher o modelo pela coluna de
cache-read, não pela de prompt.** Listar ids e preços em `<inference_base_url>/models` autenticando
com o `agent_key` de `auth.json` → `providers.nous`.

**Trocar.** O provider de OAuth do Portal chama-se `nous` e o id vai com prefixo de vendor:

```bash
hermes config set model.provider nous
hermes config set model.default '~deepseek/deepseek-flash-latest'
```

- **Aspas obrigatórias no `~`**: sem elas a shell expande para o home e o id chega corrompido. Em
  script Python, `subprocess.run([...])` com lista de argumentos evita o problema.
- **Conferir `model.base_url` depois da troca**: se ainda apontar para `api.deepseek.com`, a troca
  não pega (o `config set` de provider costuma limpar, mas um `base_url` explícito no arquivo
  sobrevive).
- **Validar com chamada real, não com leitura de config:**
  `hermes chat -q "Responda apenas: ok" --oneshot -Q -t "" -m '~deepseek/deepseek-flash-latest' --provider nous`
  A resposta traz o modelo efetivo (o alias pode redirecionar, ex.: `deepseek/deepseek-v4.1-flash-1017`).

**Gatilho: antes de zerar, não depois.** Com saldo zero a chamada falha e o `fallback_providers`
assume em silêncio — no perfil dele o fallback é `gemini-flash-lite-latest`, então o agente amanhece
degradado no meio da tarefa, sem aviso. Disparar a troca com folga (~$0,50) e medir o consumo/dia em
`session_model_usage` (janela de 14 dias) para saber quanta autonomia resta.

Script pronto: `bin/portal_switch.py` — dry-run por padrão, `--min-balance` define o gatilho,
`--apply` só troca quando o saldo está nele; imprime saldo, consumo/dia, autonomia e o bloco `model`
resultante do `config.yaml`.
