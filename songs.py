"""Melodiile de pe disc: foldere (Colinde, Cântări de Cina Domnului...), mutare, durate."""
import json
import os
import re
import subprocess
import threading
from pathlib import Path

NO_WINDOW = 0x08000000
DEFAULT_FOLDERS = ["Colinde", "Cântări de Cina Domnului"]
BAD_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


def clean_name(name):
    name = BAD_CHARS.sub("", name or "").strip().strip(".")
    return name[:60]


def free_path(target):
    """Dacă există deja un fișier cu acest nume, adaugă (2), (3)..."""
    if not target.exists():
        return target
    for i in range(2, 1000):
        p = target.with_name(f"{target.stem} ({i}){target.suffix}")
        if not p.exists():
            return p
    return target


class Songs:
    def __init__(self, root_folder, ffprobe, data_dir):
        self.root = Path(root_folder)
        self.ffprobe = ffprobe
        self.data = Path(data_dir)
        self._cache_file = self.data / "durate.json"
        self._lock = threading.Lock()
        try:
            self._durations = json.loads(self._cache_file.read_text(encoding="utf-8"))
        except Exception:
            self._durations = {}
        self._make_default_folders()

    def _make_default_folders(self):
        marker = self.data / "foldere_create.txt"
        if marker.exists():
            return                      # o singură dată: dacă le șterge, nu mai apar
        for name in DEFAULT_FOLDERS:
            (self.root / name).mkdir(parents=True, exist_ok=True)
        self.data.mkdir(parents=True, exist_ok=True)
        marker.write_text("Folderele implicite au fost create.\n", encoding="utf-8")

    # ---------- foldere ----------
    def folders(self):
        return sorted((p.name for p in self.root.iterdir() if p.is_dir()), key=str.lower)

    def folder_of(self, path):
        return "" if Path(path).parent == self.root else Path(path).parent.name

    def create_folder(self, name):
        name = clean_name(name)
        if not name:
            return None
        (self.root / name).mkdir(exist_ok=True)
        return name

    def rename_folder(self, old, new):
        new = clean_name(new)
        if not new or new == old:
            return None
        target = self.root / new
        if target.exists():
            raise FileExistsError(new)
        (self.root / old).rename(target)
        return new

    def delete_folder(self, name):
        """Melodiile din folder NU se șterg: trec înapoi în „Toate melodiile”."""
        folder = self.root / name
        for f in folder.glob("*.mp3"):
            os.replace(f, free_path(self.root / f.name))
        try:
            folder.rmdir()
        except OSError:
            pass                        # mai are alte fișiere: îl lăsăm în pace

    # ---------- melodii ----------
    def list(self, folder=None):
        """folder=None -> toate melodiile; altfel doar cele din folderul dat ("" = fără folder)."""
        if folder is None:
            files = list(self.root.glob("*.mp3")) + list(self.root.glob("*/*.mp3"))
        else:
            files = list((self.root / folder if folder else self.root).glob("*.mp3"))
        return sorted(files, key=lambda p: p.stat().st_mtime, reverse=True)

    def count(self, folder=None):
        return len(self.list(folder))

    def move(self, path, folder):
        target_dir = self.root / folder if folder else self.root
        target_dir.mkdir(exist_ok=True)
        if Path(path).parent == target_dir:
            return Path(path)
        target = free_path(target_dir / Path(path).name)
        os.replace(path, target)
        return target

    def open_folder(self, folder=None):
        os.startfile(self.root / folder if folder else self.root)

    # ---------- durate (salvate pe disc, ca lista să se încarce repede) ----------
    @staticmethod
    def _key(path):
        st = Path(path).stat()
        return f"{Path(path).name}|{st.st_size}|{int(st.st_mtime)}"

    def duration(self, path, compute=True):
        try:
            key = self._key(path)
        except OSError:
            return 0.0
        with self._lock:
            if key in self._durations:
                return self._durations[key]
        if not compute:
            return None
        r = subprocess.run([self.ffprobe, "-v", "error", "-show_entries", "format=duration",
                            "-of", "csv=p=0", str(path)], capture_output=True, text=True,
                           creationflags=NO_WINDOW)
        try:
            value = float(r.stdout.strip())
        except ValueError:
            value = 0.0
        with self._lock:
            self._durations[key] = value
        return value

    def fill_durations(self, paths, done):
        """Calculează în fundal duratele lipsă, apoi cheamă done()."""
        missing = [p for p in paths if self.duration(p, compute=False) is None]
        if not missing:
            return

        def work():
            for p in missing:
                self.duration(p)
            self.save()
            done()
        threading.Thread(target=work, daemon=True).start()

    def save(self):
        try:
            self.data.mkdir(parents=True, exist_ok=True)
            with self._lock:
                text = json.dumps(self._durations)
            self._cache_file.write_text(text, encoding="utf-8")
        except Exception:
            pass
