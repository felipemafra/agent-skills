# Hermes lento / state.db gigante — medir, limpar, e não otimizar o alvo errado

Pedido típico: "você ficou lento e consumindo muitos tokens, sanitize o state.db e as skills para
serem chamadas sob demanda". O pressuposto costuma vir errado em duas frentes — **meça antes de
mexer** e corrija o usuário com números.

## 1. O que realmente custa token por chamada

Três parcelas, medidas nesta instalação (97 skills, prompt de ~43k chars):

| Parcela | Como medir | Ordem de grandeza |
|---|---|---|
| Prompt fixo (schemas de ferramentas + índice de skills + memória + perfil) | `select length(prompt) from system_prompts order by length(prompt) desc limit 3` | ~43k chars ≈ 11k tokens **por turno** |
| Índice de skills (nome + description de cada SKILL.md) | script abaixo | ~7.1k chars ≈ 1,8k tokens (≈4% do prompt) |
| Contexto da conversa | `select session_id,count(*),sum(length(content)) from messages where active=1 group by 1 order by 3 desc limit 5` | cresce com a sessão; é o maior item |

Conclusões que valem como regra:

- **Skills já são sob demanda por construção.** Só o índice entra em toda chamada; o corpo só carrega
  via `skill_view`. Sanitizar skills quase não muda o custo por turno — se as descrições estiverem
  ≤60 chars (padrão já exigido ao criar skill), não há nada a fazer. Diga isso em vez de reescrever
  97 skills para economizar 2% do prompt.
- **Quem domina o prompt fixo são os schemas de ferramentas**, e eles vêm dos plugins habilitados.
  Cortar plugin é alavanca real; enxugar skill não é.
- **Sessão arquivada custa 0 token por turno.** Arquivar só tira da listagem/busca; as mensagens
  continuam no banco e nunca entram na janela de contexto. Apagar histórico de sessão arquivada
  libera disco e destrói busca — não acelera nem barateia turno. Quando ele perguntar se o histórico
  arquivado consome token, a resposta é "não", com esta tabela de qual parcela custa o quê.
- Medir o índice de skills:

```python
import glob,os,re
tot=n=0
for p in glob.glob('skills/**/SKILL.md',recursive=True):
    t=open(p,encoding='utf-8',errors='replace').read()[:1500]
    m=re.search(r'^description:\s*["\']?(.{0,300})',t,re.M)
    d=(m.group(1) if m else '').strip('"\' ')
    tot+=len(os.path.basename(os.path.dirname(p)))+len(d); n+=1
print(n,'skills | indice ~',tot,'chars ~',tot//4,'tokens')
```

## 2. Onde o state.db infla (e não é nas mensagens)

**Primeiro medir espaço morto, depois hipótese de conteúdo.** `pragma page_size / page_count /
freelist_count` responde em um comando se o problema é lixo ou é dado:

```sql
pragma page_size; pragma page_count; pragma freelist_count;
```

Caso real: 569 MB, `freelist_count` = 83.504 páginas de 4 KB = **326 MB livres (57% do arquivo)**, e
o `VACUUM INTO` levou a 241 MB com as 43.881 mensagens intactas — nenhuma linha apagada. Quando o
freelist é a maior parcela, **a resposta é compactar, e podar histórico é ruído**: aqui não existia
uma mensagem com mais de 60 dias. Só proponha poda depois de conferir a distribuição por idade (e
ver a armadilha de timestamp epoch na seção 4).

`state.db` em 569 MB com 43,7k mensagens: **em outra medição, 340 MB eram cache de idempotência do
gateway**, não conversa — o alvo muda de instalação para instalação, então meça os dois. Diagnosticar
por tabela, não por `ls -lh`:

