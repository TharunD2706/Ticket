# 🎫 Customer Support Ticket Management System

A web application where customers raise support tickets and track them, and support staff review, reply to and resolve them.

**Tech stack:** Python · Flask · SQLite · HTML · CSS (Jinja2 templates)

## Features

**Customers**
- Submit a ticket (name, email, category, priority, subject, description) with validation
- Automatic unique ticket ID, e.g. `TKT-20261215-0001`
- Track status and read support replies using ticket ID + email

**Support staff** (login required)
- Dashboard with counts per status (Open / In Progress / Resolved / Closed)
- Search by ID, subject, name or email; filter by status and priority
- Urgent/High tickets sorted to the top
- Update status and priority, add replies visible to the customer
- Resolution time recorded automatically when a ticket is Resolved/Closed

## Project structure

```
app.py            # Flask app: routes, validation, database helpers
schema.sql        # SQLite tables (tickets, notes)
templates/        # Jinja2 HTML pages
static/style.css  # Styling
tests/test_app.py # Automated tests (pytest)
```

## Run locally

```bash
git clone https://github.com/TharunD2706/ticket-management-system.git
cd ticket-management-system
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python app.py
```

Open http://127.0.0.1:5000

**Staff login (demo):** username `admin`, password `admin123`.
Override with environment variables `STAFF_USERNAME`, `STAFF_PASSWORD`, `SECRET_KEY`.

## Run tests

```bash
python -m pytest -q
```

## Ticket lifecycle

`Open → In Progress → Resolved → Closed`

## Design notes

- SQLite via Python's built-in `sqlite3` with parameterised queries (prevents SQL injection)
- Jinja2 auto-escaping protects against XSS
- Customers can only view a ticket when the ticket ID **and** email match
- App-factory pattern (`create_app`) makes the app easy to test

## Future improvements

- Email notifications on status change
- Staff accounts with hashed passwords and roles
- Ticket assignment to agents, SLA/due dates
- Deployment on Render / PythonAnywhere
