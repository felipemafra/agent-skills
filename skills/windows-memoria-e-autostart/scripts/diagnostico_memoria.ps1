# Diagnostico de memoria e inicializacao no Windows (somente leitura).
# Uso: powershell -NoProfile -ExecutionPolicy Bypass -File diagnostico_memoria.ps1
$ErrorActionPreference = 'Continue'

$os = Get-CimInstance Win32_OperatingSystem
$m = Get-CimInstance Win32_PerfRawData_PerfOS_Memory
$ps = Get-Process
$ramGB = [math]::Round($os.TotalVisibleMemorySize / 1MB, 1)
$commitGB = [math]::Round(($os.TotalVirtualMemorySize - $os.FreeVirtualMemory) / 1MB, 1)
$pf = Get-CimInstance Win32_PageFileUsage

'=== RESUMO ==='
"RAM total GB      : $ramGB"
"Commit GB         : $commitGB"
"Disponivel MB     : " + [math]::Round($m.AvailableMBytes, 0)
"Em cache MB       : " + [math]::Round($m.CacheBytes / 1MB, 0)
"Pool paginado MB  : " + [math]::Round($m.PoolPagedBytes / 1MB, 0)
"Pool nao paginado : " + [math]::Round($m.PoolNonpagedBytes / 1MB, 0)
if ($pf) { "Pagefile MB       : " + ($pf.AllocatedBaseSize -join ',') + ' uso: ' + ($pf.CurrentUsage -join ',') }
"Uptime            : " + ((Get-Date) - $os.LastBootUpTime).ToString('d\d\ hh\hmm')
"Processos         : " + $ps.Count
"Soma WS GB        : " + [math]::Round((($ps | Measure-Object WS -Sum).Sum) / 1GB, 2)
"Soma privada GB   : " + [math]::Round((($ps | Measure-Object PrivateMemorySize64 -Sum).Sum) / 1GB, 2)

'=== TOP 15 GRUPOS (por memoria privada) ==='
$ps | Group-Object Name | ForEach-Object {
  [pscustomobject]@{
    Nome     = $_.Name
    Qtd      = $_.Count
    WS_GB    = [math]::Round((($_.Group | Measure-Object WS -Sum).Sum) / 1GB, 2)
    Priv_GB  = [math]::Round((($_.Group | Measure-Object PrivateMemorySize64 -Sum).Sum) / 1GB, 2)
  }
} | Sort-Object Priv_GB -Descending | Select-Object -First 15 | Format-Table -AutoSize

'=== APPS COM JANELA (o que esta realmente aberto) ==='
Get-Process | Where-Object { $_.MainWindowTitle } | Select-Object Name, MainWindowTitle | Format-Table -AutoSize

'=== PROCESSOS SEM JANELA SUSPEITOS (muitos procs, nenhuma janela) ==='
$semJanela = Get-Process | Where-Object { -not $_.MainWindowTitle }
$semJanela | Group-Object Name | Where-Object Count -ge 5 | ForEach-Object {
  $comJanela = @($_.Group | Where-Object { $_.MainWindowTitle }).Count
  if ($comJanela -eq 0) {
    [pscustomobject]@{
      Nome  = $_.Name
      Qtd   = $_.Count
      WS_GB = [math]::Round((($_.Group | Measure-Object WS -Sum).Sum) / 1GB, 2)
    }
  }
} | Sort-Object WS_GB -Descending | Format-Table -AutoSize

'=== WEBVIEW2 POR APP HOSPEDEIRO ==='
Get-CimInstance Win32_Process -Filter "Name='msedgewebview2.exe'" | ForEach-Object {
  if ($_.CommandLine -match '--webview-exe-name=([^\s]+)') { $matches[1] } else { 'desconhecido' }
} | Group-Object | Sort-Object Count -Descending | Format-Table Count, Name -AutoSize

'=== INICIALIZACAO (Run + pasta Startup) ==='
Get-CimInstance Win32_StartupCommand | Select-Object Name, Command, Location | Format-Table -AutoSize -Wrap

'=== ENTRADAS Run EM HKCU ==='
$run = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Run'
if (Test-Path $run) { (Get-Item $run).Property | ForEach-Object { '  ' + $_ + ' = ' + (Get-ItemProperty $run -Name $_).$_ } }

'=== StartupApproved (habilitado/desabilitado) ==='
$sa = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run'
if (Test-Path $sa) { (Get-Item $sa).Property | ForEach-Object { '  ' + $_ } }
