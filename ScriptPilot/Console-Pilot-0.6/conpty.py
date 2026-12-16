"""Windows ConPTY transport for a single local console program (Python 3.11+).

The caller owns the outer terminal, keyboard, VT interpretation and consent.
The reader passes raw VT/UTF-8 bytes to on_output, which must return promptly.
Close the PTY from the controlling thread when done, including after poll().
"""

import ctypes as c
from ctypes import wintypes as w
import os
import queue
import subprocess
import threading


class _Coord(c.Structure):
    _fields_ = [("X", w.SHORT), ("Y", w.SHORT)]


class _Startup(c.Structure):
    _fields_ = [
        ("cb", w.DWORD), ("reserved", w.LPWSTR), ("desktop", w.LPWSTR), ("title", w.LPWSTR),
        ("x", w.DWORD), ("y", w.DWORD), ("width", w.DWORD), ("height", w.DWORD),
        ("xchars", w.DWORD), ("ychars", w.DWORD), ("fill", w.DWORD), ("flags", w.DWORD),
        ("show", w.WORD), ("reservedSize", w.WORD), ("reservedBytes", c.c_void_p),
        ("stdin", w.HANDLE), ("stdout", w.HANDLE), ("stderr", w.HANDLE),
    ]


class _StartupEx(c.Structure):
    _fields_ = [("startup", _Startup), ("attributes", c.c_void_p)]


class _Process(c.Structure):
    _fields_ = [("process", w.HANDLE), ("thread", w.HANDLE), ("pid", w.DWORD), ("tid", w.DWORD)]


_kernel = c.WinDLL("kernel32", use_last_error=True)
_H, _P, _D, _B, _N = w.HANDLE, c.c_void_p, w.DWORD, w.BOOL, c.c_size_t
_PH, _PD, _PN = c.POINTER(_H), c.POINTER(_D), c.POINTER(_N)


def _api(name, result, *args):
    try:
        fn = getattr(_kernel, name)
    except AttributeError:
        raise OSError("This Windows build lacks the required console API: " + name) from None
    fn.restype, fn.argtypes = result, args
    return fn


_create_pipe = _api("CreatePipe", _B, _PH, _PH, _P, _D)
_close = _api("CloseHandle", _B, _H)
_create_pt = _api("CreatePseudoConsole", c.c_long, _Coord, _H, _H, _D, _PH)
_resize_pt = _api("ResizePseudoConsole", c.c_long, _H, _Coord)
_close_pt = _api("ClosePseudoConsole", None, _H)
_init_list = _api("InitializeProcThreadAttributeList", _B, _P, _D, _D, _PN)
_set_attr = _api("UpdateProcThreadAttribute", _B, _P, _D, _N, _P, _N, _P, _PN)
_free_list = _api("DeleteProcThreadAttributeList", None, _P)
_create_process = _api("CreateProcessW", _B, w.LPCWSTR, w.LPWSTR, _P, _P, _B, _D,
                       _P, w.LPCWSTR, c.POINTER(_StartupEx), c.POINTER(_Process))
_read = _api("ReadFile", _B, _H, _P, _D, _PD, _P)
_write = _api("WriteFile", _B, _H, _P, _D, _PD, _P)
_wait = _api("WaitForSingleObject", _D, _H, _D)
_get_exit = _api("GetExitCodeProcess", _B, _H, _PD)
_terminate = _api("TerminateProcess", _B, _H, _D)
_open_thread = _api("OpenThread", _H, _D, _B, _D)
_cancel = _api("CancelSynchronousIo", _B, _H)
_EXTENDED_STARTUPINFO_PRESENT = 0x00080000
_PROC_THREAD_ATTRIBUTE_PSEUDOCONSOLE = 0x00020016


def _ok(result):
    if not result:
        raise c.WinError(c.get_last_error())


def _hr(code):
    if code < 0:
        raise OSError("ConPTY operation failed (HRESULT 0x%08X)" % (code & 0xffffffff))


