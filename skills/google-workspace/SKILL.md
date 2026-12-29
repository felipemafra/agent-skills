---
name: google-workspace
description: "Gmail, Calendar, Drive, Docs, Sheets via gws CLI or Python."
version: 1.3.0
author: Nous Research
license: MIT
platforms: [linux, macos, windows]
required_credential_files:
  - path: google_token.json
    description: Google OAuth2 token (created by setup script)
  - path: google_client_secret.json
    description: Google OAuth2 client credentials (downloaded from Google Cloud Console)
metadata:
  hermes:
    tags: [Google, Gmail, Calendar, Drive, Sheets, Docs, Contacts, Email, OAuth]
    homepage: https://github.com/NousResearch/hermes-agent
    related_skills: [himalaya]
---

# Google Workspace

Gmail, Calendar, Drive, Contacts, Sheets, and Docs — through Hermes-managed OAuth and a thin CLI wrapper. When `gws` is installed, the skill uses it as the execution backend for broader Google Workspace coverage; otherwise it falls back to the bundled Python client implementation.

## References

- `references/gmail-search-syntax.md` — Gmail search operators (is:unread, from:, newer_than:, etc.)
- `references/gmail-inventario-e-filtros.md` — "recebo muito e-mail inútil, cria filtros" **e "crie filtros/scripts que diminuam o custo de tokens"** (nesse caso o entregável é um CLI determinístico com saída compacta, não triagem na conversa): como contar volume de verdade (estimate satura em 201), coletar metadados por batch sem segfault, ler os filtros e labels existentes, e a ordem de desenho das regras (proteção → institucional → transacional → marketing arquivado, nunca lixeira).
- `references/gmail-arquivar-entrada-por-idade.md` — "arquive o que é antigo", "deixe a entrada só com o de hoje": corte em `max(internalDate)` por thread, prévia com lista, `batchModify` removendo só `INBOX` e verificação relendo `in:inbox` dos dois lados.
- `references/daily-brief.md` — daily/morning brief procedure: schedule + conflicts + meeting prep + urgent mail from Gmail and Calendar. Load it when the user asks for a morning brief, meeting preparation, or "what's on my calendar and what email needs attention."
- `references/large-file-delivery.md` — sending documents/case files to someone who has no Google account, or when Drive sharing "doesn't work" for them: diagnosis checklist, Gmail size math, attachment batching, pt-BR email skeleton, and the SMTP transport that works when there is no `gws`/connector auth.
- `references/email-deliverable-html-pdf.md` — entregar estudo/relatório longo por e-mail: HTML com CSS de impressão → PDF por Chrome headless → conferência visual → envio com anexo por MIME. Use quando o pedido é "me manda por e-mail um documento para eu ler depois".
- `references/drive-organization.md` — auditing and reorganizing a large Drive (mounted by Drive for Desktop or via API): how to scan without timing out, the proposal-then-approve sequence, the numbered folder scheme this user already uses, and what must never be deleted.

## Scripts

- `scripts/setup.py` — OAuth2 setup (run once to authorize)
- `scripts/google_api.py` — compatibility wrapper CLI. It prefers `gws` for operations when available, while preserving Hermes' existing JSON output contract.
- `scripts/gmail_draft.py` — create a threaded Gmail draft (reply) with local files and/or Drive file IDs as attachments. The CLI has no draft command; use this.

## First-Time Setup

The setup is fully non-interactive — you drive it step by step so it works
on CLI, Telegram, Discord, or any platform.

Run the setup script with Python from the Hermes environment, not an unrelated
system Python. `--install-deps` syncs Hermes' declared Google extra through PM;
after syncing, restart Hermes and rerun the OAuth command. If Hermes is not
importable, use `hermes setup` first rather than installing packages with pip.

Define a shorthand first:

```bash
GSETUP="python ${HERMES_HOME:-$HOME/.hermes}/skills/productivity/google-workspace/scripts/setup.py"
```

### Step 0: Check if already set up

```bash
$GSETUP --check
```

If it prints `AUTHENTICATED`, skip to Usage — setup is already done.

### Step 1: Triage — ask the user what they need

Before starting OAuth setup, ask the user TWO questions:

**Question 1: "What Google services do you need? Just email, or also
Calendar/Drive/Sheets/Docs?"**

- **Email only** → They don't need this skill at all. Use the `himalaya` skill
  instead — it works with a Gmail App Password (Settings → Security → App
  Passwords) and takes 2 minutes to set up. No Google Cloud project needed.
  Load the himalaya skill and follow its setup instructions.

- **Email + Calendar** → Continue with this skill, but use
  `--services email,calendar` during auth so the consent screen only asks for
  the scopes they actually need.

- **Calendar/Drive/Sheets/Docs only** → Continue with this skill and use a
  narrower `--services` set like `calendar,drive,sheets,docs`.

- **Full Workspace access** → Continue with this skill and use the default
  `all` service set.

**Question 2: "Does your Google account use Advanced Protection (hardware
security keys required to sign in)? If you're not sure, you probably don't
— it's something you would have explicitly enrolled in."**

- **No / Not sure** → Normal setup. Continue below.
- **Yes** → Their Workspace admin must add the OAuth client ID to the org's
  allowed apps list before Step 4 will work. Let them know upfront.

### Step 2: Create OAuth credentials (one-time, ~5 minutes)

Tell the user:

> You need a Google Cloud OAuth client. This is a one-time setup:
>
> 1. Create or select a project:
>    https://console.cloud.google.com/projectselector2/home/dashboard
> 2. Enable the required APIs from the API Library:
>    https://console.cloud.google.com/apis/library
>    Enable: Gmail API, Google Calendar API, Google Drive API,
>    Google Sheets API, Google Docs API, People API
> 3. Create the OAuth client here:
>    https://console.cloud.google.com/apis/credentials
>    Credentials → Create Credentials → OAuth 2.0 Client ID
> 4. Application type: "Desktop app" → Create
> 5. If the app is still in Testing, add the user's Google account as a test user here:
>    https://console.cloud.google.com/auth/audience
>    Audience → Test users → Add users
> 6. Download the JSON file and tell me the file path
>
> Important Hermes CLI note: if the file path starts with `/`, do NOT send only the bare path as its own message in the CLI, because it can be mistaken for a slash command. Send it in a sentence instead, like:
> `The JSON file path is: ~/Downloads/client_secret_....json`

