"""Player de muzică: foldere în stânga, melodii în dreapta, butoane jos
(Amestecă, Înapoi, Play/Pauză, Înainte, Repetă)."""
import ctypes
import random
import tkinter as tk
from tkinter import messagebox, ttk

from ui import (ACCENT, ACCENT_HOVER, BG, BODY, CARD, FONT, INK, LINE, MUTED, SMALL, ask_name, link,
                mmss)

ALL = None   # „Toate melodiile”


class Mci:
    """Redare MP3 prin Windows (winmm) - nu are nevoie de nimic instalat."""

    def __init__(self):
        self._send = ctypes.windll.winmm.mciSendStringW
        self._buf = ctypes.create_unicode_buffer(256)
        self.loaded = False

    def cmd(self, text):
        err = self._send(text, self._buf, 255, 0)
        return err, self._buf.value

    def open(self, path):
        self.close()
        err, _ = self.cmd(f'open "{path}" type mpegvideo alias melodie')
        if err:
            return False
        self.cmd("set melodie time format milliseconds")
        self.loaded = True
        return True

    def close(self):
        if self.loaded:
            self.cmd("close melodie")
        self.loaded = False

    def play(self):
        self.cmd("play melodie")

    def pause(self):
        self.cmd("pause melodie")

    def seek(self, ms, playing):
        self.cmd(f"seek melodie to {max(0, int(ms))}")
        if playing:
            self.play()

    def _num(self, what):
        try:
            return int(self.cmd(f"status melodie {what}")[1])
        except ValueError:
            return 0

    def length(self):
        return self._num("length")

    def position(self):
        return self._num("position")

    def mode(self):
        return self.cmd("status melodie mode")[1]


class IconButton(tk.Canvas):
    """Buton rotund desenat - arată la fel pe orice Windows."""

    def __init__(self, parent, size, kind, command, primary=False, flat=False):
        super().__init__(parent, width=size, height=size, bg=CARD, highlightthickness=0, cursor="hand2")
        self.size, self.kind, self.command = size, kind, command
        self.primary, self.flat, self.active, self.hover = primary, flat, False, False
        self.bind("<Enter>", lambda e: self._hover(True))
        self.bind("<Leave>", lambda e: self._hover(False))
        self.bind("<Button-1>", lambda e: self.command())
        self.draw()

    def _hover(self, value):
        self.hover = value
        self.draw()

    def set(self, kind=None, active=None):
        if kind is not None:
            self.kind = kind
        if active is not None:
            self.active = active
        self.draw()

    def draw(self):
        self.delete("all")
        s, c, u = self.size, self.size / 2, self.size / 100
        if self.primary:
            fill, fg = (ACCENT_HOVER if self.hover else ACCENT), "white"
        elif self.flat:
            fill = "#eef2ff" if self.active else ("#f4f5f7" if self.hover else CARD)
            fg = ACCENT if self.active else MUTED
        else:
            fill, fg = ("#eceef2" if self.hover else "#f4f5f7"), INK
        self.create_oval(1, 1, s - 1, s - 1, fill=fill, outline="")
        w = max(2, 7 * u)
        k = self.kind
        if k == "play":
            self.create_polygon(c - 13 * u, c - 18 * u, c - 13 * u, c + 18 * u, c + 19 * u, c,
                                fill=fg, outline=fg, joinstyle="round", width=3 * u)
        elif k == "pause":
            for x in (c - 10 * u, c + 10 * u):
                self.create_rectangle(x - 5 * u, c - 16 * u, x + 5 * u, c + 16 * u, fill=fg, outline="")
        elif k in ("next", "prev"):
            d = 1 if k == "next" else -1
            for off in (-9, 9):
                x0 = c + (off - 9) * u * d
                self.create_polygon(x0, c - 13 * u, x0, c + 13 * u, x0 + 17 * u * d, c, fill=fg, outline="")
            bx = c + 18 * u * d
            self.create_rectangle(bx - 2.5 * u, c - 13 * u, bx + 2.5 * u, c + 13 * u, fill=fg, outline="")
        elif k == "shuffle":
            arrow = (11 * u, 13 * u, 6 * u)
            self.create_line(c - 22 * u, c + 14 * u, c - 8 * u, c + 14 * u, c + 8 * u, c - 14 * u,
                             c + 24 * u, c - 14 * u, fill=fg, width=w, arrow="last", arrowshape=arrow,
                             joinstyle="round", capstyle="round")
            self.create_line(c - 22 * u, c - 14 * u, c - 8 * u, c - 14 * u, c + 8 * u, c + 14 * u,
                             c + 24 * u, c + 14 * u, fill=fg, width=w, arrow="last", arrowshape=arrow,
                             joinstyle="round", capstyle="round")
        elif k in ("repeat", "repeat1"):
            arrow = (10 * u, 12 * u, 6 * u)
            self.create_line(c - 20 * u, c + 4 * u, c - 20 * u, c - 13 * u, c + 22 * u, c - 13 * u,
                             fill=fg, width=w, arrow="last", arrowshape=arrow, joinstyle="round")
            self.create_line(c + 20 * u, c - 4 * u, c + 20 * u, c + 13 * u, c - 22 * u, c + 13 * u,
                             fill=fg, width=w, arrow="last", arrowshape=arrow, joinstyle="round")
            if k == "repeat1":
                self.create_oval(c + 6 * u, c - 30 * u, c + 32 * u, c - 4 * u, fill=fg, outline="")
                self.create_text(c + 19 * u, c - 17 * u, text="1", fill="white",
                                 font=(FONT, max(7, int(15 * u)), "bold"))


