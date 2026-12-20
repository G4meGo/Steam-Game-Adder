#!/usr/bin/env python3
"""
Steam Game Adder
Aggiunge un gioco non-Steam alla libreria e scarica automaticamente:
Copertina, Sfondo, Logo e Copertina di grandi dimensioni (da SteamGridDB),
con anteprima per scegliere l'immagine preferita.

Requisiti:  pip install vdf pillow
API key gratuita: https://www.steamgriddb.com/profile/preferences/api
"""
import io, json, os, sys, shutil, subprocess, threading, urllib.parse, urllib.request, webbrowser, zlib
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

try:
    import vdf
    from PIL import Image, ImageDraw, ImageTk
except ImportError:
    sys.exit("Installa le dipendenze con:  pip install vdf pillow")

API = "https://www.steamgriddb.com/api/v2"
CONFIG = os.path.join(os.path.expanduser("~"), ".steam_game_adder.json")
UA = {"User-Agent": "SteamGridDB-SteamGameAdder/3.0"}

# Colori (stile Steam)
BG, PANEL, FIELD = "#1b2838", "#16202d", "#0e1621"
FG, MUTED, WHITE = "#c7d5e0", "#8f98a0", "#ffffff"
ACCENT, BTN, BTN_H, LINE = "#66c0f4", "#1a9fff", "#47b0ff", "#2a475e"
OK, ERR, HOVER = "#7cc04b", "#e0605e", "#4b6a85"
FONT, FONT_B = ("Segoe UI", 10), ("Segoe UI Semibold", 10)

PNG_JPG = {"mimes": "image/png,image/jpeg"}
# (etichetta, endpoint, parametri, suffisso file, dimensione miniatura, colonne)
# NB: l'endpoint dei logo accetta solo PNG/WebP (con JPEG dà "400 Bad Request").
JOBS = [
    ("a_cover", "/grids/game/{id}", {**PNG_JPG, "dimensions": "600x900"}, "p", (130, 195), 5),
    ("a_bg", "/heroes/game/{id}", {**PNG_JPG}, "_hero", (250, 81), 3),
    ("a_logo", "/logos/game/{id}", {"mimes": "image/png"}, "_logo", (210, 105), 3),
    ("a_wide", "/grids/game/{id}",
     {**PNG_JPG, "dimensions": "920x430,460x215"}, "", (250, 117), 3),
    ("a_icon", "/icons/game/{id}", {"mimes": "image/png"}, "_icon", (64, 64), 8),
]


