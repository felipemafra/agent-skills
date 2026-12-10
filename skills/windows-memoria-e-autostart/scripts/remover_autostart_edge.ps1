# Remove de forma definitiva o carregamento invisivel do Edge (--no-startup-window).
# Faz backup, mata os processos, apaga a entrada de Run, desliga startup boost / background mode
# no Local State e PROVA que a entrada nao volta ao abrir o Edge.
# Uso: powershell -NoProfile -ExecutionPolicy Bypass -File remover_autostart_edge.ps1
$ErrorActionPreference = 'Continue'

$bkp = Join-Path $env:LOCALAPPDATA 'agent_backup\edge_autostart'
New-Item -ItemType Directory -Force -Path $bkp | Out-Null
$ls = Join-Path $env:LOCALAPPDATA 'Microsoft\Edge\User Data\Local State'
$run = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Run'

# 1. Backup
& reg.exe export 'HKCU\Software\Microsoft\Windows\CurrentVersion\Run' "$bkp\HKCU_Run_antes.reg" /y | Out-Null
if (Test-Path $ls) { Copy-Item $ls "$bkp\Local State.bak" -Force }
"backup em $bkp"

# 2. Encerra o Edge (sem isso ele reescreve o Local State ao sair)
$p = @(Get-Process msedge -ErrorAction SilentlyContinue)
"msedge antes: " + $p.Count + ' procs, ' + [math]::Round((($p | Measure-Object WS -Sum).Sum) / 1GB, 2) + ' GB'
$p | Stop-Process -Force -ErrorAction SilentlyContinue
Start-Sleep -Seconds 6
"msedge depois: " + @(Get-Process msedge -ErrorAction SilentlyContinue).Count

# 3. Remove a entrada de autostart (todas com o prefixo do Edge; o sufixo muda por instalacao)
(Get-Item $run).Property | Where-Object { $_ -like 'MicrosoftEdgeAutoLaunch*' } | ForEach-Object {
  Remove-ItemProperty -Path $run -Name $_
  "REMOVIDO: $_"
}

# 4. Politicas: so se a chave aceitar escrita (GPO costuma bloquear)
$pol = 'HKCU:\Software\Policies\Microsoft\Edge'
$polOk = $false
try {
  $k = [Microsoft.Win32.Registry]::CurrentUser.OpenSubKey('Software\Policies\Microsoft\Edge', $true)
  if ($k) { $k.Close(); $polOk = $true }
} catch { $polOk = $false }
if ($polOk) {
  New-ItemProperty -Path $pol -Name 'StartupBoostEnabled' -Value 0 -PropertyType DWord -Force | Out-Null
  New-ItemProperty -Path $pol -Name 'BackgroundModeEnabled' -Value 0 -PropertyType DWord -Force | Out-Null
  'POLITICA: StartupBoostEnabled=0 BackgroundModeEnabled=0'
} else {
  'POLITICA bloqueada por ACL/GPO (sem admin) -> usando o Local State'
  $py = @'
import json, sys, io
p = sys.argv[1]
d = json.load(io.open(p, encoding="utf-8"))
sb = d.get("startup_boost") if isinstance(d.get("startup_boost"), dict) else {}
sb["enabled"] = False
d["startup_boost"] = sb
bm = d.get("background_mode") if isinstance(d.get("background_mode"), dict) else {}
bm["enabled"] = False
d["background_mode"] = bm
io.open(p, "w", encoding="utf-8").write(json.dumps(d, ensure_ascii=False, separators=(",", ":")))
print("Local State: startup_boost.enabled=false background_mode.enabled=false")
'@
  $tmp = Join-Path $env:TEMP '_edge_ls.py'
  Set-Content -Path $tmp -Value $py -Encoding UTF8
  python $tmp $ls
  Remove-Item $tmp -Force -ErrorAction SilentlyContinue
}

# 5. Prova: abre sem janela, espera, confere, fecha
$exe = 'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe'
if (Test-Path $exe) {
  Start-Process $exe -ArgumentList '--no-startup-window' -ErrorAction SilentlyContinue
  Start-Sleep -Seconds 12
  'DURANTE o teste, entrada de autostart voltou? ' + [bool]((Get-Item $run).Property | Where-Object { $_ -like 'MicrosoftEdgeAutoLaunch*' })
  Get-Process msedge -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
  Start-Sleep -Seconds 6
  'DEPOIS do teste, entrada de autostart voltou? ' + [bool]((Get-Item $run).Property | Where-Object { $_ -like 'MicrosoftEdgeAutoLaunch*' })
} else { 'msedge.exe nao encontrado no caminho padrao' }

'RAM disponivel MB: ' + [math]::Round((Get-CimInstance Win32_PerfRawData_PerfOS_Memory).AvailableMBytes, 0)
