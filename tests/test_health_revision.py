"""Revision observation must not alter database readiness semantics."""

import app.main as main_module


def test_health_returns_build_revision_and_does_not_cache(client, monkeypatch):
    revision = "a" * 40
    monkeypatch.setattr(main_module, "BUILD_REVISION", revision)

    response = client.get("/healthz?revision=untrusted")

    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    assert response.json() == {"status": "ok", "revision": revision}


def test_health_without_build_revision_preserves_payload(client, monkeypatch):
    monkeypatch.setattr(main_module, "BUILD_REVISION", None)

    response = client.get("/healthz")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_health_still_fails_when_database_is_unavailable(client, monkeypatch):
    def unavailable():
        raise RuntimeError("database unavailable")

    monkeypatch.setattr(main_module, "SessionLocal", unavailable)

    response = client.get("/healthz")

    assert response.status_code == 503
    assert response.json() == {"status": "unavailable"}
