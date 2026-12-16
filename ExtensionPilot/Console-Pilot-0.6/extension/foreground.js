'use strict';

const v = require('vscode');
const fs = require('node:fs');
const path = require('node:path');
const { createHash } = require('node:crypto');
const { spawn } = require('node:child_process');
const { stripVTControlCharacters, TextDecoder } = require('node:util');
const w = v.window;
const setup = 'Run Start-ConsolePilot.ps1 in a local PowerShell tab. Choose E, then click Connect Live in that tab.';
const risk = 'Live sharing lets tools run input and read child output without separate confirmations. Output can reach Copilot. Keep secrets out.';
const takeover = 'Click Stop or press Q in the sharing terminal to disconnect. H takes manual control. Ctrl+] returns to the local menu. The child can keep running.';
const reconfigure = 'Check runtime.json and Python. If moved or changed, run Console Pilot Live: Reconfigure Runtime.';
const storageKey = 'runtime.v1';
const requestMs = 70000;
const keys = new Set(['enter', 'tab', 'backspace', 'escape', 'up', 'down', 'left', 'right',
  'home', 'end', 'delete', 'pgup', 'pgdn', 'insert', 'shift+tab',
  ...Array.from({length:12}, (_,i) => 'f' + (i+1)),
  ...Array.from('abdefghijklmnopqrstuvwxyz', c => 'ctrl+' + c)]);
const sendsText = action => ['input', 'type', 'key'].includes(action);
const reads = action => action === 'read' || action === 'screen';
const actions = new Set(['input', 'type', 'key', 'read', 'screen', 'interrupt', 'release']);
const pid = n => Number.isSafeInteger(n) && n > 0 && n <= 0xffffffff;

// Use only locally selected drive paths and the extension's own helper code.
// Never ask a model or read workspace settings to locate an executable.
function localFile(file) {
  const local = p => typeof p === 'string' && /^[a-z]:\\/i.test(p) &&
    !/[\p{Cc}\p{Cf}\p{Zl}\p{Zp}]/u.test(p) && !p.slice(2).includes(':');
  if (!local(file)) throw Error();
  const resolved = fs.realpathSync.native(file);
  if (!local(resolved) || !fs.statSync(resolved).isFile()) throw Error();
  return resolved;
}

function fingerprint(paths) {
  const hash = createHash('sha256');
  for (const file of paths) {
    const actual = localFile(file);
    hash.update(JSON.stringify([file, actual]));
    hash.update(createHash('sha256').update(fs.readFileSync(actual)).digest());
  }
  return hash.digest('hex');
}

function runtime(file) {
  if (typeof file !== 'string' || path.basename(file).toLowerCase() !== 'runtime.json') throw Error();
  const configPath = localFile(file);
  const raw = fs.readFileSync(configPath);
  const config = JSON.parse(raw.toString('utf8').replace(/^\uFEFF/, ''));
  const name = config.python;
  if (typeof name !== 'string' || !name.trim() || /[\p{Cc}\p{Cf}]/u.test(name) ||
      /^[\\/]/.test(name) || (name.includes(':') && !/^[a-z]:[\\/]/i.test(name))) throw Error();
  const root = path.dirname(file);
  const exe = path.resolve(root, name);
  const python = localFile(exe);
  if ([exe, python].some(p => path.basename(p).toLowerCase() !== 'python.exe')) throw Error();
  const digest = createHash('sha256').update(JSON.stringify([file, configPath, exe, python]))
    .update(createHash('sha256').update(raw).digest())
    .update(createHash('sha256').update(fs.readFileSync(python)).digest()).digest('hex');
  return { root, python: exe, file, digest };
}

function adapter(tools) {
  const files = ['foreground_client.py', 'foreground_mcp.py', 'foreground_link.py', 'foreground_ipc.py']
    .map(name => path.join(tools, name));
  return { tools, client: files[0], helpers: fingerprint(files) };
}

async function chooseRuntime() {
  const selection = await w.showOpenDialog({
    title: 'Select trusted Console-Pilot-0.6/runtime.json. Its Python will run with your permissions.',
    openLabel: 'Use trusted runtime', canSelectFiles: true, canSelectFolders: false,
    canSelectMany: false, filters: { JSON: ['json'] }
  });
  if (!selection?.length) return;
  const uri = selection[0];
  if (selection.length !== 1 || uri.scheme !== 'file' || uri.authority) throw Error();
  return runtime(uri.fsPath);
}

