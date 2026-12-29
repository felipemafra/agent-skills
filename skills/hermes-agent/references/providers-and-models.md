# Providers & Model Aliases

Set via `hermes model` (picker) or `hermes setup`. 35+ provider profiles ship as
plugins under `plugins/model-providers/`; user plugins of the same name override.
Full docs: https://hermes-agent.nousresearch.com/docs/integrations/providers

### Providers

| Provider | Auth | Key env var(s) |
|----------|------|----------------|
| openrouter | API key | `OPENROUTER_API_KEY` |
| anthropic | API key | `ANTHROPIC_API_KEY` (also `CLAUDE_CODE_OAUTH_TOKEN`) |
| nous | OAuth device code | `hermes auth add nous` (or `NOUS_API_KEY`) |
| openai-codex | OAuth | `hermes auth add openai-codex` |
| qwen-oauth | OAuth | `hermes auth add qwen-oauth` |
| minimax-oauth | OAuth | `hermes auth add minimax-oauth` |
| gemini | API key | `GOOGLE_API_KEY` or `GEMINI_API_KEY` |
| xai | API key | `XAI_API_KEY` (SuperGrok OAuth also supported) |
| deepseek | API key | `DEEPSEEK_API_KEY` |
| zai (GLM) | API key | `GLM_API_KEY` / `ZAI_API_KEY` |
| minimax / minimax-cn | API key | `MINIMAX_API_KEY` / `MINIMAX_CN_API_KEY` |
| kimi-coding / -cn | API key | `KIMI_API_KEY` / `KIMI_CN_API_KEY` |
| alibaba (+coding-plan) | API key | `DASHSCOPE_API_KEY` / `ALIBABA_CODING_PLAN_API_KEY` |
| xiaomi | API key | `XIAOMI_API_KEY` |
| huggingface | Token | `HF_TOKEN` |
| fireworks / novita / nvidia / deepinfra / gmi / arcee / stepfun / upstage / kilocode / ai-gateway / opencode-zen / opencode-go / ollama-cloud | API key | `<NAME>_API_KEY` |
| bedrock / vertex / azure-foundry | Cloud SDK / key | AWS SDK creds / Vertex ADC / `AZURE_FOUNDRY_API_KEY` |
| custom | Config | `model.base_url` + `model.api_key` in config.yaml |

