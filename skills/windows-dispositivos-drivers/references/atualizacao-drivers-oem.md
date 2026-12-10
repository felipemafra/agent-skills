# Atualizar driver de família no Windows (chipset, NIC, áudio)

Trilha separada do reparo de PnP: aqui o driver está funcionando, o pedido é subir de versão sem
quebrar a máquina. Ordem obrigatória: **ponto de restauração → inventário de versões → download →
instalação → prova por versão → reboot**.

## 1. Ponto de restauração (elevado)

```powershell
Enable-ComputerRestore -Drive "C:\"
Set-ItemProperty -Path 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion\SystemRestore' `
  -Name 'SystemRestorePointCreationFrequency' -Value 0 -Type DWord   # sem isso: 1 ponto/24h
Checkpoint-Computer -Description "Agent: antes de drivers X" -RestorePointType MODIFY_SETTINGS
Get-ComputerRestorePoint   # devolve vazio sem admin -> confiar no log elevado
```

Log do script elevado em `%TEMP%\elev_*.log` — `C:\Windows\Temp` não é
legível de volta com token comum (ACL), e isso parece "log não gravado".

## 2. O que o Windows Update oferece (sem admin)

```powershell
$s = New-Object -ComObject Microsoft.Update.Session
$s.CreateUpdateSearcher().ServerSelection = 1     # 1 = Microsoft Update
$s.CreateUpdateSearcher().Search("IsInstalled=0 and Type='Driver'").Updates | Select Title
```

Zero resultados é a resposta "não há driver por aqui" — em máquina gerida, isso é o normal.

## 3. Portal da AMD: link direto devolve HTML, não o .exe

`https://drivers.amd.com/drivers/amd_chipset_software_<versao>.exe` responde 302 e, com requisição
"crua", entrega uma página **"Download Not Complete"** (~160 KB de HTML) com HTTP 200 — `file`
revela HTML, não PE. O CDN exige cookie + referer da página do produto:

```bash
curl -s -c jar.txt -A "Mozilla/5.0" "https://www.amd.com/en/support/downloads/drivers.html/chipsets/am5/b650.html" -o /dev/null
curl -sL -b jar.txt -e "https://www.amd.com/en/support/downloads/drivers.html/chipsets/am5/b650.html" \
  -A "Mozilla/5.0 (Windows NT 10.0; Win64; x64)" -H "Accept: application/octet-stream,*/*" \
  -o chipset.exe "https://drivers.amd.com/drivers/amd_chipset_software_<versao>.exe"
file chipset.exe   # precisa dizer PE32 / Nullsoft Installer — se disser HTML, o contorno falhou
```

A página do chipset (AM5: `b650`, `a620`, `b850`…) publica revisão, tamanho e data — o pacote de
chipset é único para a família AM5 inteira, então não dependa de adivinhar o chipset exato da placa.

## 4. Catálogo da Microsoft → .cab → pnputil (NIC Realtek, Intel, etc.)

1. Achar o update em `https://www.catalog.update.microsoft.com/Search.aspx?q=<fabricante>+<classe>` e
   anotar o `updateid` da página `ScopedViewInline.aspx?updateid=<GUID>`.
2. O botão de download é um POST com JSON:

```bash
GID=<GUID>
BODY="updateIDs=[{\"size\":0,\"languages\":\"\",\"uidInfo\":\"$GID\",\"updateID\":\"$GID\"}]
&updateIDsBlockedForImport=&wsusApiPresent=&contentImport=&sku=&serverName=&ssl=&portNumber=&version="
curl -s -H "Content-Type: application/x-www-form-urlencoded" --data "$BODY" \
  "https://www.catalog.update.microsoft.com/DownloadDialog.aspx" -o dlg.html
grep -oE "https://[^\"]*\.(cab|msu)" dlg.html
```

   Não use a variável `UID` no bash: é *readonly* e o corpo sai vazio (erro silencioso, HTTP 200 com
   página de erro).
3. `expand.exe <pacote>.cab -F:* <pasta>` → saem `*.inf`, `*.cat`, `*.sys`; conferir
   `DriverVer = dd/mm/aaaa,versao` dentro do `.inf` antes de instalar.
4. Instalar (elevado) e provar:

```powershell
pnputil.exe /add-driver <pasta>\rt640x64.inf /install
Get-NetAdapter -Name 'Ethernet' | Select Status,LinkSpeed,DriverVersion   # releitura do alvo
(Get-CimInstance Win32_PnPSignedDriver | Where DeviceName -match 'Realtek PCIe GbE').DriverVersion
```

`pnputil` publica como `oemNN.inf`; atualização válida reinicializa o adaptador (contadores zeram —
não é regressão). Reversão: ponto de restauração ou "Reverter driver" no Gerenciador de Dispositivos.

## 5. Instalador de chipset AMD em silêncio

```powershell
$p = Start-Process -FilePath chipset.exe -ArgumentList '-INSTALL' -Wait -PassThru
$p.ExitCode   # 2 = concluiu pedindo reinício (normal); 0 = concluiu
```

Prova por versão dos nós, impressa antes e depois no mesmo log:

```powershell
Get-CimInstance Win32_PnPSignedDriver |
  Where-Object { $_.DeviceName -match 'AMD (GPIO|I2C|SMBUS|PSP|PCI)' } |
  Select DeviceName,DriverVersion,DriverDate
Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\*',
  'HKLM:\SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\*' |
  Where-Object { $_.DisplayName -match 'Chipset' } | Select DisplayName,DisplayVersion
```

Referência de leitura (Ryzen 8000G, 2026): GPIO `2.2.0.121 → 2.2.0.137`, I2C `1.2.0.99 → 1.2.0.133`,
SMBUS/PCI `2.0.0.20 → 2.0.0.29`, PSP `5.32 → 5.46` — todos mudam juntos quando o pacote entrou.

## 6. Fechamento

- Reinício: o chipset só vale pleno depois; `RebootPending` pode não estar gravado — relate pelo exit
  code e pelos nós atualizados.
- `ping <ip externo>` pode falhar por ICMP bloqueado no firewall corporativo: use DNS/HTTP como
  sonda de rede antes de anunciar "rede caiu".
- Áudio OEM: componentes de terceiro (Realtek Audio Effects etc.) não têm pacote público por modelo;
  se não houver origem oficial, declare não atualizado em vez de instalar genérico.
- Deixar os instaladores baixados em `scratch/drivers/` e dizer onde estão.
