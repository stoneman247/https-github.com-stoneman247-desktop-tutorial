"""Windows shortcut tool: Ctrl+Alt+H opens a small window.

How it works
------------
The tool uses the Windows RegisterHotKey API to register exactly ONE
shortcut (Ctrl + Alt + H). Windows sends a message only when that exact
shortcut is pressed. The tool does not record or save what you type.

Consent
-------
The tool starts OFF. It registers the shortcut only after you click
"I agree" in the consent dialog. Consent is asked again on every run.
The main window always shows the current state (ON or OFF).

Run:  python shortcut_tool.py   (Windows only)
"""

import ctypes
import queue
import sys
import threading
from datetime import datetime

HOTKEY_ID = 1
HOTKEY_LABEL = "Ctrl + Alt + H"
VK_H = 0x48
MOD_ALT = 0x0001
MOD_CONTROL = 0x0002
MOD_NOREPEAT = 0x4000
WM_HOTKEY = 0x0312
WM_QUIT = 0x0012
ERROR_HOTKEY_ALREADY_REGISTERED = 1409

HWND = ctypes.c_void_p
UINT = ctypes.c_uint
DWORD = ctypes.c_ulong
WPARAM = ctypes.c_size_t
LPARAM = ctypes.c_ssize_t


class POINT(ctypes.Structure):
    _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]


class MSG(ctypes.Structure):
    _fields_ = [
        ("hwnd", HWND),
        ("message", UINT),
        ("wParam", WPARAM),
        ("lParam", LPARAM),
        ("time", DWORD),
        ("pt", POINT),
    ]


def load_win32():
    """Load the two Win32 libraries and set the argument types."""
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    user32.RegisterHotKey.argtypes = [HWND, ctypes.c_int, UINT, UINT]
    user32.RegisterHotKey.restype = ctypes.c_int
    user32.UnregisterHotKey.argtypes = [HWND, ctypes.c_int]
    user32.UnregisterHotKey.restype = ctypes.c_int
    user32.GetMessageW.argtypes = [ctypes.POINTER(MSG), HWND, UINT, UINT]
    user32.GetMessageW.restype = ctypes.c_int
    user32.PostThreadMessageW.argtypes = [DWORD, UINT, WPARAM, LPARAM]
    user32.PostThreadMessageW.restype = ctypes.c_int
    kernel32.GetCurrentThreadId.argtypes = []
    kernel32.GetCurrentThreadId.restype = DWORD
    return user32, kernel32


class HotkeyListener(threading.Thread):
    """Background thread with its own message queue and one hotkey."""

    def __init__(self, events, user32, kernel32):
        super().__init__(daemon=True)
        self.events = events
        self.user32 = user32
        self.kernel32 = kernel32
        self.thread_id = 0
        self.ready = threading.Event()
        self.active = False
        self.error_code = 0

    def run(self):
        self.thread_id = self.kernel32.GetCurrentThreadId()
        ok = self.user32.RegisterHotKey(
            None, HOTKEY_ID, MOD_CONTROL | MOD_ALT | MOD_NOREPEAT, VK_H
        )
        if not ok:
            self.error_code = ctypes.get_last_error()
            self.ready.set()
            return
        self.active = True
        self.ready.set()
        msg = MSG()
        try:
            while self.user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
                if msg.message == WM_HOTKEY and msg.wParam == HOTKEY_ID:
                    self.events.put("pressed")
        finally:
            self.user32.UnregisterHotKey(None, HOTKEY_ID)
            self.active = False

    def stop(self):
        if self.thread_id:
            self.user32.PostThreadMessageW(self.thread_id, WM_QUIT, 0, 0)


