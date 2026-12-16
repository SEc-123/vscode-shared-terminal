"""One operator-initiated, foreground-only connection to one existing child."""
import json
import os
import time

import foreground_ipc as ipc
from foreground_link import valid, KEYS
from view import bounded

# The short window only covers finding a client. No deadline after pairing.
PAIR_SECONDS = 120
FRAME_SECONDS = 4


def payload(args):
    action = args["action"]
    if action == "key":
        return KEYS[args["text"]]
    if action == "interrupt":
        return b"\x03"
    if action in ("input", "type"):
        return args["text"].encode("utf-8") + (b"\r" if action == "input" else b"")
    return None


class Share:
    def __init__(self, app, mode):
        self.app, self.mode = app, mode
        self.pty, self.view = app.pty, app.view
        self.pid = self.pty.pid
        self.editor = None
        self.revoked = False
        self.manual = False

    def stopped(self):
        # A local stop always wins over a waiting request. Never put input
        # from this outer control menu onto the child's own input stream.
        if self.revoked:
            return True
        while True:
            key = self.app.key()
            if not key:
                return False
            if key in ("q", "h"):
                self.revoked = True
                self.manual = key == "h"
                return True

    def check(self):
        if self.app.pty is not self.pty or self.pty.pid != self.pid or self.pty.output_error:
            return "changed"
        members = self.app.members()
        if self.editor is not None and self.editor not in members:
            return "wrong_session"
        if self.pty.poll() is not None:
            return "exited"

    def display(self, prefix):
        self.app.indicator = f"[{prefix} | {self.mode} | child {self.pid}] Q stop   H take over"
        print(self.app.indicator)

    def finish(self, peer, frame):
        peer.send(frame)
        # Give the client a short chance to read the final frame. Keep
        # processing stop and takeover even if a client fails to disconnect.
        until = time.monotonic() + 0.6
        while time.monotonic() < until and not self.stopped() and peer.alive():
            time.sleep(0.01)

    def reject(self, peer, why):
        print("Request refused.", why)
        self.finish(peer, {"reject": why})

    def apply(self, action, writing, args, peer):
        if action == "attach":
            print(f"Connected client {peer.peer_pid} | PowerShell {self.app.shell} | relay {os.getpid()}")
            if self.editor is not None:
                print("Terminal API PID", self.editor, "verified in the relay's outer console.")
            return "Live. Screen and read contain only text drawn during this share."
        if writing is not None:
            # One commit, one UTF-8 stream, no synthetic key events. Between
            # blocks the operator can reclaim this same child. Never auto-clear
            # a partial edit or append a newline after losing the connection.
            pos = 0
            deadline = time.monotonic() + 10
            try:
                while pos < len(writing):
                    if (self.stopped() or self.check() or not peer.alive()
                            or time.monotonic() >= deadline):
                        raise OSError("Live input interrupted")
                    end = min(len(writing), pos + 8192)
                    while end < len(writing) and (writing[end] & 0xc0) == 0x80:
                        end -= 1
                    self.pty.write(writing[pos:end])
                    pos = end
            except OSError:
                print("Input stopped. The child may have received part or all of it. Inspect locally. Do not retry.")
                raise
            print("Sent", action, len(writing), "bytes")
            return ("Written once to the nested console. Processing and completion are unconfirmed. "
                    "Inspect read or screen. Do not repeat automatically.")
        if action == "release":
            return "Sharing stopped. The child may keep running."
        if action == "read":
            text = self.view.take()
            description = "New text since live sharing or previous read."
        else:
            _, lines, x, y = self.view.shared_screen()
            text = bounded("\n".join(lines).rstrip(), 65000)
            description = f"Approximate live view. Pre-share cells omitted. Cursor row {y+1}, column {x+1}."
        return description + "\n" + (text or "[no new visible text]")

    def respond(self, peer, step, args):
        action = args["action"]
        if action == "attach" and self.mode == "extension":
            self.editor = args["editor"]
        writing = payload(args)
        reason = self.check()
        if reason:
            return self.reject(peer, reason)
        fields = dict(step=step, action=action, shell=self.app.shell, worker=os.getpid(), child=self.pid)
        if action == "attach" and self.editor is not None:
            fields["editor"] = self.editor
        # Two-phase handoff is for identity and cancellation. No UI involved.
        peer.send(dict(fields, prepared=True))
        deadline = time.monotonic() + FRAME_SECONDS
        while time.monotonic() < deadline:
            if self.stopped() or not peer.alive():
                return
            frame = peer.recv()
            if frame is not None:
                break
            time.sleep(0.01)
        else:
            return
        if (frame != {"commit": step} or type(frame["commit"]) is not int
                or self.check() or not peer.alive() or self.stopped()):
            return
        output = self.apply(action, writing, args, peer)
        if self.stopped():
            return
        close = action == "release"
        packet = dict(fields, status="completed", state="released" if close else "ready",
                      output=output, outcome="idle" if action == "attach" else "ok")
        if close:
            return self.finish(peer, packet)
        self.display(f"LIVE #{step} {action}")
        peer.send(packet)
        return True

    def serve(self, peer):
        deadline = time.monotonic() + FRAME_SECONDS
        step = 0
        while not self.stopped():
            self.app.tick()
            if step == 0 and time.monotonic() > deadline:
                return
            if self.pty.poll() is not None or not peer.alive():
                return
            frame = peer.recv()
            if frame is None:
                time.sleep(0.02)
                continue
            args = frame.get("request")
            if set(frame) != {"step", "request"} or not valid(args, self.mode):
                return self.reject(peer, "invalid")
            if type(frame["step"]) is not int or frame["step"] != step or (step == 0) != (args["action"] == "attach"):
                return self.reject(peer, "wrong_order")
            if not self.respond(peer, step, args):
                return
            step += 1

    def run(self):
        listener = peer = None
        try:
            if self.check() or self.stopped():
                return
            listener = ipc.Listener(self.mode)
            self.view.boundary(True)
            prompt = "Console Pilot Live: Connect" if self.mode == "extension" else "request_console_live action attach"
            print("Waiting for", prompt, "| 120 seconds to connect")
            self.display("SHARING / WAITING")
            until = time.monotonic() + PAIR_SECONDS
            while not self.stopped() and self.pty.poll() is None:
                if time.monotonic() >= until:
                    print("No client paired within the connection window.")
                    return
                self.app.tick()
                peer = listener.accept()
                if peer is not None:
                    # One pipe instance, no new client after loss. The original
                    # child can still be used from the operator's local menu.
                    self.serve(peer)
                    return
                time.sleep(0.02)
        except (OSError, RuntimeError) as exc:
            if listener is None:
                print("Cannot share. Check for another active session or local policy.")
            else:
                print("Client or console unavailable. Check the kit, Python image and current program.")
            print("Local diagnostic", type(exc).__name__)
        finally:
            self.revoked = True
            if peer is not None:
                peer.close()
            if listener is not None:
                listener.close()
            self.view.boundary(False)
            self.app.indicator = ""
            print("Sharing off. Previously submitted work may continue.")
