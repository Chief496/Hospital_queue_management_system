import os, tempfile
import pytest
from app import app, init_db

@pytest.fixture
def client(tmp_path):
    db_file=tmp_path/"test.db"
    app.config["TESTING"]=True
    os.environ["DB_PATH"]=str(db_file)
    # app.DB_PATH reads environment on import; monkeypatch direct module variable
    import app as module
    module.DB_PATH=str(db_file)
    init_db()
    with app.test_client() as c:
        yield c

def test_booking_creates_appointment(client, monkeypatch):
    import app as module
    monkeypatch.setattr(module, "send_sms", lambda to,msg: "Demo SMS")
    response=client.post("/book", data={
        "full_name":"Test Patient", "phone":"+233200000000",
        "appointment_date":"2099-01-01", "appointment_time":"09:00",
        "reason":"Routine check"
    }, follow_redirects=True)
    assert response.status_code==200
    assert b"Appointment booked" in response.data
    with module.get_db() as db:
        assert db.execute("SELECT COUNT(*) FROM appointments").fetchone()[0]==1

def test_checkin_assigns_queue_number(client, monkeypatch):
    import app as module
    from datetime import date
    monkeypatch.setattr(module, "send_sms", lambda to,msg: "Demo SMS")
    client.post("/book", data={"full_name":"Queue Patient","phone":"+233200000001",
        "appointment_date":date.today().isoformat(),"appointment_time":"10:00","reason":"Review"})
    with module.get_db() as db:
        appointment_id=db.execute("SELECT id FROM appointments").fetchone()[0]
    response=client.post(f"/checkin/{appointment_id}", follow_redirects=True)
    assert response.status_code==200
    assert b"Queue number Q1" in response.data
    with module.get_db() as db:
        assert db.execute("SELECT queue_number FROM queue_entries").fetchone()[0]==1
