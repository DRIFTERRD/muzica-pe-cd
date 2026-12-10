"""Muzică pe CD - descarcă melodii de pe YouTube, le cântă și le scrie pe CD. Simplu, în română.

Pornire:  „Muzica pe CD.exe”            -> aplicația de descărcare / CD
          „Muzica pe CD.exe --player”   -> doar player-ul „Melodiile mele”
"""
import ctypes
import os
import re
import shutil
import subprocess
import sys
import threading
import tkinter as tk
import uuid
from pathlib import Path
from tkinter import messagebox, ttk

import cd_burner
import songs as songs_mod
from player import ALL, Library
from ui import (ACCENT, ACCENT_SOFT, BAD, BG, BODY, CARD, FONT, INK, LINE, MUTED, OK, SMALL, Button,
                card, fit, header, link, mmss, setup_styles, step_title)

APP = "Muzică pe CD"
PLAYER = "Melodiile mele"
NO_WINDOW = 0x08000000
FROZEN = getattr(sys, "frozen", False)
BASE = Path(getattr(sys, "_MEIPASS", Path(__file__).parent))
BIN = BASE / "bin"
ICONS = BASE / "icons"
FFMPEG = str(BIN / "ffmpeg.exe")
FFPROBE = str(BIN / "ffprobe.exe")
DENO = str(BIN / "deno.exe")
DATA = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "MuzicaPeCD"
YTDLP = DATA / "yt-dlp.exe"     # copie care se poate actualiza singura
YOUTUBE = re.compile(r"^https?://([a-z0-9-]+\.)?(youtube\.com|youtu\.be)/", re.I)


def run(args, **kw):
    return subprocess.run(args, capture_output=True, text=True, encoding="utf-8",
                          errors="replace", creationflags=NO_WINDOW, **kw)


def known_folder(guid, fallback):
    try:
        raw = uuid.UUID(guid).bytes_le
        path = ctypes.c_wchar_p()
        ctypes.windll.shell32.SHGetKnownFolderPath(ctypes.c_char_p(raw), 0, None, ctypes.byref(path))
        value = Path(path.value)
        ctypes.windll.ole32.CoTaskMemFree(path)
        return value
    except Exception:
        return fallback


def music_folder():
    """Dosarul 'Muzică' al utilizatorului (corect și când e mutat în OneDrive)."""
    folder = known_folder("{4BD8D571-6D19-48D3-BE97-422220080E43}", Path.home() / "Music")
    if os.environ.get("MUZICA_DIR"):          # doar pentru teste
        folder = Path(os.environ["MUZICA_DIR"])
    out = folder / "Melodii descărcate"
    out.mkdir(parents=True, exist_ok=True)
    return out


SHORTCUTS_DONE = DATA / "iconite_create.txt"


def make_shortcuts():
    """Prima dată pune pe Desktop cele două iconițe. După aceea nu mai creează nimic:
    doar le actualizează pe cele care sunt încă pe Desktop (dacă programul a fost mutat).
    Iconițele mutate sau șterse de utilizator nu mai reapar."""
    if not FROZEN or os.environ.get("MUZICA_NO_SHORTCUTS"):
        return
    first_time = not SHORTCUTS_DONE.exists()
    try:
        import comtypes.client as cc
        desktop = known_folder("{B4BFCC3A-DB2C-424C-B029-7FE99A87C641}", Path.home() / "Desktop")
        shell = cc.CreateObject("WScript.Shell", dynamic=True)
        exe = sys.executable
        for name, args, icon, about in (
                (APP, "", "app.ico", "Descarcă melodii de pe YouTube și scrie-le pe CD"),
                (PLAYER, "--player", "player.ico", "Ascultă melodiile descărcate")):
            path = desktop / f"{name}.lnk"
            if not first_time and not path.exists():
                continue
            # WScript.Shell pierde diacriticele din numele fișierului („Muzică” -> „Muzica”),
            # așa că salvăm sub un nume simplu și apoi îl redenumim corect.
            tmp = desktop / f"_muzica_{icon}.lnk"
            lnk = shell.CreateShortcut(str(tmp))
            lnk.TargetPath = exe
            lnk.Arguments = args
            lnk.WorkingDirectory = str(Path(exe).parent)
            lnk.IconLocation = f"{ICONS / icon},0"
            lnk.Description = about
            lnk.Save()
            os.replace(tmp, path)
        DATA.mkdir(parents=True, exist_ok=True)
        SHORTCUTS_DONE.write_text("Iconițele au fost puse pe Desktop o dată; nu se mai creează.\n",
                                  encoding="utf-8")
    except Exception:
        pass


