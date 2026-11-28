# Schichtplaner Gelb

Web-App für die Schicht Gelb: Mitarbeiter mit Rollen, Urlaubsplan, Einteilung nach Schichtwochen und Schichtaufgaben mit Pflichtzählern. Läuft im Browser, auch auf dem Handy.

**Nur Python-Standardbibliothek** (ab Python 3.9): keine Zusatzpakete, kein Internet, keine Installation. Start unter Windows per Doppelklick auf `start.bat`, siehe [LOKAL-STARTEN.md](LOKAL-STARTEN.md).

## Funktionen

- **Übersicht**: die nächsten 7 Tage mit Schicht (Früh, Spät, Nacht, frei), Besetzung, Abwesenden und Aufgaben zum Abhaken. Für das Handy gemacht.
- **Automatische Einteilung**: ein Klick teilt die Schichtwoche ein. Geblättert wird nach Schichtwochen wie in der Excel-Einteilung: Frühschichtwoche Fr–Do (beginnt mit dem 3-Tage-Frühwochenende), Nachtschichtwoche Mo–So (endet mit den 3 Nächten), Spätschichtwoche Mi–Di (Fr/Sa Spät). Die Wochen werden aus dem Schichtrhythmus abgeleitet. Warte 1 und Innenläufer tauschen jeden Tag, möglichst mit denselben zwei Personen. Andere Positionen bleiben im Schichtblock bei derselben Person, über die Blöcke wird nach den letzten 12 Wochen fair verteilt. Meister werden nicht eingeteilt (einstellbar unter "Mitarbeiter" > "Positionen").
- **Warte-Einstellung im Profil**: "Weniger Warte (kein Blockfahrer)" kommt nur in die Warte, wenn sonst niemand passt, und nicht ins tauschende Warte-Paar. "Dauerwarte" (z. B. nach Verletzung) sitzt immer in der Warte und bekommt keine andere Position.
- **Ausdruck wie die Excel-Einteilung**: "Drucken" auf der Einteilungsseite öffnet die Schichtwoche im Excel-Layout (A4 quer, gleiche Farben und Spalten). Fett steht, wer bei Block-Stillstand in der Warte ist: pro Tag wählbar, sonst täglich abwechselnd Warte 1 und Warte 2. Ein Logo für oben links lässt sich auf der Druckseite hochladen (wird nur lokal in `daten/` gespeichert).
- **Einteilung im Urlaubsplan**: beim Speichern trägt die Einteilung die Kürzel wie im Excel ein (Warte = W, Innenläufer = M, REA-Läufer = R, sonst A, auch für Anwesende ohne Position). Urlaub, Krank usw. bleiben unangetastet. Zuordnung unter "Mitarbeiter" > "Positionen" änderbar.
- **Einteilung**: pro Schichttag die Positionen Warte 1/2, Innenläufer, REA-Läufer, SE, 6. Mann und Zusatz. Zur Auswahl stehen nur Kollegen, die da sind und die Rolle haben (SE nur Elektriker). Warnungen bei unbesetzten Pflichtpositionen, Doppelbelegung oder Abwesenheit. "Wie vor 28 Tagen" übernimmt die Einteilung aus dem letzten Durchlauf des Rhythmus.
- **Urlaubsplan**: Monats- und Jahresansicht mit den Codes und Farben aus der bisherigen Excel-Legende, Zählung "Anwesende MA" und "Atemschutz" wie im Excel, Urlaubstage pro Jahr, Zeiträume für Ferien, Revision und Stillstand.
- **Aufgaben**: Aufgabenarten mit Pflichtanzahl pro Jahr (z. B. 6 Feuerwehrübungen), Fortschritt pro Mitarbeiter, anteilig bei Ein- oder Austritt im laufenden Jahr.
- **Mitarbeiter**: anlegen, bearbeiten, Rolle, Atemschutz, Ein- und Austrittsdatum. Ausgeschiedene verschwinden aus der Planung, alte Pläne bleiben erhalten.
- **Excel-Import**: den bisherigen "Urlaubsplan Gelb" hochladen, Mitarbeiter und Jahre auswählen, übernehmen. Die Datei bleibt auf dem Rechner.
- **Schichtrhythmus**: 28-Tage-Rhythmus aus dem Urlaubsplan 2026, unter "Mitarbeiter" änderbar.

## Zugang

Zwei Passwörter in `daten/einstellungen.ini`: `admin_passwort` darf alles bearbeiten, `team_passwort` nur lesen. Standardmäßig ist die App nur auf dem eigenen Rechner erreichbar (`adresse = 127.0.0.1`).

## Datenschutz

Echte Namen, Personalnummern und Excel-Originale gehören nicht ins Repository. `daten/` und `*.xlsx` sind in `.gitignore` ausgeschlossen.

## Aufbau

```
app.py                  Start (python app.py [--beispiel] [--kein-browser] [--daten ORDNER])
schichtplaner/
  server.py             Webserver (http.server), Anmeldung, Weiterleitungen
  pages.py              Seiten
  actions.py            Speichern, Löschen (nur Schichtführer)
  autoplan.py           automatische Einteilung
  xlsx.py, importer.py  Excel lesen und Urlaubsplan übernehmen
  planning.py           Planungsdaten laden (Anwesende, Einteilung, Aufgaben)
  db.py                 SQLite-Datenbank, Aufbau (Migrationen) und Grunddaten
  rhythm.py, quota.py   Schichtrhythmus, anteilige Pflichten
static/                 CSS, Icon
tests/                  python -m unittest
```

Änderungen am Datenbankaufbau kommen als neuer Eintrag in `MIGRATIONS` in `db.py`. Vorhandene Datenbanken werden beim Start automatisch nachgezogen.

## Entwickeln und testen

```bash
python app.py --beispiel
python -m unittest
```
