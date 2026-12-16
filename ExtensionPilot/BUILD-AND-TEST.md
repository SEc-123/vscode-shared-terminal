# Inspect, rebuild and test ExtensionPilot

**Console Pilot Live 0.6.0 · RC3**

Use this guide from the extracted `ExtensionPilot` directory, the folder containing `build.py`. Review the supplied code before running it. The build requires approved CPython 3.11+ and its standard library. There is no package install, network fetch, compiler, signing step or need to open VS Code for packaging.

## Source map for a human or Copilot

The [kit](Console-Pilot-0.6/) contains the executable source. Inspect these files in order.

1. [Start-ConsolePilot.ps1](Console-Pilot-0.6/Start-ConsolePilot.ps1) accepts a local interactive PowerShell tab in `ConstrainedLanguage` or `FullLanguage` and starts [console_pilot.py](Console-Pilot-0.6/console_pilot.py). [conpty.py](Console-Pilot-0.6/conpty.py) creates the child. The default PowerShell child uses `ConstrainedLanguage`. [manual.py](Console-Pilot-0.6/manual.py) handles local input and [view.py](Console-Pilot-0.6/view.py) renders output.
2. [extension/package.json](Console-Pilot-0.6/extension/package.json) declares `consolePilotLive_run` and its prompt reference `runConsoleLive`. [extension.js](Console-Pilot-0.6/extension/extension.js) checks host and policy state. [foreground.js](Console-Pilot-0.6/extension/foreground.js) owns Connect Live, Stop and the tool. [foreground_client.py](Console-Pilot-0.6/tools/foreground_client.py) runs [foreground_mcp.py](Console-Pilot-0.6/tools/foreground_mcp.py) in extension mode. It is included as helper code. No workspace MCP config is needed.
3. [foreground_link.py](Console-Pilot-0.6/tools/foreground_link.py) validates keys and request order. [foreground_ipc.py](Console-Pilot-0.6/tools/foreground_ipc.py) checks local peers. [console_server.py](Console-Pilot-0.6/console_server.py) checks takeover and identity before sending input. Keep those checks intact.
4. Review [the skill](skills/extensionpilot-live/SKILL.md), [runtime template](Console-Pilot-0.6/runtime.example.json) and [build.py](build.py). The builder reads a fixed list and excludes local configuration even after setup. [build_vsix.py](build_vsix.py) generates the VSIX XML, content types and embedded README. It takes the manifest and two JS files from `extension/` and four Python helpers from `tools/`. The launcher and relay remain external in this kit.

## Verify a clean copy

In Windows PowerShell 5.1 or PowerShell 7, first confirm that `python` resolves to your approved CPython. You may use its full local path with PowerShell's call operator instead. Use the following from the ExtensionPilot folder.

```powershell
python -I -B .\build.py check
```

This checks the declared files against [MANIFEST.json](MANIFEST.json), parses Python and JSON, checks the route configuration and reproduces the ZIP in memory. It rebuilds the unsigned VSIX in memory, verifies its metadata and matches it byte for byte against the bundled file. Extra local files are ignored. Stop if a checksum differs or the command exits with an error. A local digest alone cannot establish who published an artifact.

## Build from source

Use a clean directory without older build outputs. The command also works from the matching sources, documentation and build files without a prebuilt VSIX, ZIP or manifest.

```powershell
python -I -B .\build.py build
Get-FileHash -Algorithm SHA256 .\dist\ExtensionPilot-0.6.0-rc3.zip
Get-FileHash -Algorithm SHA256 .\dist\console-pilot-live-0.6.0.vsix
```

RC3 keeps the unsigned 0.6.0 VSIX. It has SHA-256 `2e167015a2dc0f1d63609619f12afc4a675df76c0209203330908b34838aa3a7`. The builder regenerates that artifact directly from source and includes it in the ZIP. The ZIP contains a newly derived manifest. Archive ordering, timestamps, permissions and storage method are fixed. Preserve source bytes, including LF line endings. A different file already in `dist` causes a stop. For a changed build use a separate clean copy and assign a new release identity before distribution.

To compare a downloaded archive with a rebuild, place the original ZIP beside the extracted ExtensionPilot folder and run the following from inside the folder.

```powershell
python -I -B .\build.py check --archive ..\ExtensionPilot-0.6.0-rc3.zip
```

A useful request for an independent Copilot review is “Read BUILD-AND-TEST.md and inspect the allowlist, source and manifest. Check the original package. Rebuild in a clean copy and compare SHA-256 values. Report any difference before changing files. Do not connect a terminal share, install software or publish.”

## Separate functional acceptance

The offline check does not launch the runtime. The following session requires the person at the keyboard. Follow [INSTALL.md](INSTALL.md) first in an approved, disposable local workspace. Record the actual shell and Copilot mode. Use only synthetic data.

1. **Identity.** Run `..\Start-ConsolePilot.ps1` from `Console-Pilot-0.6\ExtensionPilot`. Record `Launcher LanguageMode` and the original, relay and child PIDs. Wait for `Child LanguageMode: ConstrainedLanguage` and an empty prompt. Press **E** and click **Connect Live**. Confirm Live child PID and have Copilot call screen through `#runConsoleLive`. Never ask it to attach. Check the PIDs and any host prompts. Pre-share text can be absent. Without a confirmed clean prompt, stop.
2. **State.** After confirming the prompt locally, ask the same tool to submit `$ExecutionContext.SessionState.LanguageMode` in the child. Read the result and check for `ConstrainedLanguage` and a fresh prompt. Use the [manual](skills/extensionpilot-live/SKILL.md) to set a counter and check it on another turn. Try the interactive Read-Host example, answering only once the expected question appears. Verify output and the original child PID after each write.
3. **Long input.** Request one literal 650-character ASCII value in a single submitted assignment, then a separate length and equality check. For example, use 65 literal copies of `abcdefghij` in the first tool argument and compare inside PowerShell to `('abcdefghij' * 65)` in the second. Multiplication inside the first call would skip the transport check. Expect length 650 and equality true. Inspect the actual tool cards.
4. **Control.** Try the requested sleep interruption example in the manual. Check that the prompt returns early. Press H, change state locally, use Ctrl+] and deliberately re-share. Verify the new state in the same PID. Press Q, check OFF and return to the waiting parent through a normal child exit.
5. **Optional browser task.** If Playwright and its browser are installed and permitted, run an approved test against a local sample page through the same child. Verify the page result, exit status and child PID.
6. **Stop conditions.** Do not continue after a refusal, lost connection, error or uncertain result. Never submit extra input to determine what happened. Ask the person to inspect. Report the result separately for each shell, route and host.
