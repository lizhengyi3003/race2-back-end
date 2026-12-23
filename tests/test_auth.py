"""认证接口测试"""

from app.core.security import create_access_token, decode_token


def test_access_token_preserves_identity_and_role():
    token = create_access_token("reviewer", role="user")
    claims = decode_token(token)
    assert claims["sub"] == "reviewer"
    assert claims["role"] == "user"
    assert isinstance(claims["exp"], int)


def test_decode_token_rejects_expired_or_invalid_tokens():
    assert decode_token(create_access_token("reviewer", expires_minutes=-1)) is None
    assert decode_token("invalid") is None


def test_login_success(client):
    r = client.post("/api/v1/auth/login", json={"username": "admin", "password": "admin123"})
    assert r.status_code == 200
    data = r.json()
    assert data["code"] == 200
    assert data["data"]["token"]
    assert data["data"]["user"]["username"] == "admin"


def test_login_wrong_password(client):
    r = client.post("/api/v1/auth/login", json={"username": "admin", "password": "wrong"})
    data = r.json()
    assert data["code"] == 401


def test_me_requires_auth(client):
    r = client.get("/api/v1/auth/me")
    assert r.json()["code"] == 401


def test_me_with_token(client, auth_headers):
    r = client.get("/api/v1/auth/me", headers=auth_headers)
    data = r.json()
    assert data["code"] == 200
    assert data["data"]["username"] == "admin"
