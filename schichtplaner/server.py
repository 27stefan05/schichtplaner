"""Webserver auf Basis von http.server (Python-Standardbibliothek)."""
from __future__ import annotations

import email.parser
import email.policy
import mimetypes
import sqlite3
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qsl, quote, urlsplit

from . import auth, db
from .actions import ACTIONS, Form
from .config import Config
from .html import layout
from .pages import RAW_ROUTES, ROUTES, Ctx

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"
MAX_BODY = 2_000_000


def safe_back(target: str) -> str:
    """Nur Pfade innerhalb der App als Rücksprungziel zulassen."""
    if not target.startswith("/") or target.startswith("//") or "\\" in target:
        return "/"
    return target


def with_param(url: str, key: str, value: str) -> str:
    if not value:
        return url
    return f"{url}{'&' if '?' in url else '?'}{key}={quote(value)}"


def make_handler(cfg: Config):
    class Handler(BaseHTTPRequestHandler):
        server_version = "Schichtplaner"

        # -------- Hilfen
        def log_message(self, fmt, *args):  # ruhigere Konsole
            pass

        def send_html(self, html: str, status: int = 200, extra: list[tuple[str, str]] | None = None):
            data = html.encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Frame-Options", "DENY")
            self.send_header("X-Content-Type-Options", "nosniff")
            for k, v in extra or []:
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(data)

        def redirect(self, location: str, extra: list[tuple[str, str]] | None = None):
            self.send_response(303)
            self.send_header("Location", location)
            self.send_header("Content-Length", "0")
            for k, v in extra or []:
                self.send_header(k, v)
            self.end_headers()

        def access(self) -> str | None:
            return auth.read_access(cfg.secret, self.headers.get("Cookie"))

        def read_upload(self) -> tuple[str, bytes]:
            """multipart/form-data mit einer Datei im Feld 'datei'."""
            from .import_page import MAX_UPLOAD
            length = int(self.headers.get("Content-Length") or 0)
            if length > MAX_UPLOAD + 100_000:
                raise ValueError("Datei ist zu groß (höchstens 20 MB)")
            ctype = self.headers.get("Content-Type", "")
            if not ctype.startswith("multipart/form-data"):
                raise ValueError("Bitte eine Datei auswählen")
            raw = b"Content-Type: " + ctype.encode() + b"\r\n\r\n" + self.rfile.read(length)
            msg = email.parser.BytesParser(policy=email.policy.HTTP).parsebytes(raw)
            for part in msg.iter_parts():
                if part.get_param("name", header="content-disposition") == "datei":
                    return part.get_filename() or "datei.xlsx", part.get_payload(decode=True) or b""
            raise ValueError("Bitte eine Datei auswählen")

        def read_form(self) -> Form:
            length = int(self.headers.get("Content-Length") or 0)
            if length > MAX_BODY:
                raise ValueError("Formular zu groß")
            body = self.rfile.read(length).decode("utf-8")
            return Form(parse_qsl(body, keep_blank_values=True))

        def same_origin(self) -> bool:
            """Schutz gegen fremde Seiten, die Formulare an die App schicken."""
            origin = self.headers.get("Origin")
            if not origin or origin == "null":
                return True
            return urlsplit(origin).netloc == self.headers.get("Host")

        def conn(self) -> sqlite3.Connection:
            return db.connect(cfg.db_path)

        # -------- GET
        def do_GET(self):
            url = urlsplit(self.path)
            path = url.path.rstrip("/") or "/"
            query = dict(parse_qsl(url.query))
            if path.startswith("/static/"):
                return self.serve_static(path[len("/static/"):])
            if path == "/login":
                return self.send_html(login_page(query.get("fehler") == "1"))
            access = self.access()
            if not access:
                return self.redirect("/login")
            raw = RAW_ROUTES.get(path)
            if raw:
                conn = self.conn()
                try:
                    return self.send_html(raw(Ctx(conn, access, query, path)))
                finally:
                    conn.close()
            page = ROUTES.get(path)
            if not page:
                return self.send_html(layout("Nicht gefunden", "<h1>Seite nicht gefunden</h1>", access), 404)
            conn = self.conn()
            try:
                title, body = page(Ctx(conn, access, query, path))
            except Exception:
                traceback.print_exc()
                return self.send_html(layout("Fehler", "<h1>Da ist etwas schiefgelaufen.</h1>"
                                             "<p>Details stehen im schwarzen Fenster.</p>", access), 500)
            finally:
                conn.close()
            self.send_html(layout(title, body, access, path, query.get("hinweis", ""), query.get("fehler", "")))

        def serve_static(self, name: str):
            file = (STATIC_DIR / name).resolve()
            if STATIC_DIR not in file.parents or not file.is_file():
                return self.send_html("Nicht gefunden", 404)
            data = file.read_bytes()
            ctype = "application/manifest+json" if name.endswith(".webmanifest") else (
                mimetypes.guess_type(name)[0] or "application/octet-stream")
            self.send_response(200)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "max-age=3600")
            self.end_headers()
            self.wfile.write(data)

        # -------- POST
        def do_POST(self):
            path = urlsplit(self.path).path
            if not self.same_origin():
                return self.send_html("Anfrage abgelehnt", 403)
            if path == "/import/hochladen":
                return self.handle_upload()
            if path == "/logo/hochladen":
                return self.handle_logo()
            try:
                form = self.read_form()
            except (ValueError, UnicodeDecodeError):
                return self.send_html("Ungültige Anfrage", 400)
            if path == "/login":
                access = auth.check_password(form.get("password"), cfg.admin_password, cfg.team_password)
                if not access:
                    return self.redirect("/login?fehler=1")
                return self.redirect("/", [("Set-Cookie", auth.make_cookie(cfg.secret, access))])
            if path == "/abmelden":
                return self.redirect("/login", [("Set-Cookie", auth.clear_cookie())])
            access = self.access()
            if not access:
                return self.redirect("/login")
            back = safe_back(form.get("zurueck", "/"))
            name = path[len("/aktion/"):] if path.startswith("/aktion/") else ""
            action = ACTIONS.get(name)
            if not action:
                return self.send_html("Unbekannte Aktion", 404)
            if access != "admin":
                return self.redirect(with_param(back, "fehler", "Nur Schichtführer dürfen das ändern."))
            conn = self.conn()
            try:
                with conn:  # alles oder nichts
                    notice = action(conn, form)
            except (ValueError, sqlite3.IntegrityError) as e:
                msg = str(e)
                if isinstance(e, sqlite3.IntegrityError):
                    msg = "Das gibt es schon oder passt nicht zu vorhandenen Daten."
                return self.redirect(with_param(back, "fehler", msg))
            except Exception:
                traceback.print_exc()
                return self.redirect(with_param(back, "fehler", "Speichern fehlgeschlagen, Details im schwarzen Fenster."))
            finally:
                conn.close()
            self.redirect(with_param(back, "hinweis", notice))

        def handle_upload(self):
            from .import_page import store_upload
            if self.access() != "admin":
                return self.redirect("/login")
            conn = self.conn()
            try:
                name, data = self.read_upload()
                store_upload(conn, name, data)
            except ValueError as e:
                return self.redirect(with_param("/import", "fehler", str(e)))
            finally:
                conn.close()
            self.redirect("/import")

        def handle_logo(self):
            from .print_page import store_logo
            if self.access() != "admin":
                return self.redirect("/login")
            back = safe_back(dict(parse_qsl(urlsplit(self.path).query)).get("zurueck", "/einteilung/druck"))
            conn = self.conn()
            try:
                _, data = self.read_upload()
                with conn:
                    store_logo(conn, data)
            except ValueError as e:
                return self.redirect(with_param(back, "fehler", str(e)))
            finally:
                conn.close()
            self.redirect(back)

    return Handler


def login_page(error: bool) -> str:
    msg = '<p class="fehler">Passwort stimmt nicht.</p>' if error else ""
    body = f"""
<div class="login karte">
  <h1>Schichtplaner Gelb</h1>
  <form method="post" action="/login" class="stapel">
    <label>Passwort<input name="password" type="password" required autofocus class="feld breit"></label>
    {msg}
    <button class="knopf breit">Anmelden</button>
  </form>
</div>"""
    return layout("Anmelden", body, None)


def make_server(cfg: Config) -> ThreadingHTTPServer:
    return ThreadingHTTPServer((cfg.host, cfg.port), make_handler(cfg))


