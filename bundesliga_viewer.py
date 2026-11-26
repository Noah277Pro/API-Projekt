"""
bundesliga_viewer.py  -  Bundesliga Viewer (alles in einer Datei)

Starten:  python bundesliga_viewer.py
Logos:    pip install pillow   (optional - ohne geht's auch, nur ohne Vereinslogos)
OBEN:  dein API-Teil  -> get_table(), get_matches(), get_current_matchday()
UNTEN: die GUI        -> musst du nicht anfassen
"""
import io
import queue
import re
import threading
import urllib.request
import tkinter as tk
from datetime import datetime
from tkinter import ttk, messagebox

import requests


# =============================================================================
#  Mein API-TEIL
# =============================================================================

# Die Basis-URL der OpenLigaDB-Schnittstelle. 
# Da es sich um eine öffentliche API handelt, wird kein geheimer API-Key benötigt.
BASE_URL = "https://api.openligadb.de"          


def get_table(league, season):
    """
    Diese Funktion holt die aktuelle Tabelle für eine bestimmte Liga und Saison.
    Beispiel-Parameter: league = "bl1", season = 2026
    """
    # Erstellt die vollständige Internet-Adresse (URL) für den Tabellen-Abruf
    url = f"{BASE_URL}/getbltable/{league}/{season}"
    
    # Sendet eine HTTP-Get-Anfrage an den Server (mit einem Zeitlimit von 10 Sekunden)
    response = requests.get(url, timeout=10)
    
    # Prüft, ob die Anfrage erfolgreich war. Wenn der Server z.B. einen Fehler 
    # (wie 404 Not Found oder 500 Server Error) zurückgibt, bricht das Programm hier ab.
    response.raise_for_status()                 
    
    # Wandelt die empfangenen JSON-Daten (Rohdaten im Textformat) 
    # in ein verständliches Python-Dictionary / eine Liste um
    data = response.json()
    
    # Gibt die fertigen Daten zurück an das Hauptprogramm
    return data


def get_matches(league, season, matchday):
    """
    Diese Funktion holt alle Spiele eines bestimmten Spieltags für eine Liga und Saison.
    Beispiel: Alle Spiele vom 11. Spieltag der Bundesliga 2026.
    """
    # Baut die URL für die Spieldaten des entsprechenden Spieltags zusammen
    url = f"{BASE_URL}/getmatchdata/{league}/{season}/{matchday}"
    
    # Sendet die Anfrage an den Server
    response = requests.get(url, timeout=10)
    
    # Wirft einen Fehler, falls die Anfrage fehlschlägt
    response.raise_for_status()
    
    # Konvertiert das Ergebnis in ein nutzbares Python-Format
    data = response.json()
    
    # Gibt die Spielliste zurück
    return data


def get_current_matchday(league):
    """
    Diese Funktion fragt bei der API an, welcher Spieltag in der gewählten Liga 
    gerade aktuell (heute) gespielt wird.
    """
    # Baut die URL für die aktuelle Gruppe/den aktuellen Spieltag zusammen
    url = f"{BASE_URL}/getcurrentgroup/{league}"
    
    # Sendet die Anfrage an den Server
    response = requests.get(url, timeout=10)
    
    # Wirft einen Fehler bei Problemen
    response.raise_for_status()
    
    # Wandelt die Antwort in ein Python-Objekt (Dictionary) um
    data = response.json()
    
    # Holt aus den Daten gezielt den Wert für die ID des aktuellen Spieltags 
    # (z. B. die Zahl 11) heraus und gibt ihn zurück
    return data["groupOrderID"]



# =============================================================================
# Api-Teil Fertig
#  GUI-Teil beginnt
# =============================================================================

try:
    from PIL import Image, ImageTk
    HAS_PIL = True
except ImportError:
    HAS_PIL = False


LEAGUES = {"1. Bundesliga": "bl1", "2. Bundesliga": "bl2", "3. Liga": "bl3"}
WEEKDAYS = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"]

# colors (dark theme, Bundesliga red)
BG = "#1b1e22"
PANEL = "#252a30"
FIELD = "#2f353c"
FG = "#e8e8e8"
MUTED = "#9aa3ab"
ACCENT = "#d20515"
ACCENT_HOVER = "#ee1c2e"
HIGHLIGHT = "#ffffff"