# ---------- Traduzioni ----------
LANG = "en"  # lingua predefinita
STR = {
    "en": {
        "subtitle": "Add non-Steam games with automatic covers and artwork",
        "sec_cfg": "01  ·  SETTINGS", "sec_game": "02  ·  GAME", "sec_act": "03  ·  ACTIONS",
        "api_key": "SteamGridDB API key", "api_link": "Get a free API key  ↗",
        "steam_dir": "Steam folder", "browse": "Browse", "steam_user": "Steam user",
        "game_name": "Game name", "search": "Search", "exe": "Executable file",
        "opts": "Launch options",
        "btn_preview": "🖼   Preview and choose images  (optional)",
        "btn_add": "Add to Steam and download images", "ready": "Ready",
        "w_title": "Missing data", "w_key": "Enter your API key and the game name.",
        "w_game": "Search and select a game first.",
        "w_add": "Search and select a game, then choose the executable and the Steam user.",
        "steam_open_title": "Steam is running",
        "steam_open_msg": "Steam must be closed, otherwise it will overwrite the changes.\nContinue anyway?",
        "searching": "Searching…", "n_results": "{n} results found", "no_results": "No game found",
        "search_fail": "Search failed", "adding": "Adding “{name}”…",
        "completed": "Completed  ·  restart Steam", "op_failed": "Operation failed",
        "log_added": "✓ Shortcut added: {name}", "log_exists": "✓ Shortcut already present: {name}",
        "log_icon": "✓ Icon set on the shortcut",
        "log_done": "Done! Restart Steam to see the game in your library.",
        "log_err_search": "Search error: {e}", "log_err": "Error: {e}", "err": "Error",
        "prev_title": "Image preview – {name}",
        "prev_hint": "Click your preferred image in each tab (blue border = selected).",
        "prev_confirm": "Confirm selection", "loading": "Loading…",
        "no_images": "No images available",
        "a_cover": "Cover", "a_bg": "Background", "a_logo": "Logo",
        "a_wide": "Wide cover", "a_icon": "Icon",
        "art_ok": "✓ {label} downloaded", "art_none": "✗ {label}: no images found",
    },
    "it": {
        "subtitle": "Aggiungi giochi non-Steam con copertine e artwork automatici",
        "sec_cfg": "01  ·  IMPOSTAZIONI", "sec_game": "02  ·  GIOCO", "sec_act": "03  ·  AZIONI",
        "api_key": "API key SteamGridDB", "api_link": "Ottieni una API key gratuita  ↗",
        "steam_dir": "Cartella Steam", "browse": "Sfoglia", "steam_user": "Utente Steam",
        "game_name": "Nome del gioco", "search": "Cerca", "exe": "File eseguibile",
        "opts": "Opzioni di avvio",
        "btn_preview": "🖼   Anteprima e scelta immagini  (facoltativo)",
        "btn_add": "Aggiungi a Steam e scarica immagini", "ready": "Pronto",
        "w_title": "Dati mancanti", "w_key": "Inserisci API key e nome del gioco.",
        "w_game": "Cerca e seleziona prima un gioco.",
        "w_add": "Cerca e seleziona un gioco, poi scegli l'eseguibile e l'utente Steam.",
        "steam_open_title": "Steam è aperto",
        "steam_open_msg": "Steam deve essere chiuso, altrimenti sovrascriverà le modifiche.\nContinuare comunque?",
        "searching": "Ricerca in corso…", "n_results": "{n} risultati trovati",
        "no_results": "Nessun gioco trovato", "search_fail": "Ricerca non riuscita",
        "adding": "Aggiunta di «{name}» in corso…",
        "completed": "Completato  ·  riavvia Steam", "op_failed": "Operazione non riuscita",
        "log_added": "✓ Collegamento aggiunto: {name}",
        "log_exists": "✓ Collegamento già presente: {name}",
        "log_icon": "✓ Icona impostata sul collegamento",
        "log_done": "Fatto! Riavvia Steam per vedere il gioco in libreria.",
        "log_err_search": "Errore ricerca: {e}", "log_err": "Errore: {e}", "err": "Errore",
        "prev_title": "Anteprima immagini – {name}",
        "prev_hint": "Clicca l'immagine che preferisci in ogni scheda (bordo azzurro = selezionata).",
        "prev_confirm": "Conferma selezione", "loading": "Caricamento…",
        "no_images": "Nessuna immagine disponibile",
        "a_cover": "Copertina", "a_bg": "Sfondo", "a_logo": "Logo",
        "a_wide": "Copertina di grandi dimensioni", "a_icon": "Icona",
        "art_ok": "✓ {label} scaricata", "art_none": "✗ {label}: nessuna immagine trovata",
    },
}


def t(key, **kw):
    return STR.get(LANG, STR["en"]).get(key, STR["en"][key]).format(**kw)


# ---------- Logo e utilità finestra ----------
def make_logo(size=256):
    """Disegna il logo dell'app (usato per finestra ed eseguibile)."""
    S = size * 4
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    grad = Image.new("RGBA", (S, S))
    gd, top, bot = ImageDraw.Draw(grad), (42, 71, 94), (14, 22, 33)
    for y in range(S):
        t = y / S
        gd.line([(0, y), (S, y)], fill=tuple(int(top[i] + (bot[i] - top[i]) * t) for i in range(3)) + (255,))
    mask = Image.new("L", (S, S), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, S - 1, S - 1], radius=int(S * 0.22), fill=255)
    img.paste(grad, (0, 0), mask)
    d = ImageDraw.Draw(img)
    cx, cy, r = S * 0.45, S * 0.57, S * 0.27
    d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=(102, 192, 244, 255), width=int(S * 0.05))
    d.polygon([(cx - S * 0.07, cy - S * 0.13), (cx - S * 0.07, cy + S * 0.13),
               (cx + S * 0.15, cy)], fill=(255, 255, 255, 255))
    bx, by, br = S * 0.74, S * 0.27, S * 0.17
    d.ellipse([bx - br - S * 0.025, by - br - S * 0.025, bx + br + S * 0.025, by + br + S * 0.025],
              fill=(18, 29, 42, 255))
    d.ellipse([bx - br, by - br, bx + br, by + br], fill=(26, 159, 255, 255))
    w, L = S * 0.027, S * 0.105
    d.rounded_rectangle([bx - L, by - w, bx + L, by + w], radius=w, fill="white")
    d.rounded_rectangle([bx - w, by - L, bx + w, by + L], radius=w, fill="white")
    return img.resize((size, size), Image.LANCZOS)


