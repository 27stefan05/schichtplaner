# Schichtplaner Gelb

Web-App für die Schicht Gelb: Mitarbeiter mit Rollen, Urlaubsplan, Einteilung für die Woche und Schichtaufgaben mit Pflichtzählern. Läuft im Browser und auf dem Handy (als App auf dem Startbildschirm speicherbar).

## Funktionen

- **Übersicht**: die nächsten 7 Tage mit Schicht (Früh, Spät, Nacht, frei), Besetzung, Abwesenden und Aufgaben. Für das Handy gemacht.
- **Einteilung**: pro Schichttag die Positionen Warte 1/2, Innenläufer, REA-Läufer, SE, 6. Mann und Zusatz besetzen. Zur Auswahl stehen nur Kollegen, die da sind und die Rolle haben (SE nur Elektriker). Warnungen bei unbesetzten Pflichtpositionen, Doppelbelegung oder Abwesenheit. "Wie vor 28 Tagen" übernimmt die Einteilung aus dem letzten Durchlauf des Rhythmus.
- **Urlaubsplan**: Monatsansicht mit den Codes aus der bisherigen Excel-Legende (U, AZ, F, K, SEM, FS/SS/NS ...), Zählung "Anwesende MA" und "Atemschutz" wie im Excel, Urlaubstage pro Jahr, Zeiträume für Ferien, Revision und Stillstand.
- **Aufgaben**: Aufgabenarten mit Pflichtanzahl pro Jahr (z. B. 6 Feuerwehrübungen), Fortschritt pro Mitarbeiter, anteilig bei Eintritt oder Austritt im laufenden Jahr. Einzelaufgaben pro Schichttag zum Abhaken auf der Übersicht.
- **Mitarbeiter**: anlegen, bearbeiten, Rolle, Atemschutz, Eintritts- und Austrittsdatum. Ausgeschiedene verschwinden aus der Planung, alte Pläne bleiben erhalten.
- **Schichtrhythmus**: der 28-Tage-Rhythmus aus dem Urlaubsplan 2026 ist hinterlegt und unter "Mitarbeiter" änderbar.

## Zugang

Zwei Passwörter: Das **Admin-Passwort** (Schichtführer) darf alles bearbeiten, das **Team-Passwort** darf nur lesen.

## Datenschutz

Echte Namen, Personalnummern und die Excel-Originale gehören nicht ins Repository. `.xlsx`-Dateien sind deshalb in `.gitignore` ausgeschlossen. Mitarbeiter werden in der App angelegt und liegen nur in der Datenbank.

## Technik

Next.js 15, TypeScript, Tailwind CSS, Prisma mit PostgreSQL.

## Lokal auf Windows (ohne Installation)

Siehe [LOKAL-STARTEN.md](LOKAL-STARTEN.md): Node.js als ZIP daneben legen, `start.bat` doppelklicken. Die Datenbank liegt dann als Ordner `daten` im Projekt (PGlite), ganz ohne Datenbankserver.

## Online stellen (später)

1. **Datenbank**: Bei [Supabase](https://supabase.com) ein Projekt in der Region *Frankfurt (eu-central-1)* anlegen. Unter *Connect* die Verbindungs-URL kopieren.
2. **Hosting**: Bei [Vercel](https://vercel.com) das GitHub-Repository importieren und diese Umgebungsvariablen setzen (siehe `.env.example`):
   - `DATABASE_URL`
   - `ADMIN_PASSWORD`, `TEAM_PASSWORD`
   - `SESSION_SECRET` (mindestens 32 zufällige Zeichen)
3. **Tabellen und Grunddaten** einmalig anlegen (lokal mit derselben `DATABASE_URL`):
   ```bash
   npm install
   npx prisma migrate deploy
   npm run db:seed
   ```

`DATABASE_URL` entscheidet über die Betriebsart: `file:./daten` nutzt die lokale Ordner-Datenbank, `postgresql://...` einen PostgreSQL-Server.

## Lokal entwickeln

```bash
cp .env.example .env   # Werte anpassen
npm install
npx prisma migrate deploy
SEED_BEISPIEL=1 npm run db:seed   # legt Beispiel-Mitarbeiter an
npm run dev
npm test
```
