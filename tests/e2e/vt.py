"""Mini terminal emulator (VT100/xterm subset) to take text "screenshots" of a
TUI, with a map of red cells."""
import re
import unicodedata

RED_256 = {1, 9, 124, 160, 196, 197, 203}


def cwidth(ch):
    if unicodedata.combining(ch):
        return 0
    return 2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1


class Cell:
    __slots__ = ("ch", "red", "ul", "bg", "org")

    def __init__(self, ch=" ", red=False, ul=False, bg=False, org=False):
        self.ch, self.red, self.ul, self.bg, self.org = ch, red, ul, bg, org


class Screen:
    def __init__(self, cols=100, rows=40):
        self.cols, self.rows = cols, rows
        self.main = self._blank()
        self.alt = self._blank()
        self.buf = self.main
        self.x = self.y = 0
        self.saved = (0, 0)
        self.red = self.ul = self.redbg = self.org = False
        self.top, self.bot = 0, rows - 1
        self.osc = []
        self.pending = ""

    def _blank(self):
        return [[Cell() for _ in range(self.cols)] for _ in range(self.rows)]

    def _scroll_up(self, n=1):
        for _ in range(n):
            del self.buf[self.top]
            self.buf.insert(self.bot, [Cell() for _ in range(self.cols)])

    def _scroll_down(self, n=1):
        for _ in range(n):
            del self.buf[self.bot]
            self.buf.insert(self.top, [Cell() for _ in range(self.cols)])

    def _lf(self):
        if self.y == self.bot:
            self._scroll_up()
        elif self.y < self.rows - 1:
            self.y += 1

    def _put(self, ch):
        w = cwidth(ch)
        if w == 0:
            return
        if self.x + w > self.cols:
            self.x = 0
            self._lf()
        c = self.buf[self.y][self.x]
        c.ch, c.red, c.ul, c.bg, c.org = ch, self.red, self.ul, self.redbg, self.org
        if w == 2 and self.x + 1 < self.cols:
            self.buf[self.y][self.x + 1] = Cell("", self.red, self.ul, self.redbg)
        self.x += w

    def _sgr(self, params):
        ps = [int(p) if p.isdigit() else 0 for p in (params.split(";") if params else ["0"])]
        i = 0
        while i < len(ps):
            p = ps[i]
            if p == 0:
                self.red = self.ul = self.redbg = self.org = False
            elif p == 4:
                self.ul = True
            elif p == 24:
                self.ul = False
            elif p in (31, 91):
                self.red = True
            elif 30 <= p <= 37 or 90 <= p <= 97 or p == 39:
                self.red = self.org = False
            elif p in (41, 101):
                self.redbg = True
            elif 40 <= p <= 47 or 100 <= p <= 107 or p == 49:
                self.redbg = False
            elif p in (38, 48):
                is_fg = p == 38
                if i + 1 < len(ps) and ps[i + 1] == 5 and i + 2 < len(ps):
                    v = ps[i + 2] in RED_256
                    if is_fg:
                        self.org = ps[i + 2] in (208, 214)
                    i += 2
                elif i + 1 < len(ps) and ps[i + 1] == 2 and i + 4 < len(ps):
                    r, g, b = ps[i + 2:i + 5]
                    v = r > 180 and g < 110 and b < 110
                    i += 4
                else:
                    v = False
                if is_fg:
                    self.red = v
                else:
                    self.redbg = v
            i += 1

    def feed(self, data):
        s = self.pending + data
        self.pending = ""
        i, n = 0, len(s)
        while i < n:
            ch = s[i]
            if ch == "\x1b":
                if i + 1 >= n:
                    self.pending = s[i:]
                    return
                nx = s[i + 1]
                if nx == "[":
                    m = re.compile(r"\[([?>=!<]?)([0-9;:]*)([ -/]*)([@-~])").match(s, i + 1)
                    if not m:
                        self.pending = s[i:]
                        return
                    self._csi(m.group(1), m.group(2), m.group(4))
                    i = m.end()
                    continue
                if nx == "]":
                    j = i + 2
                    end = None
                    while j < n:
                        if s[j] == "\x07":
                            end = (j, j + 1)
                            break
                        if s[j] == "\x1b" and j + 1 < n and s[j + 1] == "\\":
                            end = (j, j + 2)
                            break
                        j += 1
                    if end is None:
                        self.pending = s[i:]
                        return
                    self.osc.append(s[i + 2:end[0]])
                    i = end[1]
                    continue
                if nx in "()":
                    i += 3
                    continue
                if nx == "7":
                    self.saved = (self.x, self.y)
                elif nx == "8":
                    self.x, self.y = self.saved
                elif nx == "M":
                    if self.y == self.top:
                        self._scroll_down()
                    elif self.y > 0:
                        self.y -= 1
                elif nx == "D":
                    self._lf()
                elif nx == "E":
                    self.x = 0
                    self._lf()
                i += 2
                continue
            if ch == "\r":
                self.x = 0
            elif ch == "\n":
                self._lf()
            elif ch == "\b":
                self.x = max(0, self.x - 1)
            elif ch == "\t":
                self.x = min(self.cols - 1, (self.x // 8 + 1) * 8)
            elif ch == "\x07" or ord(ch) < 32:
                pass
            else:
                self._put(ch)
            i += 1

    def _csi(self, priv, params, final):
        ps = [int(p) if p.isdigit() else 0 for p in params.split(";")] if params else []
        a = ps[0] if ps else 0
        n = a or 1
        if priv == "?":
            if final in "hl" and a in (1049, 47, 1047):
                self.buf = self.alt if final == "h" else self.main
                if final == "h":
                    self.alt[:] = self._blank()
            return
        if priv:
            return
        if final == "m":
            self._sgr(params)
        elif final == "A":
            self.y = max(0, self.y - n)
        elif final == "B":
            self.y = min(self.rows - 1, self.y + n)
        elif final == "C":
            self.x = min(self.cols - 1, self.x + n)
        elif final == "D":
            self.x = max(0, self.x - n)
        elif final == "E":
            self.x = 0
            self.y = min(self.rows - 1, self.y + n)
        elif final == "F":
            self.x = 0
            self.y = max(0, self.y - n)
        elif final == "G":
            self.x = min(self.cols - 1, n - 1)
        elif final in "Hf":
            r = (ps[0] if len(ps) > 0 and ps[0] else 1) - 1
            c = (ps[1] if len(ps) > 1 and ps[1] else 1) - 1
            self.y, self.x = min(self.rows - 1, r), min(self.cols - 1, c)
        elif final == "d":
            self.y = min(self.rows - 1, n - 1)
        elif final == "J":
            if a == 0:
                self._el(0)
                for yy in range(self.y + 1, self.rows):
                    self.buf[yy] = [Cell() for _ in range(self.cols)]
            elif a == 1:
                for yy in range(0, self.y):
                    self.buf[yy] = [Cell() for _ in range(self.cols)]
                self._el(1)
            else:
                for yy in range(self.rows):
                    self.buf[yy] = [Cell() for _ in range(self.cols)]
        elif final == "K":
            self._el(a)
        elif final == "X":
            for xx in range(self.x, min(self.cols, self.x + n)):
                self.buf[self.y][xx] = Cell()
        elif final == "P":
            row = self.buf[self.y]
            del row[self.x:self.x + n]
            row.extend(Cell() for _ in range(self.cols - len(row)))
        elif final == "@":
            row = self.buf[self.y]
            for _ in range(n):
                row.insert(self.x, Cell())
            del row[self.cols:]
        elif final == "L":
            for _ in range(n):
                del self.buf[self.bot]
                self.buf.insert(self.y, [Cell() for _ in range(self.cols)])
        elif final == "M":
            for _ in range(n):
                del self.buf[self.y]
                self.buf.insert(self.bot, [Cell() for _ in range(self.cols)])
        elif final == "S":
            self._scroll_up(n)
        elif final == "T":
            self._scroll_down(n)
        elif final == "r":
            self.top = (ps[0] - 1) if ps and ps[0] else 0
            self.bot = (ps[1] - 1) if len(ps) > 1 and ps[1] else self.rows - 1
            self.x = self.y = 0

    def _el(self, mode):
        row = self.buf[self.y]
        rng = range(self.x, self.cols) if mode == 0 else range(0, self.x + 1) if mode == 1 else range(self.cols)
        for xx in rng:
            if xx < self.cols:
                row[xx] = Cell()

    def dump(self, marks=True):
        out = []
        for row in self.buf:
            line = "".join(c.ch for c in row).rstrip()
            out.append(line)
            if marks and any(c.red or c.bg or (c.org and c.ul) for c in row):
                m = "".join(("^" if (c.red and c.ul) else "~" if (c.org and c.ul) else "r" if c.red else "b" if c.bg else " ") for c in row).rstrip()
                out.append(m)
        while out and not out[-1]:
            out.pop()
        return "\n".join(out)
