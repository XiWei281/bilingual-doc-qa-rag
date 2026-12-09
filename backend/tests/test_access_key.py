def test_no_key_configured_allows_everything(client):
    assert client.get("/api/documents").status_code == 200


def test_access_key_required_when_set(client, settings, monkeypatch):
    monkeypatch.setattr(settings, "access_key", "s3cret")
    res = client.get("/api/documents")
    assert res.status_code == 401 and res.json()["error"]["code"] == "UNAUTHORIZED"
    assert client.get("/api/documents", headers={"X-Access-Key": "wrong"}).status_code == 401
    assert client.get("/api/documents", headers={"X-Access-Key": "s3cret"}).status_code == 200
    assert client.get("/api/health").status_code == 200


def test_401_keeps_cors_headers(client, settings, monkeypatch):
    monkeypatch.setattr(settings, "access_key", "s3cret")
    res = client.get("/api/documents", headers={"Origin": "http://localhost:3000"})
    assert res.status_code == 401
    assert res.headers["access-control-allow-origin"] == "http://localhost:3000"
