# Bundesliga Viewer

Eine Desktop-Anwendung in Python (Tkinter) zur Anzeige aktueller Spieltage, Ergebnisse und Tabellen der 1. Bundesliga, 2. Bundesliga und 3. Liga. Die Daten werden live über die kostenlose OpenLigaDB-API abgerufen.

## Funktionen

* **Ligen- & Saisonauswahl:** Unterstützt die 1., 2. und 3. Liga sowie aktuelle und vergangene Saisons (bis zu 15 Jahre zurück).
* **Spieltags-Übersicht:** Zeigt Anstoßzeiten, Begegnungen, Live-Spielstände und Endergebnisse. Über Navigationsbuttons lässt sich bequem zwischen den Spieltagen blättern.
* **Detailansicht:** Klickt man auf ein Spiel, erscheinen Stadion, Zuschauerzahl, Halbzeitstand sowie alle Torschützen inkl. Spielminute (auch Elfmeter und Eigentore).
* **Blitztabelle:** Übersichtliche Tabellendarstellung mit Spielen, Siegen, Unentschieden, Niederlagen, Torverhältnis und Punkten[cite: 1]. Ein Klick auf einen Verein öffnet dessen Saisonstatistik[cite: 1].
* **Vereinslogos:** Lädt Vereinswappen automatisch im Hintergrund (inklusive automatischer Umwandlung von Wikipedia-SVGs)[cite: 1].

## Voraussetzungen & Installation

Für das Programm wird **Python 3** benötigt. Zusätzlich muss die Bibliothek `requests` installiert sein[cite: 1]. Für die Anzeige der Vereinslogos wird optional `pillow` benötigt[cite: 1]:

```bash
pip install requests pillow
