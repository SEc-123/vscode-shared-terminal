"""Foreground RPC over a single local connection. No bearer credentials.

The shell starts the listener. Only an explicit attach request can connect.
The person starts a share locally. An identity check and commit bind each
action to that same live connection. Public PID and
sequence metadata are checks on the same live connection, never credentials.
"""
import re
import json
import threading
import time

import foreground_ipc as ipc

ACTIONS = ("attach", "input", "type", "key", "read", "screen", "interrupt", "release")
KEYS = {"enter": b"\r", "tab": b"\t", "backspace": b"\x7f", "escape": b"\x1b",
        "up": b"\x1b[A", "down": b"\x1b[B", "right": b"\x1b[C", "left": b"\x1b[D",
        "home": b"\x1b[H", "end": b"\x1b[F", "delete": b"\x1b[3~", "pgup": b"\x1b[5~",
        "pgdn": b"\x1b[6~", "ctrl+d": b"\x04", "ctrl+z": b"\x1a"}
KEYS.update({"insert": b"\x1b[2~", "shift+tab": b"\x1b[Z"})
KEYS.update({f"f{i}": b"\x1bO" + bytes([code]) for i, code in enumerate(b"PQRS", 1)})
KEYS.update({f"f{i}": f"\x1b[{code}~".encode("ascii") for i, code in
             enumerate((15, 17, 18, 19, 20, 21, 23, 24), 5)})
KEYS.update({"ctrl+" + chr(96+n): bytes([n]) for n in range(1, 27) if n != 3})
# Literal text never carries key events, line separators or malformed UTF-16.
TEXT_PATTERN = r"^[^\u0000-\u001f\u007f-\u009f\u2028\u2029]*$"
DEADLINE = 12  # Per RPC only. No active session timer or action allowance.
RESULT_KEYS = {"action", "status", "state", "output", "step", "shell", "worker", "child", "outcome"}
OUTCOMES = ("idle", "ok")
REASONS = {
    "wrong_session": "The selected terminal API PID could not be verified in the launcher's console. Check the selected PowerShell tab. Nothing submitted.",
    "wrong_order": "This session needs a fresh attachment. Nothing submitted.",
    "console": "Unable to verify the original Windows console.",
    "exited": "The nested program exited. Nothing sent. Check the terminal.",
    "invalid": "The local request was invalid. Nothing submitted.",
    "changed": "The foreground process or terminal changed before dispatch.",
}


def valid_pid(value):
    return type(value) is int and 0 < value < 2**32


def valid(args, mode):
    if not isinstance(args, dict) or not isinstance(args.get("action"), str):
        return False
    action = args["action"]
    if action == "attach" and mode == "extension":
        return set(args) == {"action", "editor"} and valid_pid(args["editor"])
    if action in ("input", "type", "key"):
        if set(args) != {"action", "text"} or not isinstance(args["text"], str):
            return False
        if action == "key":
            return args["text"] in KEYS
        text = args["text"]
        return (bool(text) or action == "input") and bool(re.fullmatch(TEXT_PATTERN, text)) and not re.search(
            r"[\ud800-\udfff]", text)
    return action in ACTIONS and set(args) == {"action"}


def failure(reason, uncertain=False):
    return {"status": "unknown" if uncertain else "refused", "output": reason}


