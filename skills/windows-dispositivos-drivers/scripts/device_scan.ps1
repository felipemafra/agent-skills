param(
  [string]$Match = '',
  [int]$Days = 14
)
# Coleta de estado de dispositivo PnP. Nao altera nada.
$ErrorActionPreference = 'SilentlyContinue'

Write-Output '===== 1. Dispositivos com erro (ConfigManagerErrorCode != 0) ====='
Get-CimInstance Win32_PnPEntity | Where-Object { $_.ConfigManagerErrorCode -ne 0 } |
  Select-Object Name,ConfigManagerErrorCode,Status,DeviceID | Format-Table -AutoSize | Out-String -Width 220

if (-not $Match) { Write-Output "`nInforme -Match '<trecho do nome ou InstanceId>' para detalhar um dispositivo."; return }

Write-Output "===== 2. Candidatos para '$Match' ====="
$devs = Get-PnpDevice | Where-Object { $_.FriendlyName -match $Match -or $_.InstanceId -match $Match }
$devs | Select-Object Status,Class,FriendlyName,InstanceId | Format-Table -AutoSize | Out-String -Width 220

Write-Output '===== 3. Detalhe de cada candidato ====='
foreach ($d in $devs) {
  Write-Output "`n--- $($d.InstanceId)"
  $d | Format-List Status,Problem,ProblemDescription | Out-String
  foreach ($k in 'DEVPKEY_Device_ProblemCode','DEVPKEY_Device_Service','DEVPKEY_Device_DriverVersion',
                 'DEVPKEY_Device_DriverProvider','DEVPKEY_Device_ConfigFlags','DEVPKEY_Device_Parent',
                 'DEVPKEY_Device_IsPresent') {
    $v = Get-PnpDeviceProperty -InstanceId $d.InstanceId -KeyName $k
    if ($v) { '{0} = {1}' -f $k, $v.Data }
  }
}

Write-Output "`n===== 4. Filhos (por DEVPKEY_Device_Parent) ====="
Get-PnpDevice | ForEach-Object {
  $parent = (Get-PnpDeviceProperty -InstanceId $_.InstanceId -KeyName 'DEVPKEY_Device_Parent').Data
  if ($parent -match $Match) { [pscustomobject]@{ Status = $_.Status; Name = $_.FriendlyName; Parent = $parent; InstanceId = $_.InstanceId } }
} | Format-Table -AutoSize | Out-String -Width 240

Write-Output "===== 5. Erros no log System ($Days dias) ====="
Get-WinEvent -FilterHashtable @{LogName='System'; Level=1,2,3; StartTime=(Get-Date).AddDays(-$Days)} -MaxEvents 300 |
  Where-Object { $_.ProviderName -match 'Kernel-PnP|HID|i8042|ACPI|WudfRd|DriverFrameworks' } |
  Select-Object TimeCreated,LevelDisplayName,ProviderName,Id,Message | Format-List | Out-String -Width 240

Write-Output "===== 6. Eventos de configuracao PnP para '$Match' ====="
Get-WinEvent -FilterHashtable @{LogName='Microsoft-Windows-Kernel-PnP/Configuration'; StartTime=(Get-Date).AddDays(-$Days)} -MaxEvents 3000 |
  Where-Object { $_.Message -match $Match } |
  Select-Object TimeCreated,Id,LevelDisplayName,Message | Format-List | Out-String -Width 240

Write-Output '===== 7. Atualizacoes recentes ====='
Get-HotFix | Sort-Object InstalledOn -Descending | Select-Object -First 8 HotFixID,InstalledOn | Format-Table -AutoSize | Out-String