class SeekBar(tk.Canvas):
    def __init__(self, parent, on_seek):
        super().__init__(parent, height=22, bg=CARD, highlightthickness=0, cursor="hand2")
        self.on_seek = on_seek
        self.frac, self.dragging = 0.0, False
        self.bind("<Configure>", lambda e: self.draw())
        self.bind("<Button-1>", self._drag)
        self.bind("<B1-Motion>", self._drag)
        self.bind("<ButtonRelease-1>", self._release)

    def _x_to_frac(self, x):
        return max(0.0, min(1.0, (x - 8) / max(1, self.winfo_width() - 16)))

    def _drag(self, e):
        self.dragging = True
        self.frac = self._x_to_frac(e.x)
        self.draw()

    def _release(self, e):
        self.dragging = False
        self.on_seek(self._x_to_frac(e.x))

    def set(self, frac):
        if not self.dragging:
            self.frac = frac
            self.draw()

    def draw(self):
        self.delete("all")
        w, y = self.winfo_width(), 11
        x = 8 + (w - 16) * self.frac
        self.create_line(8, y, w - 8, y, fill="#e4e6eb", width=6, capstyle="round")
        self.create_line(8, y, max(8.1, x), y, fill=ACCENT, width=6, capstyle="round")
        self.create_oval(x - 8, y - 8, x + 8, y + 8, fill="white", outline=ACCENT, width=3)


