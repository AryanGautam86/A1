"""The A1 window on the laptop: linking, the list of allowed apps, Stop and Resume.

Start it with start.cmd. Keep it open while A1 should be able to use the laptop.
"""

import ctypes
import queue
import threading
import tkinter as tk
from ctypes import wintypes
from tkinter import messagebox, ttk

import tabs

from agent import Agent
from apps import App, installed
from link import Link, Settings, address, pair
from session import Refused

BACK, SOFT, INK, DIM = "#14171c", "#1f242d", "#e8eaee", "#a5adba"
BLUE, RED = "#3b76e0", "#e5484d"
ACCESS = {None: "Not allowed", "open_only": "Open only", "control": "Open and control"}


def _never_takes_focus(window: tk.Toplevel, clicks_pass: bool) -> None:
    """The bar and the border must not become the front app."""
    window.update_idletasks()
    handle = ctypes.windll.user32.GetParent(window.winfo_id()) or window.winfo_id()
    style = ctypes.windll.user32.GetWindowLongW(handle, -20)
    style |= 0x08000000 | 0x00000080 | (0x00000020 | 0x00080000 if clicks_pass else 0)
    ctypes.windll.user32.SetWindowLongW(handle, -20, style)


class Window:
    def __init__(self):
        self.inbox: queue.Queue = queue.Queue()  # work for this thread, from the others
        self.settings = Settings()
        self.agent = Agent(
            changed=lambda: self.inbox.put(self.show_state),
            timer_rang=lambda text: self.inbox.put(lambda: self.ring(text)),
        )
        self.settings.load_apps(self.agent)
        self.link = Link(self.agent, self.settings, lambda: self.inbox.put(self.show_state))
        self.apps: list[App] = []
        self.overlay: list[tk.Toplevel] = []

        self.root = root = tk.Tk()
        root.title("A1 laptop control")
        root.configure(bg=BACK, padx=16, pady=12)
        root.geometry("460x700")
        root.protocol("WM_DELETE_WINDOW", self.close)
        style = ttk.Style(root)
        style.theme_use("clam")
        style.configure("Treeview", background=SOFT, fieldbackground=SOFT, foreground=INK, rowheight=26,
                        borderwidth=0)
        style.configure("Treeview.Heading", background=BACK, foreground=DIM, relief="flat")
        style.map("Treeview", background=[("selected", BLUE)])

        root.update_idletasks()
        dark = ctypes.c_int(1)  # a dark title bar
        ctypes.windll.dwmapi.DwmSetWindowAttribute(
            wintypes.HWND(ctypes.windll.user32.GetParent(root.winfo_id())), 20, ctypes.byref(dark), 4
        )

        self.state = self._label("", 13)
        self.session_text = self._label("", 10, DIM)
        self.linking = tk.Frame(root, bg=BACK)
        self._label("A1's address:", 10, DIM, self.linking)
        self.server = tk.Entry(self.linking, font=("Segoe UI", 11), bg=SOFT, fg=INK, insertbackground=INK,
                               relief="flat")
        self.server.insert(0, self.settings.server)
        self.server.pack(fill="x", pady=(2, 8), ipady=3)
        self._label("In A1, open Connections, choose Link this laptop, and type the code here:", 10, DIM,
                    self.linking)
        row = tk.Frame(self.linking, bg=BACK)
        row.pack(fill="x", pady=4)
        self.code = tk.Entry(row, font=("Segoe UI", 14), width=12, bg=SOFT, fg=INK, insertbackground=INK,
                             relief="flat")
        self.code.pack(side="left", ipady=4)
        self.code.bind("<Return>", lambda _: self.pair())
        self._button(row, "Link", self.pair, BLUE).pack(side="left", padx=8)
        self.message = self._label("", 10, RED)

        hint = self._label("Stop control at any time: Ctrl + Alt + Esc", 9, DIM)
        hint.pack_configure(side="bottom")
        self.lists = tk.Frame(root, bg=BACK)
        self.lists.pack(fill="both", expand=True)
        self._label("Apps that A1 may use", 12, INK, self.lists)
        self._label(
            "Only you can change this list, and only here. Banking, password and command apps are never "
            "offered. Browsers and system apps can only be opened.", 9, DIM, self.lists,
        )
        self.browser_ok = tk.BooleanVar(value=tabs.allowed(self.settings.path) is True)
        tk.Checkbutton(
            self.lists, text="Let A1 handle browser tabs and windows, Bluetooth, Wi-Fi and dark mode",
            variable=self.browser_ok, command=self._set_browser, bg=BACK, fg=INK, selectcolor=SOFT,
            activebackground=BACK, activeforeground=INK, font=("Segoe UI", 10), anchor="w",
        ).pack(fill="x", pady=(6, 0))
        self._label("Search", 9, DIM, self.lists)
        self.search = tk.StringVar()
        self.search.trace_add("write", lambda *_: self.show_apps())
        box = tk.Entry(self.lists, textvariable=self.search, bg=SOFT, fg=INK, insertbackground=INK,
                       relief="flat", font=("Segoe UI", 11))
        box.pack(fill="x", pady=6, ipady=4)
        self.table = ttk.Treeview(self.lists, columns=("access",), selectmode="browse", height=5)
        self.table.heading("#0", text="App", anchor="w")
        self.table.heading("access", text="A1 may", anchor="w")
        self.table.column("access", width=130, stretch=False)
        row = tk.Frame(self.lists, bg=BACK)
        row.pack(side="bottom", fill="x", pady=8)  # before the table, so that it always fits
        self.table.pack(fill="both", expand=True)
        for access, text in ((None, "Not allowed"), ("open_only", "Open only"), ("control", "Open and control")):
            self._button(row, text, lambda a=access: self.set_access(a), SOFT).pack(side="left", padx=(0, 6))

        threading.Thread(target=self._load_apps, daemon=True).start()
        threading.Thread(target=self._hotkey, daemon=True).start()
        self.link.start()
        self.show_state()
        root.after(50, self._drain)
        if tabs.allowed(self.settings.path) is None:
            root.after(700, self._ask_browser)

    def _label(self, text, size, colour=INK, parent=None) -> tk.Label:
        label = tk.Label(parent or self.root, text=text, bg=BACK, fg=colour, font=("Segoe UI", size),
                         justify="left", anchor="w", wraplength=420)
        label.pack(fill="x")
        return label

    def _button(self, parent, text, command, colour) -> tk.Button:
        return tk.Button(parent, text=text, command=command, bg=colour, fg=INK, relief="flat",
                         activebackground=colour, activeforeground=INK, font=("Segoe UI", 10), padx=10, pady=4)

    def _drain(self) -> None:
        while not self.inbox.empty():
            self.inbox.get_nowait()()
        self.root.after(50, self._drain)

    # ---------- Background threads ----------

    def _load_apps(self) -> None:
        try:
            found = installed()
        except Exception:
            self.inbox.put(lambda: self.message.configure(text="The list of apps could not be read."))
            return

        def show() -> None:
            self.apps = found
            self.agent.set_installed(found)
            self.link.wake()  # A1 learns which apps there are
            self.show_apps()

        self.inbox.put(show)

    def _hotkey(self) -> None:
        """Ctrl+Alt+Esc stops control without waiting for anything else."""
        user32 = ctypes.windll.user32
        if not user32.RegisterHotKey(None, 1, 0x0001 | 0x0002 | 0x4000, 0x1B):
            self.inbox.put(lambda: self.message.configure(
                text="Another program uses Ctrl+Alt+Esc. Use the Stop button instead."))
            return
        message = wintypes.MSG()
        while user32.GetMessageW(ctypes.byref(message), None, 0, 0) > 0:
            if message.message == 0x0312:
                self.agent.stop("the user stopped it")

    # ---------- Linking and apps ----------

    def pair(self) -> None:
        code = "".join(c for c in self.code.get() if c.isdigit())
        try:
            server = address(self.server.get())
        except ValueError:
            self.message.configure(text="Type A1's address, for example a1-vcej.onrender.com.")
            return
        self.code.delete(0, "end")
        self.message.configure(text="Linking… (a sleeping A1 can take a minute)")

        def work() -> None:
            try:
                token, account = pair(code, server)
                self.inbox.put(lambda: self._confirm(server, token, account))
            except Refused as error:
                text = str(error)
                self.inbox.put(lambda: self.message.configure(text=text))

        threading.Thread(target=work, daemon=True).start()

    def _confirm(self, server: str, token: str, account: str) -> None:
        """Somebody could give you their own code. Only link to your own A1."""
        whose = account or "an A1 account"
        if not messagebox.askyesno(
            "Link this laptop?",
            f"This code belongs to {whose}.\n\nLink this laptop to it? That A1 will be able to "
            "open apps and control this laptop when asked. Say No if this is not your own account.",
            parent=self.root,
        ):
            self.message.configure(text="Not linked.")
            return
        self.settings.server = server
        self.settings.token = token
        self.message.configure(text="")
        self.link.wake()

    def _ask_browser(self) -> None:
        """Asked once, when the program is first used. It can be changed at any time below."""
        yes = messagebox.askyesno(
            "A1 laptop control",
            "May A1 switch, open, close and resize your browser tabs and windows, and turn Bluetooth, "
            "Wi-Fi, airplane mode and dark mode on or off, when you ask it to?\n\n"
            "A1 never closes its own tab. You can change this at any time in this window.",
            parent=self.root,
        )
        tabs.allow(yes, self.settings.path)
        self.browser_ok.set(yes)

    def _set_browser(self) -> None:
        tabs.allow(self.browser_ok.get(), self.settings.path)

    def show_apps(self) -> None:
        words = self.search.get().lower()
        self.table.delete(*self.table.get_children())
        known = {a.id: a for a in self.apps} | {a.id: a for a, _ in self.agent.allowed.values()}
        ordered = sorted(known.values(), key=lambda a: (a.id not in self.agent.allowed, a.name.lower()))
        for app in ordered:
            if words in app.name.lower():
                access = self.agent.access_of(app)
                self.table.insert("", "end", iid=app.id, text=app.name, values=(ACCESS[access],))

    def set_access(self, access: str | None) -> None:
        chosen = self.table.selection()
        if not chosen:
            self.message.configure(text="Choose an app in the list first.")
            return
        app = next((a for a in [*self.apps, *(a for a, _ in self.agent.allowed.values())]
                    if a.id == chosen[0]), None)
        if app is None:
            return
        if self.agent.session and not self.agent.session.ended:
            self.agent.stop("the list of apps was changed")
        self.agent.allow(app, access)
        limited = access == "control" and app.limit == "open_only"
        self.message.configure(text=f"{app.name} can only be opened, not controlled." if limited else "")
        self.settings.save_apps(self.agent)
        self.link.wake()
        self.show_apps()
        if self.table.exists(app.id):
            self.table.selection_set(app.id)
            self.table.see(app.id)

    # ---------- State, bar and border ----------

    def show_state(self) -> None:
        self.state.configure(text=self.link.state)
        if self.link.state == "Not linked":
            self.linking.pack(fill="x", after=self.session_text)
        else:
            self.linking.pack_forget()
        session = self.agent.session
        active = session is not None and session.ended is None
        self.session_text.configure(
            text=f"Control is on: {session.task}" if active
            else f"The last control session ended: {session.ended}." if session else ""
        )
        if active and not self.overlay:
            self._open_overlay()
        if not active:
            for window in self.overlay:
                window.destroy()
            self.overlay = []
            return
        paused = session.paused
        self.bar_text.configure(
            text=f"Paused: {paused}" if paused else f"A1 is using {self._names(session)} · step {session.actions}"
        )
        if paused:
            self.resume.pack(side="left", padx=4)
        else:
            self.resume.pack_forget()
        for window in self.overlay[1:]:
            window.configure(bg="#f2a600" if paused else RED)

    def _names(self, session) -> str:
        return ", ".join(self.agent.allowed[i][0].name for i in session.apps if i in self.agent.allowed)

    def _open_overlay(self) -> None:
        """A bar with Stop, and a border around the screen that lets clicks pass."""
        wide, high, edge = self.root.winfo_screenwidth(), self.root.winfo_screenheight(), 5
        bar = tk.Toplevel(self.root, bg=BACK, padx=10, pady=6, highlightthickness=2, highlightbackground=RED)
        self.bar_text = tk.Label(bar, bg=BACK, fg=INK, font=("Segoe UI", 11))
        self.bar_text.pack(side="left", padx=6)
        self.resume = self._button(bar, "Resume", lambda: self.agent.session.resume(), BLUE)
        self._button(bar, "Stop", lambda: self.agent.stop("the user stopped it"), RED).pack(side="right")
        bar.geometry(f"+{wide // 2 - 220}+12")
        places = [(wide, edge, 0, 0), (wide, edge, 0, high - edge), (edge, high, 0, 0),
                  (edge, high, wide - edge, 0)]
        self.overlay = [bar]
        for width, height, x, y in places:
            line = tk.Toplevel(self.root, bg=RED)
            line.geometry(f"{width}x{height}+{x}+{y}")
            self.overlay.append(line)
        for i, window in enumerate(self.overlay):
            window.overrideredirect(True)
            window.attributes("-topmost", True)
            _never_takes_focus(window, clicks_pass=i > 0)

    def ring(self, text: str) -> None:
        box = tk.Toplevel(self.root, bg=BACK, padx=24, pady=18)
        box.title("A1 timer")
        box.attributes("-topmost", True)
        tk.Label(box, text=text, bg=BACK, fg=INK, font=("Segoe UI", 16)).pack(pady=(0, 12))
        self._button(box, "OK", box.destroy, BLUE).pack()
        self.root.bell()

    def close(self) -> None:
        self.agent.stop("the A1 window on the laptop was closed")
        self.root.destroy()


if __name__ == "__main__":
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
    # A second copy would fight over the connection.
    ctypes.windll.kernel32.CreateMutexW(None, False, "A1LaptopControl")
    if ctypes.windll.kernel32.GetLastError() == 183:
        ctypes.windll.user32.MessageBoxW(None, "A1 laptop control is already open.", "A1", 0x40)
    else:
        Window().root.mainloop()
