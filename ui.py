"""Aspectul comun: culori, fonturi, butoane, carduri."""
import os
import tkinter as tk
from pathlib import Path
from tkinter import ttk

_WINFONTS = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"
FONT = "Segoe UI Variable Display" if (_WINFONTS / "SegUIVar.ttf").exists() else "Segoe UI"
BG = "#f4f5f7"
CARD = "#ffffff"
LINE = "#e4e6eb"
INK = "#16181d"
MUTED = "#6b7280"
ACCENT = "#4f46e5"
ACCENT_HOVER = "#4338ca"
ACCENT_SOFT = "#eef2ff"
OK = "#059669"
BAD = "#dc2626"

H1 = (FONT, 26, "bold")
H2 = (FONT, 16, "bold")
BODY = (FONT, 13)
SMALL = (FONT, 11)
BTN = (FONT, 15, "bold")


def mmss(sec):
    sec = int(round(sec))
    return f"{sec // 60}:{sec % 60:02}"


def fit(win, w, h):
    """Dimensiunea ferestrei, ajustată la mărirea textului din Windows și la ecran."""
    scale = win.winfo_fpixels("1i") / 96
    w = min(int(w * scale), int(win.winfo_screenwidth() * 0.95))
    h = min(int(h * scale), int(win.winfo_screenheight() * 0.88))
    win.geometry(f"{w}x{h}")
    win.minsize(min(w, int(640 * scale)), min(h, int(600 * scale)))


def card(parent, fill="x", expand=False, **pack):
    f = tk.Frame(parent, bg=CARD, highlightbackground=LINE, highlightcolor=LINE,
                 highlightthickness=1, padx=24, pady=20)
    f.pack(fill=fill, expand=expand, padx=28, **pack)
    return f


def header(parent, title, subtitle):
    head = tk.Frame(parent, bg=BG)
    head.pack(fill="x", padx=28, pady=(26, 18))
    tk.Label(head, text=title, font=H1, bg=BG, fg=INK).pack(anchor="w")
    tk.Label(head, text=subtitle, font=BODY, bg=BG, fg=MUTED).pack(anchor="w", pady=(2, 0))
    return head


def step_title(parent, number, text):
    row = tk.Frame(parent, bg=CARD)
    row.pack(fill="x", pady=(0, 12))
    if number:
        c = tk.Canvas(row, width=30, height=30, bg=CARD, highlightthickness=0)
        c.create_oval(1, 1, 29, 29, fill=ACCENT_SOFT, outline="")
        c.create_text(15, 15, text=str(number), fill=ACCENT, font=(FONT, 12, "bold"))
        c.pack(side="left", padx=(0, 10))
    tk.Label(row, text=text, font=H2, bg=CARD, fg=INK).pack(side="left")
    return row


def link(parent, text, command, bg=CARD):
    lab = tk.Label(parent, text=text, font=(FONT, 12, "underline"), bg=bg, fg=ACCENT, cursor="hand2")
    lab.bind("<Button-1>", lambda e: command())
    return lab


class Button(tk.Label):
    """Buton plat, cu efect la trecerea mouse-ului."""

    def __init__(self, parent, text, command, primary=True, font=BTN, pady=14, padx=22):
        self.colors = ((ACCENT, ACCENT_HOVER, "white") if primary else (CARD, "#f0f1f4", INK))
        super().__init__(parent, text=text, font=font, bg=self.colors[0], fg=self.colors[2],
                         padx=padx, pady=pady, cursor="hand2",
                         highlightthickness=0 if primary else 1, highlightbackground=LINE)
        self.command, self.enabled = command, True
        self.bind("<Enter>", lambda e: self.enabled and self.config(bg=self.colors[1]))
        self.bind("<Leave>", lambda e: self.config(bg=self.colors[0] if self.enabled else "#a5a7f0"))
        self.bind("<Button-1>", lambda e: self.enabled and self.command())

    def set(self, text=None, enabled=True):
        self.enabled = enabled
        self.config(text=text or self.cget("text"), cursor="hand2" if enabled else "watch",
                    bg=self.colors[0] if enabled else "#a5a7f0")