def enable_dpi():
    """Testo nitido su schermi ad alta risoluzione e icona corretta nella barra delle applicazioni."""
    if sys.platform.startswith("win"):
        try:
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("steamgameadder.app")
        except Exception:
            pass


def dark_titlebar(win):
    """Barra del titolo scura su Windows 10/11."""
    if not sys.platform.startswith("win"):
        return
    try:
        import ctypes
        win.update()
        hwnd = ctypes.windll.user32.GetParent(win.winfo_id())
        v = ctypes.c_int(1)
        for attr in (20, 19):
            ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, attr, ctypes.byref(v), ctypes.sizeof(v))
    except Exception:
        pass


# ---------- Steam ----------
def find_steam():
    if sys.platform.startswith("win"):
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam") as k:
                return winreg.QueryValueEx(k, "SteamPath")[0]
        except OSError:
            return r"C:\Program Files (x86)\Steam"
    if sys.platform == "darwin":
        return os.path.expanduser("~/Library/Application Support/Steam")
    for p in ("~/.steam/steam", "~/.local/share/Steam",
              "~/.var/app/com.valvesoftware.Steam/.local/share/Steam"):
        if os.path.isdir(os.path.expanduser(p)):
            return os.path.expanduser(p)
    return ""


def steam_users(steam):
    base = os.path.join(steam, "userdata")
    if not os.path.isdir(base):
        return []
    return [d for d in os.listdir(base) if d.isdigit() and d != "0"]


def steam_running():
    try:
        if sys.platform.startswith("win"):
            out = subprocess.check_output("tasklist", text=True, creationflags=0x08000000)
            return "steam.exe" in out.lower()
        return subprocess.run(["pgrep", "-x", "steam"], capture_output=True).returncode == 0
    except Exception:
        return False


def make_appid(exe, name):
    """ID usato da Steam per i collegamenti non-Steam."""
    return (zlib.crc32((f'"{exe}"' + name).encode("utf-8")) & 0xFFFFFFFF) | 0x80000000


def add_shortcut(steam, user, name, exe, start_dir, launch_opts):
    cfg = os.path.join(steam, "userdata", user, "config")
    os.makedirs(cfg, exist_ok=True)
    path = os.path.join(cfg, "shortcuts.vdf")
    data = {"shortcuts": {}}
    if os.path.isfile(path):
        shutil.copy2(path, path + ".bak")
        with open(path, "rb") as f:
            data = vdf.binary_loads(f.read()) or {"shortcuts": {}}
    sc = data.setdefault("shortcuts", {})
    appid = make_appid(exe, name)
    for v in sc.values():  # evita duplicati
        if v.get("AppName") == name and v.get("Exe") == f'"{exe}"':
            return appid, False
    sc[str(len(sc))] = {
        "appid": appid - 2**32, "AppName": name, "Exe": f'"{exe}"',
        "StartDir": f'"{start_dir}"', "icon": "", "ShortcutPath": "",
        "LaunchOptions": launch_opts, "IsHidden": 0, "AllowDesktopConfig": 1,
        "AllowOverlay": 1, "OpenVR": 0, "Devkit": 0, "DevkitGameID": "",
        "LastPlayTime": 0, "tags": {},
    }
    with open(path, "wb") as f:
        f.write(vdf.binary_dumps(data))
    return appid, True


