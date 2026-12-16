# ExtensionPilot · Console Pilot Live 0.6.0 RC3

For the person at the keyboard. The [skill](skills/extensionpilot-live/SKILL.md) gives Copilot instructions only. **You start each share.** Live tools can run input with your permissions and read child output without further Console Pilot confirmation. Other local clients may have access. Use a dedicated, clean tab, keep it visible, and exclude secrets and private data. Treat output as untrusted. Follow all VS Code, Copilot, MCP and company decisions. Stop if blocked.

**Upgrading?** Stop the previous share and keep your old kit separate. RC3 updates the launcher and skill. The bundled 0.6.0 VSIX is unchanged. If you already installed this exact VSIX, keep it. Installing it over 0.5 updates that extension. Both releases use the same tool and skill names.

## Set up this route

Use a local Windows desktop VS Code 1.110+ build with Agent Skills, Copilot and extension tools. You need Windows ConPTY, an interactive tab with real console handles, approved CPython 3.11+ and permission to run the supplied scripts and unsigned VSIX. No MCP server setup is needed.

Windows PowerShell 5.1 and PowerShell 7 can launch the kit in `ConstrainedLanguage` or `FullLanguage`. The default child uses `ConstrainedLanguage` even when the parent uses `FullLanguage`. The mode reported by a separate Copilot terminal does not determine the mode of this child.

1. Extract `ExtensionPilot-0.6.0-rc3.zip` to a new folder on a local drive. Open the ExtensionPilot directory. See [Build and test](BUILD-AND-TEST.md) for an offline integrity check. Review `MANIFEST.json` and its files. Here **K** means the enclosed `Console-Pilot-0.6` folder. Skip steps already completed for this kit.
2. In Explorer, copy the entire `skills\extensionpilot-live` folder into `%USERPROFILE%\.copilot\skills\` (create the parent if needed). The [personal skill](https://code.visualstudio.com/docs/agents/reference/agent-skills-reference) must end in `extensionpilot-live\SKILL.md`. Compare any existing copy and back it up outside the skills directory before an approved replacement. Keep only one discoverable copy.
3. Save a copy of **K\runtime.example.json** as **K\runtime.json**. Set `python` to the full local path of an approved `python.exe`. Use forward slashes in JSON, save as UTF-8 and check file extensions.
4. If needed and permitted, use **Extensions → … → Install from VSIX…** with the enclosed **console-pilot-live-0.6.0.vsix**. Use **File → Open Folder** on **K\ExtensionPilot** (the local launch folder). Use a trusted workspace only after review. This route refuses remote or virtual workspaces and incompatible policy or sandbox configurations.
5. Confirm **Connect Live** appears in the status bar. On first connection, inspect and select this kit's **K\runtime.json**. The extension stores its path and a digest in the profile. When upgrading or changing the kit, configuration or Python, disconnect first. Open the Command Palette, run **Console Pilot Live: Reconfigure Runtime** and choose the new `runtime.json` before sharing.
6. Start a fresh local Copilot chat. Type `/extensionpilot-live` and select the matching skill. If missing, check **Chat: Open Customizations → Skills**, spelling, folder depth and host support. A listed skill alone does not supply its tool.

## Start in the visible tab

1. Open an idle Windows PowerShell 5.1 or PowerShell 7 integrated terminal in **K\ExtensionPilot**. Note `$PID` and `$PWD.Path`. Run the launcher yourself.

   ```powershell
   ..\Start-ConsolePilot.ps1
   ```

2. Check that `Launcher LanguageMode` shows either `ConstrainedLanguage` or `FullLanguage`. The launcher starts a new PowerShell child from the same installation. Your original shell waits with its mode unchanged.
3. Before sharing, wait for `Child LanguageMode: ConstrainedLanguage`, **OFF** and three distinct PIDs. Press **V** for the local view and confirm a clean child prompt. Stop if startup fails or the mode differs.
4. Press **E** once. Keep the tab selected and click **Connect Live** within 120 seconds. Check **LIVE** and **Live child PID … | Stop**. Switching terminals ends access. Hover over the status bar for errors.
5. Send this in your local Copilot chat.

   > /extensionpilot-live I connected with E and Connect Live. Use only #runConsoleLive. Inspect screen and report shell, worker and child PIDs. Do not send input yet. Keep the connection.

6. Match all three PIDs. The extension pairs locally. Copilot has no attach action on this route.

You and Copilot control the same **new nested ConPTY** child. It inherits the launch directory and process environment. Parent-only variables and functions stay in the parent. Already-running programs cannot be adopted.

## Verify and take over

1. Check the actual tool cards. A blank view is possible because earlier cells are hidden until redrawn. After verifying the prompt locally, send this follow-up.

   > Same tool and child only. I confirmed a clean PowerShell prompt. Use input for `$n=19; "$PID $n"`, then read the result. At the next prompt input `$a=Read-Host 'Label'`. Wait for Label, then send `blue` as a separate input. After the prompt returns, input `"$PID $n $a"` and read it. Check actual output between writes. Stop if unsure. Leave sharing active.

2. Check the child PID, 19 and blue. Press **H** in the sharing terminal without Enter. Wait for manual control. Type `$n+=4` and press Enter. Press **Ctrl+]** to return to **OFF**. Repeat the connection step above without relaunching. After confirming a clean prompt ask the same tool to input `"$PID $n $a"` and read. Expect the same child PID, 23 and blue.
3. Press **Q** without Enter during sharing. Confirm **OFF**. **Stop** in the status bar also disconnects. Already delivered input may continue. To finish, use **H** from the menu and enter `exit` at the idle child prompt. Verify the parent PID and directory.

Pairing expires after two minutes. There is no active 30-minute or eight-command limit. Stop when done. A write receipt alone proves only delivery. Never replay an uncertain write. Output is approximate and bounded. Interrupt sends Ctrl+C without guaranteeing termination. Use one action at a time. See [SKILL.md](skills/extensionpilot-live/SKILL.md) for tool arguments.

## Check a longer line

1. At a clean prompt in a fresh test share, ask Copilot to submit a literal ASCII assignment containing 400 repeated letters. Check the tool card for the full text. Generating the string inside PowerShell skips the transport check.
2. Wait for the prompt. In a separate call, ask for the variable length and child PID. Confirm 400, the same child PID and a fresh prompt.
3. Stop on refusal, uncertain state or any mismatch. See the skill for Unicode, keys, redraws and interruption.

## Run an optional browser task

1. Confirm that the intended Python or Node environment has an approved Playwright installation and compatible browser. These are separate from the kit.
2. At a verified child prompt, ask Copilot to run your approved browser test through `#runConsoleLive`. Check the expected page result, process exit status and return to the same child prompt.
3. If the script, browser or PowerShell operation is blocked, stop and review the message. Sharing leaves host policy and PowerShell language restrictions in effect.
