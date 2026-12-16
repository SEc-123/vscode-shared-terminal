# ScriptPilot for Console Pilot Live

**Windows · version 0.6.0 · RC1 packaging · partial validation**

Use a local stdio MCP server to connect Copilot to a new nested console in a visible PowerShell tab. The [MCP adapter](Console-Pilot-0.6/tools/foreground_mcp.py) and [inactive workspace template](Console-Pilot-0.6/ScriptPilot/mcp.example.json) are included. This route requires no custom extension.

1. [Inspect the source, verify and rebuild](BUILD-AND-TEST.md). The [file manifest](MANIFEST.json) lists every payload file and its SHA-256.
2. [Set up the kit](INSTALL.md). Configure only reviewed local paths after checking policy. Install the [personal skill](skills/scriptpilot-live/SKILL.md) separately if approved.
3. The person starts the launcher and chooses **S** and requests one initial **attach**. Use `/scriptpilot-live` and only `consolePilotLive / request_console_live` in the local chat. Compare the three PIDs before writing.
4. Press **Q** to stop or **H** to take over the same child. Use **Ctrl+]** to return from manual control. A fresh connection requires your action. Stop sharing before switching away. This route cannot detect terminal selection.

The parent shell waits. The child inherits the environment and working directory. An already-running application cannot be adopted. Once paired, tools can execute input as you and read fresh output. Keep secrets out, treat child text as untrusted and stay present. Never bypass host or company restrictions. A stopped connection does not undo submitted work.

Windows testing of this route used a synthetic MCP client. Real Copilot acceptance of ScriptPilot 0.6 is still pending. Isolated checks covered both Windows PowerShell 5.1 and PowerShell 7.2.2. Other host configurations, company policies and general interactive programs remain unverified.