Once they provide the path:

```bash
$GSETUP --client-secret /path/to/client_secret.json
```

If they paste the raw client ID / client secret values instead of a file path,
write a valid Desktop OAuth JSON file for them yourself, save it somewhere
explicit (for example `~/Downloads/hermes-google-client-secret.json`), then run
`--client-secret` against that file.

### Step 3: Get authorization URL

Use the service set chosen in Step 1. Examples:

```bash
$GSETUP --auth-url --services email,calendar --format json
$GSETUP --auth-url --services calendar,drive,sheets,docs --format json
$GSETUP --auth-url --services all --format json
```

This returns JSON with an `auth_url` field and also saves the exact URL to
`~/.hermes/google_oauth_last_url.txt`.

Agent rules for this step:
- Extract the `auth_url` field and send that exact URL to the user as a single line.
- Tell the user that the browser will likely fail on `http://localhost:1` after approval, and that this is expected.
- **Peça o código como TEXTO colado, nunca como print de tela.** Diga a ele para selecionar a barra de
  endereços (Ctrl+L), copiar e colar aqui. Transcrever `code=` de um screenshot erra em `0`/`O`,
  `l`/`1` e `Z`/`z` (um código lido assim trocou `ZAbrr6`→`ZAbRr6` e devolveu `invalid_grant`), e cada
  tentativa com código errado queima a janela de validade — o exchange é a única fonte de verdade.
- If the user gets `Error 403: access_denied`, send them directly to `https://console.cloud.google.com/auth/audience` to add themselves as a test user.

### Step 4: Exchange the code

The user will paste back either a URL like `http://localhost:1/?code=4/0A...&scope=...`
or just the code string. Either works. The `--auth-url` step stores a temporary
pending OAuth session locally so `--auth-code` can complete the PKCE exchange
later, even on headless systems:

```bash
$GSETUP --auth-code "THE_URL_OR_CODE_THE_USER_PASTED" --format json
```

If `--auth-code` fails because the code expired, was already used, or came from
an older browser tab, it now returns a fresh `fresh_auth_url`. In that case,
immediately send the new URL to the user and have them retry with the newest
browser redirect only.

### Step 5: Verify

```bash
$GSETUP --check
```

Should print `AUTHENTICATED`. Setup is complete — token refreshes automatically from now on.

### Notes

- **Resolva o caminho pelo `HERMES_HOME`, nunca por `~/.hermes`.** No Windows desta instalação `HERMES_HOME` é `%LOCALAPPDATA%\hermes`, e `~/.hermes/google_token.json` simplesmente não existe — abrir esse caminho devolve `FileNotFoundError` e o diagnostico erra para "nao configurado". Antes de qualquer coisa: `echo $HERMES_HOME` e `ls "$HERMES_HOME"/google_*.json`.
- Token is stored at `$HERMES_HOME/google_token.json` and auto-refreshes.
- Pending OAuth session state/verifier are stored temporarily at `$HERMES_HOME/google_oauth_pending.json` until exchange completes.
- If `gws` is installed, `google_api.py` points it at the same `$HERMES_HOME/google_token.json` credentials file. Users do not need to run a separate `gws auth login` flow.
- To revoke: `$GSETUP --revoke`

## Usage

All commands go through the API script. Set `GAPI` as a shorthand:

```bash
GAPI="python ${HERMES_HOME:-$HOME/.hermes}/skills/productivity/google-workspace/scripts/google_api.py"
```

### Gmail

```bash
# Search (returns JSON array with id, from, subject, date, snippet)
$GAPI gmail search "is:unread" --max 10
$GAPI gmail search "from:boss@company.com newer_than:1d" <!-- pii-allow -->
$GAPI gmail search "has:attachment filename:pdf newer_than:7d"

# Read full message (returns JSON with body text)
$GAPI gmail get MESSAGE_ID

# Send
$GAPI gmail send --to user@example.com --subject "Hello" --body "Message text" <!-- pii-allow -->
$GAPI gmail send --to user@example.com --subject "Report" --body "<h1>Q4</h1><p>Details...</p>" --html <!-- pii-allow -->
$GAPI gmail send --to user@example.com --subject "Hello" --from '"Research Agent" <user@example.com>' --body "Message text" <!-- pii-allow -->

# Reply (automatically threads and sets In-Reply-To)
$GAPI gmail reply MESSAGE_ID --body "Thanks, that works for me."
$GAPI gmail reply MESSAGE_ID --from '"Support Bot" <user@example.com>' --body "Thanks" <!-- pii-allow -->

# Labels
$GAPI gmail labels
$GAPI gmail modify MESSAGE_ID --add-labels LABEL_ID
$GAPI gmail modify MESSAGE_ID --remove-labels UNREAD
```

#### Corpo vazio e inventário de anexos (API direta)

- **`gmail get` pode voltar com `body` vazio** em mensagem de thread longa (muito texto citado). O
  conteúdo existe, está em `payload.parts`. Não conclua "mensagem sem conteúdo": puxe
  `format="full"` e ande as partes, decodificando `body.data` (base64url) das `text/plain`.

  ```python
  m = svc.users().messages().get(userId="me", id=MSG, format="full").execute()
  def walk(p, out):
      if p.get("mimeType", "").startswith("text/") and p.get("body", {}).get("data"):
          out.append(base64.urlsafe_b64decode(p["body"]["data"]).decode("utf-8", "replace"))
      for c in p.get("parts", []) or []:
          walk(c, out)
  ```