def _size(cols, rows):
    if any(type(v) is not int or not 1 <= v <= 32767 for v in (cols, rows)):
        raise ValueError("ConPTY dimensions must be positive signed 16-bit integers")
    return _Coord(cols, rows)


def _pipe():
    read, write = _H(), _H()
    # A null SECURITY_ATTRIBUTES pointer makes both ends non-inheritable.
    _ok(_create_pipe(c.byref(read), c.byref(write), None, 65536))
    return read.value, write.value


def _launch(hpc, argv):
    size = _N()
    _init_list(None, 1, 0, c.byref(size))
    if not size.value or c.get_last_error() != 122:  # ERROR_INSUFFICIENT_BUFFER
        raise c.WinError(c.get_last_error())
    attrs = c.create_string_buffer(size.value)
    _ok(_init_list(attrs, 1, 0, c.byref(size)))
    try:
        # PSEUDOCONSOLE takes the HPCON itself as lpValue, not its address.
        _ok(_set_attr(attrs, 0, _PROC_THREAD_ATTRIBUTE_PSEUDOCONSOLE,
                      hpc, c.sizeof(_H), None, None))
        info, proc = _StartupEx(), _Process()
        info.startup.cb = c.sizeof(info)
        # STARTF_USESTDHANDLES with zeroed slots suppresses implicit copying
        # of redirected parent pipes. Console startup fills the three empty
        # slots from the pseudoconsole. No parent handle is changed or passed.
        info.startup.flags = 0x00000100
        info.attributes = c.addressof(attrs)
        command = c.create_unicode_buffer(subprocess.list2cmdline(argv))
        # Exact application path, parent cwd/environment, no inherited handles.
        _ok(_create_process(argv[0], command, None, None, False, _EXTENDED_STARTUPINFO_PRESENT,
                            None, None, c.byref(info), c.byref(proc)))
        _close(proc.thread)
        return proc.process, proc.pid
    finally:
        _free_list(attrs)


def _cancel_io(thread):
    if thread and thread.is_alive():
        handle = _open_thread(1, False, thread.native_id)  # THREAD_TERMINATE for CancelSynchronousIo
        if handle:
            try:
                if thread.is_alive():
                    _cancel(handle)
            finally:
                _close(handle)


def _write_bytes(sink, data, stopped):
    """Stream a single submission. Progress is the acknowledged byte offset.

    Never resubmit a prefix, infer a count on failure or add a delimiter.
    """
    offset = 0
    while offset < len(data):
        if stopped():
            raise OSError("ConPTY input stopped")
        part = data[offset:offset + 65536]
        count = _D()
        _ok(_write(sink, part, len(part), c.byref(count), None))
        if not 0 < count.value <= len(part):
            raise OSError("Unconfirmed ConPTY write. Do not retry.")
        offset += count.value


