---
name: live-status-board
description: "Quadro de status local ao vivo para trabalho em andamento."
version: 1.0.0
author: Hermes Agent
license: MIT
platforms: [windows, linux, macos]
metadata:
  hermes:
    tags: [Kanban, Status, Dashboard, HTML, LocalServer, Acompanhamento]
    related_skills: [hermes-agent, claude-design]
---

> **REMOVIDO em 19/11/2026, a pedido dele.** O quadro local (`bin/quadro/`, porta 8765, `kanban.db`,
> inicialização por `quadro-pod.bat`) não existe mais nesta máquina: pasta apagada, banco apagado,
> autostart retirado. Backup completo em
> `%LOCALAPPDATA%\hermes\backup\quadro_removido_20261119\quadro_e_kanban.zip` (22,7 MB) — restaurar dali
> se um dia voltar, e nesse caso **perguntar antes**: não recriar por conta própria.
> Esta skill fica como referência histórica; nada abaixo está instalado hoje.
>
> **Estado anterior (13/11/2026), pedido dele:** o modo servidor voltou, mas em `bin/quadro/` e com
> UI estilo Trello (arrasto entre colunas, modal, chat por cartão, miniaturas). O `kanban_data.json`,
> o `--serve` antigo e o quadro em widget `::preview` do chat são passado: não reativar nenhum dos dois.
> Ver a seção "App web estilo Trello" abaixo — é o que existe de verdade.
>
> Histórico que continua valendo como regra: nada de inflar JSON com a conversa duplicada; a
> conversa mora na thread do cartão, não em arquivo paralelo.

# Quadro de Status ao Vivo

Kanban de trabalho em andamento servido em `localhost`, com cartões clicáveis que mostram a
análise do agente, barra de progresso por tarefa e caixas onde o usuário responde às dúvidas
sem rolar chat.

## When to Use

- O usuário pede "kanban", "quadro de tarefas" ou "painel de andamento" para acompanhar trabalho longo.
- Ele quer acompanhar e **responder** dúvidas organizadamente, em vez de rolar o chat.
- O agente já mantém lista de tarefas e o usuário quer ver progresso por item.

Não use para relatório único nem para página que não recebe resposta (aí basta HTML estático).

## Preferências do usuário (valem em toda instância)

- Cartão **clicável**: ao abrir, mostra "Resposta" (o que o agente concluiu, com números) e
  "Dúvidas / preciso de você".
- **Barra de progresso com percentual embaixo de cada cartão**, mais uma barra de conclusão geral
  no topo (média dos `progress`).
- **Caixa de texto + botão Enviar dentro de cada dúvida**, com histórico da resposta logo abaixo:
  ele se perde nas rolagens do chat e prefere responder ali.
- **A conversa de cada cartão é uma thread cronológica**: pergunta do agente → resposta do usuário
  → próxima pergunta/nota, cada fala com autor e horário. Nunca agrupar todas as respostas no fim do
  bloco: respostas de assuntos diferentes empilhadas parecem fora de contexto.
- **Cada pergunta aberta tem a sua própria caixa de resposta**, dentro da fala da pergunta (com a
  etiqueta "aguardando sua resposta"), e a resposta é gravada amarrada àquela pergunta. Uma caixa
  livre no fim do cartão serve só para observação solta.
- **Atualiza sozinho**, sem F5.
- Título do quadro: **"Lista de tarefas do Hermes"** (é o nome que ele quer ver no topo e na aba).
- Rótulos e textos em português (norma culta), tom direto, sem adjetivos.

## App web estilo Trello (o que existe hoje)

`$HERMES_HOME/bin/quadro/` — **em `bin/` de propósito**: essa pasta entra no backup
(`hermes-backup-gdrive`), então o quadro viaja para casa/trabalho junto com o agente. Ele quer
"o kanban em qualquer máquina onde eu sincronizo o agente": a resposta é essa pasta + um comando.