# ---------- SteamGridDB ----------
def api_get(key, endpoint, params=None):
    url = API + endpoint + ("?" + urllib.parse.urlencode(params) if params else "")
    req = urllib.request.Request(url, headers={**UA, "Authorization": f"Bearer {key}"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read().decode())["data"]


def search_games(key, term):
    return api_get(key, "/search/autocomplete/" + urllib.parse.quote(term))


def fetch_options(key, game_id, job, limit=15):
    return api_get(key, job[1].format(id=game_id), job[2])[:limit]


def download(url, dest_base):
    ext = os.path.splitext(urllib.parse.urlparse(url).path)[1] or ".png"
    dest = dest_base + ext
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=30) as r, open(dest, "wb") as f:
        shutil.copyfileobj(r, f)
    return dest


def fetch_artwork(key, game_id, appid, grid_dir, log, chosen):
    """Scarica le immagini scelte; se una categoria non è stata scelta usa la prima."""
    os.makedirs(grid_dir, exist_ok=True)
    saved = {}
    for job in JOBS:
        label, suffix = t(job[0]), job[3]
        try:
            url = chosen.get(suffix)
            if not url:
                items = fetch_options(key, game_id, job, limit=1)
                url = items[0]["url"] if items else None
            if not url:
                log(t("art_none", label=label))
                continue
            for e in (".png", ".jpg", ".jpeg", ".ico"):  # rimuove versioni precedenti
                old = os.path.join(grid_dir, f"{appid}{suffix}{e}")
                if os.path.exists(old):
                    os.remove(old)
            saved[suffix] = download(url, os.path.join(grid_dir, f"{appid}{suffix}"))
            log(t("art_ok", label=label))
        except Exception as e:
            log(f"✗ {label}: {e}")
    return saved


def set_shortcut_icon(steam, user, appid, icon_path):
    """Imposta il campo 'icon' del collegamento (l'icona accanto al nome in libreria)."""
    path = os.path.join(steam, "userdata", user, "config", "shortcuts.vdf")
    with open(path, "rb") as f:
        data = vdf.binary_loads(f.read())
    for v in data.get("shortcuts", {}).values():
        if v.get("appid") == appid - 2**32:
            v["icon"] = os.path.normpath(icon_path)
            with open(path, "wb") as f:
                f.write(vdf.binary_dumps(data))
            return True
    return False


# ---------- Tema ----------
def apply_theme(root):
    root.configure(bg=BG)
    s = ttk.Style(root)
    s.theme_use("clam")
    s.configure(".", background=BG, foreground=FG, font=FONT, fieldbackground=FIELD,
                bordercolor=LINE, lightcolor=BG, darkcolor=BG, troughcolor=FIELD,
                focuscolor=BG)
    s.configure("TFrame", background=BG)
    s.configure("Card.TFrame", background=PANEL)
    s.configure("TLabel", background=BG, foreground=FG)
    s.configure("Card.TLabel", background=PANEL, foreground=FG)
    s.configure("Title.TLabel", foreground=WHITE, font=("Segoe UI Semibold", 18))
    s.configure("Sub.TLabel", foreground=MUTED)
    s.configure("Section.TLabel", background=PANEL, foreground=ACCENT, font=FONT_B)
    s.configure("TEntry", fieldbackground=FIELD, foreground=WHITE, insertcolor=WHITE,
                padding=6, bordercolor=LINE, lightcolor=LINE, darkcolor=LINE)
    s.map("TEntry", bordercolor=[("focus", ACCENT)], lightcolor=[("focus", ACCENT)],
          darkcolor=[("focus", ACCENT)])
    s.configure("TCombobox", fieldbackground=FIELD, foreground=WHITE, arrowcolor=FG,
                background=LINE, padding=6, bordercolor=LINE, lightcolor=LINE, darkcolor=LINE)
    s.map("TCombobox", fieldbackground=[("readonly", FIELD)],
          foreground=[("readonly", WHITE)], selectbackground=[("readonly", FIELD)],
          selectforeground=[("readonly", WHITE)])
    root.option_add("*TCombobox*Listbox.background", FIELD)
    root.option_add("*TCombobox*Listbox.foreground", FG)
    root.option_add("*TCombobox*Listbox.selectBackground", BTN)
    s.configure("TButton", background=LINE, foreground=WHITE, padding=(14, 7),
                borderwidth=0, focusthickness=0)
    s.map("TButton", background=[("active", "#3d6c8d")])
    s.configure("Accent.TButton", background=BTN, foreground=WHITE, font=FONT_B,
                padding=(14, 11))
    s.map("Accent.TButton", background=[("disabled", LINE), ("active", BTN_H)],
          foreground=[("disabled", MUTED)])
    s.configure("Link.TLabel", background=PANEL, foreground=ACCENT, font=("Segoe UI", 9, "underline"))
    s.configure("Horizontal.TProgressbar", troughcolor=FIELD, background=BTN, bordercolor=FIELD,
                lightcolor=BTN, darkcolor=BTN, thickness=5)
    s.configure("TNotebook", background=BG, borderwidth=0, tabmargins=(0, 0, 0, 0))
    s.configure("TNotebook.Tab", background=PANEL, foreground=MUTED, padding=(16, 9),
                borderwidth=0)
    s.map("TNotebook.Tab", background=[("selected", LINE)], foreground=[("selected", WHITE)])
    s.configure("Vertical.TScrollbar", background=LINE, troughcolor=FIELD,
                bordercolor=FIELD, arrowcolor=FG, gripcount=0)
    s.map("Vertical.TScrollbar", background=[("active", HOVER)])


