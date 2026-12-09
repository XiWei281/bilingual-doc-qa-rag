from sqlalchemy import inspect

from app.db.session import engine


def test_health_ok(client):
    res = client.get("/api/health")
    assert res.status_code == 200
    assert res.json() == {"status": "ok"}


def test_cors_allows_frontend_origin(client):
    res = client.get("/api/health", headers={"Origin": "http://localhost:3000"})
    assert res.headers["access-control-allow-origin"] == "http://localhost:3000"


def test_migrations_create_schema():
    tables = set(inspect(engine).get_table_names())
    assert {"documents", "chunks", "conversations", "messages"} <= tables