| arquivo | papel |
|---|---|
| `board.py` | servidor stdlib, `127.0.0.1:8765` (`--host 0.0.0.0` expõe na LAN) |
| `trello.html` | UI: 3 abas (Quadro, Agentes, Dependências), arrasto, modal, chat, miniaturas, filtros |
| `quadro.json` | estado (tarefas + `thread` + `anexos` + `deps` + `executor` + `ordem`) |
| `respostas_pendentes.jsonl` | fila de respostas do usuário |
| `anexos/` | imagens coladas/anexadas |
| `quadro.py` | CLI: `add · reply · ls · show · move · despachar · iniciar · finalizar · autonomia · read · open · serve` |
| `watch.py` | watchdog: imprime e esvazia a fila (silêncio quando vazia) |
| `supervisor.py` | roda dentro do container: sobe o `board.py` e consome a fila por conta própria |
| `autonomo.py` | daemon **na máquina**: reivindica cartão da fila e executa com worker headless (host ou container, por executor) |
| `setup_worker_container.sh`, `Containerfile.worker` | prepara o volume do worker em container e documenta por que o build a partir do fonte não existe |
| `Containerfile`, `quadro.service` | imagem `quadro:1` e unit do systemd na distro WSL |
| `trocar_para_pod.sh` | migra nativo ↔ pod com espera de 40 s e rollback automático |

Rotas: `/api/estado`, `/api/hash`, `/api/saude`, `/api/mover`, `/api/acao`, `/api/card`,
`/api/editar`, `/api/progresso`, `/api/urgente`, `/api/responder`, `/api/pendentes`,
`/api/pendentes/consumir`, `GET /anexos/<arquivo>`.

Detalhe operacional (colunas, contrato dos campos, heurística de despacho, capacidades dos agentes,
migração de carimbo de horário, preferências de UX já aprovadas): `references/app-quadro.md`.

Regras de operação (o que erra fácil):

- **Nunca testar contra a `respostas_pendentes.jsonl` viva.** Rodar `watch.py` "para ver se imprime"
  consome e apaga mensagem real do usuário — aconteceu: ele tinha escrito "pode me passar o link do
  download?" no cartão e o teste engoliu. Para testar, copiar a fila para um arquivo temporário ou
  usar `read --manter`.
- **Um consumidor da fila só.** Dois leitores de `respostas_pendentes.jsonl` comem a mensagem um do
  outro. Escolha **um**: (a) pod no ar → o `supervisor.py` do container já consome a cada 20 s;
  (b) servidor nativo → cron `no_agent` `quadro-watch` com `script: quadro_watch.py` (launcher em
  `$HERMES_HOME/scripts/`, porque cron recusa caminho absoluto; stdout vazio não entrega nada, custo
  zero em repouso). Ao trocar de modo, **remova/recrie o job** — e lembre que jobs de cron não viajam
  no backup, então em outra máquina eles precisam ser recriados.

- **Resposta do usuário no cartão não desperta o agente.** Ela fecha a pergunta e entra na fila.
  Ler com `python bin/quadro/quadro.py read` (esvazia) ou `--manter`; dizer isso ao usuário em vez
  de deixar ele achando que o chat do cartão acorda o agente. **Interrupção de verdade exige canal de
  entrada:** sem plataforma de mensagem configurada (`hermes send --list` vazio) nada acorda a sessão;
  com Telegram/Slack configurado, o `autonomo.py`/supervisor já pode fazer `hermes send`
  (`HERMES_SEND_TARGET`) e a mensagem chega como entrada. Não prometa interrupção sem isso.
- **Script de cron `no_agent` não herda o ambiente do usuário:** `LOCALAPPDATA`/`HERMES_HOME` não
  chegam ao processo do cron. Derive o caminho de `__file__` (o launcher mora em
  `$HERMES_HOME/scripts/`, ao lado de `bin/`), senão ele sai com stdout vazio, o job aparece `ok` e a
  fila fica intocada — falha invisível.
- **Acento do git-bash chega em latin-1.** O servidor tenta `utf-8` e cai para `latin-1`; teste da
  CLI com acento pelo `terminal` é obrigatório, foi o único bug real do `POST /api/responder`.
- **`--img clip`** pega o print da área de transferência (`powershell -STA` +
  `System.Windows.Forms.Clipboard`); sem imagem sai com mensagem e **não** cria cartão vazio.
