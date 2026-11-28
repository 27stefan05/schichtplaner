"""Einstellungen aus daten/einstellungen.ini (wird beim ersten Start angelegt)."""
from __future__ import annotations

import configparser
import secrets
from dataclasses import dataclass
from pathlib import Path

TEMPLATE = """\
# Einstellungen für den Schichtplaner. Nach Änderungen die App neu starten.
[schichtplaner]
# Passwort zum Bearbeiten (Schichtführer). Bitte ändern!
admin_passwort = gelb
# Passwort nur zum Lesen (Mitarbeiter)
team_passwort = team
# Port im Browser: http://localhost:8000
port = 8000
# 127.0.0.1 = nur dieser Rechner. 0.0.0.0 = auch andere Geräte im Netz (erst später!)
adresse = 127.0.0.1
# Zufallswert zum Absichern der Anmeldung, nicht weitergeben
geheimnis = {secret}
"""


@dataclass
class Config:
    admin_password: str
    team_password: str
    port: int
    host: str
    secret: str
    data_dir: Path

    @property
    def db_path(self) -> Path:
        return self.data_dir / "schichtplaner.db"


def load(data_dir: Path) -> Config:
    data_dir.mkdir(parents=True, exist_ok=True)
    path = data_dir / "einstellungen.ini"
    if not path.exists():
        path.write_text(TEMPLATE.format(secret=secrets.token_hex(32)), encoding="utf-8")
    cp = configparser.ConfigParser()
    cp.read(path, encoding="utf-8")
    s = cp["schichtplaner"]
    secret = s.get("geheimnis", "").strip()
    if len(secret) < 32:
        raise SystemExit("In einstellungen.ini fehlt 'geheimnis' (mindestens 32 Zeichen).")
    return Config(
        admin_password=s.get("admin_passwort", "").strip(),
        team_password=s.get("team_passwort", "").strip(),
        port=s.getint("port", 8000),
        host=s.get("adresse", "127.0.0.1").strip(),
        secret=secret,
        data_dir=data_dir,
    )
