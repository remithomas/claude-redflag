#!/usr/bin/env python3
"""Drives a TUI program in a PTY: sends keys, takes text snapshots.

usage: drive.py --steps steps.json -- cmd args...
steps: [{"wait_for": "text", "timeout": 20}, {"sleep": 1}, {"send": "\\r"}, {"snap": "name"}]
"""
import argparse, fcntl, json, os, pty, select, struct, sys, termios, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from vt import Screen

ap = argparse.ArgumentParser()
ap.add_argument("--steps", required=True)
ap.add_argument("--cols", type=int, default=110)
ap.add_argument("--rows", type=int, default=45)
ap.add_argument("--raw", default="/tmp/drive.raw")
ap.add_argument("cmd", nargs=argparse.REMAINDER)
a = ap.parse_args()
cmd = a.cmd[1:] if a.cmd and a.cmd[0] == "--" else a.cmd
steps = json.load(open(a.steps))

pid, fd = pty.fork()
if pid == 0:
    os.execvp(cmd[0], cmd)
fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", a.rows, a.cols, 0, 0))
scr = Screen(a.cols, a.rows)
raw = open(a.raw, "wb")
dec_buf = b""


def pump(t):
    global dec_buf
    end = time.time() + t
    alive = True
    while True:
        rem = end - time.time()
        if rem <= 0:
            break
        r, _, _ = select.select([fd], [], [], rem)
        if not r:
            continue
        try:
            d = os.read(fd, 65536)
        except OSError:
            alive = False
            break
        if not d:
            alive = False
            break
        raw.write(d)
        raw.flush()
        dec_buf += d
        try:
            txt = dec_buf.decode("utf-8")
            dec_buf = b""
        except UnicodeDecodeError as e:
            txt = dec_buf[:e.start].decode("utf-8")
            dec_buf = dec_buf[e.start:]
        scr.feed(txt)
        # answers to terminal position / attribute queries
        if b"\x1b[6n" in d:
            os.write(fd, f"\x1b[{scr.y+1};{scr.x+1}R".encode())
        if b"\x1b]11;?" in d:
            os.write(fd, b"\x1b]11;rgb:1e1e/1e1e/1e1e\x1b\\")
        if b"\x1b[c" in d or b"\x1b[0c" in d:
            os.write(fd, b"\x1b[?62;22c")
    return alive


for st in steps:
    if "sleep" in st:
        pump(st["sleep"])
    if "wait_for" in st:
        deadline = time.time() + st.get("timeout", 20)
        while time.time() < deadline:
            pump(0.3)
            if st["wait_for"] in scr.dump(marks=False):
                break
        else:
            print(f"!! timed out waiting for {st['wait_for']!r}")
    if "send" in st:
        os.write(fd, st["send"].encode())
        pump(0.5)
    if "snap" in st:
        print(f"===== {st['snap']} =====")
        print(scr.dump())
        if scr.osc:
            print("OSC:", [o[:60] for o in scr.osc[-8:]])
        print()
try:
    os.kill(pid, 9)
except Exception:
    pass