- **Provar antes de dizer que está no ar**: `curl -o /dev/null -w %{http_code}` = 200, arrasto
  mudando o `status` no JSON, e o chat gravando em `thread` **e** na fila.
- **Duas máquinas = last-write-wins no `quadro.json`.** Não editar nas duas ao mesmo tempo; depois
  de restaurar backup, abrir o quadro na máquina ativa.
- Matar o servidor no Windows: `netstat -ano | grep :8765` mostra o PID do **filho** python, não o
  do shell em background — `taskkill /PID <pid> /F` com `MSYS_NO_PATHCONV=1`.
- **Duas instâncias `python board.py` na lista de processos é normal**, não é lixo: o launcher em
  background cria pai e filho, e só um detém o socket. Não "limpar duplicata" — matar uma derruba as
  duas e o quadro sai do ar (aconteceu: `curl` passou a devolver `000`). A CLI continua funcionando
  porque cai no fallback de ler/escrever o `quadro.json` direto, o que mascara a queda; confira o
  HTTP 200 antes de dizer que está no ar.

## Quem move o quê (regra dura, decidida por ele)

| quem | pode mover para |
|---|---|
| usuário | A fazer · Fila de execução · Cancelado |
| orquestrador (agente) | Em andamento e Concluído |

- **`POST /api/mover` para `em_andamento` ou `concluido` exige `papel: "agente"`; sem isso devolve 403.**
  A UI não manda esse campo, então o arrasto do usuário é recusado no cliente (toast explicando) e no
  servidor. Motivo dele: "assim garantimos o trabalho do orquestrador" — nada entra em execução nem é
  dado por concluído sem alguém ter triado e delegado. No modal, o seletor de status do usuário não
  oferece Em andamento.
- **Cartão criado pelo usuário nasce SEMPRE em `a_fazer`**, qualquer que seja o status pedido —
  `/api/card` força isso quando não vem `papel: "agente"`. Daí ele move para a fila ou o orquestrador
  puxa. O formulário novo não tem seletor de coluna; tem seletor de `depende de`.
