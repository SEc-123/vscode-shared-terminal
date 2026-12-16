"""Local, one-session Windows named pipe. No listener is created on import.

The endpoint identifies a kit, logon and mode. It is not an authorization
secret. One explicitly opened foreground share can accept exactly one peer.
"""
import ctypes as ct
from ctypes import wintypes as wt
import hashlib
import json
import os
from pathlib import Path
import struct
import threading


_kernel = ct.WinDLL("kernel32", use_last_error=True)
_advapi = ct.WinDLL("advapi32", use_last_error=True)
_H, _U, _B, _P = wt.HANDLE, wt.DWORD, wt.BOOL, ct.c_void_p
_PU = ct.POINTER(_U)
_PH = ct.POINTER(_H)
_INVALID = _P(-1).value
_HEADER = struct.Struct("<I")
# Same endpoint, ACL, length prefix and kernel buffer sizes. The buffer is
# flow control, not a line limit. Bound the memory of untrusted JSON messages.
BLOCK = 60 * 1024
MAX_MESSAGE = 4 * 1024 * 1024
MAX_RESULT = 65536
_PIPE_NOWAIT = 1
_PIPE_REJECT_REMOTE_CLIENTS = 8
_FIRST_INSTANCE = 0x00080000
_SQOS_IDENTIFICATION = 0x00100000 | 0x00010000
_PENDING = 536    # ERROR_PIPE_LISTENING
_CONNECTED = 535   # ERROR_PIPE_CONNECTED


class _SecurityAttributes(ct.Structure):
    _fields_ = [("length", _U), ("descriptor", _P), ("inherit", _B)]


def _api(lib, name, result, *parameters):
    fn = getattr(lib, name)
    fn.restype, fn.argtypes = result, parameters
    return fn


_create = _api(_kernel, "CreateNamedPipeW", _H, wt.LPCWSTR, _U, _U, _U, _U, _U, _U, _P)
_open = _api(_kernel, "CreateFileW", _H, wt.LPCWSTR, _U, _U, _P, _U, _U, _H)
_accept = _api(_kernel, "ConnectNamedPipe", _B, _H, _P)
_mode = _api(_kernel, "SetNamedPipeHandleState", _B, _H, _PU, _PU, _PU)
_client_pid = _api(_kernel, "GetNamedPipeClientProcessId", _B, _H, _PU)
_server_pid = _api(_kernel, "GetNamedPipeServerProcessId", _B, _H, _PU)
_peek = _api(_kernel, "PeekNamedPipe", _B, _H, _P, _U, _PU, _PU, _PU)
_read = _api(_kernel, "ReadFile", _B, _H, _P, _U, _PU, _P)
_write = _api(_kernel, "WriteFile", _B, _H, _P, _U, _PU, _P)
_process = _api(_kernel, "OpenProcess", _H, _U, _B, _U)
_self = _api(_kernel, "GetCurrentProcess", _H)
_image = _api(_kernel, "QueryFullProcessImageNameW", _B, _H, _U, wt.LPWSTR, _PU)
_wait = _api(_kernel, "WaitForSingleObject", _U, _H, _U)
_close = _api(_kernel, "CloseHandle", _B, _H)
_free = _api(_kernel, "LocalFree", _P, _P)
_token = _api(_advapi, "OpenProcessToken", _B, _H, _U, _PH)
_info = _api(_advapi, "GetTokenInformation", _B, _H, _U, _P, _U, _PU)
_sid = _api(_advapi, "ConvertSidToStringSidW", _B, _P, _PH)
_sddl = _api(_advapi, "ConvertStringSecurityDescriptorToSecurityDescriptorW",
             _B, wt.LPCWSTR, _U, _PH, _PU)


def _check(ok):
    if not ok:
        raise OSError(ct.get_last_error(), "Local pipe operation failed")


def _token_info(token, kind):
    size = _U()
    _info(token, kind, None, 0, ct.byref(size))
    if not 0 < size.value <= 65536:
        raise OSError("Cannot identify local peer")
    buf = ct.create_string_buffer(size.value)
    _check(_info(token, kind, buf, size, ct.byref(size)))
    return buf


