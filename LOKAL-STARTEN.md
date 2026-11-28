# Schichtplaner auf dem Windows-Rechner starten

Es wird nur **Python** gebraucht (ab Version 3.9), sonst nichts. Keine Zusatzpakete, kein Internet, keine Admin-Rechte. Die Daten liegen im Ordner `daten` und verlassen den Rechner nicht.

## Einmalig

1. Auf GitHub im Repository auf den grünen Knopf **Code** und dann **Download ZIP** klicken.
2. Die ZIP-Datei entpacken, z. B. nach `Dokumente\schichtplaner`.

## Starten

Doppelklick auf **`start.bat`**. Der Browser öffnet sich mit <http://localhost:8000>.

- Passwort zum Bearbeiten: **gelb**, nur Lesen: **team**
- Beenden: das schwarze Fenster schließen

## Bisherigen Urlaubsplan übernehmen

Unter **Mitarbeiter** auf "Mitarbeiter und Urlaubsplan aus Excel übernehmen" klicken, die Excel-Datei auswählen und hochladen. In der Vorschau die Jahre wählen und bei allen den Haken entfernen, die nicht übernommen werden sollen. Dann "Jetzt übernehmen".

Zum Ausprobieren mit Beispiel-Mitarbeitern (nur solange noch keine angelegt sind): im Ordner `cmd` öffnen und `start.bat --beispiel` eingeben.

## Einstellungen

Beim ersten Start entsteht `daten\einstellungen.ini`. Mit dem Editor öffnen, um die **Passwörter** oder den **Port** zu ändern. Danach neu starten.

## Sicherung

Den Ordner `daten` ab und zu kopieren, z. B. auf einen USB-Stick. Am besten, während das schwarze Fenster geschlossen ist.

## Neue Version

Neue ZIP herunterladen und entpacken, dann den Ordner `daten` aus dem alten Ordner in den neuen kopieren. Beim nächsten Start wird die Datenbank automatisch auf den neuen Stand gebracht, die Einträge bleiben erhalten.

## Falls etwas nicht klappt

- **Fenster geht sofort zu oder zeigt einen Fehler**: Foto vom schwarzen Fenster schicken.
- **Seite lädt nicht**: Läuft das schwarze Fenster noch? Steht dort "Schichtplaner läuft"?
- **Port belegt**: In `daten\einstellungen.ini` einen anderen Port eintragen, z. B. `8080`.