LOGO_SIZE = (110, 110)


class BundesligaViewer(tk.Tk):  # pylint: disable=too-many-instance-attributes
    """Hauptfenster des Bundesliga Viewers."""

    def __init__(self):
        super().__init__()
        self.title("Bundesliga Viewer")
        self.geometry("1150x680")
        self.minsize(900, 520)
        self.configure(bg=BG)

        self.season_now = _current_season()
        self.matches = []
        self.table = []
        self.matchday = 1
        self.selected = None         # match or team that is shown on the right
        self.logo_cache = {}         # url -> PIL image (or None if it failed)
        self.logo_photos = [None, None]   # keeps the images alive (tkinter needs this)
        self._empty = tk.PhotoImage(width=1, height=1)
        self._jobs = queue.Queue()   # results from background threads

        self._setup_style()
        self._build_top_bar()
        self._build_status_bar()     # before main area, so it never gets squeezed out
        self._build_main_area()
        self._show_details(None)

        self.after(100, self._poll_jobs)
        self.after(200, self.load_season)

    # ------------------------------------------------------------- styling
    def _setup_style(self):
        s = ttk.Style(self)
        s.theme_use("clam")
        s.configure(".", background=BG, foreground=FG, fieldbackground=FIELD,
                    font=("Segoe UI", 10))
        s.configure("TFrame", background=BG)
        s.configure("Panel.TFrame", background=PANEL)
        s.configure("TLabel", background=BG, foreground=FG)
        s.configure("Panel.TLabel", background=PANEL, foreground=FG)
        s.configure("Muted.TLabel", background=PANEL, foreground=MUTED)
        s.configure("Header.TLabel", background=BG, foreground=HIGHLIGHT,
                    font=("Segoe UI", 16, "bold"))
        s.configure("Matchday.TLabel", background=BG, foreground=FG,
                    font=("Segoe UI", 11, "bold"))
        s.configure("Title.TLabel", background=PANEL, foreground=FG,
                    font=("Segoe UI", 13, "bold"))
        s.configure("Score.TLabel", background=PANEL, foreground=HIGHLIGHT,
                    font=("Segoe UI", 30, "bold"))
        s.configure("Status.TLabel", background=PANEL, foreground=MUTED,
                    padding=(10, 4))

        s.configure("Accent.TButton", background=ACCENT, foreground="white",
                    borderwidth=0, padding=(14, 6), font=("Segoe UI", 10, "bold"))
        s.map("Accent.TButton",
              background=[("disabled", "#5a2a32"), ("active", ACCENT_HOVER)])
        s.configure("Nav.TButton", background=FIELD, foreground=FG,
                    borderwidth=0, padding=(8, 4), font=("Segoe UI", 10, "bold"))
        s.map("Nav.TButton", background=[("active", ACCENT)])

        s.configure("TCombobox", fieldbackground=FIELD, background=FIELD,
                    foreground=FG, arrowcolor=FG, padding=4)
        s.map("TCombobox", fieldbackground=[("readonly", FIELD)],
              foreground=[("readonly", FG)])
        self.option_add("*TCombobox*Listbox.background", FIELD)
        self.option_add("*TCombobox*Listbox.foreground", FG)
        self.option_add("*TCombobox*Listbox.selectBackground", ACCENT)

        s.configure("TNotebook", background=PANEL, borderwidth=0)
        s.configure("TNotebook.Tab", background=FIELD, foreground=FG,
                    padding=(16, 6), borderwidth=0)
        s.map("TNotebook.Tab", background=[("selected", ACCENT)],
              foreground=[("selected", "white")])

        s.configure("Treeview", background=PANEL, fieldbackground=PANEL,
                    foreground=FG, rowheight=28, borderwidth=0)
        s.map("Treeview", background=[("selected", ACCENT)],
              foreground=[("selected", "white")])
        s.configure("Treeview.Heading", background=FIELD, foreground=HIGHLIGHT,
                    font=("Segoe UI", 10, "bold"), borderwidth=0)
        s.map("Treeview.Heading", background=[("active", FIELD)])

    # ------------------------------------------------------------- layout
    def _build_top_bar(self):
        top_bar = ttk.Frame(self, padding=(14, 12))
        top_bar.pack(fill="x")

        ttk.Label(top_bar, text="BUNDESLIGA VIEWER", style="Header.TLabel").pack(
            side="left", padx=(0, 20))

        ttk.Label(top_bar, text="Liga").pack(side="left", padx=(0, 4))
        self.league_var = tk.StringVar(value="1. Bundesliga")
        league_box = ttk.Combobox(top_bar, textvariable=self.league_var,
                                  values=list(LEAGUES), state="readonly", width=13)
        league_box.pack(side="left")
        league_box.bind("<<ComboboxSelected>>", self._on_league_selected)

        ttk.Label(top_bar, text="Saison").pack(side="left", padx=(12, 4))
        self.seasons_by_league = {
            "bl1": [_season_name(y) for y in range(self.season_now, self.season_now - 15, -1)],
            "bl2": [_season_name(y) for y in range(self.season_now, self.season_now - 15, -1)],
            # OpenLigaDB has no table data for the 3. Liga season 2022.
            "bl3": [_season_name(y) for y in range(
                self.season_now, max(self.season_now - 15, 2023) - 1, -1)],
        }
        seasons = self.seasons_by_league[LEAGUES[self.league_var.get()]]
        self.season_var = tk.StringVar(value=seasons[0])
        season_box = ttk.Combobox(top_bar, textvariable=self.season_var,
                                  values=seasons, state="readonly", width=8)
        self.season_box = season_box
        season_box.pack(side="left")
        season_box.bind("<<ComboboxSelected>>", lambda e: self.load_season())

        self.prev_btn = ttk.Button(top_bar, text="◀", style="Nav.TButton", width=3,
                                   command=lambda: self.change_matchday(-1))
        self.prev_btn.pack(side="left", padx=(20, 0))
        self.matchday_label = ttk.Label(top_bar, text="", style="Matchday.TLabel",
                                        width=13, anchor="center")
        self.matchday_label.pack(side="left", padx=6)
        self.next_btn = ttk.Button(top_bar, text="▶", style="Nav.TButton", width=3,
                                   command=lambda: self.change_matchday(1))
        self.next_btn.pack(side="left")

        self.load_btn = ttk.Button(top_bar, text="REFRESH", style="Accent.TButton",
                                   command=self.load_season)
        self.load_btn.pack(side="left", padx=(20, 0))

    def _on_league_selected(self, _event=None):
        """Updates the available seasons when the league changes."""
        seasons = self.seasons_by_league[self._league()]
        self.season_box.configure(values=seasons)
        if self.season_var.get() not in seasons:
            self.season_var.set(seasons[0])
        self.load_season()

    def _build_main_area(self):
        paned = ttk.PanedWindow(self, orient="horizontal")
        paned.pack(fill="both", expand=True, padx=14, pady=(0, 10))
        # start with the list a bit wider than the details (drag to resize)
        self.after(50, lambda: paned.sashpos(0, int(self.winfo_width() * 0.58)))

        # left: tabs with matches and table
        self.tabs = ttk.Notebook(paned)
        paned.add(self.tabs, weight=3)

        match_tab = ttk.Frame(self.tabs, style="Panel.TFrame")
        self.match_tree = self._make_tree(match_tab, [
            ("date", "Anstoß", 120, False, "w"),
            ("home", "Heim", 190, True, "w"),
            ("score", "Ergebnis", 85, False, "center"),
            ("away", "Gast", 190, True, "w"),
        ])
        self.match_tree.bind("<<TreeviewSelect>>", self._on_match_select)
        self.tabs.add(match_tab, text="Spieltag")

        table_tab = ttk.Frame(self.tabs, style="Panel.TFrame")
        self.table_tree = self._make_tree(table_tab, [
            ("pos", "#", 38, False, "center"),
            ("team", "Verein", 200, True, "w"),
            ("games", "Sp", 42, False, "center"),
            ("won", "S", 38, False, "center"),
            ("draw", "U", 38, False, "center"),
            ("lost", "N", 38, False, "center"),
            ("goals", "Tore", 62, False, "center"),
            ("diff", "Diff", 48, False, "center"),
            ("points", "Pkt", 48, False, "center"),
        ])
        self.table_tree.bind("<<TreeviewSelect>>", self._on_team_select)
        self.tabs.add(table_tab, text="Tabelle")

        # right: details
        right = ttk.Frame(paned, style="Panel.TFrame", padding=16)
        logos = ttk.Frame(right, style="Panel.TFrame")
        logos.pack(fill="x")
        self.logo_labels = []
        for column in (0, 2):
            lbl = tk.Label(logos, bg=PANEL, fg=MUTED, image=self._empty, compound="center",
                           width=LOGO_SIZE[0], height=LOGO_SIZE[1],
                           wraplength=LOGO_SIZE[0], font=("Segoe UI", 10, "bold"))
            lbl.grid(row=0, column=column)
            self.logo_labels.append(lbl)
        self.score_label = ttk.Label(logos, style="Score.TLabel", anchor="center")
        self.score_label.grid(row=0, column=1, sticky="ew")
        logos.columnconfigure(1, weight=1)

        self.title_label = ttk.Label(right, style="Title.TLabel",
                                     wraplength=420, justify="left")
        self.title_label.pack(fill="x", pady=(14, 4))
        self.meta_label = ttk.Label(right, style="Muted.TLabel",
                                    wraplength=420, justify="left")
        self.meta_label.pack(fill="x")
        self.info_label = ttk.Label(right, style="Panel.TLabel",
                                    wraplength=420, justify="left")
        self.info_label.pack(fill="x", pady=(8, 0))

        self.detail_text = tk.Text(right, wrap="word", height=4, bg=PANEL, fg=FG,
                                   relief="flat", font=("Segoe UI", 10),
                                   highlightthickness=0, padx=0, pady=8)
        self.detail_text.pack(fill="both", expand=True, pady=(10, 0))
        paned.add(right, weight=2)

    def _make_tree(self, parent, columns):
        tree = ttk.Treeview(parent, columns=[c[0] for c in columns], show="headings",
                            selectmode="browse")
        for col, text, width, stretch, anchor in columns:
            tree.heading(col, text=text)
            tree.column(col, width=width, minwidth=30, stretch=stretch, anchor=anchor)
        scroll = ttk.Scrollbar(parent, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=scroll.set)
        tree.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        return tree

    def _build_status_bar(self):
        self.status_var = tk.StringVar(value="Loading...")
        ttk.Label(self, textvariable=self.status_var, style="Status.TLabel",
                  anchor="w").pack(fill="x", side="bottom")

    # ------------------------------------------------------------- background jobs
    def _run_in_background(self, func, callback, *args):
        """Runs func(*args) in a thread so the window doesn't freeze."""
        def worker():
            try:
                self._jobs.put((callback, func(*args), None))
            except Exception as e:  # pylint: disable=broad-exception-caught
                self._jobs.put((callback, None, e))
        threading.Thread(target=worker, daemon=True).start()

    def _poll_jobs(self):
        while not self._jobs.empty():
            callback, result, error = self._jobs.get_nowait()
            callback(result, error)
        self.after(100, self._poll_jobs)

    # ------------------------------------------------------------- loading
    def _league(self):
        return LEAGUES[self.league_var.get()]

    def _season(self):
        return int(self.season_var.get()[:4])

    def _last_matchday(self):
        return 38 if self._league() == "bl3" else 34

    def _set_busy(self, busy):
        for btn in (self.load_btn, self.prev_btn, self.next_btn):
            btn.state(["disabled"] if busy else ["!disabled"])

    def load_season(self):
        """Laedt Tabelle + Spieltag fuer die gewaehlte Liga und Saison."""
        league, season = self._league(), self._season()
        self._set_busy(True)
        self.status_var.set("Loading...")

        def job():
            table = get_table(league, season)
            if season == self.season_now:
                matchday = get_current_matchday(league)   # current season: today's matchday
            else:
                matchday = self._last_matchday()          # old season: last matchday
            return table, matchday, get_matches(league, season, matchday)

        self._run_in_background(job, self._on_season)

    def _on_season(self, result, error):
        self._set_busy(False)
        if error:
            self.status_var.set(f"Error: {error}")
            messagebox.showerror("Loading failed", str(error))
            return
        self.table, self.matchday, matches = result
        self._fill_table()
        self._on_matches(matches, None)

    def change_matchday(self, step):
        """Blaettert einen Spieltag vor oder zurueck."""
        new = self.matchday + step
        if not 1 <= new <= self._last_matchday():
            return
        self.matchday = new
        self._set_busy(True)
        self.status_var.set("Loading...")
        self._run_in_background(get_matches, self._on_matches,
                                self._league(), self._season(), new)

    def _on_matches(self, matches, error):
        self._set_busy(False)
        if error:
            self.status_var.set(f"Error: {error}")
            messagebox.showerror("Loading failed", str(error))
            return
        self.matches = list(matches or [])
        self.matchday_label.config(text=f"{self.matchday}. Spieltag")
        self.match_tree.delete(*self.match_tree.get_children())
        for i, m in enumerate(self.matches):
            self.match_tree.insert("", "end", iid=str(i), values=(
                _kickoff_text(m), m["team1"]["teamName"], _score(m), m["team2"]["teamName"]))
        self.status_var.set(f"{self.league_var.get()} {self.season_var.get()}  |  "
                            f"{self.matchday}. Spieltag  |  {len(self.matches)} Spiele  |  "
                            "Daten: OpenLigaDB")
        if self.matches and self.tabs.index("current") == 0:
            self.match_tree.selection_set("0")
            self.match_tree.focus("0")

    def _fill_table(self):
        self.table_tree.delete(*self.table_tree.get_children())
        for i, t in enumerate(self.table):
            self.table_tree.insert("", "end", iid=str(i), values=(
                i + 1, t["teamName"], t["matches"], t["won"], t["draw"], t["lost"],
                f"{t['goals']}:{t['opponentGoals']}", t["goalDiff"], t["points"]))

    # ------------------------------------------------------------- details
    def _on_match_select(self, _event=None):
        sel = self.match_tree.selection()
        self._show_details(self.matches[int(sel[0])] if sel else None)

    def _on_team_select(self, _event=None):
        sel = self.table_tree.selection()
        if sel:
            self._show_team(self.table[int(sel[0])], int(sel[0]) + 1)

    def _show_details(self, match):
        self.selected = match
        if match is None:
            self.title_label.config(text="Kein Spiel ausgewählt")
            for lbl in (self.meta_label, self.info_label, self.score_label):
                lbl.config(text="")
            self._set_text("")
            for side in (0, 1):
                self._set_logo(side, None, "")
            return

        home, away = match["team1"], match["team2"]
        self.title_label.config(text=f"{home['teamName']}  –  {away['teamName']}")
        self.score_label.config(text=_score(match).replace(" live", ""))

        place = match.get("location") or {}
        meta = [_kickoff_text(match), place.get("locationStadium"), place.get("locationCity")]
        self.meta_label.config(text="  |  ".join(m for m in meta if m))

        halftime = _result(match, 1)
        if match["matchIsFinished"]:
            info = "Spiel beendet" + (f"  (Halbzeit {halftime})" if halftime else "")
        elif _kickoff(match) <= datetime.now():
            info = "● LIVE"
        else:
            info = "Noch nicht gespielt"
        if match.get("numberOfViewers"):
            info += f"  |  {match['numberOfViewers']:,} Zuschauer".replace(",", ".")
        self.info_label.config(text=info)

        lines = []
        for g in match.get("goals", []):
            extra = " (Elfmeter)" if g.get("isPenalty") else ""
            extra += " (Eigentor)" if g.get("isOwnGoal") else ""
            minute = f"{g['matchMinute']}'" if g.get("matchMinute") else "?'"
            lines.append(f"{minute:>4}   {g['scoreTeam1']}:{g['scoreTeam2']}   "
                         f"{g.get('goalGetterName') or '?'}{extra}")
        self._set_text("TORE\n\n" + "\n".join(lines) if lines else "Noch keine Tore.")

        self._set_logo(0, home.get("teamIconUrl"), home.get("shortName") or home["teamName"])
        self._set_logo(1, away.get("teamIconUrl"), away.get("shortName") or away["teamName"])

    def _show_team(self, team, position):
        self.selected = team
        self.title_label.config(text=team["teamName"])
        self.score_label.config(text=f"Platz {position}")
        self.meta_label.config(text=f"{self.league_var.get()}  |  Saison {self.season_var.get()}")
        self.info_label.config(text=f"{team['points']} Punkte aus {team['matches']} Spielen")
        self._set_text(
            f"Siege:            {team['won']}\n"
            f"Unentschieden:    {team['draw']}\n"
            f"Niederlagen:      {team['lost']}\n\n"
            f"Tore:             {team['goals']}:{team['opponentGoals']}\n"
            f"Tordifferenz:     {team['goalDiff']:+d}")
        self._set_logo(0, team.get("teamIconUrl"), team.get("shortName") or team["teamName"])
        self._set_logo(1, None, "")

    def _set_logo(self, side, url, name):
        label = self.logo_labels[side]
        self.logo_photos[side] = None
        label.config(image=self._empty, text=name)
        if not url or not HAS_PIL:
            return
        if url in self.logo_cache:
            self._put_logo(side, url, self.logo_cache[url])
        else:
            selected = self.selected
            self._run_in_background(_download_logo, lambda r, e: self._on_logo(side, selected, r, e), url)

    def _on_logo(self, side, selected, result, error):
        url, img = result if result else (None, None)
        if url:
            self.logo_cache[url] = img
        if error or selected is not self.selected:
            return  # failed, or user already clicked something else
        self._put_logo(side, url, img)

    def _put_logo(self, side, _url, img):
        if img is None:
            return  # no logo -> the team name stays visible
        self.logo_photos[side] = ImageTk.PhotoImage(img)
        self.logo_labels[side].config(image=self.logo_photos[side], text="")

    def _set_text(self, text):
        self.detail_text.config(state="normal")
        self.detail_text.delete("1.0", "end")
        self.detail_text.insert("1.0", text)
        self.detail_text.config(state="disabled")


