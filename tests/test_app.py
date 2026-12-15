import pytest
from app import create_app


@pytest.fixture
def client(tmp_path):
    app = create_app({"TESTING": True, "DATABASE": str(tmp_path / "test.db"),
                      "STAFF_PASSWORD": "pw"})
    return app.test_client()


VALID = {"name": "Asha", "email": "Asha@Example.com", "subject": "Cannot log in",
         "description": "I get an error when I try to log in.",
         "category": "Account", "priority": "High"}


def create_ticket(client):
    r = client.post("/submit", data=VALID)
    assert r.status_code == 302
    return r.headers["Location"].rsplit("/", 1)[-1]


def staff_login(client):
    return client.post("/staff/login", data={"username": "admin", "password": "pw"})


def test_submit_generates_ticket_id(client):
    tid = create_ticket(client)
    assert tid.startswith("TKT-") and tid.endswith("-0001")


def test_submit_validation(client):
    r = client.post("/submit", data={**VALID, "email": "bad"})
    assert r.status_code == 200 and b"valid email" in r.data


def test_track_requires_matching_email(client):
    tid = create_ticket(client)
    assert b"No ticket found" in client.post("/track", data={"ticket_id": tid, "email": "x@y.com"}).data
    ok = client.post("/track", data={"ticket_id": tid, "email": "asha@example.com"})
    assert b"Cannot log in" in ok.data


def test_staff_pages_need_login(client):
    assert client.get("/staff").status_code == 302


def test_staff_workflow(client):
    tid = create_ticket(client)
    staff_login(client)
    assert tid.encode() in client.get("/staff").data
    client.post(f"/staff/ticket/{tid}", data={"action": "update", "status": "In Progress", "priority": "High"})
    client.post(f"/staff/ticket/{tid}", data={"action": "note", "body": "Looking into it"})
    client.post(f"/staff/ticket/{tid}", data={"action": "update", "status": "Resolved", "priority": "High"})
    page = client.get(f"/staff/ticket/{tid}").data
    assert b"Resolved" in page and b"Looking into it" in page and b"resolved 20" in page
    tracked = client.post("/track", data={"ticket_id": tid, "email": "asha@example.com"}).data
    assert b"Looking into it" in tracked


def test_filter_and_search(client):
    tid = create_ticket(client)
    staff_login(client)
    assert tid.encode() in client.get("/staff?status=Open&q=log").data
    assert tid.encode() not in client.get("/staff?status=Closed").data