# ---------- Finestra anteprima ----------
class PreviewWindow(tk.Toplevel):
    def __init__(self, parent, key, game, chosen):
        super().__init__(parent)
        self.title(t("prev_title", name=game["name"]))
        self.sc = parent.scale
        self.geometry(f"{int(900 * self.sc)}x{int(720 * self.sc)}")
        self.configure(bg=BG)
        self.key, self.gid, self.chosen = key, game["id"], chosen
        self.photos, self.cells, self.canvases = [], {}, []

        head = ttk.Frame(self, padding=(16, 14, 16, 8))
        head.pack(fill="x")
        ttk.Label(head, text=game["name"], style="Title.TLabel").pack(anchor="w")
        ttk.Label(head, text=t("prev_hint"), style="Sub.TLabel").pack(anchor="w")

        self.nb = ttk.Notebook(self)
        self.nb.pack(fill="both", expand=True, padx=16)
        for job in JOBS:
            tab = ttk.Frame(self.nb)
            self.nb.add(tab, text=t(job[0]))
            canvas = tk.Canvas(tab, bg=FIELD, highlightthickness=0)
            sb = ttk.Scrollbar(tab, orient="vertical", command=canvas.yview)
            canvas.configure(yscrollcommand=sb.set)
            sb.pack(side="right", fill="y")
            canvas.pack(side="left", fill="both", expand=True)
            inner = tk.Frame(canvas, bg=FIELD)
            canvas.create_window((0, 0), window=inner, anchor="nw")
            inner.bind("<Configure>", lambda e, c=canvas: c.configure(scrollregion=c.bbox("all")))
            self.canvases.append(canvas)
            self.message(inner, t("loading"))
            threading.Thread(target=self.load, args=(job, inner), daemon=True).start()

        foot = ttk.Frame(self, padding=16)
        foot.pack(fill="x")
        ttk.Button(foot, text=t("prev_confirm"), style="Accent.TButton",
                   command=self.destroy).pack(side="right")

        self.bind("<MouseWheel>", lambda e: self.scroll(-1 if e.delta > 0 else 1))
        self.bind("<Button-4>", lambda e: self.scroll(-1))
        self.bind("<Button-5>", lambda e: self.scroll(1))
        dark_titlebar(self)

    def scroll(self, d):
        self.canvases[self.nb.index("current")].yview_scroll(d * 2, "units")

    @staticmethod
    def message(inner, text, color=MUTED):
        for w in inner.winfo_children():
            w.destroy()
        tk.Label(inner, text=text, bg=FIELD, fg=color, font=FONT).grid(padx=24, pady=24)

    def load(self, job, inner):
        try:
            thumbs = []
            for it in fetch_options(self.key, self.gid, job):
                try:
                    req = urllib.request.Request(it.get("thumb") or it["url"], headers=UA)
                    with urllib.request.urlopen(req, timeout=20) as r:
                        img = Image.open(io.BytesIO(r.read()))
                        img.load()
                    img.thumbnail((int(job[4][0] * self.sc), int(job[4][1] * self.sc)))
                    thumbs.append((it["url"], img))
                except Exception:
                    continue
            self.after(0, lambda: self.build(job, inner, thumbs))
        except Exception as e:
            try:
                self.after(0, lambda: self.message(inner, f"{t('err')}: {e}", ERR))
            except Exception:
                pass

    def build(self, job, inner, thumbs):
        if not self.winfo_exists():
            return
        if not thumbs:
            return self.message(inner, t("no_images"))
        for w in inner.winfo_children():
            w.destroy()
        suffix, cols = job[3], job[5]
        urls = [u for u, _ in thumbs]
        if self.chosen.get(suffix) not in urls:
            self.chosen[suffix] = urls[0]  # predefinita: la prima
        cells = self.cells[suffix] = {}
        for i, (url, img) in enumerate(thumbs):
            ph = ImageTk.PhotoImage(img)
            self.photos.append(ph)
            lb = tk.Label(inner, image=ph, bg=PANEL, bd=0, highlightthickness=3,
                          cursor="hand2")
            lb.grid(row=i // cols, column=i % cols, padx=8, pady=8)
            lb.bind("<Button-1>", lambda e, s=suffix, u=url: self.pick(s, u))
            lb.bind("<Enter>", lambda e, s=suffix, u=url, l=lb: self.hover(s, u, l))
            lb.bind("<Leave>", lambda e, s=suffix: self.refresh(s))
            cells[url] = lb
        self.refresh(suffix)

    def hover(self, suffix, url, lb):
        if self.chosen.get(suffix) != url:
            lb.config(highlightbackground=HOVER, highlightcolor=HOVER)

    def pick(self, suffix, url):
        self.chosen[suffix] = url
        self.refresh(suffix)

    def refresh(self, suffix):
        for u, lb in self.cells.get(suffix, {}).items():
            col = ACCENT if u == self.chosen.get(suffix) else FIELD
            lb.config(highlightbackground=col, highlightcolor=col)


# ---------- GUI principale ----------
LANG_NAMES = {"en": "English", "it": "Italiano"}


class App(tk.Tk):
    def __init__(self):
        global LANG
        super().__init__()
        self.scale = self.winfo_fpixels("1i") / 96
        self.title("Steam Game Adder")
        self.geometry(f"{int(700 * self.scale)}x{int(930 * self.scale)}")
        self.minsize(int(660 * self.scale), int(850 * self.scale))
        apply_theme(self)
        self.icon_img = ImageTk.PhotoImage(make_logo(64))
        self.iconphoto(True, self.icon_img)
        self.results, self.chosen, self.chosen_game = [], {}, None
        cfg = {}
        if os.path.isfile(CONFIG):
            try:
                cfg = json.load(open(CONFIG))
            except Exception:
                pass
        LANG = cfg.get("lang") if cfg.get("lang") in STR else "en"  # predefinita: inglese
        self.v_key = tk.StringVar(value=cfg.get("api_key", ""))
        self.v_steam = tk.StringVar(value=cfg.get("steam", find_steam()))
        self.v_user = tk.StringVar()
        self.v_search = tk.StringVar()
        self.v_exe = tk.StringVar()
        self.v_opts = tk.StringVar()
        self.v_lang = tk.StringVar(value=LANG_NAMES[LANG])
        self.status = tk.StringVar(value=t("ready"))
        self.root_f = None
        self.bind("<Return>", lambda e: self.do_search())
        self.build_ui()
        dark_titlebar(self)

    def save_cfg(self):
        try:
            with open(CONFIG, "w") as f:
                json.dump({"api_key": self.v_key.get().strip(), "steam": self.v_steam.get(),
                           "lang": LANG}, f)
        except Exception:
            pass

    def change_lang(self, e=None):
        global LANG
        LANG = {v: k for k, v in LANG_NAMES.items()}[self.v_lang.get()]
        self.save_cfg()
        self.status.set(t("ready"))
        cur = self.lb.curselection()
        self.build_ui(cur[0] if cur else 0)

    def build_ui(self, sel=0):
        if self.root_f is not None:
            self.root_f.destroy()
        root = self.root_f = ttk.Frame(self, padding=(26, 22, 26, 14))
        root.pack(fill="both", expand=True)

        # --- Intestazione
        head = ttk.Frame(root)
        head.pack(fill="x", pady=(0, 18))
        self.logo_img = ImageTk.PhotoImage(make_logo(int(56 * self.scale)))
        tk.Label(head, image=self.logo_img, bg=BG, bd=0).pack(side="left", padx=(0, 16))
        tt = ttk.Frame(head)
        tt.pack(side="left")
        ttk.Label(tt, text="Steam Game Adder", style="Title.TLabel").pack(anchor="w")
        ttk.Label(tt, text=t("subtitle"), style="Sub.TLabel").pack(anchor="w")
        cb = ttk.Combobox(head, textvariable=self.v_lang, values=list(LANG_NAMES.values()),
                          state="readonly", width=9)
        cb.pack(side="right", anchor="n")
        cb.bind("<<ComboboxSelected>>", self.change_lang)

        # --- 01 Impostazioni
        c1 = self.card(root, t("sec_cfg"))
        self.row(c1, 1, t("api_key"), self.v_key, show="•")
        link = ttk.Label(c1, text=t("api_link"), style="Link.TLabel", cursor="hand2")
        link.grid(row=2, column=1, sticky="w", padx=10)
        link.bind("<Button-1>", lambda e: webbrowser.open(
            "https://www.steamgriddb.com/profile/preferences/api"))
        self.row(c1, 3, t("steam_dir"), self.v_steam, (t("browse"), self.pick_steam))
        ttk.Label(c1, text=t("steam_user"), style="Card.TLabel").grid(row=4, column=0, sticky="w", pady=6)
        self.cb_user = ttk.Combobox(c1, textvariable=self.v_user, state="readonly")
        self.cb_user.grid(row=4, column=1, sticky="ew", padx=10)
        self.refresh_users()

        # --- 02 Gioco
        c2 = self.card(root, t("sec_game"))
        self.row(c2, 1, t("game_name"), self.v_search, (t("search"), self.do_search))
        self.lb = tk.Listbox(c2, height=6, exportselection=False, bg=FIELD, fg=FG,
                             selectbackground=BTN, selectforeground=WHITE, bd=0,
                             highlightthickness=1, highlightbackground=LINE,
                             highlightcolor=ACCENT, activestyle="none",
                             font=("Segoe UI", 11))
        self.lb.grid(row=2, column=0, columnspan=3, sticky="ew", pady=8)
        self.lb.bind("<Double-Button-1>", lambda e: self.open_preview())
        self.fill_list(sel)
        self.row(c2, 3, t("exe"), self.v_exe, (t("browse"), self.pick_exe))
        self.row(c2, 4, t("opts"), self.v_opts)

        # --- 03 Azioni
        c3 = self.card(root, t("sec_act"))
        c3.columnconfigure(0, weight=1)
        ttk.Button(c3, text=t("btn_preview"), command=self.open_preview).grid(
            row=1, column=0, sticky="ew", pady=(0, 8))
        self.btn_add = ttk.Button(c3, text=t("btn_add"), style="Accent.TButton",
                                  command=self.do_add)
        self.btn_add.grid(row=2, column=0, sticky="ew")

        # --- Stato e log
        self.bar = ttk.Progressbar(root, mode="indeterminate", style="Horizontal.TProgressbar")
        self.bar.pack(fill="x", pady=(2, 6))
        ttk.Label(root, textvariable=self.status, style="Sub.TLabel").pack(anchor="w")
        self.logbox = tk.Text(root, height=7, state="disabled", bg=FIELD, fg=MUTED, bd=0,
                              highlightthickness=1, highlightbackground=LINE,
                              font=("Consolas", 9), padx=12, pady=10, wrap="word")
        self.logbox.pack(fill="both", expand=True, pady=(8, 0))
        self.logbox.tag_config("ok", foreground=OK)
        self.logbox.tag_config("err", foreground=ERR)

    # -- helper UI
    def card(self, parent, title):
        border = tk.Frame(parent, bg=LINE)
        border.pack(fill="x", pady=(0, 14))
        inner = ttk.Frame(border, style="Card.TFrame", padding=18)
        inner.pack(fill="both", padx=1, pady=1)
        ttk.Label(inner, text=title, style="Section.TLabel").grid(row=0, column=0, sticky="w", pady=(0, 10))
        inner.columnconfigure(1, weight=1)
        return inner

    def row(self, parent, r, label, var, btn=None, show=None):
        ttk.Label(parent, text=label, style="Card.TLabel").grid(row=r, column=0, sticky="w", pady=6)
        ttk.Entry(parent, textvariable=var, show=show or "").grid(row=r, column=1, sticky="ew", padx=10)
        if btn:
            ttk.Button(parent, text=btn[0], command=btn[1]).grid(row=r, column=2)

    def fill_list(self, sel=0):
        self.lb.delete(0, "end")
        for g in self.results:
            self.lb.insert("end", g["name"])
        if self.results:
            self.lb.selection_set(min(sel, len(self.results) - 1))

    def busy(self, on, msg=None):
        def w():
            self.status.set(msg or t("ready"))
            self.bar.start(12) if on else self.bar.stop()
            self.btn_add.config(state="disabled" if on else "normal")
        self.after(0, w)

    def log(self, msg):
        tag = "ok" if msg.startswith("✓") else "err" if msg.startswith(("✗", "Err")) else ""
        def w():
            self.logbox.config(state="normal")
            self.logbox.insert("end", msg + "\n", tag)
            self.logbox.see("end")
            self.logbox.config(state="disabled")
        self.after(0, w)

    def refresh_users(self):
        users = steam_users(self.v_steam.get())
        self.cb_user["values"] = users
        if users and not self.v_user.get():
            self.v_user.set(users[0])

    def pick_steam(self):
        d = filedialog.askdirectory()
        if d:
            self.v_steam.set(d)
            self.refresh_users()

    def pick_exe(self):
        p = filedialog.askopenfilename()
        if p:
            self.v_exe.set(p)
            if not self.v_search.get():
                self.v_search.set(os.path.splitext(os.path.basename(p))[0])

    def do_search(self):
        key, term = self.v_key.get().strip(), self.v_search.get().strip()
        if not key or not term:
            return messagebox.showwarning(t("w_title"), t("w_key"))
        def work():
            self.busy(True, t("searching"))
            try:
                self.results = search_games(key, term)
                self.after(0, self.fill_list)
                self.busy(False, t("n_results", n=len(self.results)) if self.results
                          else t("no_results"))
            except Exception as e:
                self.log(t("log_err_search", e=e))
                self.busy(False, t("search_fail"))
        threading.Thread(target=work, daemon=True).start()

    def selected_game(self):
        sel = self.lb.curselection()
        return self.results[sel[0]] if sel and self.results else None

    def open_preview(self):
        game, key = self.selected_game(), self.v_key.get().strip()
        if not game or not key:
            return messagebox.showwarning(t("w_title"), t("w_game"))
        if self.chosen_game != game["id"]:  # gioco diverso: azzera le scelte
            self.chosen.clear()
            self.chosen_game = game["id"]
        PreviewWindow(self, key, game, self.chosen).transient(self)

    def do_add(self):
        game, exe, key = self.selected_game(), self.v_exe.get().strip(), self.v_key.get().strip()
        if not game or not os.path.isfile(exe) or not self.v_user.get():
            return messagebox.showwarning(t("w_title"), t("w_add"))
        if steam_running() and not messagebox.askyesno(t("steam_open_title"), t("steam_open_msg")):
            return
        self.save_cfg()
        steam, user = self.v_steam.get(), self.v_user.get()
        chosen = dict(self.chosen) if self.chosen_game == game["id"] else {}

        def work():
            self.busy(True, t("adding", name=game["name"]))
            try:
                appid, new = add_shortcut(steam, user, game["name"], exe,
                                          os.path.dirname(exe), self.v_opts.get())
                self.log(t("log_added" if new else "log_exists", name=game["name"]))
                grid = os.path.join(steam, "userdata", user, "config", "grid")
                saved = fetch_artwork(key, game["id"], appid, grid, self.log, chosen)
                if "_icon" in saved and set_shortcut_icon(steam, user, appid, saved["_icon"]):
                    self.log(t("log_icon"))
                self.log(t("log_done"))
                self.busy(False, t("completed"))
            except Exception as e:
                self.log(t("log_err", e=e))
                self.busy(False, t("op_failed"))
        threading.Thread(target=work, daemon=True).start()


if __name__ == "__main__":
    enable_dpi()
    App().mainloop()
