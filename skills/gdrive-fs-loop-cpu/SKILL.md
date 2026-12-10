---
name: gdrive-fs-loop-cpu
description: "Drive FS com CPU alta: achar o arquivo em loop e destravar."
version: 1.0.0
author: Hermes Agent
license: MIT
platforms: [windows]
metadata:
  hermes:
    tags: [windows, google-drive, drivefs, cpu, sync, desempenho]
---

# Google Drive FS com consumo de CPU constante

## When to Use

"O Google Drive está comendo CPU", máquina lenta com `GoogleDriveFS.exe`/`msedgewebview2` do Drive
entre os primeiros, sync que nunca termina, ou pedido para investigar o Drive depois de uma limpeza
de autostart.

## Passo 1 — atribuir o consumo ao processo certo

`Get-Process GoogleDriveFS` só mostra parte: a interface é um **WebView2 por app**. Some os dois:

```powershell
# CPU média desde o início = melhor que instântaneo para "gira em falso"
Get-Process GoogleDriveFS | Select-Object Id,@{n='MB';e={[math]::Round($_.PrivateMemorySize64/1MB)}},@{n='CPU_s';e={[math]::Round($_.CPU,1)}},StartTime
Get-CimInstance Win32_Process -Filter "Name='msedgewebview2.exe'" | Where-Object { $_.CommandLine -match 'DriveFS' }
```

CPU acumulada ÷ tempo de vida dá a taxa real; delta de 30 s só depois disso, porque rajadas de
inicialização enganam. Numa medição real o processo principal tinha 18% de um núcleo **contínuo** e
os webviews 317 s + 210 s acumulados.

## Passo 2 — ler o log, não o gerenciador de tarefas

`%LOCALAPPDATA%\Google\DriveFS\Logs\drive_fs.txt` (rotativo, um por sessão). Procurar:

```powershell
$l = Get-Content "$env:LOCALAPPDATA\Google\DriveFS\Logs\drive_fs.txt"
$l | Select-String 'CANCELLED|Failure writing output|Could not resolve host|FetchCloudChangeIds'
$l | Select-String 'Range=bytes=' | Select-Object -Last 5     # revela o arquivo problemático
$l | Select-String 'error|Content-Range' | Select-Object -Last 3
```

Assinatura do loop de arquivo corrompido: `content-range=bytes X-Y/TOTAL` + `Failure writing output
destination` + `reader: CANCELLED` repetidos, sempre com o **mesmo TOTAL**. Esse TOTAL é o tamanho
exato do arquivo — achar com
`Get-ChildItem '<caminho_do_meu_drive>' -Recurse -File -Filter '*.tar' | Where-Object { $_.Length -eq TOTAL }` (ex.: `G:\Meu Drive` ou `G:\My Drive`).

## Passo 3 — descartar o que não é

Checar e dizer explicitamente que foi checado: fila (`operation_queue_size: 0`,
`change_ids_up_to_date: true` no `sync_engine activity state`), tamanho do cache
(`%LOCALAPPDATA%\Google\DriveFS` ≈ centenas de MB é normal), espaço em disco, eventos de disco no
log do Sistema, e a **versão do Drive pelo `LastWriteTime` do binário** — a numeração do Drive NÃO
acompanha a do Chrome (Drive 134 em 2026 é normal); julgar por data de instalação, nunca por "está
24 versões atrás do Chrome".

## Passo 3.5 — Espelhamento x streaming antes de culpar arquivo

Medir isto ANTES de perseguir arquivo isolado, porque muda todo o diagnóstico:

```powershell
Get-ChildItem '<caminho_do_meu_drive>' -Recurse -File -Force -ErrorAction SilentlyContinue |
  Select-Object -First 40 | Group-Object { $_.Attributes.ToString() } | Select-Object Count,Name
```

- Tudo `Normal` → **espelhamento**: arquivos são cópias reais. Aí compare o tamanho do conteúdo
  (`(Get-ChildItem '<caminho_do_meu_drive>' -Recurse -File | Measure-Object Length -Sum).Sum`) com o espaço
  livre. Conteúdo maior que o livre = espelhamento **impossível de concluir**: `Failure writing output
  to destination` + retentativa eterna é consequência, e nenhum ajuste por arquivo resolve.
- Presença de `RecallOnDataAccess` → streaming (placeholders), cache pequeno em
  `%LOCALAPPDATA%\Google\DriveFS` e o volume reporta o tamanho da nuvem.

Em espelhamento **não existe verbo "Liberar espaço"** no menu do arquivo (nem no Explorer nem via
`Shell.Application` → `item.Verbs()`): não há placeholder para desidratar. O ajuste é na política, em
Preferências → opções de sincronização de Meu Drive (streaming ou espelhar só pastas escolhidas).
Mudança de política altera o comportamento dele — perguntar antes, sempre.

## DNS: `netsh` primeiro

`netsh interface ipv4 set dnsservers name="Wi-Fi" source=static address=<gw> register=primary` resolve
mais direto que `Set-DnsClientServerAddress` (que exige elevação e não mostra o estado DHCP anterior).
Conferir com `netsh interface ipv4 show config name="Wi-Fi"`: servidor de outra sub-rede na lista,
mesmo respondendo a consulta direta, causa `Could not resolve host` intermitente e retentativas.

