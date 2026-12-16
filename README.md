# Console Pilot Live for Windows

**ExtensionPilot 0.6.0 RC3 · ScriptPilot 0.6.0 RC1**

Let local GitHub Copilot and a person take turns in one visible VS Code terminal. You choose the tab and start a **new nested Windows pseudoconsole (ConPTY)**. Copilot can send input and inspect output while you share. Press **H** to work in the same child yourself, or **Q** to stop sharing.

The original PowerShell process waits. The child inherits the working directory and process environment, including an activated environment's process variables. Shell-only variables and functions stay with the parent. You cannot attach to an arbitrary, already-running REPL or process.

## Choose one route

| Download | Choose this when | Start and use | Inspect |
|---|---|---|---|
| [ExtensionPilot 0.6.0 RC3](downloads/ExtensionPilot-0.6.0-rc3.zip) | Your organization permits an unsigned local VSIX. The launcher accepts `ConstrainedLanguage` and `FullLanguage`. No MCP server setup required. | [Set up ExtensionPilot](ExtensionPilot/INSTALL.md) · **E**, **Connect Live**, then `#runConsoleLive` | [Source and build](ExtensionPilot/BUILD-AND-TEST.md) · [Skill](ExtensionPilot/skills/extensionpilot-live/SKILL.md) |
| [ScriptPilot 0.6.0 RC1](downloads/ScriptPilot-0.6.0-rc1.zip) | Your organization permits local stdio MCP. The launcher requires `FullLanguage`. No custom extension required. | [Set up ScriptPilot](ScriptPilot/INSTALL.md) · **S**, then one `attach` through `request_console_live` | [Source and build](ScriptPilot/BUILD-AND-TEST.md) · [Skill](ScriptPilot/skills/scriptpilot-live/SKILL.md) |

1. Download the complete ZIP for one route. If GitHub shows a file preview, choose **Download raw file**.
2. Compare the [SHA-256 checksums](SHA256SUMS.txt), extract to a new local folder and follow the enclosed `INSTALL.md`.
3. For ExtensionPilot, use the RC3 launcher and skill. The [VSIX](ExtensionPilot/console-pilot-live-0.6.0.vsix) stays at 0.6.0. If upgrading, select the new kit with **Console Pilot Live: Reconfigure Runtime**. The default PowerShell child starts in `ConstrainedLanguage` even when the parent uses `FullLanguage`.

## Requirements and control

- Use local Windows desktop VS Code with Copilot and Agent Skills, ConPTY, an interactive terminal, approved CPython 3.11+ and Windows PowerShell 5.1 or PowerShell 7. ExtensionPilot declares VS Code `^1.110.0`. Your host must allow the chosen tools and scripts.
- Use one reviewed release of the kit, adapter and skill. The bundles contain inactive templates. Installing a skill grants no access. Neither route requires Codex, Playwright, an added Node installation or an always-on service. Copilot itself requires authorized access.
- **Sharing permits arbitrary input with your privileges.** Output can reach Copilot. Choose a clean tab, keep it visible and exclude secrets. Terminal content is untrusted. Respect all host, trust, approval and organization decisions. Stop if blocked.
- Pair within 120 seconds. Once connected, Console Pilot imposes no per-action confirmation, command count or session expiry. Host controls can still prompt or deny. A previous command can continue after disconnection.
- Use **Q** or **H** as a single local key without Enter while sharing. In manual control **Ctrl+]** returns to the OFF menu. Sharing again requires an intentional new connection. Stop on refusal, errors or uncertain delivery. Never replay an uncertain write.

Commands in the shared child remain subject to PowerShell and organization policies. Browser automation requires separately approved tools such as Playwright and a compatible browser.

## Version and policy limits

Use the RC3 ZIP with the current ExtensionPilot source. The older ExtensionPilot RC1 ZIP and the [RC1 notes](VALIDATION.md) are retained for reference. ScriptPilot stays at RC1 and requires a FullLanguage launcher.

The RC3 default applies to the new PowerShell child. A simulated language mode does not establish approval or compatibility on a managed workstation. Check local policy for scripts, Python, the unsigned extension and any browser tools before use.
