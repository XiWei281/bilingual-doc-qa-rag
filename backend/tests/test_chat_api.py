import json

from google.genai import errors

from app.services.chat import NOT_FOUND_ANSWER
from tests.test_retrieval import add_doc, unit


def events(res) -> list[tuple[str, dict]]:
    out = []
    for block in res.text.strip().split("\n\n"):
        lines = dict(line.split(": ", 1) for line in block.splitlines())
        out.append((lines["event"], json.loads(lines["data"])))
    return out


def new_conversation(client) -> str:
    res = client.post("/api/conversations")
    assert res.status_code == 201
    assert res.json()["title"] == "Cuộc hội thoại mới"
    return res.json()["id"]


def ask(client, conv_id, question):
    return client.post(f"/api/conversations/{conv_id}/messages", json={"content": question})


def use_query_vector(monkeypatch, vector):
    monkeypatch.setattr("app.services.embedding.embed_query", lambda _q: vector)


def test_streams_sources_tokens_done_and_saves(client, db, fake_gemini, monkeypatch):
    add_doc(db, "hd.pdf", [("Hợp đồng có hiệu lực 12 tháng", unit(0)), ("phụ lục", unit(0))])
    use_query_vector(monkeypatch, unit(0))
    conv = new_conversation(client)
    question = "Hợp đồng có hiệu lực bao lâu? " + "x" * 80

    res = ask(client, conv, question)
    assert res.status_code == 200
    assert res.headers["content-type"].startswith("text/event-stream")
    ev = events(res)
    assert [e for e, _ in ev] == ["sources", "token", "token", "token", "done"]
    assert len(ev[0][1]["sources"]) == 2
    assert "".join(d["text"] for e, d in ev if e == "token") == "Hợp đồng có hiệu lực 12 tháng [1]."
    done = ev[-1][1]
    assert [c["n"] for c in done["citations"]] == [1]  # only cited sources

    detail = client.get(f"/api/conversations/{conv}").json()
    assert detail["title"] == question[:60]  # FR-CONV-2
    user, answer = detail["messages"]
    assert (user["role"], user["content"]) == ("user", question)
    assert answer["id"] == done["message_id"]
    assert answer["citations"][0]["snippet"] == "Hợp đồng có hiệu lực 12 tháng"
    assert answer["citations"][0]["document_deleted"] is False
    # system prompt + temperature
    config = fake_gemini.chat_calls[0]["config"]
    assert config.temperature == 0.2 and "[n]" in config.system_instruction


def test_follow_up_sends_history(client, db, fake_gemini, monkeypatch):
    add_doc(db, "a.txt", [("nội dung", unit(0))])
    use_query_vector(monkeypatch, unit(0))
    conv = new_conversation(client)
    for q in ["câu 1", "câu 2", "câu 3", "còn cái thứ hai thì sao?"]:
        ask(client, conv, q)
    contents = fake_gemini.chat_calls[-1]["contents"]
    assert len(contents) == 7  # 6 previous messages + current question
    assert contents[-1].parts[0].text.endswith("CÂU HỎI: còn cái thứ hai thì sao?")
    # the title stays the first question
    assert client.get(f"/api/conversations/{conv}").json()["title"] == "câu 1"


def test_no_ready_documents_no_llm(client, fake_gemini):
    conv = new_conversation(client)
    ev = events(ask(client, conv, "Xin chào"))
    assert ev == [
        ("error", {"code": "NO_DOCUMENTS", "message": "Bạn chưa có tài liệu nào sẵn sàng"})
    ]
    assert fake_gemini.embed_calls == [] and fake_gemini.chat_calls == []


def test_not_found_fixed_answer_without_llm(client, db, fake_gemini, monkeypatch):
    add_doc(db, "a.txt", [("thời tiết", unit(1))])
    use_query_vector(monkeypatch, unit(0))
    conv = new_conversation(client)
    ev = events(ask(client, conv, "Thủ đô của Pháp là gì?"))
    assert ev[0] == ("sources", {"sources": []})
    assert ev[1] == ("token", {"text": NOT_FOUND_ANSWER})
    assert ev[2][0] == "done" and ev[2][1]["citations"] == []
    assert fake_gemini.chat_calls == []
    messages = client.get(f"/api/conversations/{conv}").json()["messages"]
    assert messages[1]["content"] == NOT_FOUND_ANSWER


def test_llm_error_keeps_partial_answer(client, db, fake_gemini, monkeypatch):
    add_doc(db, "a.txt", [("nội dung", unit(0))])
    use_query_vector(monkeypatch, unit(0))
    fake_gemini.fail_after = 2
    conv = new_conversation(client)
    ev = events(ask(client, conv, "hỏi"))
    assert [e for e, _ in ev] == ["sources", "token", "token", "error"]
    assert ev[-1][1]["code"] == "LLM_ERROR"
    messages = client.get(f"/api/conversations/{conv}").json()["messages"]
    assert messages[1]["content"] == "Hợp đồng có hiệu lực "


def test_embedding_error(client, db, fake_gemini):
    add_doc(db, "a.txt", [("nội dung", unit(0))])
    fake_gemini.fail_with = errors.ServerError(503, {"error": {"message": "down"}})
    conv = new_conversation(client)
    ev = events(ask(client, conv, "hỏi"))
    assert ev == [("error", {"code": "LLM_ERROR", "message": "Dịch vụ AI đang lỗi, thử lại sau"})]


def test_deleted_document_citation_is_flagged(client, db, monkeypatch):
    doc = add_doc(db, "a.txt", [("nội dung", unit(0))])
    use_query_vector(monkeypatch, unit(0))
    conv = new_conversation(client)
    ask(client, conv, "hỏi")
    client.delete(f"/api/documents/{doc.id}")
    citation = client.get(f"/api/conversations/{conv}").json()["messages"][1]["citations"][0]
    assert citation["document_deleted"] is True
    assert citation["snippet"] == "nội dung"


def test_invalid_question_and_not_found(client):
    conv = new_conversation(client)
    for content in ["   ", "x" * 2001]:
        res = ask(client, conv, content)
        assert res.status_code == 422
        assert res.json()["error"]["code"] == "INVALID_QUESTION"
    missing = "00000000-0000-0000-0000-000000000000"
    assert ask(client, missing, "hi").status_code == 404
    assert client.get(f"/api/conversations/{missing}").status_code == 404
