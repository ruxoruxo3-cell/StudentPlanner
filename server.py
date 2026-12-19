"""სტუდენტის გეგმარი — python server.py"""
import json
import re
import sqlite3
from contextlib import closing
from datetime import date
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent
DB = ROOT / "tasks.db"
COLUMNS = "id, title, completed, priority, due_date"
SELECT = "SELECT " + COLUMNS + " FROM tasks"
LEVELS = {"დაბალი": "low", "საშუალო": "medium", "მაღალი": "high"}


class Problem(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status


def connect():
    if not DB.is_file():
        raise Problem(503, "tasks.db ვერ მოიძებნა. მოათავსე server.py-ის გვერდით.")
    db = sqlite3.connect(DB.as_uri() + "?mode=rw", uri=True, timeout=3)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    return db


def task(row):
    if row is None:
        raise Problem(404, "დავალება ვერ მოიძებნა.")
    item = dict(row)
    item["completed"] = str(item["completed"]).lower() in ("1", "true")
    level = str(item["priority"]).strip().lower()
    level = LEVELS.get(level, level)
    item["priority"] = level if level in LEVELS.values() else "medium"
    item["due_date"] = item["due_date"] or ""
    return item


def validate(data):
    if not isinstance(data, dict) or not data or data.keys() - {"title", "completed", "priority", "due_date"}:
        raise Problem(400, "მიუთითე დავალების სწორი ველები.")
    if "title" in data:
        title = data["title"]
        if not isinstance(title, str) or not 1 <= len(title.strip()) <= 250:
            raise Problem(400, "სათაური უნდა შეიცავდეს 1–250 სიმბოლოს.")
        data["title"] = title.strip()
    if "completed" in data:
        flag = data["completed"]
        if type(flag) not in (bool, int) or flag not in (0, 1):
            raise Problem(400, "შესრულების სტატუსი არასწორია.")
        data["completed"] = int(flag)
    if "priority" in data and data["priority"] not in tuple(LEVELS.values()):
        raise Problem(400, "პრიორიტეტი არასწორია.")
    due = data.get("due_date")
    if due not in (None, ""):
        try:
            if date.fromisoformat(due).isoformat() != due:
                raise ValueError
        except (ValueError, TypeError):
            raise Problem(400, "თარიღის ფორმატია წელი-თვე-დღე.")
    elif "due_date" in data:
        data["due_date"] = ""
    return data


def execute(db, method, ident, data):
    if method == "GET" and ident is None:
        return 200, [task(row) for row in db.execute(SELECT + " ORDER BY id DESC")]
    if method == "POST":
        if "title" not in data:
            raise Problem(400, "სათაური აუცილებელია.")
        cursor = db.execute(
            "INSERT INTO tasks(title,completed,priority,due_date) VALUES(?,?,?,?)",
            (data["title"], data.get("completed", 0), data.get("priority", "medium"),
             data.get("due_date", "")))
        ident = cursor.lastrowid
    elif method == "PUT":
        # ველების სახელები უკვე შემოწმებულია validate ფუნქციით.
        fields = ", ".join(name + "=?" for name in data)
        db.execute("UPDATE tasks SET " + fields + " WHERE id=?", (*data.values(), ident))
    elif method == "DELETE":
        if not db.execute("DELETE FROM tasks WHERE id=?", (ident,)).rowcount:
            raise Problem(404, "დავალება ვერ მოიძებნა.")
        return 200, {"id": ident}
    row = db.execute(SELECT + " WHERE id=?", (ident,)).fetchone()
    return (201 if method == "POST" else 200), task(row)


class Handler(BaseHTTPRequestHandler):
    def respond(self, status, body, mime="application/json"):
        if not isinstance(body, bytes):
            body = json.dumps(body, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def payload(self):
        if self.headers.get_content_type() != "application/json":
            raise Problem(415, "საჭიროა JSON ფორმატი.")
        size = int(self.headers.get("Content-Length", "0"))
        if not 0 < size <= 16384:
            raise Problem(400, "მოთხოვნა ცარიელი ან ზედმეტად დიდია.")
        data = json.loads(self.rfile.read(size).decode())
        json.dumps(data, ensure_ascii=False).encode()
        return validate(data)

    def dispatch(self):
        method = self.command
        path = urlsplit(self.path).path
        host = self.headers.get("Host")
        if host not in ("127.0.0.1:8000", "localhost:8000", "host.docker.internal:8000") or self.headers.get("Origin") not in (None, "http://" + host):
            raise Problem(403, "მოთხოვნის წყარო დაუშვებელია.")
        if method == "GET" and path in ("/", "/index.html"):
            return self.respond(200, (ROOT / "index.html").read_bytes(), "text/html")
        match = re.fullmatch(r"/api/tasks(?:/([0-9]+))?/?", path)
        if not match:
            raise Problem(404, "მისამართი ვერ მოიძებნა.")
        ident = match.group(1)
        if method != "GET" and (ident is None) != (method == "POST"):
            raise Problem(405, "მეთოდი ამ მისამართზე დაუშვებელია.")
        data = self.payload() if method in ("POST", "PUT") else None
        with closing(connect()) as db, db:
            result = execute(db, method, ident, data)
        self.respond(*result)

    def handle_request(self):
        try:
            self.dispatch()
        except Problem as exc:
            self.respond(exc.status, {"error": str(exc)})
        except (ValueError, RecursionError):
            self.respond(400, {"error": "მოთხოვნის ფორმატი არასწორია."})
        except sqlite3.IntegrityError:
            self.respond(409, {"error": "მონაცემები ეწინააღმდეგება ბაზის შეზღუდვებს."})
        except (sqlite3.Error, OSError) as exc:
            self.log_error("%s", exc)
            self.respond(503, {"error": "შეამოწმე ბაზის სტრუქტურა და ფაილებზე წვდომა."})

    do_GET = do_POST = do_PUT = do_DELETE = handle_request


if __name__ == "__main__":
    with ThreadingHTTPServer(("127.0.0.1", 8000), Handler) as server:
        print("სტუდენტის გეგმარი — http://127.0.0.1:8000", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
