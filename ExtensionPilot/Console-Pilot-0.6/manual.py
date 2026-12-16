"""Local keyboard takeover for an outer Windows console and a VT child.

Call drive only while this foreground Python process owns console input.
It changes no output modes, installs no hooks and does not read screen contents.
"""

import ctypes as ct
import os
import time


# Win32 INPUT_RECORD is a WORD followed by a DWORD-aligned 16-byte union.
# Fixed widths keep the keyboard layout explicit. Other event types are skipped.
_WORD, _DWORD, _BOOL = ct.c_uint16, ct.c_uint32, ct.c_int32


class _Key(ct.Structure):
    _fields_ = [("down", _BOOL), ("repeat", _WORD), ("vk", _WORD),
                ("scan", _WORD), ("char", _WORD), ("flags", _DWORD)]


class _Record(ct.Structure):
    _fields_ = [("kind", _WORD), ("key", _Key)]


_KEY_EVENT = 1
_PROCESSED, _LINE, _ECHO, _VT_INPUT = 0x1, 0x2, 0x4, 0x200
_CLEAR = _PROCESSED | _LINE | _ECHO | _VT_INPUT
_INTERVAL = 0.04


class _Console:
    """Only the actual drive call obtains a handle to this process's stdin."""

    def __init__(self):
        if os.name != "nt":
            raise OSError("Manual control requires a Windows console.")
        api = self.api = ct.WinDLL("kernel32", use_last_error=True)
        handle = ct.c_void_p
        api.GetStdHandle.argtypes = [_DWORD]
        api.GetStdHandle.restype = handle
        api.WaitForSingleObject.argtypes = [handle, _DWORD]
        api.WaitForSingleObject.restype = _DWORD
        api.GetConsoleMode.argtypes = [handle, ct.POINTER(_DWORD)]
        api.SetConsoleMode.argtypes = [handle, _DWORD]
        api.FlushConsoleInputBuffer.argtypes = [handle]
        api.GetNumberOfConsoleInputEvents.argtypes = [handle, ct.POINTER(_DWORD)]
        api.ReadConsoleInputW.argtypes = [handle, ct.POINTER(_Record), _DWORD, ct.POINTER(_DWORD)]
        for fn in (api.GetConsoleMode, api.SetConsoleMode, api.FlushConsoleInputBuffer,
                   api.GetNumberOfConsoleInputEvents, api.ReadConsoleInputW):
            fn.restype = _BOOL
        self.handle = api.GetStdHandle(-10 & 0xffffffff)  # STD_INPUT_HANDLE, borrowed
        if self.handle in (None, handle(-1).value):
            raise OSError("No interactive console input handle.")
        self.buf = (_Record * 64)()

    def mode(self):
        mode = _DWORD()
        if not self.api.GetConsoleMode(self.handle, ct.byref(mode)):
            raise ct.WinError(ct.get_last_error())
        return mode.value

    def set_mode(self, mode):
        if not self.api.SetConsoleMode(self.handle, mode):
            raise ct.WinError(ct.get_last_error())

    def flush(self):
        if not self.api.FlushConsoleInputBuffer(self.handle):
            raise ct.WinError(ct.get_last_error())

    def size(self):
        return os.get_terminal_size(1)

    def read(self, timeout_ms):
        wait = self.api.WaitForSingleObject(self.handle, timeout_ms)
        if wait == 258:  # WAIT_TIMEOUT
            return ()
        if wait != 0:
            raise ct.WinError(ct.get_last_error())
        n = _DWORD()
        if not self.api.GetNumberOfConsoleInputEvents(self.handle, ct.byref(n)):
            raise ct.WinError(ct.get_last_error())
        if not n.value:
            return ()
        if not self.api.ReadConsoleInputW(self.handle, self.buf, min(n.value, len(self.buf)), ct.byref(n)):
            raise ct.WinError(ct.get_last_error())
        return (self.buf[i].key for i in range(n.value) if self.buf[i].kind == _KEY_EVENT)


# VK_LEFT, UP, RIGHT, DOWN, HOME, END and keypad center.
_CURSOR = {0x25: "D", 0x26: "A", 0x27: "C", 0x28: "B", 0x24: "H", 0x23: "F", 0x0c: "E"}
_TILDE = {0x2d: 2, 0x2e: 3, 0x21: 5, 0x22: 6}  # insert, delete, page up/down
_TILDE.update(enumerate((15, 17, 18, 19, 20, 21, 23, 24), start=0x74))  # F5-F12
_CTRL = {0x20: 0, 0x32: 0, 0xdb: 27, 0xdc: 28, 0xdd: 29, 0x36: 30, 0xbd: 31}