function clean(text) {
  return stripVTControlCharacters(text.replace(/(?:\x1b\]|\x9d)[\s\S]*?(?:\x07|\x1b\\|\x9c|$)/g, ''))
    .replace(/\r\n?/g, '\n').replace(/(?![\u200c\u200d])[\x00-\x08\x0b-\x1f\x7f-\x9f\p{Cf}]/gu, '');
}

function parse(bytes, s, action) {
  const line = new TextDecoder('utf-8', { fatal: true }).decode(bytes);
  if (!/^[^\r\n]+\r?\n$/.test(line)) throw Error();
  const obj = JSON.parse(line);
  const { status, shell, worker, child, editor, state, output, step, outcome } = obj;
  if (typeof output !== 'string' || Array.from(output).length > 65536) throw Error();
  if (Object.keys(obj).length === 2 && ['refused', 'failed', 'unknown'].includes(status) &&
      /^[ -~]{1,240}$/.test(output)) return { status, output };
  if (Object.keys(obj).length !== (action === 'attach' ? 10 : 9) ||
      !['completed', 'refused', 'failed', 'unknown'].includes(status) ||
      obj.action !== action || step !== s.step || !pid(shell) || !pid(worker) || !pid(child) ||
      new Set([shell, worker, child]).size !== 3 ||
      !['ready', 'released'].includes(state) || !['idle', 'ok'].includes(outcome) ||
      (status === 'completed' && outcome !== (action === 'attach' ? 'idle' : 'ok'))) throw Error();
  if (action === 'attach') {
    // The terminal API PID may differ from PowerShell. The relay verifies
    // actual console membership, and the local client verifies the relay.
    if (editor !== s.editor || (status === 'completed' && state === 'released')) throw Error();
  } else if (shell !== s.shell || worker !== s.worker || child !== s.child || editor !== undefined ||
      (status === 'completed' && action === 'release' && state !== 'released')) throw Error();

  // Only explicit read and screen requests may relay console text.
  let message = 'Check the child locally. Stop and do not retry.';
  if (status === 'completed') {
    if (reads(action)) message = clean(output);
    else if (sendsText(action)) message = 'Input delivered. Inspect fresh output to check the result.';
    else if (action === 'interrupt') message = 'Ctrl+C sent. Check whether the child stopped.';
    else if (action === 'release') message = 'Sharing ended. The child may continue running.';
    else message = 'Console attached.';
  }
  return { status, action, shell, worker, child, step, state, outcome, output: message };
}

