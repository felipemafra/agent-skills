---
name: windows-dispositivos-drivers
description: "Diagnosticar e reparar dispositivo/driver PnP no Windows."
version: 1.0.0
author: Hermes Agent
license: MIT
platforms: [windows]
metadata:
  hermes:
    tags: [windows, pnp, driver, device-manager, hid, touchpad, usb, hardware]
---

# Dispositivo e driver (PnP) no Windows

## When to Use

"O touchpad/teclado/webcam/USB parou de responder", "analise os logs e conserte", ícone amarelo no
Gerenciador de Dispositivos, periférico que existe mas não funciona, dispositivo que sumiu depois de
uma atualização do Windows.

O pedido "analise e **repare**" autoriza reparo reversível de dispositivo (restart de nó, remover e
reenumerar). **Não** autoriza reiniciar/reiniciar a máquina, trocar driver de terceiro nem desabilitar
serviço — isso derruba trabalho dele e precisa de aval explícito.

## Regras sempre válidas

- **Todo PowerShell vai em `.ps1` escrito com `write_file` e executado com `-File`.** `powershell -Command`
  pelo bash do MSYS come `$_`, `$env:` e barras invertidas e devolve erro de cmdlet inexistente
  (`Where-Object { /c/Windows/System32.FriendlyName ... }`). Não tente escapar; escreva arquivo.
- **Coletar estado não é diagnosticar.** O primeiro script só coleta (status, código de problema,
  árvore, chaves, eventos). Conclusão vem depois de cruzar as leituras.
- **Toda alteração precisa de sonda pós-reparo.** "Dispositivo OK no gerenciador" não é prova de que
  o dado chega. Sem sonda funcional, não anuncie que consertou.
- **Ponto de parada explícito:** camada de software limpa (nó presente, `CM_PROB_NONE`, driver carregando,
  zero eventos PnP de falha) + funcionalidade ausente = **firmware/EC ou hardware**. Aí pare de mexer
  em driver e diga isso — insistir em reinstalação é teatro e queima a confiança dele.
- **Elevação perde stdout e o log precisa cair em caminho legível pelo usuário comum.**
  `Start-Process powershell -Verb RunAs -ArgumentList '-File',<script> -Wait` roda em outro processo
  (outra conta, se ele autenticar com credencial de suporte) e com `-Wait` o wrapper sai com 0 mesmo
  que o script elevado falhe. Regras: gravar log em **`%TEMP%\agent_scratch\*.log`**
  (não em `C:\Windows\Temp`, cuja ACL impede reler com token comum), usar `-PassThru` e checar
  `.ExitCode`, e **confirmar o efeito no alvo** (`Test-Path`, versão de driver) em vez de confiar no
  log.
- **Credencial nunca entra no chat.** Se ele oferecer "coloca a senha aqui", recuse e use o UAC:
  `Start-Process -Verb RunAs` abre o prompt do Windows e **ele digita ali** (inclusive com outra conta
  admin, ex.: `admsuporte`). O script elevado deve registrar em log quem executou
  (`WindowsIdentity::GetCurrent().Name`) para provar qual conta fez a mudança.

## Passo 1 — Achar o culpado

`scripts/device_scan.ps1 -Match 'touchpad|VEN_27C6'` faz o bloco inicial. Em resumo:

```powershell
Get-CimInstance Win32_PnPEntity | Where-Object { $_.ConfigManagerErrorCode -ne 0 } |
  Select-Object Name,ConfigManagerErrorCode,Status,DeviceID
Get-PnpDevice -Class 'HIDClass','Mouse','System' | Where-Object { $_.FriendlyName -match '<termo>' }
```

`ConfigManagerErrorCode` de uma vez só acha todos os dispositivos com problema — mais rápido que olhar
classe por classe. Códigos que importam: `0` OK, `10` não inicia, `22` desabilitado, `28` sem driver,
`43` falhou depois de iniciar.

