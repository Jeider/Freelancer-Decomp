"""Capture the already foreground Freelancer window; never focus or control it."""
import argparse
import ctypes as C
from ctypes import wintypes as W
import datetime
import json
from pathlib import Path
import time
from PIL import ImageGrab

p = argparse.ArgumentParser(description=__doc__)
p.add_argument('--pid', type=int, required=True)
p.add_argument('--seconds', type=int, default=1, choices=range(1, 61))
p.add_argument('--interval', type=float, default=1)
p.add_argument('--output', type=Path, required=True)
args = p.parse_args()
assert .1 <= args.interval <= 2
root = Path(__file__).resolve().parents[2]
out = args.output.resolve()
assert out.is_relative_to(root / 'out')
out.mkdir(parents=True, exist_ok=True)
u = C.WinDLL('user32', use_last_error=True)
u.GetForegroundWindow.restype = W.HWND
u.GetWindowThreadProcessId.argtypes = [W.HWND, C.POINTER(W.DWORD)]
u.GetClassNameW.argtypes = [W.HWND, W.LPWSTR, C.c_int]
u.GetWindowRect.argtypes = [W.HWND, C.POINTER(W.RECT)]
with (out / 'frames.jsonl').open('w', encoding='utf-8') as stream:
    start = time.monotonic()
    i = 0
    while time.monotonic() - start < args.seconds:
        hwnd = u.GetForegroundWindow()
        owner = W.DWORD()
        u.GetWindowThreadProcessId(hwnd, C.byref(owner))
        name = C.create_unicode_buffer(128)
        u.GetClassNameW(hwnd, name, 128)
        row = {'utc': datetime.datetime.now(datetime.timezone.utc).isoformat(), 'captured': False}
        if owner.value == args.pid and name.value == 'Freelancer':
            rect = W.RECT()
            if u.GetWindowRect(hwnd, C.byref(rect)):
                path = out / f'frame_{i:03}.png'
                ImageGrab.grab(bbox=(rect.left, rect.top, rect.right, rect.bottom)).save(path)
                row.update(captured=True, file=str(path))
        stream.write(json.dumps(row) + '\n')
        stream.flush()
        i += 1
        time.sleep(args.interval)
print(out)
