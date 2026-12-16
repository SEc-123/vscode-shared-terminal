"""Attended Windows console relay. Run directly through Start-ConsolePilot.ps1."""
import ctypes as ct
from ctypes import wintypes as wt
import json
import msvcrt
import os
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]
from conpty import Pty
from view import View, dimensions
import manual
from console_server import Share

kernel = ct.WinDLL("kernel32", use_last_error=True)
kernel.GetConsoleProcessList.argtypes = (ct.POINTER(wt.DWORD), wt.DWORD)
kernel.GetConsoleProcessList.restype = wt.DWORD
kernel.GetConsoleMode.argtypes = (wt.HANDLE, ct.POINTER(wt.DWORD))
kernel.SetConsoleMode.argtypes = (wt.HANDLE, wt.DWORD)
kernel.GetConsoleMode.restype = kernel.SetConsoleMode.restype = wt.BOOL


def console_members(shell):
    pids = (wt.DWORD * 1024)()
    count = kernel.GetConsoleProcessList(pids, len(pids))
    members = set(pids[:count])
    if not 0 < count <= len(pids) or shell == os.getpid() or not {shell, os.getpid()} <= members:
        raise RuntimeError("Cannot verify the original shell and relay in this console.")
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        if not stream.isatty() or not kernel.GetConsoleMode(msvcrt.get_osfhandle(stream.fileno()), ct.byref(wt.DWORD())):
            raise RuntimeError("Real console handles are required for all three streams.")
    return members


def button():
    if msvcrt.kbhit():
        c = msvcrt.getwch()
        if c in ("\x00", "\xe0"):
            msvcrt.getwch()
        else:
            return c.lower()
    return ""


def show_text(text):
    # Only sanitized child data goes here. Prefix every line, never replay VT.
    if text:
        for line in text.removesuffix("\n").split("\n"):
            print("| " + line)


class Pilot:
    def __init__(self, shell, argv):
        self.shell = shell
        self.program = json.dumps(Path(argv[0]).name)
        self.size = dimensions(*os.get_terminal_size(1))
        self.view = View(*self.size)
        self.pty = Pty(argv, *self.size, self.view.feed)
        self.next_tick = 0
        self.indicator = ""

    def members(self):
        return console_members(self.shell)

    def resize(self, cols, rows):
        size = dimensions(cols, rows)
        if size != self.size and self.pty.poll() is None:
            self.size = size
            self.view.resize(*size)
            self.pty.resize(*size)

    def tick(self, force=False):
        if self.pty.output_error:
            raise OSError("The console output reader failed.")
        if force or time.monotonic() >= self.next_tick:
            self.resize(*os.get_terminal_size(1))
            text = self.view.take(local=True)
            if text:
                show_text(text)
                if self.indicator:
                    print(self.indicator)
            self.next_tick = time.monotonic() + 0.15

    def key(self):
        return button()

    def discard_keys(self):
        while msvcrt.kbhit():
            button()

    def take(self):
        self.members()
        out = msvcrt.get_osfhandle(sys.stdout.fileno())
        saved = wt.DWORD()
        if not kernel.GetConsoleMode(out, ct.byref(saved)):
            raise OSError("Cannot check the outer terminal output mode.")
        if not kernel.SetConsoleMode(out, saved.value | 0x05):
            raise OSError("Cannot enable local VT rendering.")
        last = -1
        previous = []
        def draw():
            nonlocal last, previous
            if self.pty.output_error:
                raise OSError("Console reader stopped.")
            rev, lines, x, y = self.view.picture()
            if rev == last:
                return
            # The outer console receives only our own cursor controls. Escape
            # sequences supplied by a child can never set its title/clipboard.
            body = ["\x1b[?25l"]
            if len(previous) != len(lines):
                body.append("\x1b[2J")
                previous = []
            label = f"Manual control | PID {self.pty.pid} | Ctrl+] returns to menu"
            body.append("\x1b[1;1H\x1b[2K" + label[:self.size[0]])
            for i, line in enumerate(lines):
                if not previous or previous[i] != line:
                    body.append(f"\x1b[{i+2};1H\x1b[2K" + line)
            body.append(f"\x1b[{y+2};{x+1}H\x1b[?25h")
            sys.stdout.write("".join(body))
            sys.stdout.flush()
            last, previous = rev, lines
        try:
            sys.stdout.write("\x1b[?1049h\x1b[H\x1b[2J")
            manual.drive(self.pty.write, draw, self.pty.poll, self.resize)
        finally:
            try:
                sys.stdout.write("\x1b[0m\x1b[?25h\x1b[?1049l")
                sys.stdout.flush()
                self.view.take(local=True)
            finally:
                if not kernel.SetConsoleMode(out, saved.value):
                    raise OSError("Cannot restore console output mode.")

    def menu(self):
        print(f"Console handles verified. Original PowerShell {self.shell} | relay {os.getpid()} | nested child {self.pty.pid}")
        print("The new program owns a separate Windows pseudoconsole inside this tab.")
        print("No secrets. Child text is untrusted. Lines beginning with | come from the child.")
        while self.pty.poll() is None:
            self.discard_keys()
            print(f"\nConsole Pilot Live menu | OFF | {self.program} child {self.pty.pid}")
            print("H manual   V local view   X close   E share with extension   S share with script")
            print("E or S starts sharing immediately. The connected client can execute code as you")
            print("and read new output until stopped. No per-action approval. Use only trusted sessions.")
            print("Keep secrets out. Q stops and H takes over. Press one key without Enter.")
            try:
                while self.pty.poll() is None:
                    self.tick()
                    choice = self.key()
                    if choice in ("h", "e", "s", "x", "v"):
                        break
                    time.sleep(0.035)
                else:
                    break
                self.members()
                if choice == "x":
                    if input("Close this nested console? Unsaved work can be lost. Type CLOSE then Enter: ") == "CLOSE":
                        return
                elif choice == "h":
                    self.discard_keys()
                    self.take()
                elif choice == "v":
                    show_text("\n".join(self.view.picture()[1]).rstrip())
                else:
                    route = "extension" if choice == "e" else "script"
                    session = Share(self, route)
                    session.run()
                    if session.manual and self.pty.poll() is None:
                        self.discard_keys()
                        self.take()
            except KeyboardInterrupt:
                print("\nLocal cancel. Verify the child's state before proceeding.")
        # Let the output reader finish. Closing an exited root also closes its
        # nested console. A detached application is outside our control.
        self.pty.close()
        self.tick(True)
        print(f"Nested program exited with status {self.pty.poll()}.")


def main():
    if sys.version_info < (3, 11) or len(sys.argv) < 3:
        raise RuntimeError("Use Start-ConsolePilot.ps1 with CPython 3.11 or later.")
    shell = int(sys.argv[1])
    console_members(shell)
    exe = Path(sys.argv[2])
    if not exe.is_absolute() or len(exe.drive) != 2:
        raise ValueError("Local executable required.")
    exe = exe.resolve(strict=True)
    if len(exe.drive) != 2 or not exe.is_file() or exe.suffix.lower() != ".exe":
        raise ValueError("Local executable required.")
    app = Pilot(shell, [str(exe), *sys.argv[3:]])
    try:
        app.menu()
    finally:
        app.pty.close()


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, ValueError) as exc:
        print("Console Pilot Live stopped.", str(exc), file=sys.stderr)
        raise SystemExit(1)
