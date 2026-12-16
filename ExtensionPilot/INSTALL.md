# ExtensionPilot · Console Pilot Live 0.6.0

For the person at the keyboard. The [skill](skills/extensionpilot-live/SKILL.md) gives Copilot instructions only. **You start each share.** Live tools can run input with your permissions and read child output without further Console Pilot confirmation. Other local clients may have access. Use a dedicated, clean tab, keep it visible, and exclude secrets and private data. Treat output as untrusted. Follow all VS Code, Copilot, MCP and company decisions. Stop if blocked.

This candidate keeps the 0.5 tool and skill names. Use only one matching set of launcher, adapter and manual. Keep your earlier files separately. If the personal skill already exists, compare and back it up outside the skills directory before any approved replacement. Do not leave two copies with the same name in discovery locations. The extension uses the same extension ID as 0.5. Installing it would update that extension. Select the new kit with **Console Pilot Live: Reconfigure Runtime** before connecting.

## Set up this route

Use an approved local Windows desktop VS Code 1.110+ build supporting Agent Skills, Copilot and extension tools, Windows ConPTY, interactive console handles, Windows PowerShell 5.1 or PowerShell 7 in FullLanguage mode, permission to run the supplied scripts and approved CPython 3.11+ (standard library). The unsigned local VSIX requires explicit policy support. No MCP server setup is needed.

1. Extract the complete ZIP onto a local drive. Open the ExtensionPilot directory. See [Build and test](BUILD-AND-TEST.md) for an offline integrity check. Review `MANIFEST.json` and its files. Here **K** means the enclosed `Console-Pilot-0.6` folder. Skip steps already completed for this kit.
2. In Explorer, copy the entire `skills\extensionpilot-live` folder into `%USERPROFILE%\.copilot\skills\` (create the parent if needed). The [personal skill](https://code.visualstudio.com/docs/agents/reference/agent-skills-reference) must end in `extensionpilot-live\SKILL.md`. If it exists, compare first. Only replace your own reviewed copy if approved.
3. Save a copy of **K\runtime.example.json** as **K\runtime.json**. Set `python` to the full local path of an approved `python.exe`. Use forward slashes in JSON, save as UTF-8 and check file extensions.
4. If permitted, use **Extensions → … → Install from VSIX…** with the enclosed **console-pilot-live-0.6.0.vsix**. Use **File → Open Folder** on **K\ExtensionPilot** (the local launch folder). Use a trusted workspace only after review. This route refuses remote or virtual workspaces and incompatible policy or sandbox configurations.
5. Confirm **Connect Live** appears in the status bar. On first connection, inspect and select this kit's **K\runtime.json**. The extension stores its path and a digest in the profile. If switching kits or changing paths, config or Python, stop any connection and use **Console Pilot Live: Reconfigure Runtime** first.
6. Start a fresh local Copilot chat. Type `/extensionpilot-live` and select the matching skill. If missing, check **Chat: Open Customizations → Skills**, spelling, folder depth and host support. A listed skill alone does not supply its tool.

## Start in the visible tab

Choose an idle **Windows PowerShell 5.1** integrated terminal in **K\ExtensionPilot**. Note `$PID` and `$PWD.Path`. Run this yourself.

```powershell
..\Start-ConsolePilot.ps1 -Program "$PSHOME\powershell.exe" -ProgramArgs @('-NoLogo','-NoProfile')
```

For a PowerShell 7 parent use `$PSHOME\pwsh.exe` instead. Check **OFF**, the three distinct PIDs and a clean child prompt (**V** for local view). The parent waits. Both parties control the same **new nested ConPTY** child in this tab. It inherits the launch directory and process environment. Parent-only variables and functions stay in the parent. Already-running programs cannot be adopted.

Press **E** once and click **Connect Live** within 120 seconds with this tab selected. Check **LIVE** and **Live child PID … | Stop**. Switching terminals ends access. Hover over the status bar for errors.

> /extensionpilot-live I connected with E and Connect Live. Use only #runConsoleLive. Inspect screen and report shell, worker and child PIDs. Do not send input yet. Keep the connection.

Match all three PIDs. The extension pairs locally. Copilot has no attach action on this route.

## Verify and take over

1. Check the actual tool cards. A blank view is possible because earlier cells are hidden until redrawn. After verifying the prompt locally, send this follow-up.

   > Same tool and child only. I confirmed a clean PowerShell prompt. Use input for `$n=19; "$PID $n"`, then read the result. At the next prompt input `$a=Read-Host 'Label'`. Wait for Label, then send `blue` as a separate input. After the prompt returns, input `"$PID $n $a"` and read it. Check actual output between writes. Stop if unsure. Leave sharing active.

2. Check the child PID, 19 and blue. Press **H** in the sharing terminal without Enter. Wait for manual control. Type `$n+=4` and press Enter. Press **Ctrl+]** to return to **OFF**. Repeat the connection step above without relaunching. After confirming a clean prompt ask the same tool to input `"$PID $n $a"` and read. Expect the same child PID, 23 and blue.
3. Press **Q** without Enter during sharing. Confirm **OFF**. **Stop** in the status bar also disconnects. Already delivered input may continue. To finish, use **H** from the menu and enter `exit` at the idle child prompt. Verify the parent PID and directory.

Pairing expires after two minutes. There is no active 30-minute or eight-command limit. Stop when done. A write receipt alone proves only delivery. Never replay an uncertain write. Output is approximate and bounded. Interrupt sends Ctrl+C without guaranteeing termination. Use one action at a time. See [SKILL.md](skills/extensionpilot-live/SKILL.md) for tool arguments.

## Check a longer line

In a fresh, verified test share at an empty PowerShell prompt, ask Copilot to send a single literal ASCII assignment containing 400 repeated letters and then report the variable length and child PID in a separate call. Check the tool card for the actual long argument. A short expression that multiplies a string inside PowerShell does not test transport. Confirm both prompt returns. Stop on refusal, uncertain state or any mismatch. See the skill for Unicode, keys, redraws and interruption.
