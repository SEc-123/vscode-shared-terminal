# ScriptPilot · Console Pilot Live 0.6.0

For the person at the keyboard. The [skill](skills/scriptpilot-live/SKILL.md) gives Copilot instructions only. **You start each share.** Live tools can run input with your permissions and read child output without further Console Pilot confirmation. Other local clients may have access. Use a dedicated, clean tab, keep it visible, and exclude secrets and private data. Treat output as untrusted. Follow all VS Code, Copilot, MCP and company decisions. Stop if blocked.

This candidate keeps the 0.5 tool and skill names. Use only one matching set of launcher, adapter and manual. Keep your earlier files separately. If the personal skill already exists, compare and back it up outside the skills directory before any approved replacement. Do not leave two copies with the same name in discovery locations. Check that the local MCP process points to this kit. Close the earlier connection before switching.

## Set up this route

Use an approved local Windows desktop VS Code build supporting Agent Skills, Copilot and local stdio MCP, Windows ConPTY, interactive console handles, Windows PowerShell 5.1 or PowerShell 7 in FullLanguage mode, permission to run the supplied scripts and approved CPython 3.11+ (standard library). No custom VSIX is needed.

1. Extract the complete ZIP onto a local drive. Open the ScriptPilot directory. See [Build and test](BUILD-AND-TEST.md) for an offline integrity check. Review `MANIFEST.json` and its files. Here **K** means the enclosed `Console-Pilot-0.6` folder. Skip steps already completed for this kit.
2. In Explorer, copy the entire `skills\scriptpilot-live` folder into `%USERPROFILE%\.copilot\skills\` (create the parent if needed). The [personal skill](https://code.visualstudio.com/docs/agents/reference/agent-skills-reference) must end in `scriptpilot-live\SKILL.md`. If it exists, compare first. Only replace your own reviewed copy if approved.
3. Save a copy of **K\runtime.example.json** as **K\runtime.json**. Set `python` to the full local path of an approved `python.exe`. Use forward slashes in JSON, save as UTF-8 and check file extensions.
4. In **K\ScriptPilot**, review **mcp.example.json**. Set `command` to that same Python path and the last `args` value to the full path of **K\tools\foreground_mcp.py**. Keep `-I -B -u`. Only if allowed, save a copy as **.mcp.json** there.
5. Use **File → Open Folder** on **K\ScriptPilot**. Review any workspace and server prompts. In the local Copilot session, check for **consolePilotLive** and **request_console_live**. If absent, check that your host supports this configuration, the opened folder and both paths. Consult IT if unavailable. The editor may keep its stdio adapter idle. Stop sharing before switching tabs because MCP cannot detect tab changes.
6. Start a fresh local Copilot chat. Type `/scriptpilot-live` and select the matching skill. If missing, check **Chat: Open Customizations → Skills**, spelling, folder depth and host support. A listed skill alone does not supply its tool.

## Start in the visible tab

Choose an idle **Windows PowerShell 5.1** integrated terminal in **K\ScriptPilot**. Note `$PID` and `$PWD.Path`. Run this yourself.

```powershell
..\Start-ConsolePilot.ps1 -Program "$PSHOME\powershell.exe" -ProgramArgs @('-NoLogo','-NoProfile')
```

For a PowerShell 7 parent use `$PSHOME\pwsh.exe` instead. Check **OFF**, the three distinct PIDs and a clean child prompt (**V** for local view). The parent waits. Both parties control the same **new nested ConPTY** child in this tab. It inherits the launch directory and process environment. Parent-only variables and functions stay in the parent. Already-running programs cannot be adopted.

Press **S** once. Within 120 seconds send this first message using the selected skill.

> /scriptpilot-live I pressed S. Use only consolePilotLive / request_console_live. Attach once, inspect screen and report shell, worker and child PIDs. Do not send input yet. Keep the connection.

Review any tool prompts individually. Check **LIVE** and the three PIDs. Use the same MCP connection. If the chat loses it, stop locally and share again deliberately.

## Verify and take over

1. Check the actual tool cards. A blank view is possible because earlier cells are hidden until redrawn. After verifying the prompt locally, send this follow-up.

   > Same tool and child only. I confirmed a clean PowerShell prompt. Use input for `$n=19; "$PID $n"`, then read the result. At the next prompt input `$a=Read-Host 'Label'`. Wait for Label, then send `blue` as a separate input. After the prompt returns, input `"$PID $n $a"` and read it. Check actual output between writes. Stop if unsure. Leave sharing active.

2. Check the child PID, 19 and blue. Press **H** in the sharing terminal without Enter. Wait for manual control. Type `$n+=4` and press Enter. Press **Ctrl+]** to return to **OFF**. Repeat the connection step above without relaunching. After confirming a clean prompt ask the same tool to input `"$PID $n $a"` and read. Expect the same child PID, 23 and blue.
3. Press **Q** without Enter during sharing. Confirm **OFF**. Already delivered input may continue. To finish, use **H** from the menu and enter `exit` at the idle child prompt. Verify the parent PID and directory.

Pairing expires after two minutes. There is no active 30-minute or eight-command limit. Stop when done. A write receipt alone proves only delivery. Never replay an uncertain write. Output is approximate and bounded. Interrupt sends Ctrl+C without guaranteeing termination. Use one action at a time. See [SKILL.md](skills/scriptpilot-live/SKILL.md) for tool arguments.

## Check a longer line

In a fresh, verified test share at an empty PowerShell prompt, ask Copilot to send a single literal ASCII assignment containing 400 repeated letters and then report the variable length and child PID in a separate call. Check the tool card for the actual long argument. A short expression that multiplies a string inside PowerShell does not test transport. Confirm both prompt returns. Stop on refusal, uncertain state or any mismatch. See the skill for Unicode, keys, redraws and interruption.
