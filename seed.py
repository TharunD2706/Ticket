"""Optional: add sample tickets for a demo.  Usage: python seed.py"""
import app

samples = [
    ("Priya S", "priya@example.com", "Billing", "High", "Charged twice for my subscription", "I was billed twice this month. Please refund the duplicate payment."),
    ("Arun K", "arun@example.com", "Technical Issue", "Urgent", "Cannot log in to my account", "Login page keeps showing an error after I enter the correct password."),
    ("Meena R", "meena@example.com", "Feature Request", "Low", "Dark mode for the dashboard", "It would be great to have a dark theme option."),
]
with app.app.app_context():
    db = app.get_db()
    for name, email, cat, pri, subj, desc in samples:
        ts = app.now()
        cur = db.execute("INSERT INTO tickets (name,email,category,priority,subject,description,status,created_at,updated_at) VALUES (?,?,?,?,?,?,?,?,?)",
                         (name, email, cat, pri, subj, desc, "Open", ts, ts))
        db.execute("UPDATE tickets SET ticket_id=? WHERE id=?", (app.make_ticket_id(cur.lastrowid), cur.lastrowid))
    db.commit()
print("Added", len(samples), "sample tickets.")
