"""Bounded plain-text view of one nested terminal. Never replay child VT."""
import codecs
import collections
import threading
import unicodedata


def dimensions(cols, rows):
    # Reserve a right margin and the manual-mode status row. Bound allocation
    # for pathological window sizes, without clipping ordinary wide terminals.
    w = max(1, min(32767, cols - 1))
    return w, max(1, min(32767, rows - 1, 524288 // w))


def bounded(text, limit=65000):
    if len(text) <= limit:
        return text
    return "[earlier text omitted]\n" + text[-(limit - 24):]


class Transcript:
    """Record the rendered changes of each row, not every VT paint operation.

    A real LF commits a line, including identical and blank lines. A cursor
    return or erase only edits pending cells. Keep a preview of drained rows
    to recognize a line editor repainting the same prefix on the next tick.
    """
    def __init__(self):
        self.dirty = {}
        self.preview = {}
        self.lines = collections.deque()
        self.size = 0
        self.dropped = False

    def mark(self, y, x, end=None):
        # Keep intentionally written spaces distinct from blank grid padding.
        left, right = self.dirty.get(y, (x, x))
        self.dirty[y] = min(left, x), max(right, x if end is None else end)

    def erase(self, y, start):
        if y in self.dirty:
            left, right = self.dirty[y]
            if left >= start:
                self.dirty.pop(y)
            else:
                self.dirty[y] = left, min(right, start)

    def append(self, text):
        if not text:
            return
        self.lines.append(text)
        self.size += len(text)
        while self.size > 1024 * 1024 or len(self.lines) > 65536:
            self.size -= len(self.lines.popleft())
            self.dropped = True

    def render(self, grid, through=None):
        previous = False
        for y in sorted(self.dirty):
            if through is not None and y > through:
                break
            start, end = self.dirty.pop(y)
            row = grid[y]
            line = "".join(row[:end]) + "".join(row[end:]).rstrip(" ")
            old = self.preview.get(y)
            # If the application rewrote a previous preview, report the new
            # suffix or the corrected span. Never compare different rows.
            if old is not None and line.startswith(old):
                piece = line[len(old):]
            else:
                piece = line[len("".join(row[:start])):]
            self.preview[y] = line
            if piece:
                if previous:
                    self.append("\n")
                self.append(piece)
                previous = True

    def finish(self, grid, y):
        self.render(grid, y)
        self.append("\n")
        self.preview.pop(y, None)

    def reset_positions(self, grid):
        self.render(grid)
        self.preview.clear()

    def drain(self, grid):
        self.render(grid)
        pieces = []
        if self.dropped:
            pieces.append("[earlier text omitted]\n")
            self.dropped = False
        space = 64000
        while self.lines and space:
            line = self.lines.popleft()
            pieces.append(line[:space])
            if len(line) > space:
                self.lines.appendleft(line[space:])
            used = min(len(line), space)
            space -= used
            self.size -= used
        if self.lines:
            pieces.append("\n[more unread text]")
        return "".join(pieces)


class View:
    def __init__(self, cols, rows):
        self.lock = threading.Lock()
        self.decoder = codecs.getincrementaldecoder("utf-8")("replace")
        self.cols, self.rows = cols, rows
        self.grid = [self.blank() for _ in range(rows)]
        self.x = self.y = self.version = 0
        self.saved = (0, 0)
        self.primary = None
        self.state = self.csi = ""
        self.transcript = Transcript()
        self.shared_picture = None

    def blank(self):
        return [" "] * self.cols

    def resize(self, cols, rows):
        with self.lock:
            if (cols, rows) == (self.cols, self.rows):
                return
            self.transcript.reset_positions(self.grid)
            self.cols, self.rows = cols, rows
            self.grid = [(r + self.blank())[:cols] for r in self.grid[-rows:]]
            self.grid.extend(self.blank() for _ in range(rows - len(self.grid)))
            self.primary = None
            self.move(self.x, self.y)
            self.version += 1
            if self.shared_picture is not None:
                self.shared_picture.resize(cols, rows)

    def boundary(self, enabled):
        with self.lock:
            # A read can only consume text received during this same share.
            # A new view starts with blank cells and no old scrollback, sorted
            # by the same cursor coordinates as the operator's display. A
            # program can of course print old content again while shared.
            self.shared_picture = None
            if enabled:
                fresh = View(self.cols, self.rows)
                fresh.x, fresh.y = self.x, self.y
                fresh.state, fresh.csi = self.state, self.csi
                self.shared_picture = fresh

    def shared_screen(self):
        with self.lock:
            if self.shared_picture is None:
                raise RuntimeError("No live screen")
            return self.shared_picture.picture()

    def take(self, local=False):
        with self.lock:
            view = self if local else self.shared_picture
            if view is None:
                return ""
            return view.transcript.drain(view.grid)

    def picture(self):
        with self.lock:
            return self.version, ["".join(row).rstrip() for row in self.grid], self.x, self.y

    def move(self, x, y):
        self.x = min(max(x, 0), self.cols - 1)
        self.y = min(max(y, 0), self.rows - 1)

    def lf(self, wrap=False):
        if not wrap:
            self.transcript.finish(self.grid, self.y)
        if self.y + 1 >= self.rows:
            if wrap and 0 in self.transcript.dirty:
                self.transcript.finish(self.grid, 0)
            self.grid.pop(0)
            self.grid.append(self.blank())
            self.transcript.preview = {i-1: line for i,line in self.transcript.preview.items() if i}
            self.transcript.dirty = {i-1: col for i,col in self.transcript.dirty.items() if i}
        else:
            self.y += 1
        if not wrap:
            self.transcript.preview.pop(self.y, None)

    def command(self, letter):
        raw = self.csi
        if raw in ("?1049", "?1047", "?47"):
            self.transcript.reset_positions(self.grid)
            if letter == "h" and self.primary is None:
                self.primary = self.grid, self.x, self.y
                self.grid = [self.blank() for _ in range(self.rows)]
                self.x = self.y = 0
            elif letter == "l" and self.primary:
                self.grid, self.x, self.y = self.primary
                self.primary = None
            return
        if not all(c in "0123456789;" for c in raw):
            return
        values = [min(int(v or 0), 32767) for v in raw.split(";")[:2]] + [0, 0]
        n, m = values[0] or 1, values[1] or 1
        x, y = min(self.x, self.cols - 1), self.y
        row = self.grid[y]
        if letter in "Hf":
            self.move(m - 1, n - 1)
        elif letter in "ABCDEFa":
            dx, dy = {"A":(0,-n), "B":(0,n), "C":(n,0), "a":(n,0),
                      "D":(-n,0), "E":(0,n), "F":(0,-n)}[letter]
            self.move(0 if letter in "EF" else x + dx, y + dy)
        elif letter in ("G", chr(96)):
            self.move(n - 1, y)
        elif letter == "d":
            self.move(x, n - 1)
        elif letter in "KJ":
            mode = values[0]
            if mode not in (0, 1, 2):
                return
            a, b = (x if mode == 0 else 0), (x + 1 if mode == 1 else self.cols)
            row[a:b] = [" "] * (b - a)
            if b == self.cols:
                self.transcript.erase(y, a)
            if letter == "J":
                for idx in range(self.rows):
                    if (idx < y and mode != 0) or (idx > y and mode != 1):
                        self.transcript.erase(idx, 0)
                        self.grid[idx] = self.blank()
        elif letter in "@PX":
            self.transcript.mark(y, x)
            count = min(n, self.cols - x)
            if letter == "X":
                row[x:x+count] = [" "] * count
            elif letter == "P":
                row[x:] = row[x+count:] + [" "] * count
            else:
                row[x:] = [" "] * count + row[x:self.cols-count]
        elif letter in "STLM":
            self.transcript.reset_positions(self.grid)
            start = 0 if letter in "ST" else y
            for _ in range(min(n, self.rows - start)):
                self.grid.pop(start if letter in "SM" else -1)
                self.grid.insert(self.rows - 1 if letter in "SM" else start, self.blank())
        elif letter == "s":
            self.saved = (x, y)
        elif letter == "u":
            self.move(*self.saved)

    def consume(self, c):
        if self.state in ("string", "end"):
            if c in "\x07\x9c" or (self.state == "end" and c == "\\"):
                self.state = ""
            else:
                self.state = "end" if c == "\x1b" else "string"
            return
        if c == "\x1b":
            self.state = "esc"
            return
        if self.state == "esc":
            self.state = ""
            if c == "[":
                self.csi, self.state = "", "csi"
            elif c in "]PX^_":
                self.state = "string"
            elif c in "()*+#%":
                self.state = "charset"
            elif c == "7":
                self.saved = self.x, self.y
            elif c == "8":
                self.move(*self.saved)
            elif c in "DE":
                self.lf()
                if c == "E":
                    self.x = 0
            return
        if self.state == "charset":
            self.state = ""
            return
        if self.state in ("csi", "ignore"):
            if "@" <= c <= "~":
                if self.state == "csi":
                    self.command(c)
                self.state = ""
            elif len(self.csi) < 80:
                self.csi += c
            else:
                self.state = "ignore"
            return
        if c in "\x90\x98\x9d\x9e\x9f":
            self.state = "string"
        elif c == "\x9b":
            self.csi, self.state = "", "csi"
        elif c == "\r":
            self.x = 0
        elif c == "\n":
            self.lf()
        elif c == "\b":
            self.move(self.x - 1, self.y)
        elif c == "\t":
            self.move((self.x // 8 + 1) * 8, self.y)
        elif c.isprintable() or c in "\u200c\u200d" or unicodedata.category(c) == "Zs":
            if unicodedata.category(c) in {"Mn", "Me"} or c in "\u200c\u200d":
                if self.x:
                    pos = self.x - 1
                    if pos and self.grid[self.y][pos] == "":
                        pos -= 1
                    self.transcript.mark(self.y, pos, self.x)
                    if len(self.grid[self.y][pos]) < 32:
                        self.grid[self.y][pos] += c
                return
            width = 2 if unicodedata.east_asian_width(c) in "WF" and self.cols > 1 else 1
            if self.x + width > self.cols:
                self.x = 0
                self.lf(wrap=True)
            self.transcript.mark(self.y, self.x, self.x + width)
            self.grid[self.y][self.x] = c
            if width == 2:
                self.grid[self.y][self.x+1] = ""
            self.x += width

    def feed(self, chunk):
        with self.lock:
            for c in self.decoder.decode(chunk):
                self.consume(c)
                if self.shared_picture is not None:
                    self.shared_picture.consume(c)
            self.version += 1
            if self.shared_picture is not None:
                self.shared_picture.version += 1
