[CmdletBinding()]
param([string]$Package, [string]$Config)
$ErrorActionPreference = 'Stop'
$reportLensArguments = @()
if ($Package) { $reportLensArguments = @($Package) }
elseif ($Config) { $reportLensArguments = @('--config', $Config) }
& (Join-Path $PSScriptRoot 'Start-ReportLens.cmd') @reportLensArguments
exit $LASTEXITCODE
