#Requires -Version 7
[CmdletBinding()]
param([string]$PythonExe)

$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $false

function Invoke-Checked {
    param([string]$Program, [string[]]$Arguments)
    & $Program @Arguments
    if ($LASTEXITCODE -ne 0) { throw "Command failed ($LASTEXITCODE): $Program" }
}

Push-Location -LiteralPath $PSScriptRoot
try {
    $python = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
    $venv = Join-Path $PSScriptRoot '.venv'
    if (Test-Path -LiteralPath $venv) {
        if ((Get-Item -LiteralPath $venv -Force).Attributes -band [IO.FileAttributes]::ReparsePoint) {
            throw 'Refusing a linked virtual environment.'
        }
    }
    if (-not (Test-Path -LiteralPath $python -PathType Leaf)) {
        if ($PythonExe) {
            $base = (Get-Command $PythonExe -CommandType Application -ErrorAction Stop | Select-Object -First 1).Source
            $prefix = @()
        } else {
            $base = (Get-Command py -CommandType Application -ErrorAction Stop | Select-Object -First 1).Source
            $prefix = @('-3')
        }
        Invoke-Checked $base ($prefix + @('-c', 'import sys; assert sys.version_info >= (3, 12), "Python 3.12+ required"'))
        Invoke-Checked $base ($prefix + @('-m', 'venv', '.venv'))
    }
    Invoke-Checked $python @('-c', 'import sys; assert sys.version_info >= (3, 12) and sys.prefix != sys.base_prefix, "Python 3.12+ venv required"')
    Invoke-Checked $python @('-m', 'pip', 'install', '-r', 'requirements-dev.txt')
    Invoke-Checked $python @('-m', 'pip', 'install', '-e', '.')
    Write-Host "Environment ready: $python"
} finally {
    Pop-Location
}
