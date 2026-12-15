#Requires -Version 5.1
#Requires -RunAsAdministrator
<#
.SYNOPSIS
Render the shared cloud-init bootstrap and package it as a NoCloud seed VHDX (label CIDATA).
.DESCRIPTION
Substitutes exactly the eight contract placeholders (D12), writes user-data (UTF-8, no BOM)
and meta-data with a fresh instance-id, and builds a FAT seed VHDX. Secrets and machine
values are parameters, never stored in the repo. Seed output is local-only (infra/seed).
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$VmName,
    [Parameter(Mandatory)][string]$Timezone,
    [Parameter(Mandatory)][string]$OperatorUsername,
    [Parameter(Mandatory)][string]$SshPublicKeyPath,
    [Parameter(Mandatory)][string]$TailscaleAuthKey,
    [int]$SwapGB = 4,
    [int]$MinVcpu = 2,
    [int]$MinRamGB = 4,
    [int]$MinDiskGB = 40,
    [string]$TemplatePath = (Join-Path $PSScriptRoot '..\cloud-init\user-data.yml'),
    [string]$SeedPath
)
$ErrorActionPreference = 'Stop'
if (-not $SeedPath) { $SeedPath = Join-Path $PSScriptRoot "..\seed\$VmName-seed.vhdx" }
if ($SwapGB -lt 2) { throw 'SwapGB below the 2 GB floor.' }
if ($MinVcpu -lt 2 -or $MinRamGB -lt 4 -or $MinDiskGB -lt 40) { throw 'Spec floors below the minimum (2 vCPU / 4 GB / 40 GB).' }
if ($Timezone -match '\s') { throw 'Timezone must be a single IANA value, e.g. Australia/Adelaide.' }
$key = (Get-Content -LiteralPath $SshPublicKeyPath -Raw).Trim()
if ($key -notmatch '^ssh-ed25519 ') { throw 'SSH public key must be ed25519.' }
if ($TailscaleAuthKey -notmatch '^tskey-') { throw 'Tailscale auth key must start with tskey-; use a single-use, short-lived key.' }

$rendered = Get-Content -LiteralPath $TemplatePath -Raw
$map = [ordered]@{
    timezone                 = $Timezone
    operator_username        = $OperatorUsername
    ssh_authorized_keys_json = (ConvertTo-Json @($key) -Compress)
    tailscale_auth_key       = $TailscaleAuthKey
    swap_size_gb             = $SwapGB
    min_vcpu                 = $MinVcpu
    min_ram_gb               = $MinRamGB
    min_disk_gb              = $MinDiskGB
}
foreach ($k in $map.Keys) { $rendered = $rendered.Replace('${' + $k + '}', [string]$map[$k]) }
if ($rendered -match '\$\{[a-z_]+\}') { throw 'Unsubstituted contract placeholder remains; refusing to build seed.' }

$seedDir = Split-Path -Parent $SeedPath
New-Item -ItemType Directory -Path $seedDir -Force | Out-Null
$work = Join-Path $seedDir "$VmName-seedwork"
New-Item -ItemType Directory -Path $work -Force | Out-Null
$utf8NoBom = New-Object System.Text.UTF8Encoding($false)
[System.IO.File]::WriteAllText((Join-Path $work 'user-data'), $rendered, $utf8NoBom)
$meta = "instance-id: $VmName-$([guid]::NewGuid())`nlocal-hostname: $VmName`n"
[System.IO.File]::WriteAllText((Join-Path $work 'meta-data'), $meta, $utf8NoBom)

if (Test-Path -LiteralPath $SeedPath) { Dismount-VHD -Path $SeedPath -ErrorAction SilentlyContinue; Remove-Item -LiteralPath $SeedPath -Force }
New-VHD -Path $SeedPath -SizeBytes 32MB -Dynamic | Out-Null
$disk = Mount-VHD -Path $SeedPath -Passthru | Get-Disk
$disk | Initialize-Disk -PartitionStyle MBR
$part = $disk | New-Partition -UseMaximumSize -AssignDriveLetter
$deadline = (Get-Date).AddSeconds(30)
while (-not $part.DriveLetter -and (Get-Date) -lt $deadline) { Start-Sleep -Milliseconds 500; $part = $part | Get-Partition }
if (-not $part.DriveLetter) { throw 'Seed partition did not receive a drive letter.' }
Format-Volume -Partition $part -FileSystem FAT -NewFileSystemLabel 'CIDATA' -Confirm:$false | Out-Null
$root = "$($part.DriveLetter):\"
Copy-Item (Join-Path $work 'user-data') -Destination $root
Copy-Item (Join-Path $work 'meta-data') -Destination $root
Dismount-VHD -Path $SeedPath
Remove-Item -LiteralPath $work -Recurse -Force
Write-Output "seed: $SeedPath"