```sql
-- tamanho real por objeto (dbstat; se vier vazio, compile com SQLITE_ENABLE_DBSTAT_VTAB)
select name, sum(pgsize)/1024/1024 as mb from dbstat group by name order by mb desc limit 12;
-- suspeitos: state_meta (BLOB/TEXT de gateway) e messages
select key, length(value) from state_meta order by 2 desc limit 15;
select case when instr(key,'/')>0 then substr(key,1,instr(key,'/')) else substr(key,1,24) end p,
       count(*), sum(length(value)) from state_meta group by p order by 3 desc limit 12;
```

Padrão encontrado: `gateway.admission.result.v1.<admission_id>` — **1.700+ chaves, centenas de MB**,
cada uma com o payload completo de um turno antigo, referenciando `session_admissions` com
`status='terminal'`. Limpeza segura = apagar só o resultado de admissões terminais/desconhecidas
(1.458 chaves liberaram 324 MB de conteúdo), **nunca** as `queued`/`started` (podem ser o turno vivo):

```python
PREF='gateway.admission.result.v1.'
vivas={r[0] for r in c.execute(
    "select admission_id from session_admissions where status in ('queued','started')")}
for (k,) in c.execute("select key from state_meta where key like ?",(PREF+'%',)).fetchall():
    if k[len(PREF):] not in vivas:          # comparar o SUFIXO exato, nunca offset fixo
        c.execute("delete from state_meta where key=?",(k,))
c.commit()
```

**Não use `substr(key, N)` com N calculado à mão** (`substr(key,29)` aqui): erra por um caractere e o
`in (...)` não casa com nada, então a limpeza "passa" deixando centenas de chaves terminais para trás
(272 chaves / 25 MB ficaram na primeira passada). Fatie o prefixo em Python e confira o restante:
`select count(*) from state_meta where key like 'gateway.admission.result.v1.%'` deve terminar em 0 —
nenhuma admissão `queued`/`started` guarda resultado.

Antes de apagar qualquer coisa: backup com a API de backup do SQLite (consistente com WAL e writer vivo):

```python
src=sqlite3.connect('state.db'); dst=sqlite3.connect('backups/state.<stamp>.db')
src.backup(dst)
```

## 3. Compactar com o app aberto: `VACUUM INTO`

`VACUUM` puro exige lock exclusivo e **não roda com o gateway vivo** (o CLI recusa, e `--force`
"deixa todo agente recusando turnos"). O caminho seguro é gerar a cópia já compactada e trocar depois:

```python
c.execute("vacuum into 'backups/state.compactado-<stamp>.db'")   # 3 s aqui; 569 MB -> 265 MB
d=sqlite3.connect(compactado); d.execute("pragma quick_check")     # conferir 'ok' + contagens
```

`VACUUM INTO` só precisa de leitura — o turno em curso continua. A troca do arquivo é passo offline.

## 4. Script de manutenção offline

Arquitetura que funciona (três peças, cada uma com um trabalho só):

- `$HERMES_HOME/bin/hermes_db_tool.py` — motor Python com subcomandos `probe`, `holders`, `stop`,
  `backup`, `snapshot`, `swap`, `stats`, `prune`. Lógica de risco em Python (rename-probe, `backup()`
  do sqlite3, `VACUUM INTO`, `os.replace`), não em bash.
- `$HERMES_HOME/bin/hermes_db_manutencao.sh` — orquestra na ordem e loga em
  `$HERMES_HOME/logs/manutencao-<stamp>.log` (`main 2>&1 | tee "$LOG"`; o exit do script é
  `${PIPESTATUS[0]}`, não o do `tee`). Modos: sem argumento = completo; `--snapshot` = só compacta,
  seguro com o Hermes aberto; `--swap` = troca usando snapshot; `--dry` = backup + snapshot sem tocar
  em processo; `--stats` = relatório.
- `.cmd` na `Desktop` com **menu numerado** (1 compacta agora, 2 efetiva a troca, 3 relatório, 4 tudo)
  — ele não vai digitar argumento, e o menu deixa o passo arriscado explícito.

