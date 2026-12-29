---
name: hermes-agent
description: "Use, configure, theme, extend, and orchestrate Hermes Agent."
version: 3.3.0
author: Hermes Agent + Teknium
license: MIT
platforms: [linux, macos, windows]
metadata:
  hermes:
    tags: [hermes, setup, configuration, multi-agent, spawning, cli, gateway, bots, bot-mode, features, themes, skins, desktop-plugins, tui-widgets, petdex, development]
    homepage: https://github.com/NousResearch/hermes-agent
    related_skills: [claude-code, codex, opencode]
---

# Hermes Agent

Hermes Agent is an open-source AI agent framework by Nous Research that runs in your terminal, a native desktop app, messaging platforms, and IDEs. It's in the same category as Claude Code (Anthropic), Codex (OpenAI), and OpenClaw — autonomous coding and task-execution agents that use tool calling to interact with your system. Hermes works with any LLM provider (OpenRouter, Anthropic, OpenAI, Google, DeepSeek, xAI, local models, and 20+ others) and runs on Linux, macOS, Windows, and WSL.

What makes Hermes different:

- **Self-improving through skills** — Hermes learns from experience by saving reusable procedures as skills that load into future sessions.
- **Persistent memory across sessions** — remembers who you are, your preferences, environment details, and lessons learned. Pluggable memory backends.
- **Multi-platform gateway** — the same agent runs on Telegram, Discord, Slack, WhatsApp, iMessage, Signal, Matrix, Teams, Email, and a dozen more platforms with full tool access, not just chat.
- **Many surfaces** — the same agent core drives the CLI, the Ink TUI, a native Electron desktop app, a web dashboard, and an ACP server for IDEs (VS Code / Zed / JetBrains).
- **Provider-agnostic** — swap models and providers mid-workflow; credential pools rotate across multiple API keys automatically.
- **Profiles** — run multiple independent Hermes instances with isolated configs, sessions, skills, and memory.
- **Extensible & themeable** — plugins, MCP servers, custom tools, webhook triggers, cron scheduling, skins that theme every surface, desktop UI plugins, TUI widgets, and pet mascots.

**This skill is a hub.** The body covers identity, quick start, spawning/orchestration, and hard invariants. Everything else lives in reference files — **load the matching reference (below) before answering**; do not answer detail questions from the body alone.

**Docs:** https://hermes-agent.nousresearch.com/docs/

## Scope & Verification

This skill is a concise operating guide, not the complete source of truth for every Hermes feature. If a Hermes feature, command, or setting is not mentioned here or in a reference, do not treat that absence as evidence that it does not exist. Check the live repository and official docs before giving a negative answer.

Good verification targets, cheapest first:

- **Every shipped feature, one line each: https://hermes-agent.nousresearch.com/docs/llms.txt.** Start here for any "can Hermes do X?" or "how do I do X?" — it indexes the entire documentation set with a link to the page that answers. It is generated from the docs tree on every build, so it is never behind the product. Fetch it with `web_extract`, or `curl -s https://hermes-agent.nousresearch.com/docs/llms.txt` when web tools are off. The whole documentation set in one file is at `/docs/llms-full.txt`.
- CLI commands: `hermes --help`, `hermes <command> --help`, and `hermes_cli/main.py`
- Source tree: https://github.com/NousResearch/hermes-agent

Never answer "Hermes can't do that" from memory. Hermes ships far more than this skill body describes, and the index exists so a negative answer is always checkable.

## Quick Start

```bash
# Install (shell installer — bootstraps PM, Python, dependencies, and the launcher)
curl -fsSL https://hermes-agent.nousresearch.com/install.sh | bash

# Interactive chat (default surface; set display.interface: tui to launch the Ink TUI instead)
hermes

# Single query
hermes chat -q "What is the capital of France?"

# Setup wizard  /  pick model+provider  /  health check
hermes setup
hermes model
hermes doctor

# Other surfaces
hermes desktop                 # launch the native desktop app (alias: hermes gui)
hermes dashboard               # web admin panel + embedded chat
hermes proxy                   # OpenAI-compatible local proxy backed by your OAuth provider
```

## Backup entre máquinas

Quando o usuário disser "fazer backup" (ou ao fim de sessão com trabalho relevante), usar a
skill `hermes-backup-gdrive`: `bin/hermes_backup.py` empacota state.db, config, .env,
memories, skills, cron e plugins num ZIP versionado na pasta Drive `Hermes_Backup`, com modo
`--restore` para retomar numa instalação nova.