## Passo 2 — Ler o dispositivo, não só o status

```powershell
$d = Get-PnpDevice -InstanceId '<InstanceId>'
$d | Format-List Status,Problem,ProblemDescription,InstanceId
foreach ($k in 'DEVPKEY_Device_ProblemCode','DEVPKEY_Device_Service','DEVPKEY_Device_DriverVersion',
               'DEVPKEY_Device_ConfigFlags','DEVPKEY_Device_Parent') {
  (Get-PnpDeviceProperty -InstanceId '<InstanceId>' -KeyName $k).Data
}
```

Depois, a **árvore**: achar os filhos comparando `DEVPKEY_Device_Parent`. Um nó pai saudável com
fila de filhos faltando diz onde quebrou (ex.: I2C HID presente mas sem a collection de touchpad).

`Status = Unknown` em `Get-PnpDevice` costuma ser nó fantasma/não iniciado — não é o defeito.

## Passo 3 — Estado lógico e configuração

Status OK não significa habilitado no uso. Conferir as chaves que desligam por software:

- flags `Disable` em `HKLM\SYSTEM\CurrentControlSet\Enum\<classe>\<id>\<inst>\Device Parameters`;
- `UpperFilters`/`LowerFilters` da classe em `...\Control\Class\{GUID}` (filtro de terceiro removido
  ou fantasma explica dispositivo "OK" que não entrega nada);
- chaves próprias do recurso (ver `references/hid-touchpad.md` para o caso do touchpad);
- `Get-Service` do serviço do dispositivo (`hidi2c`, `HidUsb`, `mshidkmdf`…) — `Manual` rodando é normal.

## Passo 4 — Quando quebrou

```powershell
Get-WinEvent -FilterHashtable @{LogName='Microsoft-Windows-Kernel-PnP/Configuration';
  StartTime=(Get-Date).AddDays(-14)} | Where-Object { $_.Message -match '<id do dispositivo>' }
Get-HotFix | Sort-Object InstalledOn -Descending | Select-Object -First 8
Select-String -Path "$env:windir\INF\setupapi.dev.log" -Pattern '>>>  \[Device Install' | Select-Object -Last 30
```

Zero eventos de configuração para o dispositivo em duas semanas é informação forte: o Windows nunca
viu falha de driver, então o defeito não está na pilha do SO. `setupapi.dev.log` e `Get-HotFix`
delimitam a janela (atualização, driver novo) para correlacionar com a data que ele relata.

## Passo 5 — Sonda funcional decisiva

Antes e depois de cada reparo, medir a grandeza afetada em vez de perguntar "funcionou?" no escuro:

- ponteiro/touchpad: `scripts/cursor_trace.ps1 -Seconds 120` (posições distintas no log provam movimento);
- teclado: captura de tecla; USB: `Get-PnpDevice` do nó + teste de leitura real.

Rode a sonda em `background=true`, pergunte por `clarify` ("deslize o dedo agora…") e leia o log
depois. O usuário é o sensor que a máquina não expõe; a sonda impede que a resposta dele seja
interpretada à mão.

## Passo 6 — Escada de reparo

Do menos ao mais invasivo, parando na primeira que devolver função — sempre com sonda depois:

1. `Disable-PnpDevice` → `Enable-PnpDevice` (mesmo `-InstanceId`) + `pnputil /scan-devices`.
2. `pnputil /remove-device "<InstanceId>"` + `/scan-devices`: força o firmware a reentregar o
   descritor e cria instâncias novas (`&1&`). Reversível; se o scan não trouxer de volta, um reboot traz.
