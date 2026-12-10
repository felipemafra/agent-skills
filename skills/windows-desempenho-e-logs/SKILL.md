---
name: windows-desempenho-e-logs
description: "Analisar logs e performance do Windows e propor melhorias."
version: 1.0.0
author: Hermes Agent
license: MIT
platforms: [windows]
metadata:
  hermes:
    tags: [windows, logs, event-log, desempenho, performance, limpeza, outlook, diagnostico]
---

# Desempenho e logs do Windows

## When to Use

"Analise os logs deste computador, verifique a performance e proponha melhorias", máquina "pesada"
sem sintoma nomeado, decisão de limpar disco, ou pedido para executar as melhorias propostas.

Para RAM/autostart especificamente: skill `windows-memoria-e-autostart`. Para driver/dispositivo com
problema: `windows-dispositivos-drivers`. Esta skill é o **tronco**: coletar saúde, cruzar, ranquear
por ganho × risco, executar o barato e nomear o bloqueio do resto.

## Regras sempre válidas

- **Saúde primeiro, otimização depois.** Se o log está limpo e o disco tem folga, diga "está saudável"
  com o número que prova. Inventar achado para parecer útil é o pior resultado possível.
- **Coleta em blocos paralelos, cada bloco é um `.ps1`.** Um script gigante estoura o timeout e leva
  embora tudo que não foi escrito. `write_file` + `powershell -NoProfile -ExecutionPolicy Bypass -File
  "C:/.../x.ps1"`; nunca `-Command` pelo bash (come `$_`, `$env:` e barras).
- **Diagnóstico não autoriza mudança.** Apresente a tabela de melhorias ordenada por ganho/risco e
  execute só o que ele avalizar; o resto fica nomeado ("precisa de admin", "precisa do OEM").
- **Todo total declarado é reconferido** e todo "feito" é releitura do alvo (`Test-Path`, versão,
  espaço livre) — não o comando ter rodado sem erro.
- **Relate em tabela achado → evidência (ID do evento/arquivo/versão) → impacto**, com a ação
  separada em "executado" e "bloqueado, por quê".

## Passo 1 — Inventário (uma chamada)

Uptime (`LastBootUpTime`), CPU (`Win32_Processor`), disco por volume (`Win32_LogicalDisk
DriveType=3` → Size/FreeSpace), RAM (`TotalVisibleMemorySize`/`FreePhysicalMemory`), e top 15 por
working set + top 10 por CPU acumulada de `Get-Process`.

Uptime curto muda a leitura: 30 min de máquina ligada não tem histórico de vazamento para acusar.

## Passo 2 — Eventos que importam

```powershell
Get-WinEvent -FilterHashtable @{LogName=@('System','Application'); Level=1,2;
  StartTime=(Get-Date).AddDays(-7)} | Select TimeCreated,Id,ProviderName,Message
```

| ID / origem | Significa |
|---|---|
| Kernel-Power **41** + EventLog **6008** | desligamento sujo (queda de energia, travamento) |
| WER-SystemErrorReporting **1001** | bugcheck: traz o código (`0x…`) e o driver citado |
| Service Control Manager **7031/7034** | serviço morrendo; **7031** = SCM vai reiniciar sozinho |
| DistributedCOM **10010** | servidor COM não registrou no tempo; resolver o CLSID antes de culpar |
| NETLOGON **5719** | sem sessão segura com o DC no logon — cosmético em máquina com logon em cache |
| Application Hang **1002** | app travou (Outlook/SystemSettings são os suspeitos usuais) |
| WindowsUpdateClient **20** | falha de instalação (`0x80073D02` = pacote Store preso) |

Agrupar por `ProviderName` — `Group-Object` em `LevelDisplayName` lança
"não pode encontrar o arquivo especificado" no PowerShell em pt-BR.

## Passo 3 — Bugcheck, se houver

`Get-WinEvent -FilterHashtable @{LogName='System'; ProviderName='Microsoft-Windows-WER-SystemErrorReporting'}`
→ código, driver citado e caminho do dump. Cruzar com `Get-ChildItem C:\Windows\Minidump` e
`MEMORY.DMP` (3 GB típicos). Um bugcheck isolado em dias ≠ instabilidade; relate a data e o driver e
proponha monitorar. Driver de virtualização (`vfpext.sys` = Hyper-V) não se desinstala: WSL/podman
dependem dele, e a ação é atualizar chipset (skill de drivers).

## Passo 4 — Espaço e gordura recuperável

Medir, não estimar: `$env:TEMP`, `C:\Windows\MEMORY.DMP`, `WinSxS`, `AppData\Local` (as pastas
maiores), pasta do usuário. Limpeza de Temp: apagar o que tem `LastWriteTime` > 1 h, contando o que
ficou travado, e somar o liberado em GB ("9.937 MB → 1.082 MB").

Limpeza de baixo risco (Temp, dump já analisado) pode ser oferecida junto com o resto; `MEMORY.DMP`
e `WinSxS` (`DISM /Online /Cleanup-Image /StartComponentCleanup`) exigem admin.

## Passo 5 — Melhorias que costumam pagar

