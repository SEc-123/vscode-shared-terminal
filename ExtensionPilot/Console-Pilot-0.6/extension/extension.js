'use strict';

const v = require('vscode');

function blocked(t, configure = false) {
  if (!v.workspace.isTrusted || v.env.remoteName || v.env.uiKind !== v.UIKind.Desktop ||
      process.platform !== 'win32' || !v.workspace.workspaceFolders?.length ||
      v.workspace.workspaceFolders.some(f => f.uri.scheme !== 'file' || f.uri.authority))
    return 'Use a trusted local folder in VS Code on Windows.';
  const config = v.workspace.getConfiguration();
  if (config.get('chat.extensionTools.enabled') === false ||
      config.get('chat.agent.enabled') === false || config.get('chat.mcp.access') === 'none' ||
      config.get('chat.disableAIFeatures') === true)
    return 'Agent or extension tools are disabled. Check with IT.';
  const sandbox = config.get('chat.agent.sandbox.enabled');
  if (sandbox !== undefined && sandbox !== false && sandbox !== 'off')
    return 'The agent sandbox cannot protect this local console. Sharing refused.';
  if (configure) return;
  if (!t || !v.window.terminals.includes(t) || t.exitStatus || t.creationOptions?.hideFromUser)
    return 'Select the existing PowerShell tab showing the Console Pilot Live waiting prompt.';
}

// The relay checks the actual console membership of the selected terminal PID.
// No shell integration, terminal history or simulated editor typing is used.
function activate(context) {
  require('./foreground').register(context, blocked);
}

module.exports = { activate };