## Passo 4.6 — Trocar espelhamento por streaming (o conserto que funciona)

Drive FS → engrenagem → Preferências → aba **Google Drive** → opção *Transferência de arquivos por
streaming*. A troca é aplicada na hora (não precisa Save) e persiste; conferir reabrindo Preferências.
Depois disso o espaço só é devolvido limpando o cache: engrenagem → **Arquivos off-line** → botão
**Limpar cache**. Medir antes/depois com `Get-Volume` — numa medição real: 34,8 GB de cache → 0 byte,
e C: 167,5 → 201,7 GB livres.

**Nunca reativar "Espelhamento de arquivos" para escolher pastas quando o conteúdo é maior que o disco
livre** — ele aplica na hora e tenta baixar tudo (risco de encher o disco). O caminho seguro é manter
streaming e marcar pasta a pasta como *Disponível off-line* (botão direito no item; o próprio painel
ensina), ou usar a seleção de pastas do espelhamento só se o total couber com folga.

**O verbo "Disponível off-line" não é acionável por automação**: não aparece em `Shell.Application` →
`Verbs()`, `InvokeVerb('<nome>')` retorna sem erro e sem efeito, e o menu legado ("Mostrar mais
opções" / Shift+F10) não abre com clique/tecla sintética no Windows 11 porque o foco volta para o
o agente. Entregar essa parte como instrução ao usuário (2 cliques por pasta) em vez de insistir.

## Pitfalls

- **Atributo de arquivo não indica o modo no Drive FS.** Arquivos em cache aparecem como `Normal`
  mesmo em streaming; `RecallOnDataAccess` não aparece. O indicador confiável é o painel *Arquivos
  off-line* (off-line vs cache em bytes) e o espaço livre real — não `Get-ChildItem -Attributes`.
- **`powercfg`/UI e shell: cada troca de modo precisa de prova numérica** (bytes de cache, GB livres,
  amostra de atributos), porque a UI mostra o rádio selecionado mesmo quando nada foi aplicado ainda.

1. **Liberar espaço / "disponível somente online"** no arquivo (contexto do Explorador, em G:): tira a
   obrigação de manter a cópia local, normalmente encerra o loop sem apagar nada.
2. **Esvaziar cache do Drive** (Preferências → Cache): força revalidação.
3. **Mover para fora da árvore sincronizada** (pasta não espelhada ou "Outros computadores").
4. **Apagar** — só com ordem explícita; é backup dele.

Confirmar o efeito medindo de novo o delta de CPU do processo principal — não pela sensação.

## Pitfalls

- **`content_cache` pode não existir** em `%LOCALAPPDATA%\Google\DriveFS`; não conclua cache
  corrompido sem medir o total da pasta.
- **Atributo `Normal` em arquivo do mount = materializado localmente.** Se ele tem o tamanho cheio
  **e** o Drive re-baixa faixas, é cópia local inconsistente: o conserto é soltar a cópia, não
  reinstalar o Drive.
- **DNS de sub-redes diferentes no mesmo Wi-Fi** (`Resolve-DnsName` ok, mas `Could not resolve host`
  intermitente no log) gera `UNAVAILABLE_WHILE_OFFLINE` e retentativas. Conferir
  `Get-DnsClientServerAddress` contra o IP da máquina e remover o servidor morto.
- **Remover a tarefa de usuário do GoogleUpdater tira atualização de Chrome/Drive.** Se fizer isso numa
  limpeza de autostart, diga na hora e ofereça restaurar — segurança vale mais que 1% no boot.
  Receita de restauração (3 peças): (1) valor `GoogleUpdaterTaskUser<versao>` em `HKCU\...\Run` =
  `"<LOCALAPPDATA>\Google\GoogleUpdater\<versao>\updater.exe" --wake` + flag `02` em
  `StartupApproved\Run`; (2) tarefa em `\GoogleUser\GoogleUpdater\` — `schtasks /create` falha com «não
  pode encontrar o caminho» mesmo com a pasta existente; usar `Register-ScheduledTask -TaskPath
  '\GoogleUser\GoogleUpdater\' -Trigger (New-ScheduledTaskTrigger -AtLogOn)`; (3) serviços
  `GoogleUpdaterService*`/`GoogleUpdaterInternalService*` em Automatic + `Start-Service` (elevado).
  Prova: `schtasks /run` e `Get-ScheduledTaskInfo` com `LastTaskResult = 0`. Os serviços voltam a
  `Stopped` sozinhos quando ociosos — normal, não é falha.
- **Automatizar a UI do Drive (WebView2):** clique por elemento funciona em background, mas itens de
  menu de contexto e comandos em primeiro plano falham quando o agente
  reaparece na frente. Fazer `SetForegroundWindow` no hwnd do Drive via `Add-Type` + `user32.dll`
  antes do clique. A janela "Preferências do Google Drive" é um **hwnd separado** — listar janelas de
  novo depois de abrir; ela pode estar aberta mesmo quando o clique parece não ter feito nada.
- **Não culpe o Drive FS por consumo de boot**: nos primeiros ~20 min após ligar ele enumera 45 mil
  arquivos e carrega a UI; isso é esperado. O defeito é o que continua depois.