Ordem: guarda → backup → snapshot → validação → troca → religar → `optimize-storage` → `clean-markers` →
`stats`.

**Nunca matar processo por padrão de linha de comando** — é o bug que fez o script "morrer" logo
depois do usuário responder `s`: o filtro `CommandLine -like '*hermes*' -and Name -match 'python'`
casava o **próprio python do script** (o exe fica em `...\hermes\tools\python-...\python3.exe`), que
dava `Stop-Process` em si mesmo no meio do laço e abortava sem encerrar nada e sem log. Regra: enumere
PIDs por `Win32_Process`, **exclua `os.getpid()`**, e mate por lista explícita de PID; antes disso
sempre o caminho gracioso (`hermes gateway stop` / `-m hermes_cli.main gateway stop`) e um loop de
releitura do rename-probe até liberar. Precedência de `-and`/`-or` sem parênteses no PowerShell
também pega processo errado: parentize sempre.

Invariantes da troca:

- guarda por **rename-probe** (`os.rename(db, db+'.probe')` e volta): é o único teste que prova handle
  aberto. `tasklist | grep -ic hermes` só conta `Hermes.exe`, nunca `hermes|electron` (electron casa
  com VS Code, Slack e qualquer app Electron). **O lock do SQLite não serve de guarda**: `begin
exclusive` em gateway ocioso *passa*;
- backup timestamped pela API (`src.backup(dst)`) antes de tudo;
- **snapshot sempre fresco**: em `--swap`, se `state.compactando.db` tiver mais de ~600 s, refaça com o
  banco já livre. Tudo que o Hermes gravou entre snapshot e troca se perde, e o backup pré-troca é a
  única rede;
- validar antes de trocar: `pragma quick_check` = ok **e** contagens de `sessions`/`messages` iguais;
- troca por `os.replace` (rename atômico, sem copiar 500 MB): atual → `backups/state.pre-swap-<stamp>.db`,
  snapshot → `state.db`, com **restauração no `except`**; remover `-wal`/`-shm` velhos antes, para não
  herdar transações do arquivo anterior;
- com o banco ocupado o `swap` **recusa** (rc=3, nada tocado) — testar isso é a verificação de
  segurança mais barata que existe;
- depois: `hermes sessions optimize-storage --yes` (FTS v23 external-content) e
  `hermes sessions clean-markers`.

**Timestamp em `state.db` é epoch REAL, não texto ISO.** `messages.timestamp` guarda float
(`1796879059.3`); comparar com `datetime('now','-30 days')` **casa tudo** (em SQLite número < texto é
sempre verdadeiro), e a poda "candidata" vira 276 de 280 sessões. Sempre `time.time() - dias*86400`
como parâmetro, e `coalesce(max(m.timestamp), <numérico>)` — `started_at`/id de sessão são de outro
formato. Depois de qualquer poda por idade, imprimir a contagem de mensagens por faixa de idade antes
de aplicar; se der igual em todas as faixas, o critério está errado.

**`backups/` cresce mais que o problema que ela resolve** — 15 arquivos, 4,1 GB, contra um `state.db`
de 569 MB. Antes de rodar de novo, listar e propor apagar os antigos mantendo o de hoje e o
`state.pre-swap-*`; apagar backup é ordem explícita do usuário, não iniciativa.

Rodar com o Hermes fechado. `hermes sessions optimize` também faz merge de FTS + VACUUM, mas é o
mesmo caso: só offline. `hermes sessions prune` apaga sessão (não é housekeeping de rotina — arquivar
resolve).

**Gatilho de um clique no Windows.** Ele não vai abrir terminal para isso: entregue um `.cmd` na
`Desktop` que chama o script pelo bash que vem dentro do próprio Hermes (sobrevive ao app fechado).
O `.cmd` resolve os caminhos e os passa por variável de ambiente; nada de caminho dentro do script:

