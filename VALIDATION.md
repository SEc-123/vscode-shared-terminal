# Validation scope for Console Pilot Live 0.6.0 RC1

**Partial acceptance.** The RC1 packaging retains the 0.6.0 runtime and unsigned VSIX. It adds independent builders, source, guides and updated evidence notes. The manuals' operating instructions are retained. The packaging label does not change the extension version.

## Real Copilot observation

On one Windows cloud VM, the operator reported that **ExtensionPilot 0.6 with pwsh 7.2.2** kept the same child and state, handled a Read-Host prompt, and accepted and matched a literal 650-character input. Using the live terminal, Copilot searched the GitHub web UI for `playwright` and clicked a search result.

This observation covers that route and setup only. It does not establish which exact skill revision loaded, general browser control, all input methods, takeover after every failure, or behavior in every agent mode. The browser exercise used Playwright separately. The product does not depend on it.

## Earlier isolated Windows regressions

These checks used an elevated test environment, CPython 3.14.4 and real Windows pseudoconsoles. ScriptPilot used a synthetic MCP client. ExtensionPilot loaded the unsigned VSIX's code with simulated VS Code APIs. No live Copilot was involved in these regressions.

| Area | Observed in isolation |
|---|---|
| Windows PowerShell 5.1.20348.4294 and PowerShell 7.2.2 | Both routes retained child state, answered Read-Host, handled a 517-character command and Ctrl+C, transferred control through H and resumed. Stale writes after H and Q were refused. |
| Input transport | Both routes matched Python line input of 327 and 4,100 ASCII characters and 4,004 Unicode characters. A separate console-event consumer matched 132,135 ASCII characters. That stress case only measures transport. Ordinary line editors can impose smaller limits. |
| Unicode caveat | One low-level reader missed characters delivered on Alt release. Windows console events and ordinary Python line input preserved the tested data. Programs can differ. |
| Unit and adapter checks | 31 editor adapter tests, 12 keyboard checks, 5 relay groups and 18 input/display regressions passed. Fault injection covered partial progress, lost confirmation and stopping between blocks. Redraw checks included repeated genuine lines and overwritten text. |

The test harnesses, local diagnostics and session data are excluded from these downloads. Each route includes an offline integrity check, reproducible packaging instructions and a short independent acceptance plan. Rebuilding the archive does not exercise the terminal.

## Limits and open work

- Real Copilot acceptance remains incomplete. ScriptPilot 0.6, other shell versions and host configurations, standard-user deployment, and company-machine policy have not been fully validated. Do not infer approval for unsigned software or scripts.
- The model, VS Code, child program, code page or line editor may impose stricter limits than the transport. The runner limits individual stdio JSON lines and internal JSON messages to 4 MiB including envelope overhead. An input action adds one Enter. Type adds none. Failed delivery can leave an edited line or running command.
- Screen and read show bounded, approximate rendered text. Earlier cells are hidden when sharing begins. A program can redraw private content. The view cannot guarantee full-screen, IME, mouse or glyph fidelity. Ctrl+C behavior is program-dependent.
- Local identity and sequence checks do not authenticate a model or protect against malicious software under the same account. Keep the terminal attended. Never grant permanent permission to overcome a prompt. If a guard refuses, stop and inspect locally.