function register(context, blocked) {
  const dev = context.extensionMode === v.ExtensionMode.Development;
  const bar = w.createStatusBarItem('consolePilotLive.control', v.StatusBarAlignment.Left, 102);
  bar.name = 'Console Pilot Live';
  let active, configuring = false;

  function idle(reason = '', error = false) {
    if (active) return;
    bar.command = configuring ? undefined : 'consolePilotLive.connect';
    bar.backgroundColor = error ? new v.ThemeColor('statusBarItem.errorBackground') : undefined;
    bar.tooltip = [reason, setup, risk].filter(Boolean).join('\n\n');
    bar.text = configuring ? '$(gear) Configuring Live' : (error ? '$(warning) ' : '$(plug) ') + 'Connect Live';
    bar.show();
  }

  function paint(s) {
    if (s !== active) return;
    bar.command = 'consolePilotLive.stop';
    bar.backgroundColor = new v.ThemeColor('statusBarItem.warningBackground');
    const title = s.child ? 'Live child PID ' + s.child : 'Connecting Live';
    bar.text = (s.busy ? '$(sync~spin) ' : '$(broadcast) ') + title + ' | Stop';
    const identity = s.child ? 'Terminal API PID ' + s.editor + ' | PowerShell PID ' + s.shell +
      ' | Relay PID ' + s.worker + ' | Child PID ' + s.child : title;
    bar.tooltip = [identity, risk, takeover].join('\n\n');
    bar.show();
  }

  function detach(s, reason, error = true, redraw = true) {
    if (!s || s !== active) return;
    active = undefined;
    s.reason = reason;
    const pending = s.call;
    s.call = undefined;
    if (pending) {
      clearTimeout(pending.timer);
      pending.reject(Error());
    }
    // Closing stdin withdraws the link. Never kill the shared program.
    if (s.clientProcess?.stdin.writable) s.clientProcess.stdin.end();
    if (redraw) idle(reason + '\n' + takeover, error);
  }

  function valid(s, editor) {
    return s === active && s.t === w.activeTerminal && !blocked(s.t) &&
      pid(editor) && editor === s.editor;
  }

  // This is the entire persistent record. A pin identifies the installation,
  // confers no access to a running console and is never restored as a session.
  function remember({file, digest}) {
    return context.globalState.update(storageKey, { file, digest });
  }

  async function configure() {
    if (active) {
      bar.tooltip = 'Stop the current connection before changing the runtime.\n\n' + takeover;
      return;
    }
    if (configuring) return;
    const why = blocked(undefined, true);
    if (why) return idle(why, true);
    if (dev) return idle('Development uses runtime.json beside the extension folder.');
    configuring = true;
    idle();
    let message = 'Runtime selection canceled. Existing configuration retained.', failed = false;
    try {
      const chosen = await chooseRuntime();
      if (chosen) {
        if (blocked(undefined, true)) throw Error();
        await remember(chosen);
        message = 'Runtime configured. Click Connect Live to start sharing.';
      }
    } catch {
      message = reconfigure;
      failed = true;
    } finally {
      configuring = false;
      idle(message, failed);
    }
  }

  async function connect() {
    if (active || configuring) return;
    const t = w.activeTerminal;
    const why = blocked(t);
    if (why || !t) return idle(why || setup, true);
    const s = active = { t, step: 0 };
    paint(s);
    try {
      s.editor = await t.processId;
      if (!valid(s, s.editor)) return detach(s, 'Check the selected tab and terminal API PID.');
      let selected;
      if (dev) {
        selected = runtime(path.resolve(__dirname, '..', 'runtime.json'));
      } else {
        const saved = context.globalState.get(storageKey);
        if (saved === undefined) {
          selected = await chooseRuntime();
          if (!selected) return detach(s, 'Runtime selection canceled.', false);
          if (!valid(s, await t.processId)) return detach(s, 'Terminal or policy changed.');
          await remember(selected);
        } else {
          selected = runtime(saved.file);
          if (selected.digest !== saved.digest) throw Error();
        }
      }
      if (s !== active) return;
      Object.assign(s, selected, adapter(path.join(dev ? selected.root : __dirname, 'tools')));
      const r = await request(s, { action: 'attach', editor: s.editor });
      if (r.status !== 'completed') return detach(s, r.output || 'Connection refused.');
      if (s.ended) return detach(s, 'Client closed during connection.');
      s.shell = r.shell;
      s.worker = r.worker;
      s.child = r.child;
      paint(s);
    } catch {
      detach(s, reconfigure + ' Check the installed local adapter files.');
    }
  }

  function startClient(s) {
    const child = s.clientProcess = spawn(s.python, ['-I', '-B', '-u', s.client, '--kit-root', s.root], {
      cwd: s.tools, windowsHide: true, shell: false, stdio: ['pipe', 'pipe', 'pipe']
    });
    child.on('error', () => detach(s, 'Local Python client failed to start or run.'));
    for (const stream of [child.stdin, child.stdout, child.stderr])
      stream.on('error', () => detach(s, 'Local client pipe error.'));
    child.stderr.resume();
    function closed() {
      s.ended = true;
      if (!s.call?.received) detach(s, 'Local console connection closed.');
    }
    child.once('close', closed);
    child.stdout.once('end', closed);
    child.stdout.on('data', chunk => {
      if (active !== s) return;
      const call = s.call;
      // ASCII-escaped helper output can take 12 bytes per Unicode scalar.
      if (!call || call.received || call.size + chunk.length > 1024 * 1024)
        return detach(s, 'Unexpected local client output.');
      call.size += chunk.length;
      call.chunks.push(chunk);
      if (!chunk.includes(10)) return;
      try {
        const response = parse(Buffer.concat(call.chunks), s, call.action);
        call.received = true;
        Promise.resolve(s.t.processId).then(editor => {
          if (s.call !== call) return;
          if (!valid(s, editor)) return detach(s, 'Terminal or policy changed.');
          clearTimeout(call.timer);
          s.call = undefined;
          call.resolve(response);
        }).catch(() => detach(s, 'Unable to verify the selected terminal.'));
      } catch {
        detach(s, 'Invalid response or changed console identity.');
      }
    });
  }

  // Only the current request owns a timeout and a completion callback.
  // A session can remain idle indefinitely without accumulating listeners.
  function request(s, data) {
    return new Promise((resolve, reject) => {
      if (s !== active || s.call) return reject(Error());
      const call = s.call = { resolve, reject, action: data.action, chunks: [], size: 0,
        timer: setTimeout(() => detach(s, 'Local client response timed out.'), requestMs) };
      Promise.resolve(s.t.processId).then(editor => {
        if (s.call !== call) return;
        if (!valid(s, editor)) return detach(s, 'Terminal or policy changed.');
        if (runtime(s.file).digest !== s.digest || adapter(s.tools).helpers !== s.helpers)
          return detach(s, 'Local files changed. ' + reconfigure);
        if (data.action === 'attach') startClient(s);
        if (s.call !== call || !s.clientProcess.stdin.writable) return detach(s, 'Local link closed.');
        s.sent = true;
        s.clientProcess.stdin.write(JSON.stringify(data) + '\n', 'utf8');
      }).catch(() => detach(s, 'Local adapter unavailable. ' + reconfigure));
    });
  }

  const result = obj => new v.LanguageModelToolResult([new v.LanguageModelTextPart(JSON.stringify(obj))]);
  const refuse = reason => result({ status: 'refused', output: reason, instruction: 'Stop. Do not retry or switch tools.' });

  async function invoke(options, token) {
    const s = active;
    if (!s?.child) return refuse('Console Pilot Live is disconnected. ' + setup);
    if (s.busy) return refuse('A Console Pilot Live request is already pending.');
    const input = options.input;
    if (!input || typeof input !== 'object' || Array.isArray(input) || !Object.hasOwn(input, 'action'))
      return refuse('Expected one action.');
    const { action, text } = input;
    if (typeof action !== 'string' || !actions.has(action)) return refuse('Unknown action.');
    if (sendsText(action)) {
      if (Object.keys(input).length !== 2 || !Object.hasOwn(input, 'text') || typeof text !== 'string')
        return refuse('Expected exactly action and a text string. No input sent.');
      if (action === 'key' && !keys.has(text)) return refuse('Unsupported named key. No input sent.');
      if (action === 'type' && !text.length) return refuse('Type needs nonempty text. No input sent.');
      if (/[\x00-\x1f\x7f-\x9f\u2028\u2029\p{Cs}]/u.test(text))
        return refuse('Expected single-line Unicode without control characters. No input sent.');
      if (Buffer.byteLength(JSON.stringify({step:s.step+1,request:{action,text}}),'utf8') > 4*1024*1024)
        return refuse('Encoded request exceeds the 4 MiB local message budget. No input sent.');
    } else if (Object.keys(input).length !== 1) return refuse('This action takes no text.');
    s.busy = true;
    s.sent = false;
    const cancel = token.onCancellationRequested(() => detach(s, 'Request canceled.'));
    paint(s);
    try {
      if (token.isCancellationRequested) return refuse('Request canceled before dispatch.');
      s.step++;
      const data = sendsText(action) ? { action, text } : { action };
      const r = await request(s, data);
      const close = s.ended || r.state === 'released' || r.status !== 'completed';
      if (close) {
        const failed = r.status !== 'completed';
        detach(s, failed ? 'Action ' + r.status + '. ' + r.output : 'Sharing ended.', failed);
      }
      if (r.status !== 'completed') {
        r.instruction = 'Stop. Ask the operator to inspect the child. Do not retry or change tools.';
      }
      return result({ ...r, sharing: close ? 'stopped' : 'active' });
    } catch {
      detach(s, 'Terminal or local files changed.');
      return s.sent ? result({ status: 'unknown', output: s.reason,
        instruction: 'Stop. The action may still run. Ask the operator to inspect the terminal.' }) : refuse(s.reason);
    } finally {
      s.busy = false;
      cancel.dispose();
      paint(s);
    }
  }

  context.subscriptions.push(
    bar,
    v.commands.registerCommand('consolePilotLive.connect', connect),
    v.commands.registerCommand('consolePilotLive.reconfigure', configure),
    v.commands.registerCommand('consolePilotLive.stop', () => detach(active, 'Sharing stopped.', false)),
    w.onDidCloseTerminal(t => {
      if (active?.t === t) detach(active, 'Terminal closed.');
    }),
    w.onDidChangeActiveTerminal(t => {
      if (active && active.t !== t) detach(active, 'Terminal selection changed.');
    }),
    v.workspace.onDidChangeConfiguration(() => {
      if (active && blocked(active.t)) detach(active, 'Configuration changed.');
    }),
    v.lm.registerTool('consolePilotLive_run', {
      prepareInvocation() { return { invocationMessage: 'Using Console Pilot Live' }; },
      invoke
    }),
    { dispose() { detach(active, 'Extension stopped.', false, false); } }
  );
  idle();
  return { active: () => Boolean(active) };
}

module.exports = { register };
