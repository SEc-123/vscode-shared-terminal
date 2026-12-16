# ExtensionPilot for Console Pilot Live

**Windows · 0.6.0 RC3**

Use GitHub Copilot in a visible VS Code terminal. The launcher accepts Windows PowerShell 5.1 or PowerShell 7 in `ConstrainedLanguage` or `FullLanguage`. The default child uses **`ConstrainedLanguage`** in both cases. The parent keeps its mode and waits. The child inherits the working directory and process environment. It cannot adopt an already-running program.

1. Extract the complete RC3 ZIP. [Check the kit](BUILD-AND-TEST.md) against its [manifest](MANIFEST.json). Keep the [VSIX](console-pilot-live-0.6.0.vsix), [extension source](Console-Pilot-0.6/extension/), [helper sources](Console-Pilot-0.6/tools/) and [builder](build_vsix.py) together.
2. [Set up Python, the extension and the personal skill](INSTALL.md). If upgrading, keep the same 0.6.0 VSIX, update the [skill](skills/extensionpilot-live/SKILL.md) and use **Console Pilot Live: Reconfigure Runtime** to select the new kit's `runtime.json`.
3. In the kit's `Console-Pilot-0.6\ExtensionPilot` folder, run `..\Start-ConsolePilot.ps1` yourself. Check the launcher mode and wait for `Child LanguageMode: ConstrainedLanguage`, **OFF**, three distinct process IDs and a clean child prompt.
4. Press **E**, then click **Connect Live** within 120 seconds. Use `/extensionpilot-live` and only `#runConsoleLive` in local Copilot chat. Match all three process IDs before sending input.
5. Press **Q** or click **Stop** to disconnect. Use **H** to take over the same child and **Ctrl+]** to return to the menu. Start each new connection yourself.

While connected, tools can run input with your permissions and read fresh output without further confirmation from the extension. Stay present, keep secrets out and treat child output as untrusted. Submitted work can continue after disconnection. Host and organization policies still apply. For browser automation, use a separately approved Playwright installation and compatible browser.
