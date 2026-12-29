---
name: browser-automacao-cdp
description: "Automatizar navegador real via CDP pelo terminal."
version: 1.0.0
author: Hermes Agent
license: MIT
platforms: [windows, macos, linux]
metadata:
  hermes:
    tags: [browser, cdp, chromium, edge, cli, npm-global]
    category: desktop
    related_skills: [computer-use]
---

# Automação de navegador real por CDP (`browser-cdp`)

## When to Use

Quando o pedido exige o Chromium **real** com os cookies/logins do usuário, ou dados que só o
navegador entrega: `console`, `network`, `cookies`, `storage`, `insights`, `lighthouse`, `pdf`,
`dom`, `screenshot`, `pick`. Um comando por ação, saída texto/JSON, sem dirigir UI.

Só fala com Chrome/Edge/Brave. O Firefox padrão do usuário não é alvo.

## Passo 1 — Instalar e achar o binário

```bash
npm install -g browser-cdp      # binário cai no dir global do node que o Hermes usa
which browser-cdp                # ~/AppData/Local/hermes/tools/node-*/browser-cdp
```

O pacote tem caminhos fixos de Linux (`/usr/bin/google-chrome`, `/usr/bin/microsoft-edge`). No
Windows, localizar o executável real — o Edge costuma existir só em `Program Files (x86)`:

```bash
ls '/c/Program Files (x86)/Microsoft/Edge/Application/msedge.exe' \
   '/c/Program Files/Google/Chrome/Application/chrome.exe'
```

## Passo 2 — Fixar `BROWSER_PATH` uma vez

O terminal do Hermes é git-bash, não PowerShell: escrever em `~/.bashrc` (criar se não existir).

```bash
export BROWSER=edge
export BROWSER_PATH='C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe'
alias bcdp-start='browser-cdp start edge --isolated'
```

Uso: `source ~/.bashrc && bcdp-start`.

## Passo 3 — Sempre `--isolated`

Sem `--isolated` o pacote usa o profile real e o Edge sai antes de abrir a porta — o `spawn` é
`detached` com `stdio:"ignore"`, então o único sintoma é `Failed to connect ... on port 9222` e
`ECONNREFUSED` nos comandos seguintes, sem mensagem de erro do browser. Com `--isolated` o profile
vai para `$HOME/.cache/browser-cdp/<browser>` e a conexão fecha.

## Passo 4 — Provar de ponta a ponta (uma execução só)

```bash
browser-cdp nav https://example.com
browser-cdp eval 'document.title'          # -> Example Domain
browser-cdp dom | head -c 200
browser-cdp screenshot                     # imprime o caminho do PNG
netstat -ano | grep ':9222 '
browser-cdp close
```

`cookies export --json` devolve `[]` com o profile isolado limpo — não é falha.

## App Electron (Hermes desktop) por CDP

Inspecionar o DOM real do app empacotado (medir `getBoundingClientRect`, atributos de estado, grid computado) sem tocar na sessão do usuário:

1. **Não dá para ligar CDP numa instância já aberta** — a flag só vale no launch. Copiar a pasta inteira `apps/desktop/release/win-unpacked` para `$TMPDIR/scratch/app2` e subir a cópia com `HERMES_HOME=<scratch>/home` + `--user-data-dir=<scratch>/ud` + `--remote-debugging-port=9444` usando `terminal(background=true)` (sem `&`, sem `nohup` — o tool recusa backgrounding).
2. Esperar ~15 s e provar com `curl -s http://127.0.0.1:9444/json/list`; só então falar CDP.
3. Falar CDP sem instalar nada: **Node >= 22 tem `WebSocket` global** (`pip install websocket-client` é desnecessário). Usar `scripts/cdp-node.js` — `node cdp-node.js "<expr JS>"` devolve o valor de `Runtime.evaluate` com `returnByValue`.
4. Ao terminar, matar só a cópia: `Get-CimInstance Win32_Process -Filter "Name='Hermes.exe'"` filtrado por `ExecutablePath -like '*scratch*app2*'`, e apagar `app2/ ud/ home/`.

### Pitfalls do caminho

