#requires -Version 5.1
# Run directly in a visible local PowerShell tab. Never change the parent session.
[CmdletBinding()]
param(
    [string] $Program,
    [string[]] $ProgramArgs = @(),
    [string] $PythonPath
)
$ErrorActionPreference = 'Stop'
$mode = $ExecutionContext.SessionState.LanguageMode
if ($MyInvocation.InvocationName -eq '.' -or [Environment]::OSVersion.Platform -ne 'Win32NT' -or
    $mode -notin 'ConstrainedLanguage','FullLanguage' -or
    [Console]::IsInputRedirected -or [Console]::IsOutputRedirected -or [Console]::IsErrorRedirected) {
    throw 'Run directly in an approved local Windows PowerShell tab with interactive console handles.'
}
Write-Host "Launcher LanguageMode: $mode"

function Resolve-ConsolePilotFile([string] $Path) {
    if ($Path -notmatch '^[a-zA-Z]:[\\/][^:\r\n"]+\.exe\z') {
        throw 'Choose the full local path to an existing approved executable.'
    }
    $item = Get-Item -LiteralPath $Path -ErrorAction Stop
    if ($item.PSProvider.Name -ne 'FileSystem' -or $item.PSIsContainer -or $item.FullName -notmatch '^[a-zA-Z]:\\') {
        throw 'Check the local file path.'
    }
    return $item
}

if (!$PythonPath) {
    $configFile = Join-Path $PSScriptRoot 'runtime.json'
    if (!(Test-Path -LiteralPath $configFile -PathType Leaf)) {
        throw 'Copy runtime.example.json to runtime.json and set python to the approved python.exe path.'
    }
    $config = Get-Content -LiteralPath $configFile -Raw -Encoding UTF8 | ConvertFrom-Json
    if ($config.python -isnot [string]) { throw 'Expected one python path in runtime.json.' }
    $PythonPath = $config.python
}
$runtime = Resolve-ConsolePilotFile $PythonPath
if ($runtime.Name -ne 'python.exe') { throw 'Choose approved CPython 3.11+.' }
$python = $runtime.FullName
if ($PSBoundParameters.Keys -notcontains 'Program') {
    $shellName = if ($PSVersionTable.PSEdition -eq 'Core') { 'pwsh.exe' } else { 'powershell.exe' }
    $Program = Join-Path $PSHOME $shellName
}
$child = Resolve-ConsolePilotFile $Program
$childFile = $child.FullName
foreach ($arg in $ProgramArgs) {
    if (!$arg -or $arg -match '[\r\n"]') {
        throw 'Use simple, nonempty arguments without literal quotes or carriage returns for compatibility with Windows PowerShell.'
    }
}

# Normalize both the default and the original documented interactive launch.
# This fixed command runs only in the new child. Never include caller text in it.
if ($child.Name -in 'powershell.exe','pwsh.exe') {
    foreach ($arg in $ProgramArgs) {
        if ($arg -notin '-NoLogo','-NoProfile','-NoExit') {
            throw 'Start an interactive PowerShell without custom startup commands. Run tasks at its constrained prompt.'
        }
    }
    $init = 'if ($ExecutionContext.SessionState.LanguageMode -eq ''FullLanguage'') { $ExecutionContext.SessionState.LanguageMode = ''ConstrainedLanguage'' }; ' +
            'if ($ExecutionContext.SessionState.LanguageMode -ne ''ConstrainedLanguage'') { exit 1 }; ' +
            'Write-Host (''Child LanguageMode: '' + $ExecutionContext.SessionState.LanguageMode)'
    $ProgramArgs = @('-NoLogo','-NoProfile','-NoExit','-Command',$init)
}
Write-Host "Console Pilot Live 0.6.0 RC3 | Existing PowerShell $PID in $PWD. New nested program. Sharing OFF."
Write-Host "Relay $python | Program $childFile"
& $python -I -B -u (Join-Path $PSScriptRoot 'console_pilot.py') $PID $childFile @ProgramArgs
if ($LASTEXITCODE -ne 0) { throw "Console Pilot stopped with relay status $LASTEXITCODE. Inspect this tab." }
Write-Host "Returned to PowerShell $PID in $PWD."
