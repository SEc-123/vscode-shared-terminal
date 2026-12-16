# Inspect, rebuild and test ScriptPilot

**Console Pilot Live 0.6.0 · packaging revision RC1**

Use this guide from the extracted `ScriptPilot` directory, the folder containing `build.py`. Review the supplied code before running it. The build requires approved CPython 3.11+ and its standard library. There is no package install, network fetch, compiler, signing step or need to open VS Code for packaging. The procedure was checked with CPython 3.14.4 on Windows.

## Source map for a human or Copilot

The [kit](Console-Pilot-0.6/) contains the executable source. Inspect these files in order.

1. [Start-ConsolePilot.ps1](Console-Pilot-0.6/Start-ConsolePilot.ps1) checks a real PowerShell terminal and starts [console_pilot.py](Console-Pilot-0.6/console_pilot.py). [conpty.py](Console-Pilot-0.6/conpty.py) creates the child. [manual.py](Console-Pilot-0.6/manual.py) handles local input and [view.py](Console-Pilot-0.6/view.py) renders output.
2. [tools/foreground_mcp.py](Console-Pilot-0.6/tools/foreground_mcp.py) declares `request_console_live`, validates requests and serves local stdio MCP. Check [mcp.example.json](Console-Pilot-0.6/ScriptPilot/mcp.example.json) for the launch arguments and server name. The Python and PowerShell files run as source.
3. [foreground_link.py](Console-Pilot-0.6/tools/foreground_link.py) validates keys and request order. [foreground_ipc.py](Console-Pilot-0.6/tools/foreground_ipc.py) checks local peers. [console_server.py](Console-Pilot-0.6/console_server.py) checks takeover and identity before sending input. Keep those checks intact.
4. Review [the skill](skills/scriptpilot-live/SKILL.md), [runtime template](Console-Pilot-0.6/runtime.example.json) and [build.py](build.py). The builder reads a fixed list and excludes local configuration even after setup.

## Verify a clean copy

In Windows PowerShell 5.1 or PowerShell 7, first confirm that `python` resolves to your approved CPython. You may use its full local path with PowerShell's call operator instead. Use the following from the ScriptPilot folder.

```powershell
python -I -B .\build.py check
```

This checks the declared files against [MANIFEST.json](MANIFEST.json), parses Python and JSON, checks the route configuration and reproduces the ZIP in memory. Extra local files are ignored. Stop if a checksum differs or the command exits with an error. A local digest alone cannot establish who published an artifact.

## Build from source

Use a clean directory without older build outputs. The command also works from the matching sources, documentation and build files without a prebuilt ZIP or manifest.

```powershell
python -I -B .\build.py build
Get-FileHash -Algorithm SHA256 .\dist\ScriptPilot-0.6.0-rc1.zip
```

The scripts are already the runtime. Building collects the scripts, template files, skill, guides and packaging source. There is no compiled application. The ZIP contains a newly derived manifest. Archive ordering, timestamps, permissions and storage method are fixed. Preserve source bytes, including LF line endings. A different file already in `dist` causes a stop. For a changed build use a separate clean copy and assign a new release identity before distribution.

To compare a downloaded archive with a rebuild, place the original ZIP beside the extracted ScriptPilot folder and run the following from inside the folder.

```powershell
python -I -B .\build.py check --archive ..\ScriptPilot-0.6.0-rc1.zip
```

A useful request for an independent Copilot review is “Read BUILD-AND-TEST.md and inspect the allowlist, source and manifest. Check the original package. Rebuild in a clean copy and compare SHA-256 values. Report any difference before changing files. Do not connect a terminal share, install software or publish.”

## Separate functional acceptance

The offline check does not launch the runtime. The following session requires the person at the keyboard. Follow [INSTALL.md](INSTALL.md) first in an approved, disposable local workspace. Record the actual shell and Copilot mode. Use only synthetic data.

1. **Identity.** Start a clean nested PowerShell and record the original, relay and child PIDs. Press S. Ask `consolePilotLive / request_console_live` to attach once and inspect screen on that same connection. Check the PIDs and any host prompts. Pre-share text can be absent. Without a confirmed clean prompt, stop.
2. **State.** Use the [manual](skills/scriptpilot-live/SKILL.md) to set a counter and check it on another turn. Try the interactive Read-Host example, answering only once the expected question appears. Verify output and the original child PID after each write.
3. **Long input.** Request one literal 650-character ASCII value in a single submitted assignment, then a separate length and equality check. For example, use 65 literal copies of `abcdefghij` in the first tool argument and compare inside PowerShell to `('abcdefghij' * 65)` in the second. Multiplication inside the first call would skip the transport check. Expect length 650 and equality true. Inspect the actual tool cards.
4. **Control.** Try the requested sleep interruption example in the manual. Check that the prompt returns early. Press H, change state locally, use Ctrl+] and deliberately re-share. Verify the new state in the same PID. Press Q, check OFF and return to the waiting parent through a normal child exit.
5. **Stop conditions.** Do not continue after a refusal, lost connection, error or uncertain result. Never submit extra input to determine what happened. Ask the person to inspect. Report the result separately for each shell, route and host. The candidate has incomplete acceptance.