## Apresentar uma skill a terceiro (dossiê em PDF)

"Mostre a skill X para um colega" pede **documento para circular**, não o markdown colado no chat:

1. Dossiê de arquivo único: cabeçalho com métricas (linhas do `SKILL.md`, nº de arquivos de apoio,
   total de linhas de apoio, unidades/escopo testados), o `SKILL.md` **integral**, e um anexo com
tabela dos arquivos de `references/`, `templates/` e `scripts/` (caminho, nº de linhas, primeira
linha útil como descrição).
2. Gere com `pdf/scripts/md2html_pdf.py <SKILL.md> -o dossie.pdf --title "Skill x" --appendix <dir
   da skill>`: `--appendix` monta a tabela sozinho e o CSS de impressão já dá capa, cartões e
   `thead` repetido. Só a biblioteca padrão — não depende de `import markdown`.
3. **Grave em pasta estável** (`$HERMES_HOME/data/<dominio>/apresentacao/`), nunca só no scratch,
   que é podado: o arquivo vai ser encaminhado por e-mail e precisa existir amanhã.
4. Confira por imagem (`pdftoppm` + `vision_analyze`) a página 1 e a do anexo antes de entregar, e
   entregue com `MEDIA:` junto com uma tabela das seções no chat — o corpo da skill não se recola.
5. Colega que só vai ler merece o recorte curto (2 páginas: regras de ouro + armadilhas); ofereça
   isso em vez de entregar 8 páginas como se fosse leitura obrigatória.

## Key Paths

```
~/.hermes/config.yaml       Main configuration (settings — never secrets)
~/.hermes/.env              API keys and secrets ONLY (under $HERMES_HOME if set)
$HERMES_HOME/skills/        Installed skills
~/.hermes/skins/            Custom themes (see references/themes.md)
~/.hermes/desktop-plugins/  Desktop app UI plugins (see references/desktop-plugins.md)
~/.hermes/tui-widgets/      TUI widget apps (see references/tui-widgets.md)
~/.hermes/pets/             Installed pet mascots (see references/petdex.md)
~/.hermes/state.db          Canonical session store (SQLite + FTS5)
~/.hermes/sessions/         Gateway routing index, request dumps, *.jsonl transcripts
~/.hermes/logs/             Gateway and error logs
~/.hermes/auth.json         OAuth tokens and credential pools
~/.hermes/hermes-agent/     Source code (if git-installed)
```

Profiles use `~/.hermes/profiles/<name>/` with the same layout. When a profile is active, resolve the real home from `$HERMES_HOME` — never hardcode `~/.hermes`.

## Routing Table — load the reference for the task