NO_FOLDER = "Fără folder"


def load_songs():
    data = Path(os.environ["MUZICA_DATA"]) if os.environ.get("MUZICA_DATA") else DATA   # teste
    return songs_mod.Songs(music_folder(), FFPROBE, data)


class FolderPicker(ttk.Combobox):
    """Listă derulantă cu folderele: „Fără folder”, „Colinde”, ..."""

    def __init__(self, parent, songs, with_all=False, width=24):
        self.songs, self.with_all = songs, with_all
        super().__init__(parent, state="readonly", style="Pick.TCombobox", font=BODY, width=width,
                         postcommand=self.reload)
        self.reload()

    def reload(self):
        first = "Toate melodiile" if self.with_all else NO_FOLDER
        self["values"] = [first] + self.songs.folders()
        if self.get() not in self["values"]:
            self.set(first)

    def folder(self):
        """None = toate, "" = fără folder, altfel numele folderului."""
        v = self.get()
        if v == "Toate melodiile":
            return ALL
        return "" if v == NO_FOLDER else v

    def show(self, folder):
        self.reload()
        if folder is ALL:
            self.set("Toate melodiile" if self.with_all else NO_FOLDER)
        else:
            self.set(folder or NO_FOLDER)


def prepare_window(root, title, icon, w, h):
    root.title(title)
    root.configure(bg=BG)
    try:
        root.iconbitmap(default=str(ICONS / icon))
    except tk.TclError:
        pass
    setup_styles(root)
    fit(root, w, h)