def _identity(process):
    token = _H()
    _check(_token(process, 8, ct.byref(token)))  # TOKEN_QUERY
    try:
        user = _token_info(token, 1)            # TOKEN_USER starts with PSID
        stats = _token_info(token, 10)          # TokenId followed by AuthenticationId
        session = _token_info(token, 12)        # TokenSessionId
        sid = _P()
        _check(_sid(_P.from_buffer(user), ct.byref(sid)))
        try:
            return ct.wstring_at(sid), stats.raw[8:16], session.raw[:4]
        finally:
            _free(sid)
    finally:
        _close(token)


def _endpoint(mode, kit_root=None):
    if mode not in ("script", "extension"):
        raise OSError("Unknown local pipe mode")
    identity = _identity(_self())
    # Installed extension helpers live outside the operator's kit. Use only
    # the selected directory's canonical name, never import from this path.
    directory = Path(__file__).resolve().parent.parent if kit_root is None else Path(kit_root).resolve(strict=True)
    root = os.path.normcase(str(directory))
    sid, logon, session = identity
    key = b"\0".join((os.fsencode(root), sid.encode("ascii"), logon, session, mode.encode("ascii")))
    return "\\\\.\\pipe\\ConsolePilotLive5." + hashlib.sha256(key).hexdigest(), identity


def _program(handle):
    size = _U(32768)
    buf = ct.create_unicode_buffer(size.value)
    _check(_image(handle, 0, buf, ct.byref(size)))
    return os.path.normcase(buf.value)


def _peer(pipe, identity, get_pid):
    pid, local = _U(), _U()
    local_pid = _server_pid if get_pid is _client_pid else _client_pid
    _check(local_pid(pipe, ct.byref(local)))
    _check(get_pid(pipe, ct.byref(pid)))
    if local.value != os.getpid() or not pid.value:
        raise OSError("Missing local peer")
    # Retain the process handle to detect exit without trusting a reused PID.
    process = _process(0x00100000 | 0x1000, False, pid)  # SYNCHRONIZE | QUERY_LIMITED
    _check(process)
    try:
        if _identity(process) != identity or _wait(process, 0) != 258:  # WAIT_TIMEOUT
            raise OSError("Local peer identity mismatch")
        # Keep both halves on the same operator-configured Python binary.
        # This is a consistency check, not authentication of a particular AI.
        if _program(process) != _program(_self()) or pid.value == os.getpid():
            raise OSError("Mismatched local Python image or process")
        return pid.value, process
    except BaseException:
        _close(process)
        raise


def _unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("Duplicate key")
    return obj


def _invalid(_):
    raise ValueError("Invalid JSON number")