3. **Cold boot / reset de EC** — só o usuário executa: desligar (não reiniciar), desconectar
   carregador e periféricos, segurar o power 20–30 s, religar sem tocar no dispositivo durante o boot.
   Passo mais eficaz quando o nó enumera e não entrega dados. **Confirmado como desempate**: touchpad
   Goodix I2C (Vostro 3520, `ACPI\VEN_27C6`) que enumerava limpo e não movia o cursor voltou a
   funcionar com o cold boot, depois de restart de nó e remoção/reenumeração não resolverem nada.
   Quando isso acontece, dizer que a causa foi estado do controlador embarcado e orientar repetir o
   procedimento se voltar — não vender como "driver reinstalado resolveu".
4. Firmware do componente pelo site do fabricante (o OEM documenta o sintoma por modelo).
5. Teste de hardware do firmware da máquina (Dell: F12 → Diagnostics/ePSA; SupportAssist → Test my
   hardware). Falha aqui = físico, e a conversa vira garantia/assistência.
6. Inspeção física: flat/cabo, e **bateria inflada** empurrando o conjunto (é risco de segurança,
   não só defeito).

## Passo 7 — Atualizar driver de família (chipset, rede, áudio)

Pedido "atualize o driver X" é outra trilha: primeiro **ponto de restauração**, depois download,
instalação silenciosa e prova por versão. Receitas completas (ponto de restauração, contorno do
portal AMD, catálogo da Microsoft → `pnputil`, códigos de saída) em
`references/atualizacao-drivers-oem.md`.

Sempre válido nessa trilha:

- **Restore point antes de qualquer troca**: `Enable-ComputerRestore -Drive C:\`,
  `SystemRestorePointCreationFrequency=0` em `HKLM\SOFTWARE\Microsoft\Windows NT\CurrentVersion\SystemRestore`
  (senão o Windows aceita só 1 ponto/24 h) e `Checkpoint-Computer`. Confirmar pelo log elevado —
  `Get-ComputerRestorePoint` devolve vazio sem admin.
- **`ServerSelection=1` (`Microsoft.Update.Session`) para checar driver disponível sem admin**; zero
  resultados = o argumento "está tudo atualizado" agora tem prova.
- **Provar por versão antes/depois**, impressa no mesmo log, nó por nó — não pela GUI do instalador.
- **Em máquina de domínio/OEM nacional** (site do fabricante 404, sem pacote público), o caminho
  correto é o pacote oficial via garantia/TIC; diga isso em vez de empurrar driver genérico.
- **Depois, reiniciar**: instalador de chipset retorna exit code 2 quando pede reboot, mesmo sem
  chave `RebootPending` gravada — o efeito pleno é pós-reboot, então relate assim.

## Pitfalls

- **Antes de desabilitar um nó, confirmar que existe outro dispositivo de entrada ativo** (mouse USB
  ou teclado). Desabilitar o único apontador deixa a sessão inoperável e o reparo vira o problema.
- **`Disable`/`Remove`/`Enable-PnpDevice` exigem admin**: checar `IsInRole(Administrator)` primeiro;
  se falso, montar o script inteiro (idempotente, com log) e subir uma única vez por UAC — não pedir
  UAC várias vezes para comandos separados.
- **Remover o nó não "apaga" o dispositivo**: a enumeração vem do firmware. Se o rescan falhar, é
  reboot, não reinstalação de driver — diga isso antes de executar.
- **Não confundir "driver carrega" com "dado chega".** Barramento I2C/USB pode entregar o dispositivo
  enumerado e nenhum pacote de entrada; é exatamente esse o caso que engana.
- **Ignorar cegamente o fabricante custa tempo.** Antes de concluir "é hardware", procurar o KB do OEM
  pelo modelo: sintomas como "cursor não mexe" costumam ter firmware específico como causa conhecida.
- **Aviso `WUDFRd`/`0xC0000365` em outro dispositivo do mesmo fornecedor** é pista de pilha do
  fornecedor (comum em Goodix, ELAN), não a causa do dispositivo afetado. Registrar como observação.
- **Veredito honesto no fim:** o que foi feito, qual leitura provou o quê, o que sobrou para o usuário
  e o que isso descarta. Não fechar com "deve ter resolvido".