class Pty:
    """Single nested console. One synchronous send at a time, no input queue."""

    def __init__(self, argv, cols, rows, on_output):
        if (not isinstance(argv, (tuple, list)) or not argv
                or not all(isinstance(s, str) and "\0" not in s for s in argv)
                or not os.path.isabs(argv[0]) or len(os.path.splitdrive(argv[0])[0]) != 2
                or not argv[0].lower().endswith(".exe")):
            raise ValueError("Choose an absolute local console .exe and a list of string arguments")
        if not callable(on_output):
            raise TypeError("A byte output callback is required")
        dimensions = _size(cols, rows)
        self._guard = threading.Lock()
        self._sending = threading.Lock()
        self._closing = threading.Lock()
        self._requests = queue.SimpleQueue()
        self._reader = self._writer = None
        self._closed = self._uncertain = False
        self._callback = on_output
        self.output_error = None
        self._hpc = self._process = self._exit = None
        inp = out = source = sink = None
        try:
            try:
                inp, sink = _pipe()
                source, out = _pipe()
                hpc = _H()
                _hr(_create_pt(dimensions, inp, out, 0, c.byref(hpc)))
                self._hpc = hpc.value
                self._reader = threading.Thread(target=self._drain, args=(source,),
                                                name="conpty-output", daemon=True)
                self._reader.start()
                source = None  # Reader now owns this handle.
                self._writer = threading.Thread(target=self._feed, args=(sink,),
                                                name="conpty-input", daemon=True)
                self._writer.start()
                sink = None
                self._process, self.pid = _launch(self._hpc, argv)
            finally:
                # ConPTY owns its own references. Keeping another writer open
                # here would prevent the reader from observing EOF.
                for handle in (inp, out, source, sink):
                    if handle:
                        _close(handle)
        except BaseException:
            self.close()
            raise

    def _drain(self, source):
        buf, count = c.create_string_buffer(16384), _D()
        try:
            while True:
                if not _read(source, buf, len(buf), c.byref(count), None):
                    error = c.get_last_error()
                    if error not in (109, 232, 995) and not self.output_error:
                        self.output_error = c.WinError(error)
                    return
                if not count.value:
                    return
                if self.output_error is None:
                    try:
                        self._callback(buf.raw[:count.value])
                    except BaseException as error:
                        # Keep draining even after a callback failure, otherwise
                        # ClosePseudoConsole can deadlock on a full output pipe.
                        self.output_error = error
        finally:
            _close(source)

    def _feed(self, sink):
        try:
            while True:
                item = self._requests.get()
                if item is None:
                    return
                data, done, errors = item
                try:
                    _write_bytes(sink, data, lambda: self._closed or self._uncertain)
                except BaseException as error:
                    errors.append(error)
                finally:
                    done.set()
        finally:
            _close(sink)

    def write(self, data):
        """One logical write. A timeout poisons this input stream."""
        if not isinstance(data, bytes) or not data:
            raise ValueError("Supply nonempty bytes")
        if not self._sending.acquire(False):
            raise BlockingIOError("ConPTY input already pending")
        try:
            done, errors = threading.Event(), []
            with self._guard:
                if self._closed or self._uncertain or self.output_error is not None:
                    raise OSError("ConPTY unavailable")
                self._requests.put((data, done, errors))
            if not done.wait(2.0):
                self._uncertain = True
                _cancel_io(self._writer)
                raise TimeoutError("ConPTY input may have arrived. Do not retry.")
            if errors:
                self._uncertain = True
                raise errors[0]
        finally:
            self._sending.release()

    def resize(self, cols, rows):
        dimensions = _size(cols, rows)
        with self._guard:
            if self._closed:
                raise OSError("ConPTY closed")
            _hr(_resize_pt(self._hpc, dimensions))

    def poll(self):
        """Return the original child's actual DWORD exit status, or None."""
        with self._guard:
            if self._process is not None and self._exit is None:
                state = _wait(self._process, 0)
                if state == 0:
                    code = _D()
                    _ok(_get_exit(self._process, c.byref(code)))
                    self._exit = code.value
                elif state != 258:
                    raise c.WinError(c.get_last_error())
            return self._exit

    def close(self):
        """Close only this nested console. Its attached programs can exit."""
        if threading.current_thread() is self._reader:
            raise RuntimeError("Close from outside the output callback")
        with self._closing:
            with self._guard:
                if self._closed:
                    return
                self._closed = True
                self._requests.put(None)
            if self._writer and self._writer.ident is not None:
                self._writer.join(0.15)
                _cancel_io(self._writer)
            if self._hpc:
                # Keep the output pump running until ConPTY has flushed its VT.
                _close_pt(self._hpc)
                self._hpc = None
            if self._process:
                try:
                    if _wait(self._process, 1000) == 258:
                        _terminate(self._process, 1)
                        _wait(self._process, 1000)
                    if self.poll() is None:
                        raise OSError("Nested console shutdown unconfirmed")
                finally:
                    with self._guard:
                        _close(self._process)
                        self._process = None
            for thread in (self._reader, self._writer):
                if thread and thread.ident is not None:
                    thread.join(1.0)
                    if thread.is_alive():
                        _cancel_io(thread)
                        thread.join(0.25)
                    if thread.is_alive():
                        raise OSError("ConPTY I/O thread did not stop")
