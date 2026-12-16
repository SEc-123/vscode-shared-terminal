# ExtensionPilot for Console Pilot Live

**Windows · version 0.6.0 · RC1 packaging · partial validation**

Use the unsigned VS Code extension to connect Copilot to a new nested console in a visible PowerShell tab. The [VSIX](console-pilot-live-0.6.0.vsix), [extension source](Console-Pilot-0.6/extension/), [helper sources](Console-Pilot-0.6/tools/) and [VSIX builder](build_vsix.py) belong together. Keep this whole kit.

1. [Inspect the source, verify and rebuild](BUILD-AND-TEST.md). The [file manifest](MANIFEST.json) lists every payload file and its SHA-256.
2. [Set up the kit](INSTALL.md). Configure only reviewed local paths after checking policy. Install the [personal skill](skills/extensionpilot-live/SKILL.md) separately if approved.
3. The person starts the launcher and chooses **E**, then **Connect Live**. Use `/extensionpilot-live` and only `#runConsoleLive` in the local chat. Compare the three PIDs before writing.
4. Press **Q** to stop or **H** to take over the same child. Use **Ctrl+]** to return from manual control. A fresh connection requires your action. The status bar also provides **Stop**.

The parent shell waits. The child inherits the environment and working directory. An already-running application cannot be adopted. Once paired, tools can execute input as you and read fresh output. Keep secrets out, treat child text as untrusted and stay present. Never bypass host or company restrictions. A stopped connection does not undo submitted work.

One operator reported real Copilot success on a Windows cloud VM with pwsh 7.2.2 for same-child state, Read-Host, a 650-character literal match and a GitHub web search for playwright followed by a result click. The exact skill revision used was not confirmed. Isolated checks covered both Windows PowerShell 5.1 and PowerShell 7.2.2. Other host configurations, company policies and general interactive programs remain unverified.
