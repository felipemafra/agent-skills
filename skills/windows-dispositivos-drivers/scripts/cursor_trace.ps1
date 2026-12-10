param(
  [int]$Seconds = 120,
  [string]$LogPath = "$env:TEMP\cursor_trace.log",
  [int]$IntervalMs = 300
)
# Sonda funcional: grava a posicao do cursor e resume posicoes distintas.
# Uso: rodar em background, pedir ao usuario para deslizar o dedo, ler o log.
Add-Type -AssemblyName System.Windows.Forms
Set-Content -Path $LogPath -Value "start $(Get-Date -Format s)" -Encoding UTF8
$end = (Get-Date).AddSeconds($Seconds)
while ((Get-Date) -lt $end) {
  $p = [System.Windows.Forms.Cursor]::Position
  "$((Get-Date).ToString('HH:mm:ss.fff')) $($p.X) $($p.Y)" | Out-File -FilePath $LogPath -Append -Encoding UTF8
  Start-Sleep -Milliseconds $IntervalMs
}
$samples = Get-Content $LogPath | Select-Object -Skip 1
$distinct = $samples | ForEach-Object { ($_ -split ' ')[1..2] -join ',' } | Select-Object -Unique
"amostras: $($samples.Count) | posicoes distintas: $($distinct.Count)" | Out-File -FilePath $LogPath -Append -Encoding UTF8
Write-Output "amostras: $($samples.Count) | posicoes distintas: $($distinct.Count) | log: $LogPath"