class Library:
    """Foldere + melodii + player. Se folosește în ambele ferestre."""

    REPEAT_TEXT = {"off": "Repetare oprită", "all": "Se repetă toate melodiile",
                   "one": "Se repetă aceeași melodie"}

    def __init__(self, parent, songs, rows=4, on_folder_change=None):
        self.songs, self.on_folder_change = songs, on_folder_change
        self.folder = ALL
        self.view = []                       # melodiile afișate acum
        self.queue, self.qi = [], 0          # ordinea în care se cântă
        self.base = []                       # aceeași listă, neamestecată
        self.current, self.playing, self.paused_at = None, False, 0
        self.shuffle, self.repeat = False, "off"
        self.mci = Mci()
        self.root = parent.winfo_toplevel()
        self._flash_job = None

        self._build_player(parent)
        body = tk.Frame(parent, bg=CARD)
        body.pack(fill="both", expand=True)
        self._build_folders(body, rows)
        tk.Frame(body, bg=LINE, width=1).pack(side="left", fill="y", padx=(0, 14))
        self._build_songs(body, rows)

        self.root.bind("<Destroy>", lambda e: e.widget is self.root and self.mci.close(), add="+")
        self.refresh()
        self._tick()

    # ================= construcție =================
    def _build_player(self, parent):
        bar = tk.Frame(parent, bg=CARD)
        bar.pack(side="bottom", fill="x", pady=(14, 0))
        tk.Frame(bar, bg=LINE, height=1).pack(fill="x", pady=(0, 14))
        row = tk.Frame(bar, bg=CARD)
        row.pack(fill="x")
        self.shuffle_btn = IconButton(row, 40, "shuffle", self.toggle_shuffle, flat=True)
        self.shuffle_btn.pack(side="left")
        IconButton(row, 46, "prev", self.prev).pack(side="left", padx=(6, 0))
        self.play_btn = IconButton(row, 62, "play", self.toggle, primary=True)
        self.play_btn.pack(side="left", padx=10)
        IconButton(row, 46, "next", self.next).pack(side="left")
        self.repeat_btn = IconButton(row, 40, "repeat", self.cycle_repeat, flat=True)
        self.repeat_btn.pack(side="left", padx=(6, 0))
        info = tk.Frame(row, bg=CARD)
        info.pack(side="left", fill="x", expand=True, padx=(18, 0))
        top = tk.Frame(info, bg=CARD)
        top.pack(fill="x")
        self.time = tk.Label(top, text="", font=SMALL, bg=CARD, fg=MUTED)
        self.time.pack(side="right")
        self.title = tk.Label(top, text="Alegeți o melodie din listă", font=(FONT, 13, "bold"),
                              bg=CARD, fg=INK, anchor="w")
        self.title.pack(side="left", fill="x", expand=True)
        self.seekbar = SeekBar(info, self.seek)
        self.seekbar.pack(fill="x", pady=(6, 0))

    def _build_folders(self, body, rows):
        side = tk.Frame(body, bg=CARD, width=280)
        side.pack(side="left", fill="y", padx=(0, 14))
        side.pack_propagate(False)
        tk.Label(side, text="FOLDERE", font=(FONT, 9, "bold"), bg=CARD, fg=MUTED).pack(anchor="w", pady=(0, 4))
        add = link(side, "+  Folder nou", self.new_folder)
        add.pack(side="bottom", anchor="w", pady=(8, 0))
        self.ftree = ttk.Treeview(side, columns=("n", "c"), show="", style="Folders.Treeview",
                                  selectmode="browse", height=rows)
        self.ftree.column("n", anchor="w", width=220, minwidth=100, stretch=True)
        self.ftree.column("c", anchor="e", width=44, minwidth=44, stretch=False)
        side.bind("<Configure>", lambda e: self.ftree.column("n", width=max(100, e.width - 50)))
        self.ftree.pack(fill="both", expand=True)
        self.ftree.bind("<<TreeviewSelect>>", lambda e: self._folder_clicked())
        self.ftree.bind("<Button-3>", self._folder_menu)

    def _build_songs(self, body, rows):
        lf = tk.Frame(body, bg=CARD)
        lf.pack(side="left", fill="both", expand=True)
        self.tree = ttk.Treeview(lf, columns=("t", "d"), show="", style="Songs.Treeview",
                                 selectmode="browse", height=rows)
        self.tree.column("t", anchor="w", stretch=True)
        self.tree.column("d", anchor="e", width=70, stretch=False)
        self.tree.tag_configure("empty", foreground=MUTED)
        self.tree.tag_configure("playing", foreground=ACCENT, font=(FONT, 13, "bold"))
        sb = ttk.Scrollbar(lf, command=self.tree.yview, style="Slim.Vertical.TScrollbar")
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y", padx=(6, 0))
        self.tree.bind("<Double-Button-1>", lambda e: self.play_selected())
        self.tree.bind("<Return>", lambda e: self.play_selected())
        self.tree.bind("<Button-3>", self._song_menu)

    # ================= afișare =================
    def refresh(self):
        folders = self.songs.folders()
        if self.folder not in (ALL, *folders):
            self.folder = ALL
        self.ftree.delete(*self.ftree.get_children())
        self.ftree.insert("", "end", iid="__all__", values=("♫  Toate melodiile", f"{self.songs.count()}  "))
        for name in folders:
            self.ftree.insert("", "end", iid="f:" + name, values=("     " + name, f"{self.songs.count(name)}  "))
        self._updating = True
        self.ftree.selection_set("__all__" if self.folder is ALL else "f:" + self.folder)
        self.root.after_idle(lambda: setattr(self, "_updating", False))

        sel = self.tree.selection()
        was_selected = self.view[int(sel[0])] if sel and sel[0].isdigit() and int(sel[0]) < len(self.view) else None
        self.view = self.songs.list(self.folder)
        self.tree.delete(*self.tree.get_children())
        if not self.view:
            msg = ("   Încă nu ați descărcat nicio melodie." if self.folder is ALL
                   else "   Folderul e gol. Alegeți-l când descărcați o melodie.")
            self.tree.insert("", "end", values=(msg, ""), tags=("empty",))
            return
        for i, f in enumerate(self.view):
            now = f == self.current
            d = self.songs.duration(f, compute=False)
            self.tree.insert("", "end", iid=str(i), values=(("♪  " if now else "   ") + f.stem,
                                                            (mmss(d) if d else "") + "  "),
                             tags=("playing",) if now else ())
        if was_selected in self.view:
            self.tree.selection_set(str(self.view.index(was_selected)))
        self.songs.fill_durations(self.view, lambda: self.root.after(0, self.refresh))

    def show_folder(self, folder):
        self.folder = folder
        self.refresh()
        if self.on_folder_change:
            self.on_folder_change(folder)

    def _folder_clicked(self):
        if getattr(self, "_updating", False):
            return
        sel = self.ftree.selection()
        if sel:
            folder = ALL if sel[0] == "__all__" else sel[0][2:]
            if folder != self.folder:
                self.show_folder(folder)

    def select_file(self, path):
        if path in self.view:
            i = str(self.view.index(path))
            self.tree.selection_set(i)
            self.tree.see(i)

    def flash(self, text):
        """Un mesaj scurt în locul titlului (ex. „Se repetă toate melodiile”)."""
        if self._flash_job:
            self.root.after_cancel(self._flash_job)
        self.title.config(text=text, fg=ACCENT)
        self._flash_job = self.root.after(1800, self._restore_title)

    def _restore_title(self):
        self._flash_job = None
        self.title.config(text=self.current.stem if self.current else "Alegeți o melodie din listă", fg=INK)

    # ================= redare =================
    def play_selected(self):
        sel = self.tree.selection()
        if sel and sel[0].isdigit():
            self.start_queue(self.view, int(sel[0]))

    def start_queue(self, files, index):
        if not files:
            return
        self.base = list(files)
        chosen = files[index]
        if self.shuffle:
            rest = [f for f in files if f != chosen]
            random.shuffle(rest)
            self.queue, self.qi = [chosen] + rest, 0
        else:
            self.queue, self.qi = list(files), index
        self._open_current()

    def _open_current(self, tries=0):
        f = self.queue[self.qi]
        if not f.exists() or not self.mci.open(str(f)):
            if tries < len(self.queue):           # fișier mutat/șters: trecem la următorul
                self.qi = (self.qi + 1) % len(self.queue)
                return self._open_current(tries + 1)
            return self.stop()
        self.current, self.playing = f, True
        self.mci.play()
        self.play_btn.set("pause")
        self.refresh()
        self.select_file(f)
        if not self._flash_job:
            self.title.config(text=f.stem, fg=INK)

    def toggle(self):
        if not self.mci.loaded:
            sel = self.tree.selection()
            self.start_queue(self.view, int(sel[0]) if sel and sel[0].isdigit() else 0)
        elif self.playing:
            self.paused_at = self.mci.position()
            self.mci.pause()
            self.playing = False
            self.play_btn.set("play")
        else:
            # continuă exact de unde s-a oprit (altfel Windows poate sări înainte)
            self.mci.seek(self.paused_at, playing=True)
            self.playing = True
            self.play_btn.set("pause")

    def next(self, automatic=False):
        if not self.queue:
            return self.toggle()
        if self.qi + 1 < len(self.queue):
            self.qi += 1
        elif self.repeat == "all" or not automatic:
            if self.shuffle:
                random.shuffle(self.queue)
            self.qi = 0
        else:
            return self.stop()                      # s-a terminat lista
        self._open_current()

    def prev(self):
        if not self.queue:
            return self.toggle()
        if self.mci.loaded and self.mci.position() > 3000:   # întâi de la începutul melodiei
            self.mci.seek(0, self.playing)
            self.paused_at = 0
            return
        self.qi = (self.qi - 1) % len(self.queue)
        self._open_current()

    def toggle_shuffle(self):
        self.shuffle = not self.shuffle
        self.shuffle_btn.set(active=self.shuffle)
        if self.queue and self.current in self.queue:
            if self.shuffle:
                rest = [f for f in self.queue if f != self.current]
                random.shuffle(rest)
                self.queue, self.qi = [self.current] + rest, 0
            else:
                self.queue = list(self.base)
                self.qi = self.queue.index(self.current) if self.current in self.queue else 0
        self.flash("Ordine amestecată" if self.shuffle else "Ordine normală")

    def cycle_repeat(self):
        self.repeat = {"off": "all", "all": "one", "one": "off"}[self.repeat]
        self.repeat_btn.set(kind="repeat1" if self.repeat == "one" else "repeat",
                            active=self.repeat != "off")
        self.flash(self.REPEAT_TEXT[self.repeat])

    def seek(self, frac):
        if self.mci.loaded:
            ms = frac * self.mci.length()
            self.paused_at = ms
            self.mci.seek(ms, self.playing)

    def stop(self):
        self.mci.close()
        self.current, self.playing, self.queue = None, False, []
        self.play_btn.set("play")
        self.title.config(text="Alegeți o melodie din listă", fg=INK)
        self.time.config(text="")
        self.seekbar.set(0)
        self.refresh()

    def _tick(self):
        if self.mci.loaded:
            length, pos = self.mci.length(), self.mci.position()
            self.seekbar.set(pos / length if length else 0)
            self.time.config(text=f"{mmss(pos / 1000)} / {mmss(length / 1000)}")
            if self.playing and self.mci.mode() == "stopped":
                if self.repeat == "one":
                    self.mci.seek(0, playing=True)
                else:
                    self.next(automatic=True)
        self.root.after(250, self._tick)

    # ================= foldere: meniuri =================
    def _menu(self):
        return tk.Menu(self.root, tearoff=0, font=BODY, bg=CARD, fg=INK, activebackground="#eef2ff",
                       activeforeground=INK, bd=0)

    def _song_menu(self, e):
        row = self.tree.identify_row(e.y)
        if not row.isdigit():
            return
        self.tree.selection_set(row)
        f = self.view[int(row)]
        here = self.songs.folder_of(f)
        menu = self._menu()
        menu.add_command(label="▶  Ascultă", command=self.play_selected)
        move = self._menu()
        for name in self.songs.folders():
            if name != here:
                move.add_command(label=name, command=lambda n=name: self.move_song(f, n))
        if here:
            move.add_command(label="Scoate din folder", command=lambda: self.move_song(f, ""))
        move.add_separator()
        move.add_command(label="+  Folder nou…", command=lambda: self.move_song(f, self.new_folder(select=False)))
        menu.add_cascade(label="Mută în folderul", menu=move)
        menu.tk_popup(e.x_root, e.y_root)

    def _folder_menu(self, e):
        row = self.ftree.identify_row(e.y)
        if not row.startswith("f:"):
            return
        name = row[2:]
        menu = self._menu()
        menu.add_command(label="Deschide în Windows", command=lambda: self.songs.open_folder(name))
        menu.add_command(label="Redenumește…", command=lambda: self.rename_folder(name))
        menu.add_command(label="Șterge folderul…", command=lambda: self.delete_folder(name))
        menu.tk_popup(e.x_root, e.y_root)

    def move_song(self, f, folder):
        if folder is None:
            return
        was_current = f == self.current
        pos, playing = (self.mci.position(), self.playing) if was_current else (0, False)
        if was_current:
            self.mci.close()                     # fișierul e deschis: îl eliberăm cât îl mutăm
        try:
            new = self.songs.move(f, folder)
        except OSError:
            new = f
            messagebox.showerror("Melodiile mele", "Nu am putut muta melodia.", parent=self.root)
        self.queue = [new if q == f else q for q in self.queue]
        self.base = [new if q == f else q for q in self.base]
        if was_current:
            self.mci.open(str(new))
            self.current = new
            self.mci.seek(pos, playing)
            self.paused_at = pos
        self.refresh()
        if folder:
            self.flash(f"Mutată în „{folder}”")

    def new_folder(self, select=True):
        name = ask_name(self.root, "Folder nou", "Cum se numește folderul?", "")
        if not name:
            return None
        name = self.songs.create_folder(name)
        if name and select:
            self.show_folder(name)
        else:
            self.refresh()
        return name

    def rename_folder(self, old):
        new = ask_name(self.root, "Redenumește folderul", "Numele nou:", old)
        if not new:
            return
        try:
            new = self.songs.rename_folder(old, new)
        except FileExistsError:
            messagebox.showwarning("Melodiile mele", "Există deja un folder cu acest nume.", parent=self.root)
            return
        except OSError:
            messagebox.showwarning("Melodiile mele", "Nu am putut redenumi folderul.\n"
                                   "Opriți melodia care cântă din el și încercați din nou.", parent=self.root)
            return
        if new and self.folder == old:
            self.folder = new
        self._fix_paths()
        self.refresh()

    def delete_folder(self, name):
        if not messagebox.askyesno("Șterge folderul", f"Ștergeți folderul „{name}”?\n\n"
                                   "Melodiile din el NU se pierd: rămân în „Toate melodiile”.",
                                   parent=self.root):
            return
        if self.current and self.songs.folder_of(self.current) == name:
            self.stop()
        self.songs.delete_folder(name)
        if self.folder == name:
            self.folder = ALL
        self._fix_paths()
        self.refresh()

    def _fix_paths(self):
        """După redenumiri, scoate din coadă fișierele care nu mai există."""
        self.queue = [q for q in self.queue if q.exists()]
        self.base = [q for q in self.base if q.exists()]
        if self.current in self.queue:
            self.qi = self.queue.index(self.current)