```bat
@echo off
title Manutencao state.db - Hermes
set "HERMES_HOME_WIN=%LOCALAPPDATA%\hermes"
set "HERMES_BASH_DIR=%LOCALAPPDATA%\hermes\tools\git-2.56.1+1-win32-x64\usr\bin"
set "BASH=%HERMES_BASH_DIR%\bash.exe"
if exist "%BASH%" goto run
set "HERMES_BASH_DIR=%ProgramFiles%\Git\bin"
set "BASH=%ProgramFiles%\Git\bin\bash.exe"
if exist "%BASH%" goto run
echo ERRO: bash nao encontrado.
pause
exit /b 1
:run
set "HERMES_HOME=%HERMES_HOME_WIN%"
set "SCRIPT=%HERMES_HOME_WIN%\bin\hermes_db_manutencao.sh"
"%BASH%" --noprofile --norc "%SCRIPT%" %*
set "RC=%ERRORLEVEL%"
echo === Fim / exit %RC% ===
pause
```

**O script precisa reconstruir o `PATH` na primeira linha de código.** Chamado por `.cmd` com
`--noprofile --norc`, o bash herda `PATH` sem `/usr/bin`: `date: command not found` (exit 127) na
linha do timestamp — e o mesmo vale para `grep`, `ls`, `mv`, `awk`, `tasklist`. Reconstruir antes de
qualquer externo e localizar os binários por caminho, com fallback:

```bash
BD="${HERMES_BASH_DIR:-}"
[ -n "$BD" ] || BD=$(dirname "$(command -v bash)")
export PATH="$BD:/usr/bin:/mingw64/bin:/c/Windows/System32:/c/Windows${PATH:+:$PATH}"
H="${HERMES_HOME:-${HERMES_HOME_WIN:-$LOCALAPPDATA\\hermes}}"; H="${H//\\//}"   # expansão bash, não tr
export HERMES_HOME="$H"
PY=$(ls -d "$H"/tools/python-*/python3.exe | tail -1); [ -n "$PY" ] || PY=$(command -v python3)
HM="$H/hermes-agent/.hermes/bin/hermes";     [ -x "$HM" ] || HM=$(command -v hermes)
```

Armadilhas do `.cmd` (custaram três rodadas):