class _Keyboard:
    def __init__(self):
        self.high = None

    def encode(self, key):
        """Return one VT key, b'' for ignored events, or None to take back control."""
        vk, ch = key.vk, key.char
        # Alt-numpad Unicode commits can arrive on the Alt key-up event.
        if not key.down and not (vk == 0x12 and ch):
            return b""
        alt = bool(key.flags & 3) and bool(key.down)
        ctrl = bool(key.flags & 12)
        shift = bool(key.flags & 16)
        if ch == 0x1d or (ctrl and not alt and (ch == ord("]") or vk == 0xdd)):
            return None
        if 0xd800 <= ch <= 0xdbff:
            self.high = ch
            return b""
        if 0xdc00 <= ch <= 0xdfff:
            ch = (0x10000 + ((self.high - 0xd800) << 10) + ch - 0xdc00
                  if self.high is not None else 0xfffd)
        self.high = None
        # Preserve committed AltGr characters instead of interpreting Ctrl+Alt
        # as a shortcut. For function keys F13-F24 use shifted F1-F12.
        if ctrl and alt and ch >= 32:
            return chr(ch).encode("utf-8")
        if 0x7c <= vk <= 0x87:
            vk -= 12
            shift = True
        mod = 1 + shift + 2 * alt + 4 * ctrl
        suffix = "" if mod == 1 else ";" + str(mod)
        if vk in _CURSOR:
            return ("\x1b[" + ("1" + suffix if suffix else "") + _CURSOR[vk]).encode("ascii")
        if vk in _TILDE:
            return ("\x1b[" + str(_TILDE[vk]) + suffix + "~").encode("ascii")
        if 0x70 <= vk <= 0x73:
            return (("\x1b[1" + suffix if suffix else "\x1bO") + "PQRS"[vk - 0x70]).encode("ascii")
        if vk == 9 and shift:
            return b"\x1b[Z"
        if vk == 8:
            ch = 8 if ctrl else 127
        elif vk == 13:
            ch = 10 if ctrl else 13
        elif vk in (9, 27):
            ch = vk
        elif ctrl and 0x41 <= vk <= 0x5a:
            ch = vk - 0x40
        elif ctrl and vk in _CTRL:
            ch = _CTRL[vk]
        elif not ch:
            return b""
        if ch == 0x1d:
            return None
        return (b"\x1b" if alt else b"") + chr(ch).encode("utf-8")


def _pump(console, send, drain, poll, resize):
    keyboard = _Keyboard()
    size = None
    next_frame = 0.0

    def frame():
        nonlocal next_frame, size
        now = time.monotonic()
        if now >= next_frame:
            drain()
            cols, rows = console.size()
            if cols > 0 and rows > 0 and size != (cols, rows):
                resize(cols, rows)
                size = (cols, rows)
            next_frame = now + _INTERVAL

    while True:
        code = poll()
        if code is not None:
            return code
        frame()
        wait = max(0, min(40, int((next_frame - time.monotonic()) * 1000 + 0.999)))
        for key in console.read(wait):
            data = keyboard.encode(key)
            if data is None:
                return poll()
            if not data:
                continue
            count = max(1, key.repeat)
            while count:
                # Large pastes and held keys must not starve output or resize.
                frame()
                code = poll()
                if code is not None:
                    return code
                amount = min(count, 1024 // len(data))
                try:
                    send(data * amount)
                except OSError:
                    code = poll()
                    if code is None:
                        raise
                    return code
                count -= amount


def _restore(console, original):
    for attempt in range(2):
        try:
            console.set_mode(original)
            if console.mode() == original:
                return
        except OSError:
            if attempt:
                raise
    raise OSError("Could not restore the original console input mode.")


def drive(send, drain, poll, resize):
    """Own the outer console until Ctrl+] (return None) or child exit (return code).

    send(bytes) writes UTF-8/VT to the child. drain() renders its output and
    poll() returns None or its exit code. resize(columns, rows) gets initial
    and changed dimensions. All callbacks must return promptly. There must
    be no other reader of the outer console while this function runs.
    """
    code = poll()
    if code is not None:
        drain()
        return code
    console = _Console()
    original = console.mode()
    entered = False
    try:
        # With processed input off, Ctrl+C is a key event, not a host signal.
        console.set_mode(original & ~_CLEAR)
        entered = True
        if console.mode() & _CLEAR:
            raise OSError("Console did not enter manual input mode.")
        code = _pump(console, send, drain, poll, resize)
        drain()
        return code
    finally:
        try:
            # Drop trailing paste/keystrokes before the outer prompt resumes.
            if entered:
                console.flush()
        finally:
            _restore(console, original)
