# Touchpad HID (Precision/Goodix/ELAN/Synaptics) no Windows 11

## Identificar a tecnologia antes de qualquer reparo

`Get-PnpDevice -Class HIDClass | Where-Object { $_.FriendlyName -match 'I2C|touch|Precision|Pad' }`

| InstanceId | Significado |
|---|---|
| `ACPI\VEN_xxxx` + nome "Dispositivo HID I2C" | touchpad no barramento I2C (driver in-box `hidi2c`) |
| `HID\VEN_xxxx&COL0n\...` | as collections HID expostas por ele |
| `ACPI\DLL0xxx` "Mouse compatível com PS/2", Status Unknown | nó fantasma de hotkey do OEM; ignore |

`VEN_27C6` = Goodix; `VEN_04F3` = ELAN; `VEN_06CB` = Synaptics. O pai do nó I2C é o controlador
Intel Serial IO (`PCI\VEN_8086&DEV_51E9` em Alder Lake) — se ele estiver com problema, o touchpad
inteiro não existe.

Árvore esperada de um I2C HID: COL01 mouse, COL02 teclado de toque, COL03 *Microsoft Input
Configuration Device*, COL04 vendor. **Faltando a collection de Precision Touchpad**, o Windows cai em
modo mouse legado: o ponteiro funciona, gestos não. Não confundir esse modo com "quebrado".

## Chaves que desligam o touchpad por software

```powershell
Get-ItemProperty 'HKCU:\Software\Microsoft\Windows\CurrentVersion\PrecisionTouchPad\Status'  # Enabled=1
Get-ItemProperty 'HKCU:\Software\Microsoft\Windows\CurrentVersion\PrecisionTouchPad'          # LeaveOnWithMouse, TapsEnabled, ScrollDirection
```

`Enabled=0` é o toggle "Touchpad" das Configurações; `LeaveOnWithMouse=0` desliga o pad quando há
mouse externo plugado (checar se existe `HID\VID_046D...` — mouse Logitech conectado é o gatilho).
Chave de política: `HKLM\SOFTWARE\Policies\Microsoft\Windows\PrecisionTouchPad`.

Filtro de terceiro fantasma na classe Mouse aparece em
`HKLM\SYSTEM\CurrentControlSet\Control\Class\{4d36e96f-e325-11ce-bfc1-08002be10318}\UpperFilters`
(esperado: `mouclass`).

## Escada específica quando enumera mas não move

1. `Disable-PnpDevice`/`Enable-PnpDevice` no `ACPI\VEN_xxxx\...` + `pnputil /scan-devices`.
2. `pnputil /remove-device "ACPI\VEN_xxxx\..."` + `/scan-devices` → reescreve o descritor vindo do
   firmware; as collections voltam com instância nova (`&1&`).
3. **Cold boot / reset de EC** (usuário executa): desligar, desconectar carregador e mouse externo,
   segurar power 20–30 s, religar **sem tocar no pad** até o Windows terminar de carregar. Um simples
   reiniciar não reseta o controlador embarcado — é por isso que costuma ser o passo que resolve.
4. **Firmware do touchpad pelo site do OEM.** Dell documenta "Goodix touchpad has no cursor movement"
   (KB 000197493) com resolução = atualizar o *Dell Touchpad Firmware* (V06+). Conferir se o pacote
   existe instalado: `Get-PnpDevice -Class Firmware` e a lista de desinstalação
   (`HKLM\...\Uninstall\*` filtrando `Dell|Touchpad|Goodix`) — ausência do pacote é sinal de que
   nunca foi aplicado.
5. Teste de hardware: Dell F12 → Diagnostics (ePSA) → *HID-compliant touch pad*; ou SupportAssist →
   Support → Test my hardware. Alternativa Linux live com `xinput list` separa SO de hardware sem
   instalar nada.
6. Físico: flat/ribbon solto e **bateria inflada** empurrando o touchpad (checar antes de condenar o
   módulo; inflada é risco de segurança).

## Sonda de movimento

`scripts/cursor_trace.ps1 -Seconds 120` grava `HH:mm:ss.fff X Y` a cada 300 ms e resume posições
distintas. Rode em background, peça ao usuário para deslizar o dedo, leia o log. Cursor
imóvel com dispositivo `CM_PROB_NONE` é a assinatura de "nenhum pacote chegando pelo barramento".

## Veredito típico deste sintoma

Nó presente + `CM_PROB_NONE` + `hidi2c` carregado + zero eventos em
`Microsoft-Windows-Kernel-PnP/Configuration` + nenhum flag `Disable` + sonda imóvel ⇒ não é Windows.
Fechar dizendo que o reparo de software foi aplicado e não resolveu, e que o caminho é cold boot →
firmware OEM → ePSA → assistência, sem prometer conserto de driver.
