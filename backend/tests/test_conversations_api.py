from sqlalchemy import func, select

from app.db.models import Message
from tests.test_chat_api import ask, new_conversation, use_query_vector
from tests.test_retrieval import add_doc, unit


def test_list_newest_activity_first(client, db, monkeypatch):
    add_doc(db, "a.txt", [("nội dung", unit(0))])
    use_query_vector(monkeypatch, unit(0))
    first, second = new_conversation(client), new_conversation(client)
    assert [c["id"] for c in client.get("/api/conversations").json()] == [second, first]
    ask(client, first, "hỏi tiếp")  # activity moves it to the top
    assert [c["id"] for c in client.get("/api/conversations").json()] == [first, second]


def test_rename(client):
    conv = new_conversation(client)
    res = client.patch(f"/api/conversations/{conv}", json={"title": "  Hợp đồng thuê nhà  "})
    assert res.status_code == 200 and res.json()["title"] == "Hợp đồng thuê nhà"
    assert client.patch(f"/api/conversations/{conv}", json={"title": " "}).status_code == 422


def test_renamed_title_survives_first_question(client, db, monkeypatch):
    add_doc(db, "a.txt", [("nội dung", unit(0))])
    use_query_vector(monkeypatch, unit(0))
    conv = new_conversation(client)
    client.patch(f"/api/conversations/{conv}", json={"title": "Tên riêng"})
    ask(client, conv, "câu hỏi đầu")
    assert client.get(f"/api/conversations/{conv}").json()["title"] == "Tên riêng"


def test_delete_removes_messages(client, db, monkeypatch):
    add_doc(db, "a.txt", [("nội dung", unit(0))])
    use_query_vector(monkeypatch, unit(0))
    conv = new_conversation(client)
    ask(client, conv, "hỏi")
    assert client.delete(f"/api/conversations/{conv}").status_code == 204
    assert client.get(f"/api/conversations/{conv}").status_code == 404
    assert db.scalar(select(func.count()).select_from(Message)) == 0


def test_not_found(client):
    missing = "00000000-0000-0000-0000-000000000000"
    assert client.patch(f"/api/conversations/{missing}", json={"title": "x"}).status_code == 404
    assert client.delete(f"/api/conversations/{missing}").status_code == 404