- **Gravar sem BOM** (`utf-8-sig` faz o cmd ler `﻿@echo` e falhar com "não é reconhecido como comando
  interno") — use `encoding='utf-8'`, `newline='\r\n'`.
- **Parênteses dentro de bloco `if (...)` quebram o parser** (mensagem ". foi inesperado neste
  momento"), inclusive parênteses dentro de `echo`. Usar rótulos `goto run` em vez de blocos, e não
  pôr `( )` em `echo`.
- Testar com o app aberto: o resultado correto é o script **recusar** pelo guarda (e, no `swap`, sair
  com rc=3 sem tocar em nada). Testar `.cmd` pelo MSYS pede `cmd.exe /c "C:\...\arquivo.cmd"`; sem
  `MSYS2_ARG_CONV_EXCL='*'` (ou `MSYS_NO_PATHCONV=1`) o argumento é convertido e `cmd //c` abre shell
  interativo. Para exercitar o menu sem digitar: `printf '3\n\n' | MSYS2_ARG_CONV_EXCL='*' cmd.exe /c
  "arquivo.cmd"` — o segundo `\n` é para o `pause` final.

**Ensaiar os passos de risco numa cópia, não no banco vivo** — e com caminho Windows:
`VACUUM INTO` + `quick_check` + troca sobre uma cópia validam o pipeline (568,7 MB → 240,5 MB, sessões
intactas) sem tocar no original. Dois tropeços: o `python3.exe` é binário nativo e **não abre caminho
`/c/...` do MSYS** (`unable to open database file`) — passar `C:/Users/...`; e nunca apontar
`HERMES_HOME` para a pasta do ensaio ao chamar o CLI `hermes`: ele interpreta como data root novo,
começa a "preparing dependencies / Installing Python dependencies" e fica minutos num bootstrap que
não tem nada a ver com a tarefa.

## 5. Plugins não carregam "sob demanda"

Hermes tem plugin habilitado ou desabilitado; não existe carga preguiçosa por turno. "Colocar plugin
sob demanda" = desabilitar e reabilitar quando o pedido exigir (`hermes plugins enable <nome>` +
reinício). Ao desabilitar, o gateway descarrega na hora, mas **hooks de plataforma já registrados só
saem no restart** — avisar que o ganho de prompt aparece na próxima sessão/abertura do app.

Antes de desabilitar, ler o `plugin.yaml` de cada um:

```bash
head -30 $HERMES_HOME/plugins/<nome>/plugin.yaml   # kind, provides_tools, provides_hooks
hermes plugins list                               # status
```

- `kind: platform` com `provides_tools` cheio (ex.: conector mobile: 16 tools + 6 hooks) → maior ganho.
- `kind: platform` de canal não usado (qqbot, weixin) → custo zero desabilitar.
- Plugin de modo de delegação só serve se houver configuração (ex.: `delegation.profile_routes`
  preenchido); rota vazia = desabilitar sem perda.
- `kind: model-provider` pode ser o **fallback** de `fallback_providers` no config.yaml (ex.: plugin
  `google` → `gemini-flash-lite-latest`). Desabilitar mata a rede de segurança — manter e dizer por quê.

Nunca reiniciar o gateway por conta própria para "aplicar" a mudança: derruba o turno de todas as
sessões. Deixar o reinício com o usuário.

## 6. Rodar a manutenção quando o pedido é "feche sua janela e dispare o script"

O turno morre junto com o app (o `db stop` mata `Hermes.exe`), então disparar de dentro da sessão só
funciona se o processo ficar **fora da árvore do Hermes**. Caminho que funcionou (10/12/2026):

1. runner `.cmd` em `$HERMES_HOME/backups/` (nunca em `cache/scratch`, que é podado): espera 30 s,
   exporta `HERMES_HOME` nativo, `HERMES_BASH_DIR` e **`HERMES_DB_YES=1`** (dispensa o `read` do
   "Parar o Hermes agora?"), chama `bash bin/hermes_db_manutencao.sh` e no fim
   `schtasks /delete /tn <nome> /f`. Gravar com `encoding='utf-8'`, CRLF e **sem BOM**.
2. **Atraso com `ping -n 31 127.0.0.1 >nul`, não `timeout`** — em contexto sem console o `timeout`
   falha ("input redirection is not supported"). Os 30 s existem para a resposta do turno sair antes
   do app fechar.
3. Disparar por **tarefa agendada**: `schtasks /create /tn X /tr "<runner.cmd>" /sc once /st 23:58 /f`
   seguido de `schtasks /run /tn X`. `Start-Process` de dentro do bash nasce na árvore do Hermes e
   pode morrer junto; a tarefa não. Usar `MSYS_NO_PATHCONV=1` no bash ou o `/tr` perde as barras.
4. O `/sc once` deixa a tarefa marcada para 23:58 — **conferir e apagar** (`schtasks /query /tn X`)
   depois de religar, senão o app fecha de novo no horário.
5. Prova depois do restart: `stats` (tamanho, sessões/mensagens, freelist), `ls state.db-wal` e
   `select length(prompt) from system_prompts order by rowid desc limit 1` para medir o prompt fixo
   contra o número de antes. Medido aqui: 707,2 → 403,9 MB com 272 sessões e 69.987 mensagens
   intactas; prompt 43.377 → 29.058 chars (~3,6k tokens/turno) só por desligar 4 plugins.
6. `backups/` vira o dobro do problema (3 cópias de 741 MB + `sync-in/`): listar e **pedir** para
   apagar; backup é ordem explícita do usuário.