- **Antes de dizer "o documento não está no e-mail", liste os anexos** com o mesmo walk
  (`p["filename"]` + `body.attachmentId`) e baixe por `messages().attachments().get(...)`. O que o
  pedido descreve costuma estar em mensagem de outro assunto (comprovante de consulta dentro de uma
  "Manifestação Operadora", por exemplo) — procure por conteúdo, não por assunto.
- **Muitas imagens (10+): monte folha de contato e leia em UMA chamada de visão.** Salve os anexos
  em scratch, gere um grid (4 colunas × N linhas) com PIL e passe o arquivo ao `vision_analyze`
  pedindo a identificação por posição. Uma chamada por imagem estoura tempo e contexto para
  entregar a mesma informação.
- **PDF no scratch sem pypdf:** `pdftotext -layout arquivo.pdf -` (vem com o git-bash, em
  `/mingw64/bin/pdftotext`) resolve quando o venv do Hermes não tem `pypdf`/`PyPDF2`; para contar
  páginas, regex `/Type\s*/Page` no binário.

### Gmail drafts (threaded replies with attachments)

There is no `gmail draft` command. Use `scripts/gmail_draft.py`: it builds the
MIME message, downloads Drive file IDs as attachments, files the draft into the
original thread and prints the draft ID.

```bash
GDRAFT="python $HERMES_HOME/skills/productivity/google-workspace/scripts/gmail_draft.py"
$GDRAFT --to a@b.com.br --subject "Re: ..." --body-file /path/corpo.txt \ <!-- pii-allow -->
        --reply-to-message-id MESSAGE_ID \
        --attach-drive FILE_ID --attach-drive FILE_ID --attach /path/local.pdf
```

- Put the body in a **UTF-8 file written by `write_file`**, not in a shell
  heredoc: accents survive, and you avoid escaping quotes mid-sentence. Do not
  strip accents from a formal Portuguese letter to dodge encoding problems —
  `EmailMessage.set_content` handles UTF-8 fine (unaccented text reads as a
  typo to the recipient).
- `--reply-to-message-id` sets `In-Reply-To`/`References` and inherits the
  thread; pass `--thread-id` as well when replying to a specific turn of a
  long thread.
- Always re-read the draft with `drafts().get(format='full')` before telling the user it is ready: confirm `To`, `Subject`, the thread ID and each
  attachment filename/size. A draft is a claim about external state.
- When the user asks for a draft ("deixe nos rascunhos"), do not send — and do
  not silently reformat the message they approved.
- Beware the empty-compose trap: a draft whose body is only `text/plain` (or
  utf-8/8bit) can appear in the Gmail web composer as a blank pane with just
  the signature, even though `drafts().get(format='full')` returns the body
  intact. Build `multipart/alternative` with explicit `text/plain` + `text/html`
  parts, both `cte="base64"` (what `gmail_draft.py` does). If it still shows
  blank, re-file it standalone (`--standalone`, no `threadId`) — long threads
  are the usual trigger — and send it into the thread afterwards with
  `messages().send(userId='me', body={'raw': raw, 'threadId': THREAD})`.
  Verify a draft by reading it back through the API *and* asking the user what
  the composer shows; do not insist "it's there" from the API alone.
- `--attach-drive` exports Drive-native files (Docs→PDF, Sheets→CSV,
  Slides→PDF) because `get_media` refuses them with `fileNotDownloadable`. That
  export is also the cure for a recipient who can open a shared Google Doc but
  cannot save it: Docs are not downloadable files, so a non-Google user is left
  with a preview and no file.

### Calendar

```bash
# List events (defaults to next 7 days)
$GAPI calendar list
$GAPI calendar list --start 2026-03-01T00:00:00Z --end 2026-03-07T23:59:59Z

# Create event (ISO 8601 with timezone required)
$GAPI calendar create --summary "Team Standup" --start 2026-03-01T10:00:00-06:00 --end 2026-03-01T10:30:00-06:00
$GAPI calendar create --summary "Lunch" --start 2026-03-01T12:00:00Z --end 2026-03-01T13:00:00Z --location "Cafe"
$GAPI calendar create --summary "Review" --start 2026-03-01T14:00:00Z --end 2026-03-01T15:00:00Z --attendees "alice@co.com,bob@co.com" <!-- pii-allow -->

# Delete event
$GAPI calendar delete EVENT_ID
```

#### Calendar API desabilitada — entregar .ics em vez de travar

Se `calendar list/create` devolver `403 accessNotConfigured` / `Google Calendar API has not been used
in project <N>`, a API está desligada no projeto do usuário: nenhum ajuste de token resolve. Ações:

1. Gere um `.ics` com os eventos (UID por evento, `TZID:America/Sao_Paulo` com bloco `VTIMEZONE`,
   `DTSTAMP` em UTC) e entregue o **caminho absoluto** — no CLI não há canal de anexo, o usuário
   importa em Calendar → Configurações → Importar. Isso grava os eventos de verdade hoje, sem depender
   do Cloud Console.
2. Em paralelo, mande o link de ativação que veio no próprio erro
   (`https://console.developers.google.com/apis/api/calendar-json.googleapis.com/overview?project=<N>`)
   e ofereça recriar via API depois; a propagação leva alguns minutos.
3. Não tente a UI web como plano B: a sessão de navegador do Hermes normalmente não está logada na
   conta Google (cai em `accounts.google.com/signin`) e as credenciais do Google não ficam no cofre.


### Drive