- **O `app.asar` pode ser stub** (~200 KB) com o renderer real em `app.asar.unpacked/dist/assets/main-*.js|css`: grepar só o asar e concluir "a UI nova não está no build" é falso negativo. Grepar `app.asar.unpacked/dist`.
- **Janela em background não recebe input**: `execCommand('insertText')` devolve `false` e `Input.insertText` não insere nada. Para exercitar observers de conteúdo, escrever no DOM (`ed.innerHTML='...'`) e despachar `ed.dispatchEvent(new InputEvent('input',{bubbles:true}))` — é o mesmo caminho de um rascunho restaurado/programático.
- **Diagnóstico de layout sai de CSS computado, não de olhômetro**: no mesmo `evaluate`, devolver `getComputedStyle(el).gridTemplateAreas/gridTemplateColumns` + `getBoundingClientRect` de body, field e editor, e o atributo de estado (`data-expanded`, `data-empty`). Largura estreita num card largo pode ser coluna de grid (lane de controles), não limite de `max-width` do editor.
- **Reproduzir no clone não prova o caso do usuário**: se o clone faz o comportamento certo, a diferença é estado/render da sessão dele — dizer isso explicitamente em vez de inventar causa.

### Captura e leitura da tela

- Captura de uma janela específica no Windows: P/Invoke `GetWindowRect` + `SetForegroundWindow` + `CopyFromScreen` em script PowerShell chamado por `powershell -NoProfile -File` (imprime `rect` e o caminho do PNG).
- `vision_analyze` **carrega a imagem no contexto** e não devolve laudo: quem descreve é você. Usar `region=[x1,y1,x2,y2]` para recortar/zoomar em vez de repetir a chamada inteira.
- Medir geometria sem IA: PIL/numpy para achar bandas de tinta/cor por linha-coluna; cor de borda/divisória entre painéis revela o grid sem precisar de DOM.
- **Página inteira (não só a viewport):** `Page.captureScreenshot(captureBeyondViewport=True)` na aba e confira `Page.getLayoutMetrics` (o `cssContentSize` diz a altura real). É a prova de layout antes de entregar um PDF/documento renderizado: arquivo grande ou texto extraído não provam que a página está legível.

## Pitfalls

- **`eval` não aceita aspas aninhadas vindas do bash**: `'… "…" …'` estoura parse error dentro do
  evaluate. Mandar expressão simples (`document.title`, `location.href`); para JS maior, escrever o
  script e extrair por `dom`/`screenshot` em vez de espremer tudo numa linha de shell.
- **Isolar o browser antes de culpar o pacote**: provar o binário direto com
  `powershell -NoProfile -Command "Start-Process -FilePath 'C:\...\msedge.exe' -ArgumentList '--remote-debugging-port=9223','--user-data-dir=C:\...\Temp\cdp-test','about:blank'"`
  e conferir `curl -s http://127.0.0.1:9223/json/version`. Respondendo ali, o defeito é do wrapper
  (profile/porta), não do Edge.
- **Porta 9222 é única no host**: se outra instância CDP já estiver de pé, `DEBUG_PORT=9333` antes do
  `start` e nos comandos seguintes.
- **Mundos isolados por frame não veem as variáveis JS da página.** `Page.createIsolatedWorld` (e
  qualquer `Runtime.evaluate` com `contextId`) compartilha o **DOM**, não o `window`: o global da página
  volta `typeof ... === 'undefined'` e função dela dá `ReferenceError` — parece página não carregada. Ler
  DOM pelo mundo isolado é o caminho bom; para **chamar ou ler global da página**, injete um `<script>` e
  devolva o resultado por atributo de DOM (o DOM é compartilhado):
  `const s=document.createElement('script'); s.textContent="document.body.setAttribute('data-x',JSON.stringify(...))"; document.documentElement.appendChild(s); s.remove();`
  e então `document.body.getAttribute('data-x')`. Dentro de um iframe, o script roda no mundo principal
  **daquele** frame — é a saída quando o frame não tem contexto main-world acessível.
- **Página que chama `window.print()` no load congela o renderer.** Navegar até uma view de impressão
  assim deixa todo `js()`/`Page.enable` seguinte em `TimeoutError` (o cliente espera resposta que nunca
  vem) e o `Page.printToPDF` responde `Page is already being printed` — o problema é a página, não o CDP.
  Neutralize antes de navegar com `Page.addScriptToEvaluateOnNewDocument(source='window.print=function(){};')`
  ou, melhor, pegue o HTML por `fetch` e renderize fora do navegador.
- **`&` não funciona no terminal do Hermes** (o tool recusa backgrounding): laçar o browser com
  `Start-Process`/`browser-cdp start`, nunca com `cmd &`.
- **`close` encerra o browser do CDP**; `msedgewebview2.exe` na máquina é outro processo e não deve
  ser morto.