- **O executor é escolha do orquestrador, não do criador.** O modal mostra quem executa (ou "o
  orquestrador define ao despachar") e não oferece troca. Ele foi explícito: "quem escolhe o executor
  é o orquestrador; ele é a inteligência".
- **Resposta do usuário no cartão devolve o cartão para a FILA DE EXECUÇÃO, no topo** (`ordem` 0),
  limpando `depende_de`/`acao_necessaria` e `triagem`. Ele corrigiu isso explicitamente: responder já
  é pedido de execução, então o cartão não deve parar no "A fazer" esperando triagem. O que o
  orquestrador controla continua sendo a atribuição de executor e a passagem para Em andamento.
- **`quadro.py despachar -n N`** é o ato de orquestração: pega os N primeiros de `a_fazer` por
  `ordem`, pula bloqueado por dependência e o que tem `depende_de: usuario`, atribui `executor` por
  palavra-chave e move para `fila` no fim da coluna. Ele espera ver isso acontecer, não o quadro
  encher sozinho: rodar quando ele pedir para andar.
- **Só fica em Em andamento o que está realmente rodando agora.** Cartão parado esperando recurso
  volta para `a_fazer`/`fila`; ele cobra coerência ("você deve manter em andamento apenas aquilo que
  realmente está em execução").
- **Conclusão não é definitiva: cartão concluído pode ser reaberto.** `POST /api/acao` com
  `reabrir` devolve para a **fila**, zera `tentativas`, limpa o lease e escreve a nota na thread; o
  modal mostra o botão `Reabrir` quando o cartão está concluído. Sem zerar `tentativas`, o daemon
  recusa reexecutar um cartão que já bateu no limite.

## Dependências: invariante nos dois sentidos

`arrumar_fila()` roda em **toda escrita e em todo `GET /api/estado`**, então nenhum caminho (arrasto,
API, worker) consegue furar a regra:

- cartão na `fila` com dependência aberta (dep fora de `concluido|cancelado`) **sai da fila** para
  `a_fazer`, ganha `retorna_a_fila: true` e uma nota dizendo por qual cartão está bloqueado;
- quando a dependência é sanada, **volta sozinho** para a `fila` e a nota registra isso.

O marcador `retorna_a_fila` é o detalhe que evita efeito colateral: só volta automaticamente o cartão
que foi tirado por bloqueio — o que o usuário parqueou de propósito em "A fazer" fica onde está.
Bloqueio também não conta como "pronto" no despacho nem no contador do header.

## O orquestrador é gerente, não executor

Regra dele, e vale para o desenho inteiro: **o orquestrador só gerencia** — triagem, dependências,
capacidade, delegação e consolidação. Todo trabalho de cartão é de subagente.

- `capacidades` traz `orquestrador: 0`; `POST /api/claim` com agente `orquestrador` devolve **400**
  ("o orquestrador é gerente e não executa").
- Fallback do despacho é `sub-geral` (cap 3), nunca o gerente. Substitua qualquer `executor:
  "orquestrador"` que já exista por um subagente ao mexer no JSON.
- Motivo declarado: não comprometer o gerente com tarefa fora do escopo dele. Ao propor arquitetura,
  trate isso como requisito, não como estilo.

## Horário: sempre o fuso local

O container roda em **UTC**; `datetime.now()` dentro dele carimba 3 h à frente do horário dele.
`board.py` e `supervisor.py` convertem com `ZoneInfo("America/Sao_Paulo")` (env `QUADRO_TZ`) e caem
para offset fixo −3 quando a imagem não tem `tzdata`. Ao corrigir carimbos já gravados, **não
subtraia 3 h de tudo**: carimbo escrito pelo servidor nativo já estava local. Só o que está claramente
à frente do horário atual é UTC.

## Autonomia: quem executa sem você

Cartão só anda sozinho com o daemon `autonomo.py` no ar. Ele reivindica da fila, roda um worker
headless (`hermes -z "<brief do cartão>"`) e devolve o resultado com `release`. **O worker roda por
executor** (`worker_por_executor`): container para trabalho local (portátil), host para o que exige
sessão autenticada — SEI e COM do Outlook não funcionam dentro do container, mesmo com o cofre
copiado para o volume (o que falta é a sessão de navegador/COM, não o segredo). Imagem, volume,
cofre e armadilhas: `references/app-quadro.md`, seção "Worker em container".

- Freios no `autonomia.json`, nenhum é opcional: `ativo` (nasce `false`), `paralelo`,
  `max_por_dia`, `timeout_seg` (= lease do cartão), `max_tentativas`, `executores_permitidos`.
- `executores_permitidos` nasce só com `sub-geral` e `sub-doc`. SEI e Outlook exigem sessão
  autenticada e worker headless não tem: não os inclua sem resolver isso antes.
- Desligar é `quadro.py autonomia off`, que cria `autonomia.off` (kill switch relido a cada ciclo);
  `on` apaga o arquivo. Instância única garantida por trava na porta 8771.
- **Só anuncie autonomia depois de um ciclo real**: cartão com o resultado escrito na thread e
  `tentativas` incrementado. `--simular` é previsão, não execução — nunca apresente como prova.

Detalhe (config completa, contrato do prompt do worker, ordem de subida no login, o que ficou de fora
e por quê): `references/app-quadro.md`, seção "Autonomia".

## Ações e sinais dentro do cartão

- `POST /api/acao` com `priorizar` **põe o cartão no topo da coluna** (insere em `ordem` 0 e renumera);
  `cancelar` muda o status e fecha as perguntas daquele cartão. Botão precisa de
  `ev.stopPropagation()`, ou o clique abre o cartão.
- **O que depende do usuário tem de estar sinalizado no cartão**, não só no chat: `depende_de: 'usuario'`
  + `acao_necessaria: '<frase imperativa>'`. O render mostra faixa âmbar `AÇÃO SUA` e manda o cartão
  para "Aguardando você".
- **A faixa `AÇÃO SUA` só vale enquanto a última fala da thread for do agente** (`acaoSua()`, mesma
  regra no servidor: resposta do usuário limpa `depende_de`/`acao_necessaria`). Ele reclamou de faixa
  presa em cartão já respondido — se a ação continua pendente, **refaça a pergunta com a pendência
  real** em vez de deixar o texto velho.
- **`POST /api/responder` é lido como fala do USUÁRIO mesmo quando quem chama é o agente**: devolve o
  cartão para a `fila` no topo e limpa `depende_de`/`acao_necessaria`. Para anotar e ao mesmo tempo
  parar o cartão no usuário, chame `/api/responder` **primeiro** e `/api/editar`
  (`papel: "agente"`) **depois** — na ordem inversa o parqueamento é desfeito em silêncio.
- **`progresso` é derivado do `status`, não um número livre.** `normalizar_progresso()` roda em toda
  escrita e em todo `GET /api/estado`: `concluido` = 100, `em_andamento` = valor gravado limitado a
  95, `cancelado` mantém, e **qualquer outro status (`a_fazer`, `fila`, `aguardando_voce`) volta a 0**.
  Gravar percentual em cartão parado devolve `{"ok": true}` e a leitura continua 0 — é a regra dele
  ("fora de execução = 0"), não falha da API. Percentual só se sustenta em `em_andamento`; para
  cartão parado o sinal honesto é o texto na thread. Confirmar sempre relendo `/api/estado`.
- **`POST /api/progresso` `{id, texto, progresso}`** grava uma fala `agente` com prefixo `· ` e ajusta
  o percentual **sem tocar em `depende_de`/`acao_necessaria`** — é o caminho para registrar avanço em
  cartão que precisa continuar em "Aguardando você". `/api/responder` não serve: entra como fala do
  usuário e devolve o cartão para a fila no topo.
- **`/api/editar` ignora campo fora da whitelist sem avisar.** Devolve `{"ok": true}` e o campo fica
  como estava; conferir o efeito exige reler `/api/estado`, nunca confiar no retorno da edição.

## Auto-atualização

- A página consulta `/api/hash` a cada ~4 s e recarrega quando muda; não há passo de re-renderizar HTML.
- Rascunho do campo de resposta e anexos pendentes moram em `sessionStorage`; sem isso o auto-reload
  apaga o que ele acabou de colar.
- Nada de `<meta http-equiv="refresh">`: recarrega por tempo e apaga digitação.

## Ligar, mostrar no chat e desligar

**Mostrar o quadro na TUI** (ele pede "mostre o kanban aqui"): a interface de terminal não renderiza
o HTML, então não basta mandar o link — suba o servidor, prove `200` e **desenhe o quadro em texto**
no chat, agrupado por coluna na ordem `a_fazer → fila → em_andamento → aguardando_voce → concluido →
cancelado`, com executor e `acao_necessaria` dos cartões em "Aguardando você"; a URL vai no fim.
Oculte os cartões cujo título começa com `TESTE` — eles se acumulam em `cancelado` e fazem o relatório
parecer maior do que o trabalho real (diga em uma linha que existem e ofereça apagar).

`GET /api/estado` devolve `{"estado": {"titulo", "atualizado", "tarefas": [...]}, "hash"}`: **os
cartões moram em `estado.tarefas`**, não na raiz. Ler `d["tarefas"]` num script devolve vazio e a
conclusão errada de que o quadro está sem cartões.

**Desligar a aplicação** (`"desligue o kanban"`):

1. `netstat -ano | grep ":8765" | grep LISTENING` → PID que detém o socket;
   `MSYS_NO_PATHCONV=1 taskkill /PID <pid> /F`.
2. Prove: `curl -s -o /dev/null -w "%{http_code}"` = `000`, a porta não aparece mais em LISTENING, e
   nenhum `python board.py` sobrou (`wmic process where "commandline like '%board.py%'" get processid`).
3. Confirme `autonomia.off` na pasta antes de dizer que nada mais roda: com o servidor morto o daemon
   `autonomo.py` poderia continuar consumindo a fila.
4. O estado não se perde — fica no `quadro.json`; para voltar basta o comando de subir.

## Verificação

- [ ] `GET /` = 200 e o número de cartões esperado em cada coluna.
- [ ] `GET /api/saude` com `hora` em `-03:00` e `ultimo_ciclo` recente (bolinha verde no header).
- [ ] Arrastar muda `status`/`ordem` no `quadro.json`; arrastar para Em andamento é recusado (toast).
- [ ] `POST /api/responder` grava na `thread` **e** em `respostas_pendentes.jsonl`.
- [ ] A conversa aparece em ordem de horário; a pergunta respondida sai de "aguardando".
- [ ] `POST /api/claim` com `agente: orquestrador` devolve 400; sem capacidade livre, 429.
- [ ] Colar print anexa **uma** figura (dedupe), e recarregar a página devolve a miniatura.

## Status, thread e pergunta aberta

Colunas reais: `a_fazer` → `fila` → `em_andamento` → `aguardando_voce` → `concluido` → `cancelado`.
`a_fazer` é o backlog (é onde o cartão nasce e para onde ele volta ao responder); `fila` é a fila de
execução que o orquestrador controla; `aguardando_voce` é derivada de `depende_de: usuario` e não
de “o agente ainda não começou”. Não invente estado novo: qualquer outra coluna quebra os contadores
do header e a heurística de despacho.

Como decidir se uma pergunta está aberta: percorra a thread em **ordem cronológica**; `pergunta`
com `resolvida:true` não entra; `resposta` com `responde_a:<índice>` fecha **só** aquela pergunta;
`resposta` sem `responde_a` fecha a última pergunta aberta.

## Procedimento

1. **Estado real, não plano.** Cada cartão com `progresso` honesto e resultado com números
   verificados (contagens, caminhos, ids). Cartão criado nasce em `a_fazer`.
2. **Subir**: `bin/quadro/trocar_para_pod.sh` (pod com espera e rollback) ou, no modo nativo,
   `python bin/quadro/board.py --port 8765 --no-browser` em background. Nunca os dois na mesma porta.
3. **Provar**: `curl -o /dev/null -w %{http_code}` = 200, `GET /api/saude` com `-03:00`, e um
   `POST /api/responder` de teste cujo rastro você apaga em seguida. Só então dizer que está no ar.
4. **Consumir a fila de recados** com `quadro.py read` **antes** de fazer qualquer pergunta nova:
   repetir pergunta já respondida é o erro que mais irrita.
5. **Manter**: a cada mudança, gravar o `quadro.json` (o servidor relê a cada request; a página se
   atualiza sozinha em ~4 s). Não há mais passo de re-renderizar HTML.

## Auto-atualização (a parte que erra fácil)

- Sirva `GET /api/hash` com `md5(mtime+size)` do JSON e faça a página consultar a cada ~4 s.
- **Ao recarregar, preserve estado**: ids dos cartões abertos, rascunho do `textarea` e anexos
  pendentes em `sessionStorage`, restaurados no load. Sem isso, F5 — e o auto-reload, que é F5
  programático — apaga o que ele digitou ou colou.
- Se houver texto **ou anexo** não enviado, não recarregue: mostre faixa clicável "há atualizações".
- Não use `<meta http-equiv="refresh">`: recarrega por tempo, apaga digitação e ignora o conteúdo.

## Pitfalls

- **HTML estático não recebe resposta.** Se o usuário precisa responder, é obrigatório o modo
  servidor com `POST`; o arquivo `.html` sozinho é só leitura. E no modo estático não desenhe a caixa
  com botão Enviar: ela parece funcional e falha em silêncio (o `fetch` não tem para onde ir) —
  renderize só a thread, ou marque a caixa como somente leitura.
- **Depois de editar o renderizador, o processo antigo continua servindo o código velho.** Descubra
  o PID com `netstat -ano | grep :8765`, mate e suba de novo — senão você testa a versão nova e o
  usuário vê a antiga.
- No MSYS/git-bash do Windows `taskkill //PID <n>` falha com "argumento inválido": use
  `MSYS_NO_PATHCONV=1 taskkill /PID <n> /F`.
- `write_file` recusa sobrescrever arquivo que só foi lido com paginação. Grave a versão nova com
  outro nome e `mv -f` por cima, ou use `patch` para edições pontuais.
- Não deixe o servidor em primeiro plano: `&` no shell é rejeitado; use `background=true`.
- **Anexo de imagem é obrigatório**: capturas de tela são como ele explica o que quer. Cada cartão
  aceita `Ctrl+V` no `textarea` (evento `paste` → `clipboardData.files`) e um botão "Anexar imagem"
  (`input[type=file] accept=image/*`), com miniatura e botão de remover antes de enviar; o POST leva
  `anexos:[{nome,mime,b64}]` (máx. 4 arquivos, 8 MB cada) e o servidor grava em `anexos/`.
- **Pergunta respondida no chat, não no quadro**: marque a fala `{papel:'pergunta', resolvida:true}`
  e registre a decisão numa fala `{papel:'agente'}`. Sem isso o cartão fica preso em "Aguardando você"
  e o usuário pergunta por que a resposta não valeu.
- **Renderize a thread ordenada por `quando`, não na ordem de inserção no JSON.** Inserir uma
  pergunta depois de uma resposta já gravada é normal (o agente escreve, ele responde antes); sem
  ordenar, a resposta aparece abaixo de uma pergunta posterior e o usuário conclui que respondeu
  ao assunto errado. Formato `dd/mm HH:MM` é ordenável por tupla numérica; fala sem horário vai
  para o começo.
- **Resposta sem vínculo (sem `responde_a`) fecha a pergunta errada** quando há mais de uma aberta:
  o contador cai, o cartão continua em "Aguardando você" e a leitura fica incoerente. Sempre grave
  `responde_a` com o índice da fala da pergunta.
- **Estado não é trabalho.** Marcar cartão em `em_andamento` sem worker executando é mentira de
  estado, e ele cobra: quem entra em execução precisa de `claim` (lease + `tentativas`) e de um
  subagente real trabalhando. Se você só marcou, **devolva para a fila** na mesma hora e diga que era
  registro. Antes de anunciar paralelismo, mostre o resultado voltando ao cartão via `finalizar`.
- Progresso inventado destrói o quadro. Só marque 100% o que foi verificado com saída de ferramenta.
- **Dividir antes de executar.** Antes de começar, quebre a tarefa em três classes e rode as duas primeiras
  em paralelo sempre que possível: (1) **coleta** que precisa de recurso exclusivo (sessão SEI, COM do Outlook) —
  serial, na fila; (2) **transformação e análise** local (parse de PDF, planilha, modelo de dados, script) —
  delegável a subagente; (3) **envio e verificação** (e-mail, conclusão de bloco, curl, releitura) — também
  delegável quando não disputa a sessão. Tarefa inteira na mão do agente vira fila única e o quadro para:
  o usuário cobra "você está andando?" e a resposta é não. Ao despachar, escrever no cartão o que está
  delegado, para o usuário ver o que anda em paralelo e o que espera a sessão. Cartão parado em "em andamento" sem
  movimento é o que ele chama de quadro que não anda: ou o trabalho é feito na mesma sessão em que a
  tarefa vira em andamento, ou ela fica em `pending`. Antes de atualizar o JSON, perguntar quais
  cartões realmente avançaram e rebaixar os que ficaram parados.
- **Faça o quadro denunciar a parada sozinho**: todo cartão leva `atualizado_em`; ao renderizar,
  `in_progress` com mais de 1 dia desde o carimbo ganha etiqueta vermelha `parado há N dias` e entra
  num contador no topo. Regra de disciplina o usuário já cobrou duas vezes; mecanismo não se esquece.
- **Paralelize o que é independente, serialize o que divide sessão.** Ele cobra andamento
  simultâneo: para cartões de frentes distintas (documento, modelo de dados, coleta em site público)
  dispare `delegate_task` com contexto autossuficiente e um diretório de saída por frente, e siga
  trabalhando no cartão que depende de sessão única. Nunca rode dois fluxos em paralelo sobre a mesma
  sessão autenticada (SEI, Outlook/COM): um derruba o outro e cada queda custa relogin.
- **Cartão delegado sem sinal de vida parece quadro parado.** Enquanto um `delegate_task` roda em
  background o cartão não muda sozinho, e o usuário conclui "parece que você não está fazendo nada".
  No cartão do delegado escreva o que já existe em disco e desde quando roda (`tags: ['delegado em
  paralelo', 'há 12 min']`) e atualize a cada checagem; subagente que passe de ~15 min sem entregar
  artefato deve ser interrompido (`delegate_task action=stop`) ou assumido pelo agente, nunca deixado
  rodando em silêncio.
- **O `#modal` é reaproveitado entre aberturas: use `onpaste = …` (propriedade), nunca
  `addEventListener`.** Listener no container acumula a cada abertura e a figura sobe 2×, 3×…
  O sintoma que ele relata é "está subindo duas vezes"; a causa não é o clipboard.
- **Print do Windows chega em `clipboardData.items`, não em `.files`.** Leia
  `items[kind=file].getAsFile()` com fallback para `.files`, e dedupe por assinatura
  (nome + tamanho + prefixo do base64) porque alguns apps disparam `paste` duas vezes.
- **Ao inserir constantes novas no `<script>`, não troque a linha de declarações.**
  `let estado, aberto, hashLocal, filtro` moram numa linha só; substituí-la por `const AGENTES = [...]`
  deixa tudo implícito e a página para em "carregando…" com `filtro is not defined`. Sintoma
  enganoso: as funções existem, o fetch responde, mas `render()` lança.
- **Rodando em pod, o ciclo de vida é da distro WSL, não da app.** `podman ps` mostrando
  "Up X segundos" de novo a cada checagem = container sendo recriado porque a distro foi derrubada;
  ver `podman-pod-local` para o keep-alive e para o rollback.
- **No WSL, inspecione imagens/containers/volume com o root da distro.** O `podman` do bash do Windows
  falha com "Acesso negado" na identidade da máquina, e o `podman` do usuário comum da distro enxerga
  **outro store** (sem `quadro-worker`) com `/var/lib/quadro-worker` em permissão negada. Rodar
  `wsl.exe -d <distro> -u root -- podman images|ps` antes de concluir que a imagem ou o volume do
  worker não existem — senão você reporta "worker inexistente" com o worker instalado.
- Resposta do usuário no quadro é decisão registrada: ao mexer no JSON, nunca apague `respostas`
  semânticas — e mostre no cartão a que pergunta ela se refere.

## Relatar andamento (quando ele pergunta "como estão as demandas")

- Liste **só as abertas**, com percentual e o **próximo passo concreto** de cada uma — não repita o
  histórico das concluídas além de uma linha de resumo com números.
- Agrupe por **quem destrava**: (a) depende só do agente, (b) depende do usuário, (c) bloqueio
  técnico (sessão caindo, pasta não sincronizada, credencial placeholder). Ele usa esse recorte para
  decidir o que fazer em 2 minutos; lista plana de percentuais não permite decidir nada.
- No grupo (b), escreva a **ação exata** que ele tem de executar (menu, tela, o que responder) — e
  replique isso no cartão via `depende_de`/`acao_necessaria`, para o quadro e o chat contarem a
  mesma história.
- Não marque como em andamento o que na prática espera ele: ou o trabalho acontece na mesma sessão
  em que o cartão vira `in_progress`, ou o cartão fica `waiting`/`pending` com a razão escrita.
- **Encerrar ≠ apagar.** Quando ele manda encerrar uma atividade, mova para `cancelled` mantendo
  `resposta`/`detail` com o que foi descoberto (arquivos, caminhos, motivo de não haver resposta
  definitiva) — o assunto volta meses depois e a varredura não deve ser refeita.
- **Conclusão, não enquete.** Ele cobra explicitamente: "pare de me trazer perguntas que você tem a
  resposta". Relatório fecha com o diagnóstico (fato datado, número de documento, o que não existe no
  registro) e com a decisão que só ele pode tomar — assinar, enviar, autorizar. Quando o recorte
  exigir um critério (o que entra no lote, o que fica fora), **escolha e declare o critério** em uma
  linha; terminar com duas ou três perguntas devolve a ele o trabalho que já era seu.

## Verificação (legado, modo servidor antigo)

A lista de checagem válida está acima, na seção "Verificação". Não usar `kanban_data.json` nem
`respostas_usuario.md`: são do modo antigo e não existem mais.