> **Duplicate Files & Retention Note:** Google Drive allows multiple files with identical names in the same folder. Repeated uploads create duplicate entries. When running automated sync/backup tasks, list folder contents, sort by `modifiedTime` descending, and delete (`drive delete <id>`) older versions to maintain a retention limit (e.g. keep max 2 newest copies).
>
> For bulk syncs (hundreds of files, nested folders, dedupe by content) drive the Python client directly instead of the CLI: build the service with `Credentials.from_authorized_user_file(HERMES_HOME/google_token.json, ['https://www.googleapis.com/auth/drive'])`, list with `fields='nextPageToken, files(id,name,mimeType,size,md5Checksum)'` and loop on `nextPageToken`, and skip uploads whose `md5Checksum` already exists in the target folder. Name comparison must be case-insensitive — Drive stores `Aluguel.pdf` and `aluguel.pdf` as different files.

```bash
# Search existing files
$GAPI drive search "quarterly report" --max 10
$GAPI drive search "mimeType='application/pdf'" --raw-query --max 5

# List a folder's contents — there is no `drive list`; use a raw parents query
$GAPI drive search "'FOLDER_ID' in parents and trashed=false" --raw-query --max 1000

# Get metadata for a single file
$GAPI drive get FILE_ID

# Upload a local file (auto-detects MIME type)
$GAPI drive upload /path/to/report.pdf
$GAPI drive upload /path/to/image.png --name "Logo.png" --parent FOLDER_ID

# Download (binary files download as-is; Google-native files export to a
# sensible default — Docs→pdf, Sheets→csv, Slides→pdf, Drawings→png)
$GAPI drive download FILE_ID
$GAPI drive download DOC_ID --output ~/doc.pdf
$GAPI drive download DOC_ID --export-mime text/plain --output ~/doc.txt

# Create a folder
$GAPI drive create-folder "Reports"
$GAPI drive create-folder "Q4" --parent FOLDER_ID

# Share
$GAPI drive share FILE_ID --email alice@example.com --role reader <!-- pii-allow -->
$GAPI drive share FILE_ID --email alice@example.com --role writer --notify <!-- pii-allow -->
$GAPI drive share FILE_ID --type anyone --role reader        # anyone with link
$GAPI drive share FILE_ID --type domain --domain example.com --role reader

# Delete — defaults to trash (reversible). Use --permanent to skip the trash.
$GAPI drive delete FILE_ID
$GAPI drive delete FILE_ID --permanent
```

### Contacts

```bash
$GAPI contacts list --max 20
```

### Tasks

```bash
$GAPI tasks list --lists-only          # nomes/ids das listas de tarefas
$GAPI tasks list --pending-only        # tarefas não concluídas, todas as listas
$GAPI tasks list --list-id TASKLIST_ID
$GAPI tasks add --title "Revisar RCC" --due 2026-11-20T00:00:00.000Z
$GAPI tasks update --id TASK_ID --notes "contexto que faltava"   # notes, --title, --due, --status
```

