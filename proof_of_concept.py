# resizing roblox windows below what you're supposed to.
# resizing needs to run in a constant loop to bypass completely, 200ms recommended as delay

import ctypes
import ctypes.wintypes as wt
import sys
import time

# constants

SWP_NOZORDER        = 0x0004
SWP_NOACTIVATE      = 0x0010
SWP_FRAMECHANGED    = 0x0020
SWP_NOSENDCHANGING  = 0x0400   # key flag: skips WM_WINDOWPOSCHANGING so
                                # Roblox's WndProc can't clamp the size

GWL_STYLE       = -16
WS_THICKFRAME   = 0x00040000
WS_MAXIMIZEBOX  = 0x00010000
WS_MINIMIZEBOX  = 0x00020000

# main funcs

def find_roblox_windows():
    """Return [(hwnd, title)] for all visible Roblox windows."""
    results = []
    try:
        import win32gui, win32process
        def _cb(hwnd, _):
            if not win32gui.IsWindowVisible(hwnd):
                return True
            title = win32gui.GetWindowText(hwnd)
            cls   = win32gui.GetClassName(hwnd)
            if "Roblox" in title or cls == "WINDOWSCLIENT":
                try:
                    _, pid = win32process.GetWindowThreadProcessId(hwnd)
                    try:
                        import psutil
                        if "roblox" in psutil.Process(pid).name().lower():
                            results.append((hwnd, title))
                    except ImportError:
                        if "Roblox" in title:
                            results.append((hwnd, title))
                except Exception:
                    if "Roblox" in title:
                        results.append((hwnd, title))
            return True
        win32gui.EnumWindows(_cb, None)
    except ImportError:
        print("pywin32 not installed falling back to EnumWindows via ctypes")
        u32 = ctypes.windll.user32
        buf = ctypes.create_unicode_buffer(256)
        def _cb2(hwnd, _):
            if not u32.IsWindowVisible(hwnd):
                return True
            u32.GetWindowTextW(hwnd, buf, 256)
            title = buf.value
            if "Roblox" in title:
                results.append((hwnd, title))
            return True
        WNDENUMPROC = ctypes.WINFUNCTYPE(ctypes.c_bool, wt.HWND, wt.LPARAM)
        u32.EnumWindows(WNDENUMPROC(_cb2), 0)
    return results


def get_rect(hwnd):
    """Return (x, y, w, h) or None."""
    r = wt.RECT()
    if ctypes.windll.user32.GetWindowRect(hwnd, ctypes.byref(r)):
        return r.left, r.top, r.right - r.left, r.bottom - r.top
    return None


def move_resize(hwnd, x, y, w, h, strip_styles=False):
    """
    Move and resize hwnd using SWP_NOSENDCHANGING to bypass min-size clamp.
    If strip_styles=True, also removes WS_THICKFRAME/MAXIMIZEBOX before resizing.
    Returns (success, actual_w, actual_h).
    """
    u32  = ctypes.windll.user32
    BASE = SWP_NOZORDER | SWP_NOACTIVATE | SWP_FRAMECHANGED | SWP_NOSENDCHANGING

    orig_style = None
    if strip_styles:
        orig_style = u32.GetWindowLongW(hwnd, GWL_STYLE)
        stripped   = orig_style & ~(WS_THICKFRAME | WS_MAXIMIZEBOX | WS_MINIMIZEBOX)
        u32.SetWindowLongW(hwnd, GWL_STYLE, stripped)

    u32.SetWindowPos(hwnd, None, x, y, w, h, BASE)

    if orig_style is not None:
        u32.SetWindowLongW(hwnd, GWL_STYLE, orig_style)
        u32.SetWindowPos(hwnd, None, x, y, w, h, BASE)

    time.sleep(0.05)
    r = get_rect(hwnd)
    if r is None:
        return False, 0, 0
    actual_w, actual_h = r[2], r[3]
    ok = (actual_w == w and actual_h == h)
    return ok, actual_w, actual_h


# test cases for the actual resizing, not needed in production

def run_tests(hwnd, title):
    print(f"\n{'─'*60}")
    print(f"Testing: {title}  [{hwnd:#010x}]")
    r = get_rect(hwnd)
    if r is None:
        print("  Could not get window rect :( skipping")
        return
    orig_x, orig_y, orig_w, orig_h = r
    print(f"  Current:  {orig_w}x{orig_h}  at ({orig_x},{orig_y})")

    tests = [
        # (label,           x,       y,        w,    h,    strip)
        ("Move only",       orig_x+40, orig_y+40, orig_w, orig_h, False),
        ("500x500",         orig_x,  orig_y,   500,  500,  False),
        ("400x300",         orig_x,  orig_y,   400,  300,  False),
        ("200x200",         orig_x,  orig_y,   200,  200,  False),
        ("100x100",         orig_x,  orig_y,   100,  100,  False),
        ("100x100+strip",   orig_x,  orig_y,   100,  100,  True),
        ("50x50",           orig_x,  orig_y,    50,   50,  False),
        ("50x50+strip",     orig_x,  orig_y,    50,   50,  True),
        ("Restore",         orig_x,  orig_y,  orig_w, orig_h, False),
    ]

    for label, x, y, w, h, strip in tests:
        ok, aw, ah = move_resize(hwnd, x, y, w, h, strip_styles=strip)
        status = "OK " if ok else "CLAMPED"
        pad    = "  (stripped styles)" if strip else ""
        print(f"  {status}  target={w}x{h}  actual={aw}x{ah}   [{label}{pad}]")
        time.sleep(0.1)


# run test cases

def main():
    if sys.platform != "win32":
        print("Windows only.")
        return

    is_admin = bool(ctypes.windll.shell32.IsUserAnAdmin())
    print(f"Running as admin: {is_admin}")
    if not is_admin:
        print("WARNING: not elevated!!!!!!!! results may be less reliable.")

    windows = find_roblox_windows()
    if not windows:
        print("No Roblox windows found. Open Roblox and try again.")
        return

    print(f"\nFound {len(windows)} Roblox window(s):")
    for i,(hwnd,title) in enumerate(windows):
        r = get_rect(hwnd)
        sz = f"{r[2]}x{r[3]}" if r else "?"
        print(f"  [{i}] {hwnd:#010x}  {sz}  {title[:50]}")

    print("\nTesting all windows...")
    for hwnd, title in windows:
        run_tests(hwnd, title)

    print("\nDone.")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        import traceback
        traceback.print_exc()
    finally:
        try:
            input("\nPress Enter to exit...")
        except Exception:
            pass
