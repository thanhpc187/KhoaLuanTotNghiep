[CmdletBinding()]
param([switch]$Run)
$ErrorActionPreference = 'Stop'
$python = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
$scriptPath = Join-Path $PSScriptRoot 'scripts\run_benign_v4.py'
$opts = @('-I', '-B', '-X', 'utf8', $scriptPath)
if ($Run) { $opts += '--run' }
& $python @opts
if ($LASTEXITCODE -ne 0) { Write-Warning "V4 stopped ($LASTEXITCODE). No automatic retry." }