# ----------------------------------------------------------------- helpers
def _current_season():
    """A season starts in summer: in November 2026 the season '2026' (2026/27) runs."""
    today = datetime.now()
    return today.year if today.month >= 7 else today.year - 1


def _season_name(year):
    return f"{year}/{str(year + 1)[2:]}"


def _kickoff(match):
    return datetime.fromisoformat(match["matchDateTime"])


def _kickoff_text(match):
    k = _kickoff(match)
    return f"{WEEKDAYS[k.weekday()]} {k:%d.%m. %H:%M}"


def _result(match, type_id):
    """type_id 1 = Halbzeit, 2 = Endergebnis"""
    for r in match.get("matchResults", []):
        if r["resultTypeID"] == type_id:
            return f"{r['pointsTeam1']}:{r['pointsTeam2']}"
    return None


def _score(match):
    if match["matchIsFinished"]:
        return _result(match, 2) or "?:?"
    if _kickoff(match) <= datetime.now():              # running right now
        goals = match.get("goals") or []
        if goals:
            return f"{goals[-1]['scoreTeam1']}:{goals[-1]['scoreTeam2']} live"
        return "0:0 live"
    return "-:-"


def _download_logo(url):
    """Wikipedia logos are often SVG (Pillow can't read that) -> ask for a PNG version."""
    m = re.match(r"(https://upload\.wikimedia\.org/wikipedia/[a-z]+/)([0-9a-f]/[0-9a-f]{2}/)"
                 r"([^/]+\.svg)$", url)
    candidates = [url]
    if m:
        candidates.insert(0, f"{m[1]}thumb/{m[2]}{m[3]}/250px-{m[3]}.png")
    for candidate in candidates:
        try:
            req = urllib.request.Request(candidate,
                                         headers={"User-Agent": "BundesligaViewer/1.0"})
            with urllib.request.urlopen(req, timeout=10) as resp:
                img = Image.open(io.BytesIO(resp.read()))
                img.load()
                img = img.convert("RGBA")
                img.thumbnail(LOGO_SIZE)
                return url, img
        except Exception:  # pylint: disable=broad-exception-caught
            continue
    return url, None


if __name__ == "__main__":
    BundesligaViewer().mainloop()