| User wants... | Load |
|---|---|
| **Anything not listed below — "can Hermes do X?", "how do I set up X?"** | **https://hermes-agent.nousresearch.com/docs/llms.txt** |
| "A outra aba", achar a conversa antiga, FTS voltou vazio | `references/session-history-queries.md` (SQL no `state.db`; colunas reais de `messages`/`sessions`) |
| Bots that chat, run routines, or message each other; the Bots tab | docs: `/user-guide/bot-mode` |
| CLI commands, subcommands, flags, "how do I run X" | `references/cli-reference.md` |
| In-session slash commands (inclui "por que aparece /help sem eu digitar") | `references/slash-commands.md` |
| "Grave esta conversa" / salvar o transcript em arquivo | `scripts/export_transcript.py` (lê `state.db`, filtra user/assistant, deduplica compressão) |
| Provider setup, API keys, OAuth | `references/providers-and-models.md` |
| "Vale instalar orquestrador externo (Paperclip e afins)?", dividir em vários agentes, cortar custo por arquitetura, usar CLI de terceiro como worker | `references/agent-architecture-and-cost.md` |
| "Quanto eu gasto", comparar preço de token entre provedores (DeepSeek x Gemini), estimar a conta mensal no meu perfil | `references/token-cost-measurement.md` + `scripts/token_usage_profile.py` |
| "Pode desligar a nuvem/Firecrawl/Browser Use e usar local?", painel *Tool Pricing* do Portal | `references/tool-gateway-local-first.md` |
| config.yaml sections, toolsets, voice/STT/TTS | `references/configuration.md` |
| Which browser `browser_exec` uses, CDP attach, real-profile logins | `references/browser-backend.md` |
| AGENTS.md / .hermes.md / CLAUDE.md project rules | `references/project-context-files.md` |
| Secret redaction, PII, approval modes, "reset permissions" | `references/security-privacy.md` |
| Delegation, cron, curator, kanban | `references/background-systems.md` |
| `hermes project` workspaces, multi-folder projects, desktop sidebar groups | `references/projects-and-folders.md` |
| MCP servers (add, catalog, `hermes mcp`) | `references/native-mcp.md` |
| Webhook routes and event-driven runs | `references/webhooks.md` |
| A custom theme/skin ("synthwave theme", "change the gold ●") | `references/themes.md` + `templates/skin.yaml` |
| A desktop app UI element (pane, widget, ⌘K command, page) | `references/desktop-plugins.md` + `templates/plugin.js` |
| A live TUI panel or modal widget (ticker, clock, dashboard) | `references/tui-widgets.md` + `templates/clock.mjs` |
| Pet mascots — install, select, scale, diagnose | `references/petdex.md` |
| Windows-specific issues (keybinds, WinError 10106, BOM) | `references/windows-quirks.md` |
| Debugging: voice, tools missing, gateway, aux models | `references/troubleshooting.md` |
| Contributing code: adding tools, slash commands, tests | `references/contributor-guide.md` |
| delegate_task "capped at N" reports | `references/delegate-task-concurrency-diagnosis.md` |
| "Can app X use my Nous Portal subscription/OAuth?" | `references/portal-auth-for-third-party-apps.md` |
| Connecting a messaging platform (Telegram, Discord, Slack, WhatsApp, Teams, …), bot tokens, allowlists, "gateway running but no chat" | `references/messaging-platforms.md` + docs: `/user-guide/messaging` |
| **Acessar o Hermes de outro dispositivo** ("pelo celular", "escolher casa × trabalho", "TUI por SSH"): comparar bot de chat × `hermes webapp` + Tailscale × SSH+TUI, e montar cada um | `references/remote-access.md` |

The reference list above is not the feature list — it is the set of topics that
need more than their docs page. For everything else Hermes ships, fetch
`llms.txt` and it maps the question to the page that answers it.