GitHub Copilot (`copilot`, `copilot-acp`) is a labs plugin, not core: `hermes plugins install github-copilot`, then `hermes auth add copilot` (https://github.com/NousResearch/hermes-labs-plugins/tree/main/github-copilot).

Multiple credentials per provider pool and rotate automatically (`hermes auth`).
Fallback chain when the primary fails: `hermes fallback add|remove|list`.

### Switching Provider Programmatically

To switch provider via CLI without the interactive wizard:
```bash
# Save API key in ~/.hermes/.env (credentials belong in .env, never config.yaml)
# e.g., DEEPSEEK_API_KEY=sk-...

# Update provider and default model in config.yaml (automatically clears old provider-specific base_url and api_mode)
hermes config set model.provider deepseek
hermes config set model.default deepseek-flash   # conta do usuário tem só deepseek-flash e deepseek-v4-pro; deepseek-chat não existe
```

### Esforço de raciocínio (reasoning effort)

Duas alavancas, e elas não se confundem com "mostrar o raciocínio" (`display.platforms.<x>.show_reasoning`,
que é só exibição — `hermes config show` imprime isso como `Reasoning: off`).

**Por sessão, com efeito imediato:** `/reasoning <nível>`. O comando grava o override da sessão e
descarta o agente em cache, então o turno seguinte já sai no nível novo — não precisa reiniciar.
Níveis válidos: `minimal`, `low`, `medium`, `high`, `xhigh`, `max`, `ultra`. `/reasoning reset` volta
ao global; `/model <modelo> --reasoning <nível>` faz as duas trocas de uma vez.

**Global:** `agent.reasoning_effort` no `config.yaml`, resolvido em tempo de execução
(`hermes_constants`, com `agent.reasoning_overrides` para exceção por modelo). Quando o valor está
ausente ou não é reconhecido, o padrão é **medium**.

Pitfall de diagnóstico: `hermes config set agent.reasoning_effort low` responde
`⚠ 'agent.reasoning_effort' is not a recognized config key — it was saved anyway` e sugere
`agent.reasoning_echo`. **É lacuna da whitelist do CLI, não chave inerte** — o runtime lê a chave.
Não "conserte" movendo o valor para outro lugar nem conclua que o ajuste não pegou: confirme pelo
arquivo (`grep reasoning_effort config.yaml`) e diga ao usuário que só vale na próxima sessão quando
a mudança for global.

Preferência do usuário (economia de token no DeepSeek): **low como padrão**, subindo para **medium em
assunto de comitê/licitação** — parecer, impugnação, minuta que sai da instituição. Elevar por
padrão encarece todo turno, inclusive os triviais; baixar sessão de trabalho jurídico prejudica o
resultado. O caminho é por sessão (`/reasoning`), não reescrever o global a cada tarefa.



### Migrar DeepSeek direto -> Nous Portal (feito em dez/2026)

Portal já autenticado por OAuth (`auth.json` -> `providers.nous`), então a troca é só config:

```bash
python bin/portal_switch.py                 # dry-run: saldo, consumo/dia, autonomia
python bin/portal_switch.py --apply         # troca quando saldo <= --min-balance
```

`hermes config set model.provider nous` limpa `model.base_url` e `model.api_mode` sozinho
(eram do deepseek) e responde isso na saída — conferir depois com `hermes config get model`.

**Escolha do id do modelo é a decisão que mais pesa** (preço do `/models` do Portal, dez/2026):

| id | prompt | saída | cache-read |
|---|---|---|---|
| `~deepseek/deepseek-flash-latest` | $0,026/M | $0,26/M | **$0,0013/M** |
| `deepseek/deepseek-v4-flash` | $0,09/M | $0,18/M | $0,018/M |

O `-latest` redireciona hoje para `deepseek-v4.1-flash-1017` (confirmado no campo `model` da
resposta). Perfil agêntico tem cache-read 100x maior que token novo: com 2,9 bi de cache/mês a
diferença entre os dois ids é ~7x na conta. **Nunca escolher o id "estável" por parecer mais seguro.**

Pitfall de shell: o id começa com `~`; em bash `-m ~deepseek/...` expande para o home. Sempre
aspas — `-m '~deepseek/deepseek-flash-latest'` — ou `subprocess` com lista de argumentos.

Verificação que prova a troca (não confiar no config sozinho):

```bash
hermes -z "ok" --usage-file "C:/Users/<user>/AppData/Local/hermes/cache/scratch/u.json"
# conferir no JSON: provider=nous, model=~deepseek/deepseek-flash-latest, cost_source=provider_models_api
```

Sobras de "deepseek" no `config.yaml` em `moa.presets` são inofensivas enquanto `moa.enabled: false`.

**Trocar o fallback sem picker.** `hermes fallback add` só abre o picker interativo (não aceita
flags), e `fallback check --live` é o teste oficial. Para reescrever a cadeia direto, `config set`
aceita JSON na lista:

```bash
hermes config set fallback_providers '[{"provider":"nous","model":"upstage/solar-mini-4-5"}]'
hermes fallback list && hermes fallback check --live
```

Antes de aceitar um modelo "barato" como fallback, checar no `/v1/models` do Portal: (a)
`context_length` — mínimo 64k; (b) `tools` em `supported_parameters` — sem isso o agente não
funciona no fallback; (c) preço de entrada **e saída** (fallback serve turnos agênticos inteiros).
`upstage/solar-mini-4-5` passa nos três (524k ctx, tools, $0,01/$0,04/$0,001) e existe em variante
`:free` — que só vale para conteúdo sem PII.

Armadilha de latência: `fallback check --live` mediu 24 s na primeira chamada e 2 s nas seguintes.
Antes de condenar (ou trocar) um modelo por lentidão, repetir 3x direto no endpoint — frio ≠ ruim.

Também: fallback no MESMO provider do primário só cobre falha de modelo (429/5xx/overload), não
queda do Portal. Se ele quer as duas coisas, manter um segundo item de outro provider na cadeia.

O `fallback_providers` continua sendo o que roda quando o primário falha. Se ele aponta para um
modelo lite, troque junto, senão a falha degrada o agente em silêncio.
### User-defined model aliases

Work with `/model <name>` in CLI and every gateway platform. Resolved by
`hermes_cli/model_switch.py::resolve_alias()`; user aliases are checked BEFORE
the built-in table, so a user `sonnet`/`grok` shadows the built-in.

```yaml
# Full form
model_aliases:
  fav:
    model: claude-sonnet-4.6
    provider: anthropic
  local-qwen:
    model: qwen3.5:397b
    provider: custom
    base_url: "https://ollama.com/v1"
  theta:
    model: theta-1
    provider: custom
    base_url: "https://theta.example.com/v1"
    key_env: THETA_API_KEY        # or: api_key: "${THETA_API_KEY}"

# Short form ("provider/model"), also via CLI:
#   hermes config set model.aliases.fav openrouter/anthropic/claude-sonnet-4.6
model:
  aliases:
    fav: openrouter/anthropic/claude-sonnet-4.6
```

`/model fav` — session-scoped; add `--global` to persist as default.

An alias with its own `base_url` authenticates with its own credential
(`api_key`, which also accepts a `"${VAR}"` reference, or `key_env`). With
neither set the key is resolved from the alias HOST, never carried over from
the provider that was active before the switch.

Built-in aliases (catalog-resolved against the active provider): `sonnet`,
`opus`, `haiku`, `claude`, `gpt5`, `gpt`, `codex`, `o3`, `o4`, `gemini`,
`deepseek`, `grok`, `llama`, `qwen`, `minimax`, `nemotron`, `kimi`, `glm`,
`step`, `mimo`, `trinity`.

### Local models as a provider (Ollama, llama.cpp, LM Studio)

Hermes enforces a **hard 64K context floor** and refuses to start a session below
it (`agent/agent_init.py::_enforce_minimum_context`, `MINIMUM_CONTEXT_LENGTH`). The
refusal names the model's advertised window, so it fires even when the server is
happy: "Model X has a context window of 32,768 tokens, which is below the minimum
64,000 required by Hermes Agent".

Consequences that decide the model choice before anything is downloaded:

- A model whose architecture tops out at 32K (Qwen2.5 family, Llama 3.1 8B) can
  **never** serve as a local Hermes provider — no `num_ctx` setting raises a GGUF
  window past its trained limit. Do not set `model.context_length` above the real
  window to sneak past the check; Hermes would then send contexts the model cannot
  hold.
- Pick a model with 64K+ native context (Qwen3, Llama 3.2/4, Gemma 3, Phi-4) and
  size the KV cache before pulling: KV bytes ≈ 2 × layers × kv_heads × head_dim ×
  bytes/elem × tokens, so 64K on a 4B model costs several GB of RAM on top of the
  weights. A 16 GB laptop that has ~8 GB free will swap and drop to well under
  1 tok/s (measured: 8.2 GB resident, 0.22 tok/s prefill).
- `model.ollama_num_ctx` (config.yaml) sets the `num_ctx` sent on every local
  Ollama request and is trusted as the served window; `OLLAMA_CONTEXT_LENGTH` on
  the server side does the same. Both only help for models that support it.
- The only exemption to the floor is an explicit positive `model.context_length`
  with `provider: lmstudio`, not a general escape hatch.

Local-endpoint alias (credentials are not needed for a loopback Ollama server):

```yaml
model_aliases:
  ollama:
    model: qwen3:4b-instruct-2507-q4_K_M
    provider: custom
    base_url: http://localhost:11434/v1
```

`hermes config set model_aliases.ollama.model <name>` writes the key correctly but
prints "'model_aliases.ollama.model' is not a recognized config key — it was saved
anyway" and suggests `model_overrides`: that is a false alarm, the alias table is
the alias table is the right place, verify with `hermes config get model_aliases`.

### Assinatura de consumidor (Google AI Pro/Ultra) como worker

Gemini CLI não atende mais conta de consumidor: desde junho/2026 o Google parou de servir o
Gemini CLI e as extensões do Code Assist para *Gemini Code Assist for individuals* (conta
grátis) e para assinantes **Google AI Pro/Ultra**. Sobrevive só com Code Assist
Standard/Enterprise ou API key paga. O substituto é o **Antigravity CLI**, binário Go `agy`
(`antigravity.google/download`) — não é mais `npm i -g @google/gemini-cli`, e tutorial que
ensina `gemini -p` está morto para esses tiers.

O único encaixe útil como worker chamado por ferramenta é o modo headless:

```bash
agy -p "<prompt>" --output-format json --json-schema '{"type":"object", ...}'
```

- Autentica **uma vez** de forma interativa; headless usa a credencial em cache e, sem
  terminal, falha com `authentication required` em vez de pendurar. Login é do dono da conta —
  o agente não digita credencial de conta Google.
- `--output-format json` devolve envelope com `status`, `response`, `structured_output` e
  `usage` (`input_tokens`, `output_tokens`, `thinking_tokens`, `cache_read_tokens`) — é assim
  que se mede economia antes/depois em vez de estimar.
- Cota do plano se lê dentro do CLI (`/usage`). Não chutar número de requisições/dia: um
  prompt agêntico consome várias requisições e o limite muda por tier.

Três regras que não são opcionais:

1. **Não aponte o Hermes para o token OAuth do Gemini/Code Assist.** Os termos do Google dizem
   que software de terceiros usando esse OAuth (o exemplo citado é OpenClaw) viola os termos e
   pode suspender a conta. Chamar o binário como subprocesso é o caminho suportado; reaproveitar
   a credencial, não.
2. **Termos de dados dependem do tier.** Code Assist for individuals coleta prompts, saída e
   edições para melhorar produtos e treinar ML; AI Pro/Ultra caem em Google Terms + Termos
   Adicionais do Google One + Privacy Policy, sem essa cláusula, e API key paga também não
   treina. Documento com PII só no tier pago (ou API paga), nunca no grátis.
3. **Flat quota não é ilimitado nem necessariamente mais barato.** Compensa só com input grande
   (≳50 mil tokens) ou em lote; em tarefa curta o hop extra custa mais do que economiza.