# ======================= aplicația de descărcare / CD =======================
class App:
    def __init__(self, root):
        self.root = root
        self.updated = threading.Event()
        self.busy = False
        prepare_window(root, APP, "app.ico", 940, 1000)
        self.songs = load_songs()

        header(root, "Muzică pe CD", "Descărcați melodii de pe YouTube, ascultați-le și scrieți-le pe CD.")

        # --- Pasul 1: descărcare ---
        c1 = card(root, pady=(0, 14))
        step_title(c1, 1, "Descărcați o melodie")
        tk.Label(c1, text="Copiați linkul de pe YouTube, apoi apăsați „Lipește”.",
                 font=BODY, bg=CARD, fg=MUTED).pack(anchor="w", pady=(0, 10))
        row = tk.Frame(c1, bg=CARD)
        row.pack(fill="x")
        box = tk.Frame(row, bg=BG, highlightthickness=1, highlightbackground=LINE)
        box.pack(side="left", fill="x", expand=True)
        self.link = tk.Entry(box, font=BODY, relief="flat", bg=BG, fg=INK, insertbackground=INK)
        self.link.pack(fill="x", padx=14, ipady=11)
        self.link.bind("<FocusIn>", lambda e: box.config(highlightbackground=ACCENT))
        self.link.bind("<FocusOut>", lambda e: box.config(highlightbackground=LINE))
        self.link.bind("<Return>", lambda e: self.download())
        Button(row, "Lipește", self.paste, primary=False, font=(FONT, 13, "bold"),
               pady=10).pack(side="left", padx=(10, 0))
        row2 = tk.Frame(c1, bg=CARD)
        row2.pack(fill="x", pady=(14, 0))
        pick = tk.Frame(row2, bg=CARD)
        pick.pack(side="left", padx=(0, 12))
        tk.Label(pick, text="Pune în folderul:", font=SMALL, bg=CARD, fg=MUTED).pack(anchor="w")
        self.target = FolderPicker(pick, self.songs, width=22)
        self.target.pack(anchor="w", pady=(2, 0))
        self.dl_btn = Button(row2, "Descarcă melodia", self.download)
        self.dl_btn.pack(side="left", fill="both", expand=True)
        self.bar = ttk.Progressbar(c1, maximum=100, style="Thin.Horizontal.TProgressbar")
        self.status = tk.Label(c1, text="", font=BODY, bg=CARD, fg=MUTED, anchor="w")

        # --- Pasul 3: CD (fixat jos, ca să fie mereu vizibil) ---
        bottom = tk.Frame(root, bg=BG)
        bottom.pack(side="bottom", fill="x", padx=28, pady=(0, 26))
        Button(bottom, "Scrie melodiile pe CD   →", self.open_burn).pack(fill="x")

        # --- Pasul 2: melodiile, cu player ---
        c2 = card(root, fill="both", expand=True, pady=(0, 14))
        top = step_title(c2, 2, "Melodiile mele")
        link(top, "Deschide în Windows", lambda: self.songs.open_folder(self.lib.folder)).pack(side="right")
        # când alege un folder în listă, melodiile noi se descarcă tot acolo
        self.lib = Library(c2, self.songs, rows=4, on_folder_change=self.target.show)

        threading.Thread(target=self.update_ytdlp, daemon=True).start()

    # ---------- utilitare ----------
    def ui(self, fn, *a):
        self.root.after(0, fn, *a)

    def set_status(self, text, color=MUTED):
        if not self.status.winfo_ismapped():
            self.bar.pack(fill="x", pady=(16, 6))
            self.status.pack(fill="x")
        self.status.config(text=text, fg=color)

    def paste(self):
        try:
            text = self.root.clipboard_get().strip()
        except tk.TclError:
            text = ""
        self.link.delete(0, "end")
        self.link.insert(0, text)
        if not text:
            messagebox.showinfo(APP, "Nu ați copiat încă niciun link.\n\n"
                                "Pe YouTube: faceți clic pe bara de adrese de sus, apoi Ctrl+C.")

    # ---------- actualizarea programului de descărcare ----------
    def update_ytdlp(self):
        try:
            DATA.mkdir(parents=True, exist_ok=True)
            if not YTDLP.exists():
                shutil.copy2(BIN / "yt-dlp.exe", YTDLP)
            run([str(YTDLP), "-U"], timeout=120)   # YouTube se schimbă des, așa rămâne funcțional
        except Exception:
            pass
        finally:
            self.updated.set()

    # ---------- descărcare ----------
    def download(self):
        if self.busy:
            return
        url = self.link.get().strip()
        if not YOUTUBE.match(url):
            messagebox.showwarning(APP, "Acesta nu pare un link de YouTube.\n\n"
                                   "Linkul trebuie să înceapă cu https://www.youtube.com sau https://youtu.be")
            return
        self.busy = True
        self.dl_btn.set("Se descarcă…", enabled=False)
        self.bar["value"] = 0
        self.set_status("Pornesc descărcarea…")
        folder = self.target.folder() or ""
        target = self.songs.root / folder
        target.mkdir(parents=True, exist_ok=True)
        threading.Thread(target=self._download, args=(url, target), daemon=True).start()

    def _download(self, url, target):
        self.updated.wait(timeout=150)
        exe = str(YTDLP) if YTDLP.exists() else str(BIN / "yt-dlp.exe")
        args = [exe, "--no-playlist", "-x", "--audio-format", "mp3", "--audio-quality", "0",
                "--encoding", "utf-8", "--embed-metadata", "--no-mtime", "--windows-filenames", "--newline",
                "--ffmpeg-location", str(BIN), "--js-runtimes", f"deno:{DENO}",
                "--print", "after_move:filepath", "--progress",
                "-o", str(target / "%(title).80s.%(ext)s"), url]
        result, log = None, []
        try:
            p = subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                                 encoding="utf-8", errors="replace", creationflags=NO_WINDOW)
            for line in p.stdout:
                line = line.strip()
                log.append(line)
                m = re.search(r"\[download\]\s+([\d.]+)%", line)
                if m:
                    pct = float(m.group(1))
                    self.ui(self.bar.config, {"value": pct * 0.9})
                    self.ui(self.set_status, f"Se descarcă… {int(pct)}%" if pct < 100
                            else "Se transformă în MP3…")
                elif line.lower().endswith(".mp3") and os.path.isfile(line):
                    result = line
            p.wait()
        except Exception as e:
            log.append(str(e))
        self.ui(self._download_done, result, "\n".join(log[-5:]))

    def _download_done(self, result, log):
        self.busy = False
        self.dl_btn.set("Descarcă melodia")
        if result:
            self.bar["value"] = 100
            folder = self.songs.folder_of(result)
            where = f" în „{folder}”" if folder else ""
            self.set_status(f"✓  Gata! „{Path(result).stem}” a fost descărcată{where}.", OK)
            self.link.delete(0, "end")
            self.lib.refresh()
            self.lib.select_file(Path(result))
        else:
            self.bar["value"] = 0
            self.set_status("Descărcarea nu a reușit.", BAD)
            hint = "Verificați dacă sunteți conectat la internet și dacă linkul e corect."
            if "Private video" in log or "unavailable" in log:
                hint = "Acest videoclip nu este disponibil (poate e privat sau a fost șters)."
            elif "Sign in to confirm your age" in log:
                hint = "Acest videoclip are restricție de vârstă și nu poate fi descărcat."
            messagebox.showerror(APP, f"Descărcarea nu a reușit.\n\n{hint}")

    # ---------- CD ----------
    def open_burn(self):
        if not self.songs.list():
            messagebox.showinfo(APP, "Întâi descărcați câteva melodii, apoi le puteți scrie pe CD.")
            return
        BurnWindow(self)