def run_app():
    import tkinter as tk

    user32, kernel32 = load_win32()
    events = queue.Queue()
    state = {"listener": None, "presses": 0, "window": None}

    root = tk.Tk()
    root.title("Shortcut Tool")
    root.geometry("560x380")
    root.resizable(False, False)

    banner = tk.Label(root, text="", font=("Segoe UI", 12, "bold"), fg="white", pady=14)
    banner.pack(fill="x")

    info_var = tk.StringVar()
    info = tk.Label(
        root,
        textvariable=info_var,
        justify="left",
        wraplength=500,
        font=("Segoe UI", 10),
        pady=16,
    )
    info.pack(fill="x", padx=24)

    button = tk.Button(root, font=("Segoe UI", 11), padx=18, pady=8)
    button.pack(pady=4)

    count_var = tk.StringVar(value="")
    count_label = tk.Label(
        root, textvariable=count_var, font=("Segoe UI", 10), fg="#555555"
    )
    count_label.pack(pady=12)

    window_text = tk.StringVar()

    def set_active_ui(active):
        if active:
            banner.config(text=f"SHORTCUT ON: {HOTKEY_LABEL} is active", bg="#1b5e20")
            info_var.set(
                f"Press {HOTKEY_LABEL} in any app to open the shortcut window.\n"
                'The shortcut stays on until you click "Disable shortcut" or close this tool.'
            )
            button.config(text="Disable shortcut", command=disable_shortcut)
            count_var.set("Shortcut pressed 0 times this session.")
        else:
            banner.config(text="SHORTCUT OFF: not active", bg="#8e1b1b")
            info_var.set(
                "The tool is off. It does not listen to your keyboard.\n"
                f"It can register one shortcut: {HOTKEY_LABEL}.\n"
                "The tool never records, saves or sends what you type."
            )
            button.config(
                text="Turn on shortcut (asks for consent)", command=enable_shortcut
            )
            count_var.set("")

    def ask_consent():
        dialog = tk.Toplevel(root)
        dialog.title("Allow keyboard shortcut?")
        dialog.transient(root)
        dialog.resizable(False, False)
        dialog.grab_set()
        dialog.protocol("WM_DELETE_WINDOW", dialog.destroy)

        tk.Label(
            dialog,
            text="Allow this keyboard shortcut?",
            font=("Segoe UI", 13, "bold"),
            pady=12,
        ).pack(padx=24)

        body = (
            f"This tool asks to register one shortcut: {HOTKEY_LABEL}.\n\n"
            f"When you press {HOTKEY_LABEL}, the tool opens a small window. "
            "This works in any app.\n\n"
            "The tool does not record, save or send what you type. "
            "It only reacts to this one shortcut.\n\n"
            'The shortcut stays on until you click "Disable shortcut" '
            "or close this tool.\n\n"
            "Do you agree?"
        )
        tk.Label(
            dialog, text=body, justify="left", wraplength=460, font=("Segoe UI", 10)
        ).pack(padx=24, pady=(0, 16))

        agreed = {"value": False}

        def agree():
            agreed["value"] = True
            dialog.destroy()

        row = tk.Frame(dialog)
        row.pack(pady=(0, 20))
        agree_btn = tk.Button(
            row,
            text="I agree - turn on the shortcut",
            font=("Segoe UI", 10),
            padx=12,
            pady=6,
            command=agree,
        )
        agree_btn.pack(side="left", padx=8)
        agree_btn.focus_set()
        tk.Button(
            row,
            text="No thanks",
            font=("Segoe UI", 10),
            padx=12,
            pady=6,
            command=dialog.destroy,
        ).pack(side="left", padx=8)

        dialog.update_idletasks()
        x = root.winfo_rootx() + (root.winfo_width() - dialog.winfo_width()) // 2
        y = root.winfo_rooty() + (root.winfo_height() - dialog.winfo_height()) // 2
        dialog.geometry(f"+{max(x, 0)}+{max(y, 0)}")

        root.wait_window(dialog)
        return agreed["value"]

    def enable_shortcut():
        if state["listener"] is not None:
            return
        if not ask_consent():
            info_var.set(
                "You did not agree. The shortcut is not active. "
                "You can agree later with the button below."
            )
            return
        listener = HotkeyListener(events, user32, kernel32)
        listener.start()
        listener.ready.wait(timeout=3)
        if not listener.active:
            text = "The shortcut could not be turned on."
            if listener.error_code == ERROR_HOTKEY_ALREADY_REGISTERED:
                text += f"\nAnother app already uses {HOTKEY_LABEL}."
            elif listener.error_code:
                text += f"\nWindows error code: {listener.error_code}"
            banner.config(text="SHORTCUT OFF: could not start", bg="#8e1b1b")
            info_var.set(text)
            return
        state["listener"] = listener
        state["presses"] = 0
        set_active_ui(True)

    def disable_shortcut():
        listener = state["listener"]
        if listener is None:
            return
        listener.stop()
        listener.join(timeout=2)
        state["listener"] = None
        set_active_ui(False)

    def on_hotkey():
        state["presses"] += 1
        n = state["presses"]
        count_var.set(
            f"Shortcut pressed {n} time{'s' if n != 1 else ''} this session."
        )
        window_text.set(
            f"You pressed {HOTKEY_LABEL} at {datetime.now():%H:%M:%S}.\n\n"
            "This window opened because you pressed the shortcut.\n"
            "Press the shortcut again to bring this window to the front."
        )
        win = state["window"]
        if win is not None and win.winfo_exists():
            win.deiconify()
            win.lift()
            win.focus_force()
            return
        win = tk.Toplevel(root)
        win.title("Shortcut window")
        win.geometry("420x200")
        state["window"] = win
        tk.Label(
            win, text="Shortcut window", font=("Segoe UI", 13, "bold"), pady=10
        ).pack()
        tk.Label(
            win,
            textvariable=window_text,
            justify="left",
            wraplength=380,
            font=("Segoe UI", 10),
        ).pack(padx=20)
        win.lift()
        win.focus_force()

    def poll_events():
        try:
            while True:
                events.get_nowait()
                on_hotkey()
        except queue.Empty:
            pass
        root.after(100, poll_events)

    def on_close():
        if state["listener"] is not None:
            state["listener"].stop()
            state["listener"].join(timeout=2)
            state["listener"] = None
        root.destroy()

    root.protocol("WM_DELETE_WINDOW", on_close)
    set_active_ui(False)
    poll_events()
    root.mainloop()


def main():
    if sys.platform != "win32":
        print("This shortcut tool runs on Windows only.")
        return 1
    run_app()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
