"""Schichtplaner Gelb starten: python app.py

Optionen:
  --daten ORDNER    Ordner für Datenbank und Einstellungen (Standard: ./daten)
  --beispiel        Beispiel-Mitarbeiter anlegen, falls noch keine da sind
  --kein-browser    Browser nicht automatisch öffnen
"""
from __future__ import annotations

import argparse
import socket
import sys
import threading
import webbrowser
from pathlib import Path

if sys.version_info < (3, 9):
    sys.exit("Bitte Python 3.9 oder neuer verwenden.")

# Eigenen Ordner sicher im Suchpfad haben, egal von wo aus gestartet wird
sys.path.insert(0, str(Path(__file__).resolve().parent))

from schichtplaner import config, db  # noqa: E402
from schichtplaner.server import make_server  # noqa: E402


def port_in_use(host: str, port: int) -> bool:
    with socket.socket() as s:
        s.settimeout(0.5)
        return s.connect_ex(("127.0.0.1" if host in ("0.0.0.0", "") else host, port)) == 0


def main() -> None:
    p = argparse.ArgumentParser(description="Schichtplaner Gelb")
    p.add_argument("--daten", default=str(Path(__file__).resolve().parent / "daten"))
    p.add_argument("--beispiel", action="store_true")
    p.add_argument("--kein-browser", action="store_true")
    args = p.parse_args()

    cfg = config.load(Path(args.daten))
    url = f"http://localhost:{cfg.port}"
    if port_in_use(cfg.host, cfg.port):
        print(f"Der Schichtplaner läuft bereits: {url}")
        if not args.kein_browser:
            webbrowser.open(url)
        return

    db.init(cfg.db_path, examples=args.beispiel)
    server = make_server(cfg)
    print(f"Schichtplaner läuft: {url}")
    print("Zum Beenden dieses Fenster schließen oder Strg+C drücken.")
    if not args.kein_browser:
        threading.Timer(1.0, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
