---
name: windows-memoria-e-autostart
description: "Diagnosticar RAM e enxugar autostart no Windows."
version: 1.0.0
author: Hermes Agent
license: MIT
platforms: [windows]
metadata:
  hermes:
    tags: [windows, memoria, ram, autostart, edge, webview2, desempenho]
---

# Memória e inicialização no Windows

## When to Use

"O que está consumindo tanta memória?", máquina que "sente" pesada, decidir se cabe um modelo local,
ou pedido para tirar um app da inicialização automática ("retira esse carregamento", "desativa o X no
boot").

**Pedido de correção nomeado — execute primeiro.** Quando ele já disse qual item remover, não abra
com diagnóstico e plano: remova, teste e relate em tabela. Diagnóstico completo só quando a pergunta
é "o que está consumindo".

## Passo 1 — Medir antes de opinar

Rodar `scripts/diagnostico_memoria.ps1` (PowerShell via `-File`). Ele devolve: soma de working set e
de memória privada, pools do kernel, cache, `AvailableMBytes`, commit x RAM física, pagefile e uptime,
mais os 12 grupos de processo que mais pesam.

Como ler o resultado — quatro leituras que decidem a conclusão:

| Sintoma | Significado |
|---|---|
| Soma de WS > RAM física | overcommit: o Windows já está paginando |
| `CacheBytes` < 500 MB | cache do sistema foi expulso; toda abertura de arquivo vai ao disco |
| Pools somando 2+ GB | acúmulo de uptime longo — só reboot devolve |
| Commit > RAM, pagefile em uso | confirma swap ativo; a máquina "trava" sem processo culpado |

`AvailableMBytes` (não `FreePhysicalMemory`) é o número para relatar ao usuário: o primeiro inclui
cache descartável, o segundo dá a impressão de que a máquina está no limite com 1 GB livre.

## Passo 2 — Achar o processo invisível

O maior consumidor costuma não ter janela. Cruzar a lista de janelas com a contagem de processos:

```powershell
Get-Process | Where-Object { $_.MainWindowTitle } | Select-Object Name,MainWindowTitle
Get-Process | Group-Object Name | Where-Object Count -gt 5 | Select-Object Name,Count
```

Exe com dezenas de processos e **nenhuma** janela = inicialização automática em segundo plano
(startup boost, background mode, autostart de sessão). É o ganho mais barato que existe.

WebView2 não compartilha memória entre apps: cada app hospedeiro sobe seu próprio conjunto de
processos. Para atribuir o consumo ao app certo, agrupar pelo argumento de linha de comando:

```powershell
Get-CimInstance Win32_Process -Filter "Name='msedgewebview2.exe'" | ForEach-Object {
  if ($_.CommandLine -match '--webview-exe-name=([^\s]+)') { $matches[1] }
} | Group-Object | Sort-Object Count -Descending
```

Outlook novo (`olk.exe`), Teams, WhatsApp e `SearchHost` costumam ser os hospedeiros — 5–6 processos
cada, ~2,7 GB com os três abertos.

## Passo 3 — Inventário da inicialização

`Get-CimInstance Win32_StartupCommand` cobre **HKCU/HKLM Run *e* a pasta Startup**. Usar só a chave
`Run` faz o relatório omitir entradas da pasta (foi assim que um `.bat` de pod continuou subindo sem
aparecer na lista). Para o estado oficial de habilitado/desabilitado, olhar também
`HKCU\...\Explorer\StartupApproved\Run`.

**Antes de caçar chave, descubra quem lança o processo.** `Get-CimInstance Win32_Process -Filter
"Name='x.exe'"` → `ParentProcessId` → `Get-CimInstance Win32_Process -Filter "ProcessId=<pai>"`.
Pai = `explorer.exe` sem entrada em `Run`/`RunOnce`/tarefa agendada/startup task = **não existe
interruptor de autostart** para desligar. Pare de procurar chave e diga isso; insistir em procurar
"o lugar certo" queima tempo e credibilidade.

## Passo 4 — Remover de forma definitiva

Apagar a entrada de `Run` **não basta** para produtos que se auto-registram (Edge, Chrome): eles
recriam a chave na próxima execução, porque quem a escreve é o *startup boost*.

Ordem que funciona:

1. Exportar backup: `reg export "HKCU\Software\Microsoft\Windows\CurrentVersion\Run" <bkp>\Run.reg /y`.
2. Encerrar todos os processos do app (sem isso ele reescreve o arquivo de estado ao sair).
3. Remover o valor de `Run`.
4. Desligar o mecanismo que o recria no arquivo de estado do próprio app.
5. **Provar**: abrir o app num modo sem janela, esperar ~12 s, verificar que a entrada não voltou
durante nem depois de fechar. Sem esse teste, "definitivo" é promessa, não fato.

Receita pronta do Edge em `scripts/remover_autostart_edge.ps1` (backup, remoção, `startup_boost` e
`background_mode` em `Local State`, teste de regressão).

## Passo 4.5 — O que sobrevive a "apagar a chave Run"

Três produtos testados na prática, cada um com um mecanismo diferente:

- **Chrome recria a entrada na hora.** Remover `GoogleChromeAutoLaunch_*` de `Run` e editar
  `background_mode.enabled=false` no `Preferences` (com o Chrome fechado) **não** impede a recriação —
  testado: a entrada volta em ~12 s ao abrir `chrome.exe --no-startup-window`. O que funciona é o
  estado do próprio Windows: `HKCU\...\Explorer\StartupApproved\Run\<nome>` = binário
  `03 00 00 00 00 00 00 00 00 00 00 00` (03 = desativada, 02 = ativa). A entrada pode continuar
  existindo em `Run` — o Windows não a executa no logon. Gravar `BackgroundModeEnabled` em
  `HKCU\Software\Policies\Google\Chrome` falhou silenciosamente (a chave não é criável sem admin).
- **Teams (novo, MSIX) tem dois gatilhos ao mesmo tempo**: valor `Teams` em `HKCU\...\Run` **e** a
  startup task empacotada em
  `HKCU\Software\Classes\Local Settings\Software\Microsoft\Windows\CurrentVersion\AppModel\SystemAppData\MSTeams_8wekyb3d8bbwe\TeamsTfwStartupTask`
  (`State=2` ativa, **`1` desativada pelo usuário**). Desligar só um dos dois deixa o app subindo no
  logon. Grave `StartupApproved\Run\Teams` = `03 00 …` **e** `State=1`, depois releia os dois valores —
  verificação é a releitura, não o comando ter rodado sem erro.
- **Copilot existe em duas formas, e a maioria dos tutoriais está desatualizada.** O pacote
  `Microsoft.MicrosoftOfficeHub` (`WebViewHostStartupId`) tem um lançador antigo, mas a versão atual é
  app Win32 próprio: `C:\Program Files (x86)\Microsoft\Copilot\Application\copilotapp.exe`
  (entrada "Copilot" no `Uninstall`). Ele **não** tem chave de autostart: é lançado direto pelo
  `explorer.exe` (conferido pelo pai do processo). Caminhos reais: política
  `HKCU\Software\Policies\Microsoft\Windows\WindowsCopilot` (`TurnOffWindowsCopilot=1`, sem admin) ou
  desinstalação (exige admin). Não anuncie "autostart desativado" quando só existe política — são
  mecanismos diferentes.
- **Agentes OEM (Dell SupportAssist/TechHub) voltam por dois caminhos**: serviço automático *e*
  tarefa agendada (`\Dell SupportAssistAgent AutoUpdate`). Zerar só o serviço não basta — desabilitar
  a tarefa (`schtasks /change /tn <nome> /disable`), depois matar os processos remanescentes.

### Modo de energia (Windows 11): não é CLI — é a tela, e você mesmo dirige

`powercfg` desta build não tem `/overlaySetAcValueIndex` (devolve "Parâmetros inválidos") e a chave
`HKLM\SYSTEM\CurrentControlSet\Control\Power\User\PowerSchemes` **nega escrita até para admin**
(ACL do SYSTEM, `reg add` → "Acesso negado"). Não devolva a tarefa pedindo o clique: ligue o
`computer_use` (skill `computer-use`) e faça — é 5 passos e não rouba o foco dele.

1. `Start-Process 'ms-settings:powersleep'`; capturar com **`pid` + `window_id`** do
   `ApplicationFrameHost` (captura só por `app=` falha com "requires both pid and window_id").
2. Clicar o botão de expandir da linha "Modo de Energia" (é `ExpandCollapse`; clicar no texto do
   valor não faz nada) e **re-capturar** — só depois de expandir existem os seletores.
3. `set_value` **é recusado** no `ComboBox` (sem ValuePattern): clicar o combo, re-capturar em `ax`
   e clicar o `ListItem` do modo desejado.
4. Rótulos não batem com a documentação: o modo máximo aparece como **"Desempenho Máximo"** e há
   **dois** seletores — "Conectado" (AC) e "Na bateria" (DC). Pedido "desempenho na tomada" = mudar
   só AC e deixar DC em Equilibrado (máximo fora da tomada só troca fluidez por descarga).
5. **Provar fora da UI**: `reg query "HKLM\SYSTEM\CurrentControlSet\Control\Power\User\PowerSchemes"
   /v ActiveOverlayAcPowerScheme` deve devolver `ded574b5-45a0-4f42-8737-46345c09c238`; ausência do
   valor DC = padrão equilibrado. Ao terminar, devolver o foco para a janela do agente/terminal.

Bateria saudável se mede pelo `powercfg /batteryreport`: capacidade projetada vs. capacidade de carga
total no HTML (ex.: 53.460 vs 49.140 mWh ≈ 8% de desgaste, normal).

## Pitfalls

- **`Get-ScheduledTask`, `Get-PhysicalDisk` e `Win32_StartupCommand` podem travar por minutos** (visto:
  script inteiro estourando 7 min sem saída). Usar `schtasks /query /fo csv /nh`, `Get-Volume` +
  `Win32_DiskDrive` para tamanho/tipo, e dividir a coleta em blocos que gravam log em arquivo —
  timeout mata o processo e leva junto tudo o que não foi escrito.
- **Não conclua "é duplicata" só pela lista do `Win32_StartupCommand`**: ele repete a mesma entrada
  várias vezes (três "GoogleDriveFS" na saída eram uma entrada só, confirmada nas chaves `Run`).
  Conte o que existe em cada hive (`HKCU`/`HKLM`/`WOW6432Node`/pasta Startup) antes de prometer
  dedupe — anunciar duplicata inexistente e depois corrigir queima credibilidade.
- **Contadores de performance têm nome localizado**: `Get-Counter '\Processor(_Total)\% Processor Time'`
  devolve vazio em pt-BR. Usar as classes neutras `Win32_PerfFormattedData_PerfOS_Processor.PercentProcessorTime`
  e `Win32_PerfFormattedData_Counters_ProcessorInformation.PercentofMaximumFrequency`.
- **Medir CPU por delta antes de acusar culpado**: snapshots de `Get-Process` em 20 s, `CPU` atual menos
  o anterior, e **descontar os próprios processos do agente**. Numa medição real 60% do consumo era o
  agente rodando o diagnóstico — relatar isso ao usuário, senão o número mente.
- **WebView2: atribuir por `--webview-exe-name=` na CommandLine**, e usar o delta de CPU para achar o
  hospedeiro que gira em falso (Google Drive FS consumindo ~60% de um núcleo parado é achado típico).
- **`BatteryStatus` do `Win32_Battery`**: `2` = na tomada, `1` = descarregando. Máquina em bateria com
  plano Equilibrado explica percepção de lentidão; conferir antes de propor otimização de software.

- **`HKCU\Software\Policies\Microsoft\Edge` pode existir e ainda assim ser inescrevível**: a ACL
  nega escrita ao usuário (gerida por GPO) e `OpenSubKey(..., $true)` lança `SecurityException`.
  Sem admin não há política; o caminho é o `Local State` do perfil, que é o mesmo que a tela
  *Configurações → Sistema → "Continuar executando extensões em segundo plano"* altera. Não anuncie
  "política aplicada" quando caiu no arquivo de estado — são mecanismos diferentes.
- **Testar acesso à chave antes de escrever nela.** Tentar `New-ItemProperty` direto custa um erro
  de permissão no meio do script e deixa a operação pela metade (entrada removida, política não
gravada). Checar `IsInRole(Administrator)` e abrir a chave em modo leitura primeiro.
- **Editar `Local State` com o app aberto é inútil**: ele mantém o JSON em memória e sobrescreve o
  arquivo no shutdown. Matar, esperar ~6 s, conferir contagem zero, só então editar.
- **Heredoc e `-Command` do bash comem `$_`, `$env:` e barras invertidas.** Escrever `.ps1` com
  `write_file` e rodar `powershell -NoProfile -ExecutionPolicy Bypass -File "C:/.../x.ps1"`.
- **Não prometer que a limpeza habilita LLM local.** Devolver 2–3 GB de RAM resolve a máquina, não o
  piso de contexto: um 7B exige dezenas de GB de KV cache em 64k e continua fora de alcance. Ver
  `local-llm-hardware-fit` antes de misturar os dois assuntos.
- **PowerShell elevado por `Start-Process -Verb RunAs` pode falhar silenciosamente** e o `-Wait`
  retorna como se tivesse rodado. Sempre `-PassThru` e checar `.ExitCode`, e validar a sintaxe do
  `.ps1` antes de subir: `[System.Management.Automation.PSParser]::Tokenize(...)` — um parêntese
  sobrando mata o script inteiro e nenhum log é gravado (parece problema de permissão).
- **Relatar em tabela culpado → processos → GB, com a ação ordenada por ganho e risco**, e dizer
  explicitamente o que não foi tocado. Ganho medido vale mais que adjetivo: `29 processos → 0`,
  `1.057 MB → 2.268 MB disponíveis`.