Two theming rules that hold even without loading the reference: **you apply skins yourself** (`hermes config set display.skin <name>` — every surface repaints live within ~a second; don't tell the user to run `/skin`), and **to tweak one color, edit the ACTIVE skin** (`hermes skin set <key> <hex>`) — never fork `default`, which drops the palette and resets the background.

## Voz em pt-BR (lições verificadas)

Detalhe completo — instalação do extra, como provar o env certo, testes offline de STT/microfone,
wake word, Porcupine — em `references/voice-ptbr.md`. O que vale sempre:

- **Bipes** 880 Hz (começar) / 660 Hz (parar) são `voice.beep_enabled`; desligar com `hermes config set voice.beep_enabled false`. Vale na próxima sessão.
- **Extra `voice`** = faster-whisper + sounddevice, instalado com `hermes pm install --extra voice`; cada extra cria env próprio em `installs/<id>/environments/<hash>/` e o processo em execução só o enxerga **depois de reiniciar o app**.
- **Wake word em pt não funciona com sherpa** (modelo KWS é inglês); o caminho é Porcupine com keyword customizada + `porcupine_params_pt.pv`, e `_PorcupineEngine._build` precisa passar `model_path`.


## Custo de token e duas instâncias (preferência explícita do usuário)

Ele quer o menor custo possível por sessão. Regras que valem em todo trabalho:

- **Uma instância só.** Duas abas de `hermes` no mesmo perfil compartilham gateway, `state.db` e
  `memories/`: a memória é *last-write-wins* (a sessão antiga regrava o que você acabou de podar) e
  escritas simultâneas disputam lock. Se ele abrir uma segunda, avisar: use-a só para consulta, não
  escreva em memória/skills/config nas duas, e reinicie a outra depois para herdar o estado novo.
  `gateway_state.json` → `active_agents` diz quantos agentes estão vivos.
- **Batched calls.** Pedidos independentes (leituras, buscas, `terminal`, `web_*`) vão na MESMA
  resposta. Em extração longa, lotes de ~3 itens por chamada gravando cada resultado em arquivo no
  workspace, para um timeout não obrigar a refazer o que já veio.
- **Automação formata a própria resposta.** Quando um script já lê a fonte (SEI, Drive, e-mail, planilha), ele deve imprimir o **bloco final** — resumo, tabela, nota — em vez de JSON para o modelo remontar: cada remontagem custa um turno inteiro e é onde campo se perde ou se inventa. JSON fica atrás de flag (`--json`) para depurar; e uma flag `--md-only` re-renderiza do JSONL/cache salvo sem tocar na fonte externa (sub-segundo, e responde de novo sem reler o mundo). Pedido dele: "trazer mais rápido, sem passar pela LLM".
- **Espere por condição, não por relógio.** Automação de tela com `sleep` fixo é ao mesmo tempo lenta e instável; polling de 0,3–0,5 s numa condição do DOM devolve em ~1 s e não quebra quando a página demora. Sleep fixo só como piso depois que o polling confirmou a tela.
- **Não repita trabalho pago:** não releia arquivo que já está no contexto, não recarregue uma skill
  que já foi carregada nesta sessão, e prefira `execute_code`/`terminal` para agregar dados em vez de
  raciocinar sobre saídas enormes.
- **Skill grande é custo em toda chamada:** SKILL.md curto (~150-200 linhas) com o sempre-necessário;
  profundidade por tema em `references/<topico>.md`, carregado só quando precisa. Quando uma skill
  passar disso, enxugar preservando o texto: `references/skill-slimming.md` (procedimento e as
  armadilhas de remontagem — quebrar por título com `re.split` descarta as linhas `##`).
- **Memória sempre enxuta, por regra dele.** `memories/MEMORY.md` tem teto (2.200 chars) e é injetada
  em toda sessão: linha que só vale para um domínio vai para `references/` da skill daquele domínio, e
  a memória fica com o ponteiro. Ao fundir/sincronizar, medir `len(open(path).read())` e informar
  chars/limite; estourada, o próximo `add` é recusado.
- **Uma tela só.** Ele trabalha no chat/TUI e já rejeitou quadro paralelo ("a tela fica muito
  confusa, acabo interagindo mais por aqui"). Não criar dashboard, kanban, HTML de status ou
  relatório vivo para "registrar a conversa" — a conversa é o registro, e duplicá-la custa token
  e polui. Estado da sessão no chat; lista de tarefas no `todo_list`. Antes de criar qualquer
  tela nova, perguntar.
- **Não criar estado persistente sem pedido.** Fila, backlog, quadro ou arquivo de "plano" só
  existem se ele pedir. Transformar decisão de conversa em artefato durável gera pendência
  fantasma que ele nunca pediu e cobra explicação depois.
- **Modelo:** a conta roda `deepseek/deepseek-flash`; trocar de modelo/provider é decisão dele, não
  otimização espontânea — detalhes em `references/providers-and-models.md`.
- **Local/grátis primeiro (regra dele).** Capability que roda local ou sem chave não vai para o Tool
  Gateway: `hermes portal info` mostra o que está em nuvem, e cada categoria tem chave própria
  (`browser.cloud_provider`, `web.search_backend`, `web.extract_backend`, `image_gen`, `tts`). Trocar
  só o que tem equivalente local, testar de fato (uma busca, uma página) e dizer o preço da economia
  — ex.: `ddgs` é grátis e mais frágil. Receita e mapa completo em
  `references/tool-gateway-local-first.md`.
- **Auditar antes de otimizar:** `python bin/hermes_custo.py` (custo por modelo/task, tokens de
  entrada por chamada, top sessões, `--simular <modelo>`) — números e alavancas em
  `references/token-cost-measurement.md` §5. Modelo caro em volume pequeno costuma ser o maior
  vazamento, não a sessão longa.
- **O contexto, não o parâmetro, é a conta.** Uso medido dele: 5,3 bi de tokens de prompt cacheado/mês
  contra 21 M de saída. Cada turno reenvia o contexto inteiro. Três peças já instaladas:
  - `agent-hooks/context_guard.py` (shell hook `pre_llm_call`, allowlistado) injeta um aviso
    **uma vez por faixa** — 60k, 120k, 200k tokens de contexto — com a dica de `/new` ou `/compress`.
    Se ele aparecer no turno, **repassar ao usuário na resposta**; não é ordem de parada.
  - `compression.threshold_tokens: 200000` — teto absoluto; acima disso o Hermes compacta (tail
    ~40k) em vez de arrastar contexto. Efeito só em sessão nova.
  - **agy para volume:** leitura de lote, transcrição longa, comparação de documentos e comitê vão
    para `bin/agy/agy_host.py` (quota Google, custo zero no modelo principal) em vez de entrar
    no contexto principal. Ver skill `antigravity-cli-agy`.
  - `reasoning_effort` **não** é alavanca de custo na DeepSeek entre `low` e `high` (medido: 0,7% de
    diferença na Flash). Só `none` economiza de fato; `max` na Pro estoura o teto de saída e devolve
    resposta vazia. Detalhe em `references/token-cost-measurement.md`.
- **Eu orquestro, subagentes executam.** Preferência explícita: pedido com várias frentes vira
  `delegate_task` com subagentes em paralelo, enquanto o agente principal coordena e responde curto.
  Regra de corte: trabalho que passa de ~3 passos interativos (wizard de TUI, login em site, varredura
  de N arquivos, coleta em várias fontes) vai para subagente com instruções fechadas — o principal
  não fica preso na tarefa, porque cada passo interativo custa um turno inteiro e o usuário percebe
  como lentidão. Antes de despachar, checar `delegate_task(action='list')`: o filho já pode ter
  terminado, e steer em id morto devolve erro — aí a execução volta para o principal, não para uma
  réplica do mesmo loop. TUI só quando não existe caminho não-interativo (flag, arquivo de config,
  `-p`/`--output-format`); se o wizard aparecer, sair e configurar por arquivo.
  Ajuste: `hermes config set delegation.reasoning_effort low` (padrão do filho) e o principal em
  `agent.reasoning_effort` **`low`** (economia é o padrão dele); `medium` só nos assuntos de
  comitê/licitação — parecer, impugnação, minuta que sai da instituição. Auxiliares
  (`auxiliary.<slot>.reasoning_effort`, slots `vision`, `title_generation`, `curator`,
  `memory_query_rewrite`, `triage_specifier`, `group_router`…) em `low`.
  `hermes config set agent.reasoning_effort low` responde "not a recognized config key" e ainda assim
  grava — o aviso é lacuna da lista de chaves do CLI, não chave inerte: o runtime lê
  `agent_cfg.get("reasoning_effort")` em `hermes_constants.py` e cai em `medium` só quando o valor
  falta ou não parseia. Para decidir se uma chave desconhecida é lida de fato, procurar o nome dela
  no `workspace/` da instalação antes de chamá-la de inerte.
  `config set` **só vale na próxima sessão**; dentro da sessão o caminho é `/reasoning <nível>`, que
  troca na hora (descarta o agente em cache) e tem `/reasoning reset` para voltar ao global.
  Não existe nível adaptativo nativo: o plugin que faz isso manda o texto da conversa para um
  scorer externo, o que conflita com o trabalho dele em dados sigilosos.

## Arquivar sessões antigas (housekeeping)

Ele pede "arquive as outras sessões" quando quer a lista limpa. Arquivar é **soft**: sai das
listagens e das buscas normais, mas nada é apagado e volta ao desarquivar.

```bash
hermes sessions list                              # o que está visível
hermes sessions archive --before "2999-01-01" --dry-run   # prévia do que será arquivado
hermes sessions archive --before "2999-01-01" --yes
```

- O comando **recusa** rodar sem pelo menos um filtro ("Refusing to archive every ended session").
  `--before` com data futura é o filtro neutro que pega tudo.
- **Sessão aberta não entra por padrão** ("N matching sessions still open — skipped"). Isso protege a
  sessão atual, mas deixa para trás sessões antigas que nunca receberam `ended_at`. Para fechar o
  serviço, achar o id da sessão atual (é a mais recente aberta em `sessions` com `ended_at is null`,
  ou a que contém as últimas mensagens) e marcar as outras por SQL:

```python
c.execute("update sessions set archived=1 where ended_at is null and id<>?", (cur_sess,))
```

- `--include-open` arquiva as abertas **incluindo a atual** — não usar quando o pedido é "todas menos
  esta".
- Confirmar no fim com `hermes sessions list`: deve sobrar só a sessão em curso.

### Arquivar por ociosidade ("sessões ociosas há N dias")

Não confie só em `hermes sessions archive --older-than 4d`: ele decide por `ended_at`, e o próprio
Hermes fecha sessões em lote (várias com o mesmo `ended_at`), o que **mascara a ociosidade real** — o
CLI devolve 1 match onde há 3-5. Classifique no banco e aplique por SQL:

1. Data de corte com `date`: "hoje − N dias, hora atual", não meia-noite.
2. Última atividade = `max(last_activity_at, max(messages.timestamp))` da sessão. **Ignore `ended_at`**
   para julgar ociosidade (é timestamp de varredura) — use-o só se não houver mais nada.
3. Mensagem automática de cron/background ("Background process ... completed", "Cronjob Response:",
   "automated delivery was interrupted") **não é atividade do usuário**: se a última mensagem é isso e
   a interação humana é mais antiga, a sessão está ociosa. Diga na resposta qual critério usou.
4. `pinned=1` é flag de "manter": o CLI já as pula silenciosamente (só avisa "N pinned sessions also
   match"). Nunca desafixar por conta própria — arquive as não fixadas e liste as fixadas pedindo ordem.
5. Sessão com `started_at` de hoje e zero mensagens não é ociosa — é nova; deixe.
6. Nunca incluir a sessão atual: exclua explicitamente o id dela no `where` (`and id<>?`), além do
   `pinned=0 and archived=0`.

```python
update sessions set archived=1, auto_archived=0 where id=? and archived=0 and pinned=0 and id<>?
```

Depois confirme com `hermes sessions list` e conte `select count(*) from sessions where archived=0`.
Entregue a tabela do que foi arquivado (título, última interação, nº de msgs), o que ficou fixado e o
comando de volta (`hermes sessions unarchive <id>`) — arquivar é soft e ele quer saber que é reversível.

## Exibição no desktop (preferência dele)

- **Ele quer ver as próprias mensagens; o raciocínio do modelo não.** `hermes config set display.show_reasoning false`
  (e `reasoning_full: false` fica irrelevante). Vale a partir da próxima sessão — a atual mantém o display em memória.
- Quando ele disser "sumiram as minhas respostas", **verificar antes de explicar**: contar por papel no banco
  (`SELECT role, count(*) FROM messages WHERE session_id=? AND active=1 GROUP BY role`). Se os turnos `user`
  estão lá, o problema é só exibição (bloco de pensamento aberto ocupando o transcript) e a resposta é "está salvo";
  se não estão, é outra coisa. Nunca confirmar perda de dado sem essa contagem.
- Carta de setup que ele deixou sem clicar aparece como "No answer" mesmo quando ele respondeu pelo chat; não
  ler isso como mensagem perdida nem reabrir a carta repetidamente.

## Consultar "a outra aba"

- **Antes de explicar uma sessão que "está rodando sem parar", prove que ela está rodando.** Dois
  sinais, nessa ordem: (i) na aba, o cronômetro ao lado do último tool call **crescendo** entre duas
  leituras de tela = turno ativo; congelado, com o chip da fila em `paused`, = nada executando. (ii) no
  `logs/agent.log`, filtrar as últimas linhas por `\[local-<8 primeiros do session_id>` — a sessão que
  aparece é a única trabalhando; ausência de eventos é a prova de que parou. O controle de parar é o
  botão redondo escuro com quadrado branco no fim do compositor; ao clicar, o chip da fila passa a
  `1 Queued · paused` e oferece `Resume`. Sem esses dois sinais, não afirme nem "travou" nem
  "está processando".
- **"A outra aba", "a outra sessão", "o que está em andamento em outro lugar" é sessão de chat
  paralela do app desktop — não aba de navegador.** Não abrir o browser nem varrer o quadro atrás
  disso: `session_search(query=<termo do assunto>, sort='newest', limit=5)` cobre o `state.db` e
  devolve id, título, janela da conversa e o `link` da sessão. Para o miolo de um resultado,
  `session_search(session_id=..., around_message_id=..., window=...)`.
- Devolver só **o estado**: o que foi decidido, o que ficou pendente, com números e caminhos.
  Recontar o transcript dele não serve — ele já sabe o que escreveu.
- Antes de dizer "não achei", repetir com outro vocabulário (nome do sistema, do cartão, do
  processo): assunto antigo raramente é indexado com a palavra que ele usou hoje.

## Spawning Additional Hermes Instances

Run additional Hermes processes as fully independent subprocesses — separate sessions, tools, and environments.

### Sintoma: "botão de stop aparece para sempre" numa sessão antiga

A UI mostra parar/`1 Queued` mesmo sem nada rodando porque existe uma **admissão órfã** em
`state.db` → `session_admissions` com `status='started'` e `owner_epoch` de uma instância de gateway
que já morreu. Nenhum lease em `session_turn_leases` (essa tabela só tem o turno da sessão atual) e
nenhum processo python daquela conversa: é estado morto, não execução.

Diagnóstico, sem tocar em nada:

```sql
-- epoch vivo
select epoch from runtime_epoch;
-- admissões presas de epochs antigos
select admission_id, target_session_id, status, owner_epoch, generation, payload_json
  from session_admissions where status='started' and owner_epoch <> (select epoch from runtime_epoch);
```

`payload_json` traz o texto exato da mensagem que ficou pendurada — serve de prova para o usuário.

Correção (uma linha, reversível em auditoria):

```sql
update session_admissions set status='terminal', outcome='cancelled'
 where admission_id='<id>' and status='started';
```

Depois reabrir a sessão no app; a fila e o botão de stop somem. Cuidar: o botão de parar da UI **é
pequeno e não responde a clique sintético** (`computer_use` background nem foreground); o que
funciona na UI é o botão grande do compositor. E não reiniciar o gateway para "limpar": derruba o
turno em andamento de todas as sessões.

## When to Use This vs delegate_task

| | `delegate_task` | Spawning `hermes` process |
|-|-----------------|--------------------------|
| Isolation | Separate conversation, shared process | Fully independent process |
| Duration | Minutes (bounded by parent loop) | Hours/days |
| Tool access | Subset of parent's tools | Full tool access |
| Interactive | No | Yes (PTY mode) |
| Use case | Quick parallel subtasks | Long autonomous missions |

### One-Shot Mode

```
terminal(command="hermes chat -q 'Research GRPO papers and write summary to ~/research/grpo.md'", timeout=300)

# Background for long tasks:
terminal(command="hermes chat -q 'Set up CI/CD for ~/myapp'", background=true)
```

### Interactive PTY Mode (via tmux)

Hermes uses prompt_toolkit, which requires a real terminal. Use tmux for interactive spawning. `tmux send-keys -t agent1 'text' Enter` in one call submits: Hermes treats a lone Enter that ends a fast burst of input as a submit once input has stayed quiet for a quarter second, while the Enters inside a multi-line paste stay newlines. The recipes below send `Enter` as its own call after a short pause, which submits at once and does not depend on that timing. Both recipes wait for the `❯` input prompt (the default skin's symbol; use your skin's prompt symbol if you changed it) instead of a fixed sleep: a first start can take far longer than a few seconds, and input sent before the prompt is lost.

```
# Start
terminal(command="tmux new-session -d -s agent1 -x 120 -y 40 'hermes'", timeout=10)

# Wait for the input prompt (❯), then send a message
terminal(command="for i in $(seq 90); do tmux capture-pane -t agent1 -p | grep -q '❯' && break; sleep 1; done; tmux capture-pane -t agent1 -p | grep -q '❯' && tmux send-keys -t agent1 'Build a FastAPI auth service' && sleep 0.5 && tmux send-keys -t agent1 Enter", timeout=100)

# Read output
terminal(command="sleep 20 && tmux capture-pane -t agent1 -p", timeout=5)

# Send follow-up
terminal(command="tmux send-keys -t agent1 'Add rate limiting middleware' && sleep 0.5 && tmux send-keys -t agent1 Enter", timeout=5)

# Exit
terminal(command="tmux send-keys -t agent1 '/exit' && sleep 0.5 && tmux send-keys -t agent1 Enter && sleep 2 && tmux kill-session -t agent1", timeout=10)
```

**No tmux** (`command -v tmux` prints nothing, e.g. an older Hermes Docker image): run Hermes as a PTY background process and drive it with `process_manage`. Stdin only exists with `pty=true`. `submit` sends the text plus the Enter key a keyboard sends, and Hermes submits it the same way as a one-call tmux `send-keys`. The recipe below instead `write`s the text, pauses, and `write`s the Enter (`"\r"`) on its own, which does not depend on burst timing. Wait for the input prompt before the first write: during startup Hermes queries the terminal's colours and then flushes its input, so text written before the prompt appears is silently dropped.

```
terminal(command="hermes", background=true, pty=true)   # returns session_id
process_manage(action="log", session_id="<id>", limit=20)   # repeat, with terminal(command="sleep 1") between, until the ❯ prompt line shows
process_manage(action="write", session_id="<id>", data="Build a FastAPI auth service")
terminal(command="sleep 0.5")
process_manage(action="write", session_id="<id>", data="\r")
process_manage(action="log", session_id="<id>", limit=40)   # read the screen
process_manage(action="write", session_id="<id>", data="/exit")
terminal(command="sleep 0.5")
process_manage(action="write", session_id="<id>", data="\r")
```

### Multi-Agent Coordination

```
# Agent A: backend
terminal(command="tmux new-session -d -s backend -x 120 -y 40 'hermes -w'", timeout=10)
terminal(command="for i in $(seq 90); do tmux capture-pane -t backend -p | grep -q '❯' && break; sleep 1; done; tmux capture-pane -t backend -p | grep -q '❯' && tmux send-keys -t backend 'Build REST API for user management' && sleep 0.5 && tmux send-keys -t backend Enter", timeout=100)

# Agent B: frontend
terminal(command="tmux new-session -d -s frontend -x 120 -y 40 'hermes -w'", timeout=10)
terminal(command="for i in $(seq 90); do tmux capture-pane -t frontend -p | grep -q '❯' && break; sleep 1; done; tmux capture-pane -t frontend -p | grep -q '❯' && tmux send-keys -t frontend 'Build React dashboard for user management' && sleep 0.5 && tmux send-keys -t frontend Enter", timeout=100)

# Check progress, relay context between them
terminal(command="tmux capture-pane -t backend -p | tail -30", timeout=5)
terminal(command="tmux send-keys -t frontend 'Here is the API schema from the backend agent: ...' && sleep 0.5 && tmux send-keys -t frontend Enter", timeout=5)
```

### Session Resume

```
# Resume most recent session
terminal(command="tmux new-session -d -s resumed 'hermes --continue'", timeout=10)

# Resume specific session
terminal(command="tmux new-session -d -s resumed 'hermes --resume 20260225_143052_a1b2c3'", timeout=10)
```

### Tips

- **Prefer `delegate_task` for quick subtasks** — less overhead than spawning a full process
- **Use `-w` (worktree mode)** when spawning agents that edit code — prevents git conflicts
- **Set timeouts** for one-shot mode — complex tasks can take 5-10 minutes
- **Use `hermes chat -q` for fire-and-forget** — no PTY needed
- **Prefer tmux for interactive sessions when it is installed** — `capture-pane` reads the rendered screen; the PTY-background fallback only has the raw output log
- **For scheduled tasks**, use the `cronjob` tool instead of spawning — handles delivery and retry
- **"delegate_task is capped at N" reports** — see `references/delegate-task-concurrency-diagnosis.md`. Three real cap paths in Hermes; if none fired, the model is self-limiting and rationalising it as "the runtime caps."
- **"Can $external_app use my Nous Portal subscription / OAuth?"** — see `references/portal-auth-for-third-party-apps.md`. Walk the user through three layers (plugin-vs-app, what Portal actually exposes, local-broker-proxy option).

## Surfaces (quick orientation)

- **Desktop app** (`hermes desktop` / `hermes gui`) — native Electron app for macOS/Linux/Windows: streaming chat, session list, Cmd+K palette, drag-and-drop files, native notifications, per-profile remote-gateway login. Extend it with UI plugins — `references/desktop-plugins.md`.
- **Web dashboard** (`hermes dashboard`) — full admin panel: messaging channels, MCP catalog, webhooks, memory, profile builder, plus an embedded `hermes --tui` chat. Secured behind an OAuth/token gate.
- **Ink TUI** (`hermes --tui` or `display.interface: tui`) — terminal UI with docked widget apps — `references/tui-widgets.md`. Mensagem enviada enquanto o agente está em tool call não se perde: vira `queued (N)` / `[unconfirmed · Alt+K retry]`, e **Alt+K reenvia**. Essa linha é da própria TUI — não é fila de trabalho, nem kanban, nem algo em `config.yaml`. Quando o usuário perguntar "por que Alt+K não retoma a fila?", ler a tela primeiro; responder procurando atalho em config/desktop é diagnóstico errado.
- **OpenAI-compatible proxy** (`hermes proxy`) — a local OpenAI API backed by whichever OAuth provider you're signed into. Point Codex CLI, Aider, Cline, or any script at it — no API key.

## Hard Invariants (never violate, regardless of what you loaded)

- **Never break prompt caching** — don't change past context, toolsets, or the system prompt mid-conversation. The only exception is context compression.
- **Message role alternation** — never two assistant or two user messages in a row; only `tool` results can repeat.
- **Secrets in `.env`, settings in `config.yaml`** — never tell a user to put a non-credential setting in `.env`.
- **Profile-safe paths** — `get_hermes_home()` in code, `$HERMES_HOME` when resolving paths in a session.
- **Never hand-edit `config.yaml` for the user** — use `hermes config set KEY VAL`; a stray indent can corrupt the file and break the live gateway.