# ======================= player separat =======================
class PlayerApp:
    def __init__(self, root):
        self.root = root
        prepare_window(root, PLAYER, "player.ico", 920, 860)
        self.songs = load_songs()
        header(root, "Melodiile mele", "Dublu-clic pe o melodie ca s-o ascultați. Apoi trec singure, una după alta.")
        c = card(root, fill="both", expand=True, pady=(0, 26))
        top = tk.Frame(c, bg=CARD)
        top.pack(fill="x", pady=(0, 10))
        link(top, "Deschide în Windows", lambda: self.songs.open_folder(self.lib.folder)).pack(side="right")
        if FROZEN:
            link(top, "Descarcă melodii noi", self.open_downloader).pack(side="right", padx=(0, 18))
        self.lib = Library(c, self.songs, rows=9)
        self.seen = self.snapshot()
        root.bind("<FocusIn>", lambda e: self.check_new())

    def snapshot(self):
        return set(self.songs.list()), tuple(self.songs.folders())

    def check_new(self):
        """Dacă între timp s-au descărcat melodii noi, apar singure în listă."""
        now = self.snapshot()
        if now != self.seen:
            self.seen = now
            self.lib.refresh()

    def open_downloader(self):
        subprocess.Popen([sys.executable])


# ======================= fereastra de scris CD =======================
class Choice(tk.Frame):
    """Opțiune sub formă de card: se evidențiază când e aleasă."""

    def __init__(self, parent, var, value, title, text, on_change):
        super().__init__(parent, bg=CARD, highlightthickness=2, padx=16, pady=12, cursor="hand2")
        self.var, self.value = var, value
        self.t = tk.Label(self, text=title, font=(FONT, 14, "bold"), bg=CARD, fg=INK, anchor="w", cursor="hand2")
        self.d = tk.Label(self, text=text, font=SMALL, bg=CARD, fg=MUTED, anchor="w", justify="left",
                          wraplength=300, cursor="hand2")
        self.t.pack(fill="x")
        self.d.pack(fill="x", pady=(2, 0))
        for w in (self, self.t, self.d):
            w.bind("<Button-1>", lambda e: (var.set(value), on_change()))

    def paint(self):
        on = self.var.get() == self.value
        color = ACCENT_SOFT if on else CARD
        self.config(highlightbackground=ACCENT if on else LINE, bg=color)
        self.t.config(bg=color)
        self.d.config(bg=color)