def ask_name(parent, title, prompt, initial=""):
    """Fereastră mică pentru un nume (ex. folder nou). Întoarce textul sau None."""
    win = tk.Toplevel(parent)
    win.title(title)
    win.configure(bg=CARD, padx=24, pady=20)
    win.transient(parent)
    win.resizable(False, False)
    result = {"value": None}
    tk.Label(win, text=prompt, font=H2, bg=CARD, fg=INK).pack(anchor="w", pady=(0, 10))
    box = tk.Frame(win, bg=BG, highlightthickness=1, highlightbackground=ACCENT)
    box.pack(fill="x")
    entry = tk.Entry(box, font=BODY, relief="flat", bg=BG, fg=INK, insertbackground=INK, width=32)
    entry.pack(fill="x", padx=12, ipady=9)
    entry.insert(0, initial)
    entry.select_range(0, "end")
    row = tk.Frame(win, bg=CARD)
    row.pack(fill="x", pady=(16, 0))

    def ok():
        result["value"] = entry.get().strip() or None
        win.destroy()
    Button(row, "Salvează", ok, font=(FONT, 13, "bold"), pady=9).pack(side="right")
    Button(row, "Renunță", win.destroy, primary=False, font=(FONT, 13), pady=9).pack(side="right", padx=(0, 10))
    entry.bind("<Return>", lambda e: ok())
    win.bind("<Escape>", lambda e: win.destroy())
    win.update_idletasks()
    x = parent.winfo_rootx() + (parent.winfo_width() - win.winfo_width()) // 2
    y = parent.winfo_rooty() + (parent.winfo_height() - win.winfo_height()) // 3
    win.geometry(f"+{max(0, x)}+{max(0, y)}")
    win.grab_set()
    entry.focus_set()
    parent.wait_window(win)
    return result["value"]


def setup_styles(root):
    s = ttk.Style(root)
    s.theme_use("clam")
    s.configure("Thin.Horizontal.TProgressbar", troughcolor="#eceef2", background=ACCENT,
                bordercolor="#eceef2", lightcolor=ACCENT, darkcolor=ACCENT, thickness=6)
    s.configure("Songs.Treeview", background=CARD, fieldbackground=CARD, foreground=INK,
                rowheight=44, font=BODY, borderwidth=0, relief="flat")
    s.layout("Songs.Treeview", [("Treeview.treearea", {"sticky": "nswe"})])
    s.map("Songs.Treeview", background=[("selected", ACCENT_SOFT)], foreground=[("selected", INK)])
    s.configure("Folders.Treeview", background=CARD, fieldbackground=CARD, foreground=INK,
                rowheight=40, font=(FONT, 12), borderwidth=0, relief="flat")
    s.layout("Folders.Treeview", [("Treeview.treearea", {"sticky": "nswe"})])
    s.map("Folders.Treeview", background=[("selected", ACCENT_SOFT)], foreground=[("selected", ACCENT)])
    s.configure("Pick.TCombobox", fieldbackground=BG, background=BG, foreground=INK, arrowcolor=MUTED,
                bordercolor=LINE, lightcolor=BG, darkcolor=BG, padding=(10, 8), arrowsize=14, relief="flat")
    s.map("Pick.TCombobox", fieldbackground=[("readonly", BG)], selectbackground=[("readonly", BG)],
          selectforeground=[("readonly", INK)], bordercolor=[("focus", ACCENT), ("hover", ACCENT)],
          background=[("active", BG), ("pressed", BG)], arrowcolor=[("hover", ACCENT)])
    root.option_add("*TCombobox*Listbox.font", BODY)
    root.option_add("*TCombobox*Listbox.selectBackground", ACCENT_SOFT)
    root.option_add("*TCombobox*Listbox.selectForeground", INK)
    s.configure("Slim.Vertical.TScrollbar", background="#d9dce1", troughcolor=CARD, bordercolor=CARD,
                arrowsize=0, gripcount=0, relief="flat", lightcolor="#d9dce1", darkcolor="#d9dce1")
    s.layout("Slim.Vertical.TScrollbar",
             [("Vertical.Scrollbar.trough", {"children": [("Vertical.Scrollbar.thumb",
                                                            {"expand": "1", "sticky": "nswe"})],
                                             "sticky": "ns"})])
