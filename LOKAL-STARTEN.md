# Schichtplaner auf dem eigenen Windows-Rechner starten

Ohne Installation und ohne Admin-Rechte. Die Daten liegen im Ordner `daten` und verlassen den Rechner nicht.

## Einmalig einrichten

1. **App herunterladen**: Auf GitHub im Repository auf den grünen Knopf **Code** und dann **Download ZIP** klicken. Die ZIP-Datei entpacken, z. B. nach `Dokumente\schichtplaner`.
2. **Node.js herunterladen (ohne Installation)**: Auf <https://nodejs.org/en/download> bei *Windows* die Version **LTS**, Architektur **x64**, als **ZIP** wählen und herunterladen.
3. Die Node.js-ZIP entpacken. Darin ist ein Ordner wie `node-v22.x.x-win-x64`. **Diesen Ordner in `node` umbenennen** und in den Schichtplaner-Ordner legen, sodass es `schichtplaner\node\node.exe` gibt.

## Starten

Doppelklick auf **`start.bat`**.

- Beim ersten Start werden Pakete aus dem Internet geladen und die App wird gebaut. Das dauert einige Minuten.
- Danach öffnet sich der Browser mit <http://localhost:3000>. Falls nicht, die Adresse selbst eingeben.
- Passwort zum Bearbeiten: **gelb**, nur Lesen: **team**. Ändern kannst du beides in der Datei `.env` im Schichtplaner-Ordner (mit dem Editor öffnen). Danach `start.bat` neu starten.
- Beenden: das schwarze Fenster schließen.

## Gut zu wissen

- **Sicherung**: Den Ordner `daten` ab und zu kopieren, z. B. auf einen USB-Stick. Dafür vorher das schwarze Fenster schließen.
- **Neue Version**: Neue ZIP herunterladen und entpacken. Die Ordner `daten` und `node` sowie die Datei `.env` aus dem alten Ordner in den neuen kopieren. Beim nächsten Start wird automatisch neu gebaut.
- **Firmenrechner**: Falls der erste Start beim Laden der Pakete hängt, blockiert vermutlich die Firmen-Firewall das Internet für `npm`. Dann kurz melden.
- **Bitte nur einmal starten**: Ein zweiter Doppelklick öffnet nur den Browser, solange die App schon läuft.