class BurnWindow:
    AUDIO_MAX_MIN = 79

    def __init__(self, app):
        self.app = app
        self.win = w = tk.Toplevel(app.root)
        w.title("Scrie pe CD")
        w.configure(bg=BG)
        fit(w, 820, 860)
        w.transient(app.root)
        w.grab_set()

        header(w, "Scrie pe CD", "Alegeți melodiile și tipul de CD, apoi puneți un CD gol în calculator.")

        bottom = tk.Frame(w, bg=BG)
        bottom.pack(side="bottom", fill="x", padx=28, pady=(0, 24))
        self.btn = Button(bottom, "Scrie CD-ul", self.start)
        self.btn.pack(fill="x")
        self.bar = ttk.Progressbar(bottom, mode="indeterminate", style="Thin.Horizontal.TProgressbar")
        self.state = tk.Label(bottom, text="", font=BODY, bg=BG, fg=MUTED, justify="left", anchor="w")

        # tipul de CD
        self.kind = tk.StringVar(value="audio")
        opts = tk.Frame(w, bg=BG)
        opts.pack(side="bottom", fill="x", padx=28, pady=(0, 14))
        opts.columnconfigure((0, 1), weight=1, uniform="o")
        self.choices = [
            Choice(opts, self.kind, "audio", "CD normal",
                   "Merge în orice CD player. Încap cam 80 de minute.", self.update_total),
            Choice(opts, self.kind, "mp3", "CD cu MP3",
                   "Încap peste 100 de melodii, dar merge doar pe aparatele pe care scrie „MP3”.",
                   self.update_total),
        ]
        self.choices[0].grid(row=0, column=0, sticky="nsew", padx=(0, 7))
        self.choices[1].grid(row=0, column=1, sticky="nsew", padx=(7, 0))

        # lista cu bife
        c1 = card(w, fill="both", expand=True, pady=(0, 14))
        top = tk.Frame(c1, bg=CARD)
        top.pack(fill="x", pady=(0, 8))
        tk.Label(top, text="Din folderul:", font=BODY, bg=CARD, fg=MUTED).pack(side="left")
        self.source = FolderPicker(top, app.songs, with_all=True, width=22)
        self.source.show(app.lib.folder)              # pornește cu folderul deschis în player
        self.source.pack(side="left", padx=(8, 0))
        self.source.bind("<<ComboboxSelected>>", lambda e: self.fill())
        link(top, "Niciuna", lambda: self.set_all(False)).pack(side="right", padx=(14, 0))
        link(top, "Toate", lambda: self.set_all(True)).pack(side="right")
        self.total = tk.Label(c1, text="", font=BODY, bg=CARD, anchor="w", justify="left")
        self.total.pack(side="bottom", fill="x", pady=(10, 0))
        frame = tk.Frame(c1, bg=CARD)
        frame.pack(fill="both", expand=True)
        canvas = tk.Canvas(frame, bg=CARD, highlightthickness=0)
        sb = ttk.Scrollbar(frame, command=canvas.yview, style="Slim.Vertical.TScrollbar")
        inner = tk.Frame(canvas, bg=CARD)
        inner.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        win_id = canvas.create_window((0, 0), window=inner, anchor="nw")
        canvas.bind("<Configure>", lambda e: canvas.itemconfigure(win_id, width=e.width))
        canvas.configure(yscrollcommand=sb.set)
        canvas.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y", padx=(6, 0))
        w.bind("<MouseWheel>", lambda e: canvas.yview_scroll(-e.delta // 120, "units"))
        self.inner, self.canvas = inner, canvas

        self.items = []
        self.running = False
        w.protocol("WM_DELETE_WINDOW", self.close)
        self.fill()

    def fill(self):
        """Arată melodiile din folderul ales (toate bifate)."""
        for child in self.inner.winfo_children():
            child.destroy()
        self.items = []
        files = list(reversed(self.app.songs.list(self.source.folder())))   # ordinea descărcării
        if not files:
            tk.Label(self.inner, text="Nu sunt melodii în acest folder.", font=BODY, bg=CARD,
                     fg=MUTED).pack(anchor="w", pady=6)
        for f in files:
            var = tk.BooleanVar(value=True)
            d = self.app.songs.duration(f)
            row = tk.Frame(self.inner, bg=CARD)
            row.pack(fill="x")
            tk.Checkbutton(row, text="  " + f.stem, variable=var, font=BODY, bg=CARD, fg=INK,
                           activebackground=CARD, selectcolor=CARD, anchor="w", bd=0,
                           highlightthickness=0, command=self.update_total).pack(side="left", pady=6)
            tk.Label(row, text=mmss(d), font=BODY, bg=CARD, fg=MUTED).pack(side="right")
            self.items.append((f, var, d))
        self.canvas.yview_moveto(0)
        self.update_total()

    def chosen(self):
        return [(f, d) for f, v, d in self.items if v.get()]

    def set_all(self, value):
        for _, v, _ in self.items:
            v.set(value)
        self.update_total()

    def too_big(self):
        ch = self.chosen()
        if self.kind.get() == "audio":
            return sum(d + 2 for _, d in ch) / 60 > self.AUDIO_MAX_MIN
        return sum(f.stat().st_size for f, _ in ch) > 690 * 1024 * 1024

    def update_total(self):
        for c in self.choices:
            c.paint()
        ch = self.chosen()
        secs = int(sum(d for _, d in ch))
        text = f"{len(ch)} melodii alese  ·  {secs // 60} min {secs % 60} sec"
        if self.too_big():
            self.total.config(text=text + "\nSunt prea multe, nu încap pe CD. Debifați câteva.", fg=BAD)
        else:
            self.total.config(text=text, fg=MUTED)

    def start(self):
        ch = [str(f) for f, _ in self.chosen()]
        if not ch:
            messagebox.showinfo("Scrie pe CD", "Bifați cel puțin o melodie.", parent=self.win)
            return
        if self.too_big():
            messagebox.showwarning("Scrie pe CD", "Melodiile alese nu încap pe un CD.\n"
                                   "Debifați câteva și încercați din nou.", parent=self.win)
            return
        self.running = True
        self.btn.set("Se scrie CD-ul…", enabled=False)
        self.bar.pack(fill="x", pady=(14, 6))
        self.state.pack(fill="x")
        self.bar.start(12)
        threading.Thread(target=self._burn, args=(ch, self.kind.get()), daemon=True).start()

    def _burn(self, files, kind):
        say = lambda t: self.app.ui(self.state.config, {"text": t})
        error = None
        try:
            if kind == "audio":
                cd_burner.burn_audio_cd(files, FFMPEG, say)
            else:
                cd_burner.burn_mp3_cd(files, say)
        except cd_burner.BurnError as e:
            error = str(e)
        except Exception as e:
            error = ("Scrierea CD-ului nu a reușit.\n\nÎncercați cu alt CD gol. "
                     f"Dacă tot nu merge, cereți ajutor.\n\n(Detalii: {e})")
        self.app.ui(self._done, error)

    def _done(self, error):
        self.running = False
        self.bar.stop()
        self.btn.set("Scrie CD-ul")
        if error:
            self.state.config(text="CD-ul nu a fost scris.", fg=BAD)
            messagebox.showerror("Scrie pe CD", error, parent=self.win)
        else:
            self.state.config(text="✓  Gata! CD-ul este scris.", fg=OK)
            messagebox.showinfo("Scrie pe CD", "Gata! CD-ul este scris și a ieșit din calculator.\n\n"
                                "Îl puteți pune în CD player.", parent=self.win)
            self.win.destroy()

    def close(self):
        if self.running:
            messagebox.showwarning("Scrie pe CD", "Așteptați să se termine scrierea CD-ului.",
                                   parent=self.win)
            return
        self.win.destroy()


def main():
    if "--selftest" in sys.argv:
        msg = cd_burner.self_test(FFMPEG, sys.argv[-1])
        DATA.mkdir(parents=True, exist_ok=True)
        (DATA / "selftest.txt").write_text(msg, encoding="utf-8")
        return
    player_mode = "--player" in sys.argv
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)   # text clar pe ecrane mari
        # fiecare fereastră cu iconița ei în bara de jos
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
            "MuzicaPeCD.Player" if player_mode else "MuzicaPeCD.App")
    except Exception:
        pass
    root = tk.Tk()
    if player_mode:
        PlayerApp(root)
    else:
        make_shortcuts()
        App(root)
    root.mainloop()


if __name__ == "__main__":
    main()
