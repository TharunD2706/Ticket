"""Customer Support Ticket Management System (Flask + SQLite)."""
import os
import re
import sqlite3
from datetime import datetime
from functools import wraps

from flask import (Flask, abort, flash, g, redirect, render_template,
                   request, session, url_for)

STATUSES = ["Open", "In Progress", "Resolved", "Closed"]
PRIORITIES = ["Low", "Medium", "High", "Urgent"]
CATEGORIES = ["Technical Issue", "Billing", "Account", "Feature Request", "Other"]
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def now():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def create_app(test_config=None):
    app = Flask(__name__)
    app.config.update(
        SECRET_KEY=os.environ.get("SECRET_KEY", "dev-change-me"),
        DATABASE=os.path.join(app.instance_path, "tickets.db"),
        STAFF_USERNAME=os.environ.get("STAFF_USERNAME", "admin"),
        STAFF_PASSWORD=os.environ.get("STAFF_PASSWORD", "admin123"),
    )
    if test_config:
        app.config.update(test_config)
    os.makedirs(app.instance_path, exist_ok=True)

    # ---------- database helpers ----------
    def get_db():
        if "db" not in g:
            g.db = sqlite3.connect(app.config["DATABASE"])
            g.db.row_factory = sqlite3.Row
            g.db.execute("PRAGMA foreign_keys = ON")
        return g.db

    @app.teardown_appcontext
    def close_db(_exc):
        db = g.pop("db", None)
        if db is not None:
            db.close()

    def init_db():
        schema = os.path.join(os.path.dirname(__file__), "schema.sql")
        with sqlite3.connect(app.config["DATABASE"]) as conn, open(schema) as f:
            conn.executescript(f.read())

    init_db()

    # ---------- auth ----------
    def staff_required(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            if not session.get("staff"):
                flash("Please log in as staff.", "error")
                return redirect(url_for("login", next=request.path))
            return view(*args, **kwargs)
        return wrapped

    @app.context_processor
    def inject_globals():
        return {"STATUSES": STATUSES, "PRIORITIES": PRIORITIES,
                "CATEGORIES": CATEGORIES, "is_staff": session.get("staff", False)}

    # ---------- customer routes ----------
    @app.route("/")
    def index():
        return render_template("index.html")

    @app.route("/submit", methods=["GET", "POST"])
    def submit():
        form = {}
        if request.method == "POST":
            form = {k: request.form.get(k, "").strip() for k in
                    ("name", "email", "subject", "description", "category", "priority")}
            errors = []
            if not form["name"]:
                errors.append("Name is required.")
            if not EMAIL_RE.match(form["email"]):
                errors.append("Enter a valid email address.")
            if len(form["subject"]) < 5:
                errors.append("Subject must be at least 5 characters.")
            if len(form["description"]) < 10:
                errors.append("Please describe the issue (at least 10 characters).")
            if form["category"] not in CATEGORIES:
                errors.append("Choose a valid category.")
            if form["priority"] not in PRIORITIES:
                errors.append("Choose a valid priority.")
            if errors:
                for e in errors:
                    flash(e, "error")
            else:
                db = get_db()
                ts = now()
                cur = db.execute(
                    """INSERT INTO tickets (ticket_id, name, email, subject, description,
                       category, priority, status, created_at, updated_at)
                       VALUES ('pending', ?, ?, ?, ?, ?, ?, 'Open', ?, ?)""",
                    (form["name"], form["email"].lower(), form["subject"],
                     form["description"], form["category"], form["priority"], ts, ts))
                ticket_id = f"TKT-{datetime.now():%Y%m%d}-{cur.lastrowid:04d}"
                db.execute("UPDATE tickets SET ticket_id = ? WHERE id = ?",
                           (ticket_id, cur.lastrowid))
                db.commit()
                return redirect(url_for("submitted", ticket_id=ticket_id))
        return render_template("submit.html", form=form)

    @app.route("/submitted/<ticket_id>")
    def submitted(ticket_id):
        return render_template("submitted.html", ticket_id=ticket_id)

    @app.route("/track", methods=["GET", "POST"])
    def track():
        ticket, notes = None, []
        if request.method == "POST":
            tid = request.form.get("ticket_id", "").strip().upper()
            email = request.form.get("email", "").strip().lower()
            ticket = get_db().execute(
                "SELECT * FROM tickets WHERE ticket_id = ? AND email = ?",
                (tid, email)).fetchone()
            if ticket:
                notes = get_db().execute(
                    "SELECT * FROM notes WHERE ticket_pk = ? ORDER BY id",
                    (ticket["id"],)).fetchall()
            else:
                flash("No ticket found for that ID and email.", "error")
        return render_template("track.html", ticket=ticket, notes=notes)

    # ---------- staff routes ----------
    @app.route("/staff/login", methods=["GET", "POST"])
    def login():
        if request.method == "POST":
            if (request.form.get("username") == app.config["STAFF_USERNAME"]
                    and request.form.get("password") == app.config["STAFF_PASSWORD"]):
                session["staff"] = True
                nxt = request.args.get("next", "")
                return redirect(nxt if nxt.startswith("/staff") else url_for("dashboard"))
            flash("Invalid credentials.", "error")
        return render_template("login.html")

    @app.route("/staff/logout")
    def logout():
        session.clear()
        flash("Logged out.", "success")
        return redirect(url_for("index"))

    @app.route("/staff")
    @staff_required
    def dashboard():
        db = get_db()
        status = request.args.get("status", "")
        priority = request.args.get("priority", "")
        q = request.args.get("q", "").strip()

        sql, params = "SELECT * FROM tickets WHERE 1=1", []
        if status in STATUSES:
            sql += " AND status = ?"
            params.append(status)
        if priority in PRIORITIES:
            sql += " AND priority = ?"
            params.append(priority)
        if q:
            sql += " AND (ticket_id LIKE ? OR subject LIKE ? OR name LIKE ? OR email LIKE ?)"
            params += [f"%{q}%"] * 4
        sql += (" ORDER BY CASE priority WHEN 'Urgent' THEN 0 WHEN 'High' THEN 1 "
                "WHEN 'Medium' THEN 2 ELSE 3 END, created_at DESC")
        tickets = db.execute(sql, params).fetchall()

        counts = {s: 0 for s in STATUSES}
        for row in db.execute("SELECT status, COUNT(*) c FROM tickets GROUP BY status"):
            counts[row["status"]] = row["c"]
        return render_template("dashboard.html", tickets=tickets, counts=counts,
                               total=sum(counts.values()), f_status=status,
                               f_priority=priority, q=q)

    @app.route("/staff/ticket/<ticket_id>", methods=["GET", "POST"])
    @staff_required
    def ticket_detail(ticket_id):
        db = get_db()
        ticket = db.execute("SELECT * FROM tickets WHERE ticket_id = ?",
                            (ticket_id,)).fetchone()
        if ticket is None:
            abort(404)

        if request.method == "POST":
            action = request.form.get("action")
            if action == "update":
                status = request.form.get("status")
                priority = request.form.get("priority")
                if status in STATUSES and priority in PRIORITIES:
                    resolved_at = ticket["resolved_at"]
                    if status in ("Resolved", "Closed") and not resolved_at:
                        resolved_at = now()
                    elif status in ("Open", "In Progress"):
                        resolved_at = None
                    db.execute("""UPDATE tickets SET status=?, priority=?, updated_at=?,
                                  resolved_at=? WHERE id=?""",
                               (status, priority, now(), resolved_at, ticket["id"]))
                    db.commit()
                    flash("Ticket updated.", "success")
                else:
                    flash("Invalid status or priority.", "error")
            elif action == "note":
                body = request.form.get("body", "").strip()
                if body:
                    db.execute("INSERT INTO notes (ticket_pk, author, body, created_at) "
                               "VALUES (?, 'Support', ?, ?)", (ticket["id"], body, now()))
                    db.execute("UPDATE tickets SET updated_at=? WHERE id=?",
                               (now(), ticket["id"]))
                    db.commit()
                    flash("Reply added.", "success")
                else:
                    flash("Reply cannot be empty.", "error")
            return redirect(url_for("ticket_detail", ticket_id=ticket_id))

        notes = db.execute("SELECT * FROM notes WHERE ticket_pk = ? ORDER BY id",
                           (ticket["id"],)).fetchall()
        return render_template("ticket.html", ticket=ticket, notes=notes)

    return app


app = create_app()

if __name__ == "__main__":
    app.run(debug=True)
