#requires -Version 5.1
# Run directly in a visible local PowerShell tab. Runspace settings are unchanged.
[CmdletBinding()]
param(
    [Parameter(Mandatory=$true)][string] $Program,
    [string[]] $ProgramArgs = @(),
    [string] $PythonPath
)
$ErrorActionPreference = 'Stop'
if ($MyInvocation.InvocationName -eq '.' -or [Environment]::OSVersion.Platform -ne 'Win32NT' -or
    $ExecutionContext.SessionState.LanguageMode -ne 'FullLanguage' -or
    [Console]::IsInputRedirected -or [Console]::IsOutputRedirected -or [Console]::IsErrorRedirected) {
    throw 'Run directly in an approved local Windows PowerShell tab with interactive console handles.'
}
function Resolve-ConsolePilotFile([string] $Path) {
    if ($Path -notmatch '^[a-zA-Z]:[\\/]' -or $Path -notmatch '\.exe$') {
        throw 'Choose the full local path to an existing approved executable.'
    }
    $item = Get-Item -LiteralPath $Path -ErrorAction Stop
    if ($item.PSProvider.Name -ne 'FileSystem' -or $item.PSIsContainer -or $item.FullName.StartsWith('\\')) {
        throw 'Check the local file path.'
    }
    return $item.FullName
}
if (!$PythonPath) {
    $config = Get-Content -LiteralPath (Join-Path $PSScriptRoot 'runtime.json') -Raw -Encoding UTF8 | ConvertFrom-Json
    $PythonPath = $config.python
}
$python = Resolve-ConsolePilotFile $PythonPath
if ([IO.Path]::GetFileName($python) -ne 'python.exe') { throw 'Choose approved CPython 3.11+.' }
$childFile = Resolve-ConsolePilotFile $Program
foreach ($item in $ProgramArgs) {
    if ([string]::IsNullOrEmpty($item) -or $item -match '[\r\n"]') {
        throw 'Use simple, nonempty arguments without literal quotes or carriage returns for compatibility with Windows PowerShell.'
    }
}
Write-Host "Console Pilot Live 0.6.0 | Existing PowerShell $PID in $PWD. New nested program. Sharing OFF."
Write-Host "Relay $python | Program $childFile"
& $python -I -B -u (Join-Path $PSScriptRoot 'console_pilot.py') $PID $childFile @ProgramArgs
if ($LASTEXITCODE -ne 0) { throw "Console Pilot stopped with relay status $LASTEXITCODE. Inspect this tab." }
Write-Host "Returned to PowerShell $PID in $PWD."