`tasks update` usa `tasks().patch`: mande só os campos que mudam. Use-o para **anexar contexto a uma
tarefa existente** quando o usuário esclarece o que ela significa ("aquele filtro é o da caixa
corporativa") — é barato e evita que a informação se perca na conversa.

`tasks list` devolve um array de listas, cada uma com `id`, `title` e `tasks[]`
(`id`, `title`, `status`, `due`, `notes`, `updated`). `--due` é RFC3339; sem hora o
Google usa 00:00 UTC e a tarefa aparece no dia anterior em America/Sao_Paulo.

- **Não existe estrela/prioridade na Tasks API.** Marcar com estrela é recurso do Keep, não do
  Tasks; a API só expõe `status`, `due`, `notes` e subtarefas. Ordem por urgência só existe como
  `due`. Se o usuário pedir "ordenar por estrela", diga isso e ofereça a convenção: prefixo `!!` no
  título + data de vencimento, que a página do Tasks ordena sozinha.
- **O serviço é `service.tasklists()`, não `service.tasklist()`** (plural em `googleapiclient`); o
  singular devolve `AttributeError: 'Resource' object has no attribute 'tasklist'`.
- `tasks add --list-id` aceita `@default`; para a lista principal do usuário, pegue o id em
  `tasks list --lists-only` uma vez e reutilize.

#### Adicionar um escopo novo (Tasks, Keep, etc.)

O mesmo `SCOPES` está duplicado em **dois** arquivos — `scripts/setup.py` e
`scripts/google_api.py`. Acrescentar só num deles gera token com escopo que o CLI não
pede, ou pedido que o token não cobre; edite os dois.

1. Acrescente o escopo às duas listas (`https://www.googleapis.com/auth/tasks`).
2. Implemente o subcomando em `google_api.py` (função + bloco no `argparse` do `main`),
   reaproveitando `build_service("tasks", "v1")`.
3. `$GSETUP --auth-url` → mande a URL ao usuário e abra no navegador que ele estiver
   usando (`"<caminho>/firefox.exe" -new-tab "$URL"` quando ele pedir o Firefox já
   aberto; chame o `.exe` com caminho nativo, sem `&` no fim do comando).
4. `$GSETUP --auth-code "<url ou código>"` → `$GSETUP --check` deve dizer `AUTHENTICATED`.
5. Só então exercite o subcomando novo. `403 SERVICE_DISABLED` ali significa que a API
   está desligada no projeto do usuário (o mesmo padrão de Docs e Sheets): o link de
   ativação vem no próprio erro (`https://console.developers.google.com/apis/api/<api>/overview?project=<N>`,
   dá para abrir no navegador do usuário por `firefox.exe -new-tab`), a propagação leva
   alguns minutos e a chamada passa a funcionar sem novo login.

**Captura automática do `code` (não depender da barra de endereço bloqueada).** O redirect padrão é
`http://localhost:1`, que o Firefox bloqueia com "Esse endereço tem restrição" e ainda corta o valor na
tela. Como o client OAuth é do tipo *Desktop*, qualquer porta de loopback é aceita: suba um servidor
temporário e troque o `redirect_uri` do pendente antes de montar a URL.

```python
# 1. ler google_oauth_pending.json -> state + code_verifier
# 2. code_challenge = base64url(sha256(verifier)) sem '=' ; pending['redirect_uri']='http://127.0.0.1:8899'
# 3. montar a URL com client_id de google_client_secret.json, os SCOPES reais, access_type=offline, prompt=consent
# 4. HTTPServer em 127.0.0.1:8899 que grava ?code&state em arquivo e responde "pode fechar esta aba"
# 5. abrir a URL no navegador do usuário e esperar o arquivo aparecer
```

Depois é só `$GSETUP --auth-code "<code>"`: o script usa o `redirect_uri` do pendente, então casa com
o que foi enviado ao Google. O servidor tem que continuar de pé até o redirect chegar; rode-o em
background e encerre depois do exchange. Deduza a porta livre antes: porta ocupada faz o `--auth-url`
"funcionar" e o navegador cair em outro serviço.

Reautorizar com `prompt=consent` reemite o token com o conjunto inteiro de escopos; os
que já funcionavam (Gmail, Drive, Calendar) continuam válidos. Avise o usuário de que
a página final vai falhar em `localhost:1` — é esperado, o código está na barra de
endereços.

### Sheets

```bash
# Create a new spreadsheet
$GAPI sheets create --title "Q4 Budget"
$GAPI sheets create --title "Inventory" --sheet-name "Stock"

# Read
$GAPI sheets get SHEET_ID "Sheet1!A1:D10"

# Write
$GAPI sheets update SHEET_ID "Sheet1!A1:B2" --values '[["Name","Score"],["Alice","95"]]'

# Append rows
$GAPI sheets append SHEET_ID "Sheet1!A:C" --values '[["new","row","data"]]'
```

#### Criar planilha formatada sem a Sheets API

Quando a Sheets API não está habilitada no projeto, `spreadsheets().create` devolve
`403 SERVICE_DISABLED` (a Drive API continua funcionando). Não peça ao usuário para habilitar no
meio da tarefa só para criar um arquivo: monte o `.xlsx` com `openpyxl` e suba pela **Drive API
com conversão**, que produz um Google Sheets nativo:

```python
meta = {"name": "Título", "mimeType": "application/vnd.google-apps.spreadsheet", "parents": [FOLDER_ID]}
media = MediaFileUpload("local.xlsx",
    mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
dr.files().create(body=meta, media_body=media, fields="id,name,mimeType,webViewLink").execute()
```

- O que sobrevive à conversão: abas, cabeçalhos, `number_format`, fórmulas (`SUMIFS`,
  `HYPERLINK`), painel congelado, largura de coluna.
- O que **não** sobrevive: validação de dados (listas suspensas). Se o usuário quiser dropdowns,
  avise que precisa da Sheets API habilitada (link `…/apis/api/sheets.googleapis.com/overview?project=<n>`
  que vem no próprio erro) e reaplique depois via `batchUpdate`.
- Verificação sem Sheets API: `dr.files().export(fileId=SSID, mimeType="…spreadsheetml.sheet")`,
  abrir com `openpyxl` e conferir cabeçalhos, fórmulas e formatos — não anuncie "planilha pronta"
  só porque o upload retornou 200.
- Em planilha de índice financeiro, guarde o **ID do arquivo** e monte o link na célula
  (`HYPERLINK("https://drive.google.com/open?id="&ID)`): link por caminho quebra no primeiro
  rename/move.

### Docs

```bash
# Read (a tabbed Doc returns a "tabs" array; single-tab and legacy Docs also return "body")
$GAPI docs get DOC_ID
$GAPI docs get DOC_ID --tab TAB_ID     # read one tab of a tabbed Doc

# Create a new Doc (optionally seeded with body text)
$GAPI docs create --title "Meeting Notes"
$GAPI docs create --title "Draft" --body "First paragraph..."

# Append text to the end of an existing Doc
$GAPI docs append DOC_ID --text "Additional content to append"
$GAPI docs append DOC_ID --tab TAB_ID --text "..."   # --tab required when the Doc has multiple tabs
```

#### Criar ou substituir um Google Doc sem a Docs API

`docs.googleapis.com` costuma responder `403 SERVICE_DISABLED` mesmo com a Drive API funcionando.
Não peça para habilitar no meio da tarefa: a Drive API converte arquivo local em Doc nativo.

```python
media = MediaFileUpload("doc.html", mimetype="text/html")   # HTML preserva titulo, listas, tabelas
meta = {"name": "Titulo", "mimeType": "application/vnd.google-apps.document", "parents": [FOLDER_ID]}
new = dr.files().create(body=meta, media_body=media, fields="id,name,webViewLink").execute()
```

- Converter de **HTML**, não de `.txt`: `<h1>/<h2>`, `<ul>/<ol>`, `<table border=1>` e `<b>` sobrevivem
  à conversão; texto puro chega como um bloco corrido, sem estrutura.
- Verificar antes de anunciar: `dr.files().export(fileId=new["id"], mimeType="text/plain")` e conferir
  tamanho e trechos-chave. O export volta em **bytes** — decodifique antes de procurar acento.
- **Substituir mantendo o nome** (reescrever documento do usuário): a Drive API não edita o corpo de um
  Doc, então publique a versão nova com o **mesmo `name`** e o mesmo `parents`, confirme o conteúdo e
  só então mande a antiga para a lixeira (`files().update(fileId=old, body={"trashed": True})`).
  Nunca apague primeiro.
- Não invente sufixo `_V2` no nome: quando o usuário pede "mesmo nome", é para link e atalho antigos
  continuarem valendo. As versões descartadas ficam recuperáveis na lixeira por 30 dias.

## Output Format

All commands return JSON. Parse with `jq` or read directly. Key fields:

- **Gmail search**: `[{id, threadId, from, to, subject, date, snippet, labels}]`
- **Gmail get**: `{id, threadId, from, to, subject, date, labels, body}`
- **Gmail send/reply**: `{status: "sent", id, threadId}`
- **Calendar list**: `[{id, summary, start, end, location, description, htmlLink}]`
- **Calendar create**: `{status: "created", id, summary, htmlLink}`
- **Drive search**: `[{id, name, mimeType, modifiedTime, webViewLink}]`
- **Drive get**: `{id, name, mimeType, modifiedTime, size, webViewLink, parents, owners}`
- **Drive upload**: `{status: "uploaded", id, name, mimeType, webViewLink}`
- **Drive download**: `{status: "downloaded", id, name, path, mimeType}`
- **Drive create-folder**: `{status: "created", id, name, webViewLink}`
- **Drive share**: `{status: "shared", permissionId, fileId, role, type}`
- **Drive delete**: `{status: "trashed" | "deleted", fileId, permanent}`
- **Contacts list**: `[{name, emails: [...], phones: [...]}]`
- **Tasks list**: `[{id, title, tasks: [{id, title, status, due, notes, updated}]}]`
- **Tasks add**: `{id, title, status, due}`
- **Sheets get**: `[[cell, cell, ...], ...]`
- **Sheets create**: `{status: "created", spreadsheetId, title, spreadsheetUrl}`
- **Docs create**: `{status: "created", documentId, title, url}`
- **Docs append**: `{status: "appended", documentId, inserted_at, characters}`

## Rules

1. **Never send email, create/delete calendar events, delete Drive files, share files, or modify Docs/Sheets without confirming with the user first.** Show what will be done (recipients, file IDs, content, share role) and ask for approval. For `drive delete`, prefer the default trash (reversible) over `--permanent`.
2. **Check auth before first use** — run `setup.py --check`. If it fails, guide the user through setup.
3. **Use the Gmail search syntax reference** for complex queries — load it with `skill_view("google-workspace", file_path="references/gmail-search-syntax.md")`.
4. **Calendar times must include timezone** — always use ISO 8601 with offset (e.g., `2026-03-01T10:00:00-06:00`) or UTC (`Z`).
5. **Respect rate limits** — avoid rapid-fire sequential API calls. Batch reads when possible.
6. **Do the attachment size math before building the message** — Gmail caps the message at 25 MB and base64 inflates attachments by ~37 %, so ~18 MB of raw attachments is the practical ceiling. Split into numbered messages ("1/3", "2/3") instead of testing the limit; see `references/large-file-delivery.md`.
7. **When a recipient says a shared Drive folder won't open, diagnose before re-sharing** — check the file itself   (a WhatsApp-exported `.zip` can hold only the `.txt` and no media), whether the item is a Google-native document (Doc/Sheet: viewable by a non-Google recipient, never savable — export it to PDF), and the share type (link-viewer blocks download in several browsers). Re-sharing the same broken package wastes a round-trip.
8. **Reorganizar o Drive é proposta primeiro, movimento depois** — auditar, apresentar o esquema novo e só mexer nos arquivos após aprovação explícita; nada de "Organizar/Outros/Downloads" como destino e nunca apagar material de trabalho antigo (Columbia, Petrobras, Dell e afins ficam como histórico). Detalhes em `references/drive-organization.md`.
9. **Match the user's voice, not textbook formality** — his e-mails are short and informal even to lawyers ("Olá, Dra. X, tudo bem?"), one sentence per cause, no "passo a enviar"/"Peço a gentileza de". A formal draft gets rejected and rewritten. Show the text in chat for approval before sending, and send only the files the recipient actually asked for — not the whole case folder.
10. **Nunca afirme sobre a situação do usuário o que você apenas inferiu.** "Não achei no Drive" não é "não tenho o documento"; "não veio na busca" não é "não existe". Onde a verdade está só com ele (se possui o documento, se vai pedir segunda via, se pagou, se já respondeu a alguém), escreva `[PENDENTE — a confirmar]` no lugar e liste no chat como decisão aberta. Rascunho com status inventado, endereçado a advogado ou a órgão público, é pior que rascunho com lacuna: a lacuna ele preenche, a invenção ele assina. **Antes de dizer "não está na caixa", enumere o que você varreu de fato** (`ol.Stores` e `ol.Accounts` no Outlook, mais o Gmail): caixa que não está configurada no cliente (a pessoal do usuário, tipicamente) é **lacuna de fonte**, não prova de inexistência — diga qual caixa faltou abrir e o que faria a busca nela.
11. **Arquivar é tirar de `INBOX`, nunca apagar.** Em pedido de limpeza da entrada ("arquive as conversas com mais de uma semana", "deixe só o de hoje") o destino é sempre `removeLabelIds: ["INBOX"]`, jamais `TRASH`/`delete` nem remoção de `UNREAD`. Prévia com contagem exata **e a lista** `data · de · assunto` numa `clarify`, uma por rodada; sinalize antes as que têm consequência (falha de pagamento, pedido cancelado, assembleia/sindicato, advogado) e ofereça "arquiva N−3" uma única vez — se ele mantiver, arquive tudo calado. Recalcule o corte no run que executa, use `max(internalDate)` da thread, e prove com releitura de `in:inbox` que nenhuma arquivada ficou **e** que as do dia continuam lá. Receita em `references/gmail-arquivar-entrada-por-idade.md`.

12. **Leitura em volume vai pela CLI do plugin; esta API fica para o que escreve.** Preferência declarada do usuário: serviço Google deve consumir o mínimo de token do modelo principal. Para listar, buscar, contar e ler metadado (caixa de entrada, pasta do Drive, agenda) use `bin/agy/google_tool.py`, que chama a CLI do plugin Antigravity com `GCLI_ACCESS_TOKEN` e devolve tabela/JSON — zero token de modelo, e `readonly`/`mutate` como limite de escrita aplicado pelo binário. `setup.py`/`google_api.py` continuam donos de enviar, criar, apagar, compartilhar e do que exige escopo que o plugin não tem (Contacts, Tasks, filtros). Nos dois caminhos, **saída bruta não entra no contexto**: filtre em código e imprima o resumo, senão a economia é zero.

## Troubleshooting

| Problem | Fix |
|---------|-----|
| `SERVICE_DISABLED` on sheets.googleapis.com | Sheets API off in the user's Cloud project. Either ask them to enable it, or work around it: build an `.xlsx` with openpyxl and `drive files().create` with `mimeType: application/vnd.google-apps.spreadsheet` + xlsx media, which converts it server-side using only the Drive API. |
| Formula lands as `#ERROR!` after a `USER_ENTERED` write | The spreadsheet locale is pt_BR, so argument separators must be `;` not `,` (`=HYPERLINK(url;"abrir")`, `=SUMIFS(a;b;c)`). Formulas imported from xlsx keep commas and evaluate fine, so the bug only shows on formulas written through the API. |
| `2026-11` becoming a date, or `SUMIFS` matching nothing | `USER_ENTERED` parses date-like strings. Write identifier/period columns with `valueInputOption: RAW` and keep `USER_ENTERED` only for the formula cells. |
| `PermissionError: [Errno 13] Permission denied: '.'` on `drive download --output` | The `--output` value arrived as an MSYS path (`/c/Users/...`) and native Python read it as `C:\c\Users\...`. Pass a Windows-style forward-slash path (`C:/Users/.../file.pdf`) to `google_api.py` on Windows, and `--output` must be a FILE path, not a directory. |
| `read_file` (ou terminal) num `.gdoc`/`.gsheet` do Drive montado devolve `Invalid request code` | Esses arquivos são **placeholders do Drive for Desktop**, não o documento — ler o byte não é caminho válido nunca. Localize por `$GAPI drive search "<trecho do nome>"` (devolve o `id` real do Docs) e leia por `$GAPI docs get FILE_ID`; o texto vem em `tabs[].body` e é preciso decodificar o JSON em UTF-8. Não conclua que o arquivo está corrompido, não peça print de tela e não ofereça "copiar e colar" ao usuário. |
| "Arquive tudo que não é de hoje" / limpeza da entrada por idade | O corte tem que ser `max(internalDate)` da thread, recalculado **no mesmo run** que executa (lista aprovada minutos antes já está velha). Se o critério novo for "não é de hoje", é meia-noite local, não 24 h. Execução: `threads().batchModify(removeLabelIds=["INBOX"])` em lotes de 20 com fallback `threads().modify` por id. Receita em `references/gmail-arquivar-entrada-por-idade.md`. |
| Auditando threads ("o que está pendente de resposta", corte por data) — `messages().list` não traz `internalDate` | `messages.list` does NOT return `internalDate` even when listed in `fields` → `KeyError: 'internalDate'`. Use `threads.list(q=...)` then `threads.get(id, format='minimal')`: the latter carries `messages[].internalDate` and `labelIds`, so 1 call per thread decides "last message is inbound?" (`SENT` absent + thread has `INBOX`). Fetch headers only for the survivors. Wrap every call in a retry — Gmail resets connections mid-pagination (`ConnectionResetError 10054`) and a bare loop dies after 300 threads. |
| criar filtros do Gmail responde `403 insufficientPermissions` | **Primeiro leia `scopes` em `google_token.json`** — se `gmail.settings.basic` já está lá, o problema não é escopo e reautorizar só custa um fluxo OAuth ao usuário. O escopo não entra no token por padrão (só `gmail.modify`, que serve para labels e mensagens, não para `settings().filters()`); acrescente-o às listas `SCOPES` de `setup.py` **e** `google_api.py` e refaça a autorização com `setup.py --auth-url`, ou rotule o acervo retroativo com `messages().batchModify` — a busca faz o papel do filtro, só não é automática. |
| `resultSizeEstimate` igual em todos os recortes (~201) | Não é contagem: o valor satura. Pagine `messages().list` e conte os ids; citar o estimate como volume entrega um inventário falso ao usuário. |
| Coleta de metadados em massa morre com `Segmentation fault` (exit 139) sem traceback | `ThreadPoolExecutor` + `googleapiclient` estoura assim neste ambiente. Use `new_batch_http_request` com chunks de 40 e retry sequencial dos ids faltantes — o batch omite itens sem levantar erro, então compare `len(rows)` com `len(ids)`. Receita em `references/gmail-inventario-e-filtros.md`. |
| `AttributeError: 'Resource' object has no attribute 'update'` ao corrigir um filtro do Gmail | A API de filtros expõe só `create`/`get`/`list`/`delete`. Corrija criando o substituto, confirmando o id novo e **só então** apagando o antigo; grave `filters().list()` em JSON antes de qualquer mutação. Detalhes em `references/gmail-inventario-e-filtros.md`. |
| Filtro legítimo desapareceu depois de uma limpeza de filtros | Casamento de `criteria` por **substring** derruba regra vizinha (`"@qualicorp.net" in from` também casa `boleto@qualicorp.net`, que é regra de boleto). Case por valor exato de `from`/`query`, e recrie na hora o que apagou por engano dizendo ao usuário — filtro apagado é silencioso. | <!-- pii-allow -->
| "Recebo muito e-mail inútil" com caixa de entrada pequena (~1 msg/dia) | O vazamento típico não é volume novo: é filtro que aplica label e **não** remove de `INBOX`. Conte as mensagens da entrada que já carregam label de usuário antes de propor filtro novo. Ver `references/gmail-inventario-e-filtros.md`. |
| `setup.py: error: unrecognized arguments: --services all --format json` | Nesta versão o `setup.py` aceita apenas `--check`, `--check-live`, `--client-secret`, `--auth-url`, `--auth-code`, `--revoke`, `--install-deps`. Rodar `--auth-url` puro devolve a URL com todos os escopos da lista. |
| Marcador com `messagesTotal: 0` parece "nunca usado" | **Antes de propor apagar ou fundir labels, liste `users().settings().filters()`.** Labels vazios costumam ser destino de filtros que aplicam o label e removem de `INBOX` — apagar quebra a automação silenciosamente. Filtros com `from` de domínio solto (`from=@dominio.gov.br`, `@a OR @b`, ou domínio com espaço) não casam com nada: são filtros mortos que dão a impressão de que a etiqueta existe sem uso. **Classifique por CONTEÚDO, não por remetente:** o mesmo fornecedor manda comprovante de pagamento e documento de processo na mesma caixa — separe por palavra (`boleto OR fatura OR pagamento OR comprovante` x `NIP OR manifestação OR demanda OR notificação`) depois de ler amostras, em vez de assumir pelo nome do remetente. |
| Recuperar o `code` da barra de endereço bloqueada | Não tente `places.sqlite` nem o session store do Firefox: quando o navegador bloqueia a porta (ex.: `localhost:1`), a URL **não é registrada** em nenhum dos dois. Use a captura por loopback (`127.0.0.1:8899`) — o `code` chega sozinho e `setup.py --auth-code` completa o PKCE com o `redirect_uri` e o `code_verifier` gravados em `google_oauth_pending.json`. |
| `gmail send` não tem anexo | O wrapper só aceita `--body`/`--html`. Para enviar arquivo, monte o MIME na mão: `EmailMessage` → `set_content` (texto) + `add_alternative(html, subtype='html')` + `add_attachment(bytes, maintype='application', subtype='pdf', filename=...)` → `base64.urlsafe_b64encode(msg.as_bytes())` → `users().messages().send(userId='me', body={'raw': raw})`. Defina `To`/`From` explicitamente nos headers (o wrapper não injeta). Confirme com `messages().get` que o anexo tem o tamanho esperado antes de dizer ao usuário que saiu. |
| `drive search "Quinta D'Or"` volta `HttpError 400` | Aspa simples dentro do termo quebra a query `fullText contains '…'` que o wrapper monta atrás (o mesmo vale para `"`, `(` e `)`). Busque por **uma** palavra do nome (`drive search "Quinta"`) e filtre em Python por `name`, ou monte a query você mesmo com `--raw-query` escapando o termo — o erro é 400 na chamada, não "arquivo não existe". |
| `gmail search` com frase longa e acentuada trava | `subject:(Ação de Reparação de Danos) newer_than:50d` não retornou em 7 min (estourou o timeout do terminal), enquanto `jbauly newer_than:20d` — um token curto, sem acento — respondeu em segundos. Busque por **um** termo estável (sobrenome, endereço, domínio) com janela curta e filtre em Python pelo `subject` normalizado; não empilhe operador `subject:(...)` com acento, parênteses e `OR` na mesma consulta. |
| `NOT_AUTHENTICATED` | Run setup Steps 2-5 above |
| `REFRESH_FAILED` / `RefreshError: invalid_grant: Token has been expired or revoked` | **Repita a chamada uma vez antes de mandar o usuário reautorizar.** Esse erro aparece de forma transitória (refresh concorrente, relógio, conexão) e a chamada seguinte funciona sem nenhum ajuste — reautorizar por causa disso custa um fluxo OAuth inteiro ao usuário. Só trate como revogado se a segunda tentativa falhar igual; aí sim redo Steps 3-5. **Confirmar antes de gastar o fluxo:** `$GSETUP --check` — se responder `TOKEN_REVOKED: invalid_grant ... Re-run setup to re-authenticate`, está revogado de fato (não é transitório) e o caminho é `--auth-url` + `--auth-code`; se responder `AUTHENTICATED`, o problema é outro e reautorizar não resolveria nada. |
| `HttpError 403: Insufficient Permission` | Missing API scope — `$GSETUP --revoke` then redo Steps 3-5 |
| `AUTHENTICATED (partial)` or "Token missing scopes" | New write capabilities (Drive write/delete, Docs create/edit) require re-authorization. `$GSETUP --revoke` then redo Steps 3-5 to grant the upgraded scopes. |
| `HttpError 403: Access Not Configured` | API not enabled — user needs to enable it in Google Cloud Console. Sem credencial no cofre e sem sessão logada no navegador, o caminho que funciona já é gerar um `.ics` para o usuário importar (ver Calendar). |
| `HttpError 403: SERVICE_DISABLED` (ex.: `sheets.googleapis.com`) | The API is off for the user's project. Don't stop: for creating/formatting a spreadsheet, build an `.xlsx` with `openpyxl` and upload it through the Drive API with `mimeType=application/vnd.google-apps.spreadsheet` (see Sheets section). Enable the API only if the task truly needs `batchUpdate`/`values` calls, and ask the user to click the activation URL that came in the error. |
| `ModuleNotFoundError` | Run `$GSETUP --install-deps` |
| `ERROR: Run this script in the Hermes environment` from `setup.py --check` | The script imports the `hermes` package. Any Python that has `googleapiclient` + `google.oauth2` works for `google_api.py` and `gmail_draft.py` once `HERMES_HOME` is exported — pick the interpreter from a Hermes-managed venv (`$LOCALAPPDATA/hermes/installs/*/environments/*/venv/Scripts/python.exe` on Windows) and do not read this error as "not authenticated". |
| Advanced Protection blocks auth | Workspace admin must allowlist the OAuth client ID |
| `--auth-code` responde `invalid_grant (Bad Request)` | O código chegou errado ou expirou, não é falha de credencial. O pendente continua válido: gere URL nova com `--auth-url` e peça o **texto** colado (Ctrl+L → Ctrl+C), não screenshot. Duas variantes do mesmo código lido de imagem não valem a tentativa — peça o texto. |
| Browser blocks port 1 ("Esse endereço tem restrição") | Firefox/browsers block port 1 by default. The address bar still contains `code=...`; copy the full redirected URL from the address bar — but prefer the loopback capture recipe in "Adicionar um escopo novo", which receives the code without any copying. |

## Revoking Access

```bash
$GSETUP --revoke
```