class Connection:
    def __init__(self, pipe, identity, get_pid):
        self._guard = threading.RLock()
        self._pipe = pipe
        self._incoming = bytearray()
        self._needed = _HEADER.size
        self.peer_pid, self._process = _peer(pipe, identity, get_pid)

    def close(self):
        # Closing the handle leaves already-written data available to the
        # peer. Do not flush synchronously or discard with DisconnectNamedPipe.
        with self._guard:
            if self._pipe is not None:
                _close(self._pipe)
                _close(self._process)
                self._pipe = self._process = None

    def alive(self):
        with self._guard:
            # A broken connection can still have buffered input. Peek alone
            # reports success in that case. A zero-length byte-mode NOWAIT
            # write checks the peer's read end without injecting a frame.
            return bool(self._pipe is not None and _wait(self._process, 0) == 258
                        and _peek(self._pipe, None, 0, None, None, None)
                        and _write(self._pipe, b"", 0, ct.byref(_U()), None))

    def send(self, item):
        if not isinstance(item, dict):
            raise OSError("Local pipe requires a JSON object")
        try:
            data = json.dumps(item, ensure_ascii=False, allow_nan=False,
                              separators=(",", ":")).encode("utf-8")
        except (ValueError, TypeError, OverflowError, RecursionError):
            raise OSError("Invalid local pipe object") from None
        if len(data) > MAX_MESSAGE:
            raise OSError("Local pipe frame too large")
        frame = _HEADER.pack(len(data)) + data
        with self._guard:
            if self._pipe is None:
                raise OSError("Local pipe closed")
            # NOWAIT can accept a prefix or zero bytes. Only advance by an
            # acknowledged count. Any error abandons the entire connection.
            import time
            pos, end = 0, time.monotonic() + 3
            try:
                while pos < len(frame):
                    part = frame[pos:pos + BLOCK]
                    count = _U()
                    _check(_write(self._pipe, part, len(part), ct.byref(count), None))
                    if count.value > len(part) or time.monotonic() > end:
                        raise OSError("Local pipe stalled")
                    pos += count.value
                    if not count.value:
                        time.sleep(0.002)
            except BaseException:
                self.close()
                raise

    def recv(self):
        with self._guard:
            if self._pipe is None:
                raise OSError("Local pipe closed")
            try:
                # Drain incrementally, never crossing a frame boundary.
                # A partial object is never offered to the commit protocol.
                for _ in range(16):
                    available, copied = _U(), _U()
                    _check(_peek(self._pipe, None, 0, None, ct.byref(available), None))
                    amount = min(available.value, self._needed - len(self._incoming), BLOCK)
                    if not amount:
                        if self._incoming and not self.alive():
                            raise OSError("Incomplete local pipe frame")
                        return None
                    buf = ct.create_string_buffer(amount)
                    _check(_read(self._pipe, buf, amount, ct.byref(copied), None))
                    if not 0 < copied.value <= amount:
                        raise OSError("Invalid local pipe read")
                    self._incoming.extend(buf.raw[:copied.value])
                    if len(self._incoming) < self._needed:
                        continue
                    if self._needed == _HEADER.size:
                        size, = _HEADER.unpack(self._incoming)
                        if not 2 <= size <= MAX_MESSAGE:
                            raise ValueError("Bad frame length")
                        self._needed += size
                    else:
                        break
                else:
                    return None
                body = self._incoming[_HEADER.size:]
                self._incoming = bytearray()
                self._needed = _HEADER.size
                item = json.loads(body.decode("utf-8"),
                                  object_pairs_hook=_unique, parse_constant=_invalid)
                if not isinstance(item, dict):
                    raise ValueError("Not an object")
                return item
            except (OSError, ValueError, OverflowError, RecursionError):
                self.close()
                raise OSError("Local pipe closed or invalid frame") from None


class Listener:
    def __init__(self, mode):
        name, self._identity = _endpoint(mode)
        self._guard = threading.Lock()
        desc = _P()
        acl = "D:P(A;;GA;;;" + self._identity[0] + ")"
        _check(_sddl(acl, 1, ct.byref(desc), None))
        try:
            attrs = _SecurityAttributes(ct.sizeof(_SecurityAttributes), desc, False)
            pipe = _create(name, 3 | _FIRST_INSTANCE, _PIPE_NOWAIT | _PIPE_REJECT_REMOTE_CLIENTS,
                           1, 2 * BLOCK, 2 * BLOCK, 0, ct.byref(attrs))
            _check(pipe != _INVALID)
            self._pipe = pipe
        finally:
            _free(desc)

    def accept(self):
        with self._guard:
            if self._pipe is None:
                raise OSError("Local listener closed")
            if not _accept(self._pipe, None):
                error = ct.get_last_error()
                if error == _PENDING:
                    return None
                if error != _CONNECTED:
                    raise OSError(error, "Local pipe accept failed")
            conn = Connection(self._pipe, self._identity, _client_pid)
            self._pipe = None
            return conn

    def close(self):
        with self._guard:
            if self._pipe is not None:
                _close(self._pipe)
                self._pipe = None


def connect(mode, kit_root=None):
    name, identity = _endpoint(mode, kit_root)
    pipe = _open(name, 0xC0000000, 0, None, 3, _SQOS_IDENTIFICATION, None)
    _check(pipe != _INVALID)
    try:
        _check(_mode(pipe, ct.byref(_U(_PIPE_NOWAIT)), None, None))
        return Connection(pipe, identity, _server_pid)
    except BaseException:
        _close(pipe)
        raise
