"""In-app key-press logger for your own app.

This tool records keys typed ONLY inside its own input box.
It does not use system-wide key hooks and does not listen to other apps.

Rules it follows:
- It starts OFF and shows a red "OFF" notice.
- It turns on only after the user clicks "I agree" in the consent dialog.
- The banner and the input label always show the current state (ON or OFF).
- The log stays in this window. Nothing is saved to disk or sent anywhere.
- Consent is asked again on every run.

Run:  python keypress_logger.py
"""

import tkinter as tk
from datetime import datetime

APP_TITLE = "Key-press Logger"


def describe_key(event):
    """Return a readable name for one key press event."""
    char = event.char
    if char and char.isprintable():
        return f"'{char}'  ({event.keysym})"
    return event.keysym


def run_app():
    root = tk.Tk()
    root.title(APP_TITLE)
    root.geometry("620x600")
    root.resizable(False, False)

    state = {"active": False, "count": 0}

    banner = tk.Label(root, text="", font=("Segoe UI", 12, "bold"), fg="white", pady=14)
    banner.pack(fill="x")

    info_var = tk.StringVar()
    tk.Label(
        root,
        textvariable=info_var,
        justify="left",
        wraplength=560,
        font=("Segoe UI", 10),
        pady=10,
    ).pack(fill="x", padx=24)

    button = tk.Button(root, font=("Segoe UI", 11), padx=18, pady=8)
    button.pack(pady=(0, 10))

    input_label_var = tk.StringVar()
    tk.Label(
        root, textvariable=input_label_var, anchor="w", font=("Segoe UI", 10, "bold")
    ).pack(fill="x", padx=24)

    entry = tk.Entry(root, font=("Segoe UI", 12))
    entry.pack(fill="x", padx=24, pady=(4, 12))

    tk.Label(
        root, text="Log (keys typed in the input box above):", anchor="w", font=("Segoe UI", 10)
    ).pack(fill="x", padx=24)

    log_frame = tk.Frame(root)
    log_frame.pack(fill="both", expand=True, padx=24, pady=(4, 8))
    scrollbar = tk.Scrollbar(log_frame)
    scrollbar.pack(side="right", fill="y")
    log_text = tk.Text(
        log_frame,
        height=10,
        font=("Consolas", 10),
        state="disabled",
        yscrollcommand=scrollbar.set,
    )
    log_text.pack(fill="both", expand=True)
    scrollbar.config(command=log_text.yview)

    footer = tk.Frame(root)
    footer.pack(fill="x", padx=24, pady=(0, 16))
    count_var = tk.StringVar(value="Recorded keys: 0")
    tk.Label(footer, textvariable=count_var, font=("Segoe UI", 10), fg="#555555").pack(
        side="left"
    )
    clear_btn = tk.Button(footer, text="Clear log", font=("Segoe UI", 10), padx=10)
    clear_btn.pack(side="right")

    # --- consent dialog -------------------------------------------------

    def ask_consent():
        dialog = tk.Toplevel(root)
        dialog.title("Allow key-press logging?")
        dialog.transient(root)
        dialog.resizable(False, False)
        dialog.grab_set()
        dialog.protocol("WM_DELETE_WINDOW", dialog.destroy)

        tk.Label(
            dialog,
            text="Allow key-press logging?",
            font=("Segoe UI", 13, "bold"),
            pady=12,
        ).pack(padx=24)

        body = (
            f"This tool records keys typed in the input box of {APP_TITLE}.\n\n"
            "It works only inside this app. Keys typed in other apps, "
            "windows or on the desktop are not recorded.\n\n"
            "The log stays in this window. The tool does not save the log to disk "
            "and does not send it anywhere.\n\n"
            "A notice at the top of the window shows when logging is ON. "
            'You can turn logging off at any time with the "Turn off logging" button.\n\n'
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
            text="I agree - turn on logging",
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

    # --- logging --------------------------------------------------------

    def set_ui():
        if state["active"]:
            banner.config(text="LOGGING ON: keys in the input box are recorded", bg="#1b5e20")
            info_var.set(
                "Logging is on. Only keys typed in the input box below are recorded.\n"
                "Keys typed in other apps are not recorded. The log stays in this window."
            )
            button.config(text="Turn off logging", command=on_toggle)
            input_label_var.set("Input box - LOGGING ON (recorded in this app)")
        else:
            banner.config(text="LOGGING OFF: this app does not record keys", bg="#8e1b1b")
            info_var.set(
                "Logging is off. The tool does not record keys.\n"
                "It records keys only inside this app, and only after you agree.\n"
                "It never records keys in other apps."
            )
            button.config(text="Turn on logging (asks for consent)", command=on_toggle)
            input_label_var.set("Input box - logging off (not recorded)")

    def on_toggle():
        if state["active"]:
            state["active"] = False
            set_ui()
            return
        if ask_consent():
            state["active"] = True
            set_ui()
        else:
            info_var.set(
                "You did not agree. Logging stays off. "
                "You can agree later with the button above."
            )
        entry.focus_set()

    def on_key(event):
        # Runs only for keys typed in this Entry widget, and only when on.
        if not state["active"]:
            return
        state["count"] += 1
        line = f"{datetime.now():%H:%M:%S}  {describe_key(event)}"
        log_text.configure(state="normal")
        log_text.insert("end", line + "\n")
        log_text.see("end")
        log_text.configure(state="disabled")
        count_var.set(f"Recorded keys: {state['count']}")

    def clear_log():
        state["count"] = 0
        log_text.configure(state="normal")
        log_text.delete("1.0", "end")
        log_text.configure(state="disabled")
        count_var.set("Recorded keys: 0")

    entry.bind("<KeyPress>", on_key)
    clear_btn.config(command=clear_log)

    set_ui()
    entry.focus_set()
    root.mainloop()


if __name__ == "__main__":
    run_app()
