#Requires -Version 5.1
#Requires -RunAsAdministrator
<#
.SYNOPSIS
Provision the next free RPDW Hyper-V VM, gated on bootstrap confirmation (KVP pool 1).
.DESCRIPTION
Defaults to the Recommended specification (D8): 4 vCPU, 8 GB static RAM, 64 GB disk, 4 GB
encrypted swap. Validates host capacity and spec floors before creating anything; copies
and resizes the OS disk; builds the seed; creates a Gen2 VM with the Ubuntu Secure Boot
template; re-grants the per-VM SID ACE; starts the VM; waits for rpdw_bootstrap; then
hot-adds the management NIC. Base image, auth key, timezone, operator and key path are
parameters — never hardcoded. Transcript is local-only (infra/logs).
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$BaseVhdxPath,
    [Parameter(Mandatory)][string]$SwitchName,
    [Parameter(Mandatory)][string]$Timezone,
    [Parameter(Mandatory)][string]$OperatorUsername,
    [Parameter(Mandatory)][string]$SshPublicKeyPath,
    [Parameter(Mandatory)][string]$TailscaleAuthKey,
    [string]$ManagementSwitchName,
    [int]$VcpuCount = 4,
    [int]$MemoryGB = 8,
    [int]$DiskGB = 64,
    [int]$SwapGB = 4,
    [string]$VmRoot = 'C:\HyperV\RPDW',
    [int]$BootstrapTimeoutMinutes = 20
)
$ErrorActionPreference = 'Stop'

function Invoke-Native {
    param([Parameter(Mandatory)][scriptblock]$Command)
    $prev = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    try { & $Command 2>&1 | ForEach-Object { "$_" } } finally { $ErrorActionPreference = $prev }
    if ($LASTEXITCODE -ne 0) { throw "native command failed ($LASTEXITCODE): $Command" }
}

if ($VcpuCount -lt 2 -or $MemoryGB -lt 4 -or $DiskGB -lt 40 -or $SwapGB -lt 2) {
    throw 'Below the minimum specification (2 vCPU / 4 GB RAM / 40 GB disk / 2 GB swap).'
}
if (-not (Test-Path -LiteralPath $BaseVhdxPath)) { throw "Base VHDX not found: $BaseVhdxPath" }
$os = Get-CimInstance Win32_OperatingSystem
$freeGB = [math]::Round($os.FreePhysicalMemory / 1MB, 1)
if ($freeGB -lt ($MemoryGB + 2)) { throw "Host free RAM $freeGB GB insufficient for $MemoryGB GB VM plus headroom." }
$cs = Get-CimInstance Win32_ComputerSystem
if ($cs.NumberOfLogicalProcessors -lt $VcpuCount) { throw 'Host logical processors below the requested vCPU count.' }
$drive = (Split-Path -Qualifier $VmRoot).TrimEnd(':')
$vol = Get-Volume -DriveLetter $drive
if ($vol.SizeRemaining -lt ($DiskGB * 1GB)) { throw "Volume $drive free space below the $DiskGB GB disk size." }

$VmName = $null
for ($i = 1; $i -le 99; $i++) {
    $candidate = 'RPDW-VM-{0:D2}' -f $i
    if (-not (Get-VM -Name $candidate -ErrorAction SilentlyContinue)) { $VmName = $candidate; break }
}
if (-not $VmName) { throw 'No free RPDW-VM-NN name in 01..99.' }

New-Item -ItemType Directory -Path $VmRoot -Force | Out-Null
$logDir = Join-Path $PSScriptRoot '..\logs'
New-Item -ItemType Directory -Path $logDir -Force | Out-Null
Start-Transcript -Path (Join-Path $logDir "$VmName-provision.log") | Out-Null
try {
    $osDisk = Join-Path $VmRoot "$VmName-os.vhdx"
    Copy-Item -LiteralPath $BaseVhdxPath -Destination $osDisk
    Resize-VHD -Path $osDisk -SizeBytes ($DiskGB * 1GB)

    $seedOut = & (Join-Path $PSScriptRoot 'build-seed.ps1') -VmName $VmName -Timezone $Timezone `
        -OperatorUsername $OperatorUsername -SshPublicKeyPath $SshPublicKeyPath `
        -TailscaleAuthKey $TailscaleAuthKey -SwapGB $SwapGB -MinDiskGB $DiskGB
    $seedPath = ("$seedOut" -replace '^seed: ', '')

    New-VM -Name $VmName -Generation 2 -MemoryStartupBytes ($MemoryGB * 1GB) -VHDPath $osDisk -SwitchName $SwitchName -Path $VmRoot | Out-Null
    Set-VMMemory -VMName $VmName -DynamicMemoryEnabled $false
    Set-VMProcessor -VMName $VmName -Count $VcpuCount
    Set-VMFirmware -VMName $VmName -EnableSecureBoot On -SecureBootTemplate 'MicrosoftUEFICertificateAuthority'
    Add-VMHardDiskDrive -VMName $VmName -Path $seedPath

    $vmId = (Get-VM -Name $VmName).Id
    Invoke-Native { icacls $osDisk /grant "NT VIRTUAL MACHINE\$($vmId):(F)" }
    Invoke-Native { icacls $seedPath /grant "NT VIRTUAL MACHINE\$($vmId):(F)" }
    Start-VM -Name $VmName

    Write-Output "Waiting for rpdw_bootstrap KVP (timeout $BootstrapTimeoutMinutes min)..."
    $deadline = (Get-Date).AddMinutes($BootstrapTimeoutMinutes)
    $status = $null
    while ((Get-Date) -lt $deadline) {
        $cim = Get-CimInstance -Namespace root\virtualization\v2 -ClassName Msvm_ComputerSystem -Filter "ElementName='$VmName'"
        $kvp = Get-CimAssociatedInstance -InputObject $cim -ResultClassName 'Msvm_KvpExchangeComponent'
        foreach ($item in @($kvp.GuestExchangeItems)) {
            $x = [xml]$item
            $name = ($x.INSTANCE.PROPERTY | Where-Object { $_.NAME -eq 'Name' }).VALUE
            $data = ($x.INSTANCE.PROPERTY | Where-Object { $_.NAME -eq 'Data' }).VALUE
            if ($name -eq 'rpdw_bootstrap') { $status = $data }
        }
        if ($status) { break }
        Start-Sleep -Seconds 15
    }
    if ($status -ne 'ok') {
        throw "Bootstrap not confirmed (status='$status'). If still installing, wait and re-check; or read 'ip -4 addr' from the Hyper-V console and use the tailnet name. 'failed' means the in-guest spec check rejected the VM."
    }
    $mgmtSwitch = if ($ManagementSwitchName) { $ManagementSwitchName } else { $SwitchName }
    Add-VMNetworkAdapter -VMName $VmName -SwitchName $mgmtSwitch -Name 'management'
    Write-Output "$VmName provisioned: bootstrap ok, management NIC hot-added."
    Write-Output "Next: ssh $OperatorUsername@$VmName (tailnet); forward: ssh -N -L 1433:127.0.0.1:1433 $OperatorUsername@$VmName"
}
finally { Stop-Transcript | Out-Null }