1. **RAM**: navegador duplicado + WebView2 hospedeiros + Teams/WhatsApp; Memory Compression > 1 GB é
   o sintoma de pressão. Detalhe e receita em `windows-memoria-e-autostart`.
2. **Autostart**: DCOM 10010 recorrente quase sempre é o atalho "Enviar para o OneNote" (CLSID
   `LiveCapture COM Server` → `onenotecapture.exe`); tirar o atalho da pasta Startup mata o erro.
3. **Drivers**: ver `windows-dispositivos-drivers` (ponto de restauração + catálogo + `pnputil`).
4. **Outlook**: OST grande + travamentos → reduzir cache local (ver abaixo).
5. **Agente de inventário** (GLPI, OEM): se a versão instalada é a última release upstream, **não há
   o que atualizar** — confira antes de prometer update; o 7031 passa a ser observação.

### Cache do Outlook em 6 meses (sem GPO no caminho)

```powershell
$hk = 'HKCU:\Software\Microsoft\Office\16.0\Outlook\Cached Mode'
New-Item -Path $hk -Force | Out-Null
Set-ItemProperty $hk -Name 'SyncWindowSetting' -Value 6 -Type DWord      # 6 meses
Set-ItemProperty $hk -Name 'SyncWindowSettingDays' -Value 182 -Type DWord
```

Checar antes se existe `HKCU\Software\Policies\Microsoft\Office\16.0\Outlook\Cached Mode` (política
vence e a chave do usuário fica sem efeito). Aplicar com o Outlook fechado; vale no próximo start e o
OST só encolhe depois do resync — diga isso em vez de prometer GB na hora. O dado antigo continua no
servidor, então é reversível.

## Passo 6 — Apps WebView2, Widgets e Copilot

Muitos `msedgewebview2.exe` não é vazamento: cada app WebView2 abre ~7 processos (browser, GPU, rede,
áudio, storage, renderer, crashpad). Conte **por dono**, nunca pelo número bruto:

```powershell
# cadeia de pai até um processo que não seja msedgewebview2.exe
# + --user-data-dir e --type= na CommandLine
```

Devolva tabela dono → processos → MB. Os donos típicos: `olk.exe` (novo Outlook),
`WhatsApp.Root.exe`, `ms-teams.exe`, `SearchHost.exe` (busca/widgets). O número de processos só cai
fechando o app; nenhum ajuste transforma a árvore em um processo.

**Valores de barra de tarefas e `HKCU\Software\Policies` podem recusar escrita mesmo elevado**
(`TaskbarDa`, `TurnOffWindowsCopilot`), com ACL da chave dando FullControl — a proteção é no valor ou
na chave Policies. Não insista por script: o caminho é a UI de Configurações (o broker do shell tem o
direito) ou Intune/TIC. Diga isso em vez de repetir a tentativa com UAC.

**App Copilot** é Win32 (`copilotapp.exe` + `copilotapphost.exe`), lançado **pelo explorer.exe** — não
há Run, RunOnce ou tarefa agendada para desligar. Desinstalação:
`copilot_setup.exe --uninstall --mscopilot --channel=stable --system-level --force-uninstall` elevado;
verifique entrada de desinstalação + pasta ausentes (o exitcode pode ser != 0 e a remoção ter
funcionado). Sobras: `AppData\Local\Microsoft\Copilot` (~150 MB de perfil) e cópias do binário em
`C:\Program Files (x86)\Microsoft\EdgeCore\<versão>\` — o Copilot viaja com o Edge, então ele pode
voltar numa atualização; avise em vez de prometer que não volta.

## Pitfalls

- **O 6008 carrega no texto a hora do desligamento anterior, não a do evento.** Um 6008 gravado dia 26
  pode descrever o desligamento do dia 19. Leia a mensagem, não só `TimeCreated`.
- **`Get-StorageReliabilityCounter`/SMART volta vazio** em disco que o Windows enxerga como SCSI ou
  virtualizado. Nesse caso a afirmação correta é "SMART não exposto pelo WMI" — nunca "disco saudável".
- **`Get-MpPreference` (exclusões do Defender) exige admin** ("Must be an administrator to view
  exclusions"); não conte com isso na coleta padrão.
- **Inicialização Rápida (`HiberbootEnabled=1`) faz "Desligar" não aplicar atualização pendente**: se
  `PendingFileRenameOperations` existe, a orientação é **Reiniciar**, não desligar.
- **Não confunda boot lento com log sujo**: o intervalo real é 1074 (desligamento) → 6005 (log
  iniciado). Ruído de NETLOGON/DCOM no boot não implica lentidão.
- **Reduza cache do Outlook e aumente memória livre conferindo `Memory Compression`**: ele caindo
  (1.087 → 700 MB) é prova de alívio de pressão; o `FreePhysicalMemory` sozinho oscila demais.
- **Ganho de espaço se declara por pasta, não por "liberou X GB"**: apagar 149 MB e ver o volume subir
  2,4 GB significa que outras coisas saíram junto — diga o que foi medido.
- **Cada subsistema tem sua skill**: antes de escrever aqui sobre autostart ou driver, veja se a lição
  pertence a `windows-memoria-e-autostart` / `windows-dispositivos-drivers` e ponha lá.