class BrokerLink:
    def __init__(self, mode, kit_root=None):
        if mode not in ("extension", "script"):
            raise ValueError("Invalid adapter")
        self.mode = mode
        self.kit_root = kit_root
        self._admission = threading.Lock()
        self.lost = threading.Event()
        self._guard = threading.Lock()
        self.conn = None
        self.sequence = 0
        self.identity = None

    def _drop(self):
        self.lost.set()
        if self.conn is not None:
            try:
                self.conn.close()
            except OSError:
                pass
            self.conn = None

    def close(self):
        self.lost.set()
        with self._guard:
            self._drop()

    def _monitor(self):
        # A tool call owns the pipe while waiting. Only monitor idle handles here.
        while not self.lost.wait(0.15):
            if not self._guard.acquire(False):
                continue
            try:
                if self.conn is None or not self.conn.alive():
                    self._drop()
            except OSError:
                self._drop()
            finally:
                self._guard.release()

    def call(self, args, cancel):
        if not valid(args, self.mode):
            return failure("Unsupported arguments. No request sent.")
        if not self._admission.acquire(False):
            return failure("Another request is active. No request queued.")
        try:
            # A liveness probe is not a competing user request.
            with self._guard:
                return self._call(args, cancel)
        finally:
            self._admission.release()

    def _call(self, args, cancel):
        try:
            if cancel.is_set() or self.lost.is_set():
                return failure("Connection closed or canceled. Attach explicitly.")
            attach = args["action"] == "attach"
            if attach and self.conn is not None:
                return failure("Already paired. Release the existing session before switching.")
            if not attach and self.conn is None:
                return failure("Not attached. Start sharing locally and request attach first.")
            if attach:
                try:
                    self.conn = ipc.connect(self.mode, self.kit_root)
                except OSError:
                    self._drop()
                    return failure("No available share for this kit and route. Check the visible waiting prompt. If already paired, take over locally before re-sharing.")
            return self._exchange(args, cancel)
        except OSError:
            self._drop()
            return failure("Local link unavailable. Check the foreground terminal.")

    def _exchange(self, args, cancel):
        committed = False
        n = self.sequence
        action = args["action"]
        editor = self.mode == "extension" and action == "attach"
        keys = RESULT_KEYS | {"editor"} if editor else RESULT_KEYS
        limit = time.monotonic() + DEADLINE
        reason = "The foreground connection closed before dispatch."
        try:
            frame = {"step": n, "request": args}
            if len(json.dumps(frame, ensure_ascii=False, separators=(",", ":")).encode("utf-8")) > ipc.MAX_MESSAGE:
                self._drop()
                return failure("Encoded request exceeds the 4 MiB local message budget. Nothing sent. Stop.")
            self.conn.send(frame)
            while not self.lost.is_set() and not cancel.is_set():
                if time.monotonic() >= limit:
                    reason = "Local connection timed out. Check the terminal."
                    break
                r = self.conn.recv()
                if r is None:
                    time.sleep(0.02)
                    continue
                if not committed and r.get("reject") in REASONS:
                    reason = REASONS[r["reject"]]
                    break
                if (type(r.get("step")) is not int or r["step"] != n or
                        r.get("action") != action or not valid_pid(r.get("shell")) or
                        not valid_pid(r.get("worker")) or not valid_pid(r.get("child")) or
                        len({r["shell"], r["worker"], r["child"]}) != 3 or
                        r.get("worker") != self.conn.peer_pid or
                        (editor and r.get("editor") != args["editor"])):
                    reason = "Reply identity mismatch before dispatch."
                    break
                pair = (r["shell"], r["worker"], r["child"])
                if self.identity is not None and pair != self.identity:
                    reason = REASONS["changed"]
                    break
                if not committed:
                    if r.get("prepared") is not True:
                        reason = REASONS["wrong_session"]
                        break
                    if cancel.is_set() or self.lost.is_set() or time.monotonic() >= limit:
                        break
                    self.identity = pair
                    # After this boundary a failure may have happened after execution.
                    committed = True
                    self.conn.send({"commit": n})
                    continue
                if (set(r) != keys or r["outcome"] not in OUTCOMES
                        or r["status"] not in ("completed", "failed", "unknown", "refused")
                        or r["state"] not in ("ready", "released")
                        or not isinstance(r["output"], str) or len(r["output"]) > ipc.MAX_RESULT
                        or (n == 0 and r["state"] != "ready")):
                    break
                self.sequence += 1
                if r["state"] == "released" or r["status"] != "completed":
                    self._drop()
                elif n == 0:
                    threading.Thread(target=self._monitor, daemon=True).start()
                return r
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            pass
        self._drop()
        if committed:
            return failure("Lost confirmation after commit. Inspect the terminal. Do not retry.", True)
        return failure(reason)
