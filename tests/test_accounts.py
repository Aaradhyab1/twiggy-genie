import pytest
from fastapi.testclient import TestClient

from backend import accounts, db
from backend.main import app

PROFILE = {"diet": "veg", "allergens": ["peanut"], "city": "Pune", "budget": 400}


@pytest.fixture
def browser(database):
    # No `with`: the MCP server isn't needed, and each test gets its own cookies.
    return TestClient(app, base_url="https://twiggy.example")


def sign_up(browser, email, **changes):
    details = {"email": email, "password": "correct horse", "profile": PROFILE} | changes
    return browser.post("/api/signup", json=details)


def test_sign_up_then_log_in(browser):
    response = sign_up(browser, "Asha@Example.com")
    assert response.status_code == 201
    assert response.json()["email"] == "asha@example.com"
    assert "password" not in response.text
    cookie = response.headers["set-cookie"].lower()
    assert "httponly" in cookie and "secure" in cookie and "samesite=lax" in cookie
    assert browser.get("/api/profile").json()["diet"] == "veg"

    assert browser.post("/api/logout").status_code == 204
    assert browser.get("/api/profile").status_code == 401

    login = {"email": "asha@example.com", "password": "correct horse"}
    assert browser.post("/api/login", json=login).status_code == 200
    assert browser.get("/api/profile").status_code == 200


def test_failed_logins_look_the_same(browser):
    sign_up(browser, "ravi@example.com")
    answers = [
        browser.post("/api/login", json={"email": email, "password": "wrong password"})
        for email in ("ravi@example.com", "nobody@example.com")
    ]
    assert [answer.status_code for answer in answers] == [401, 401]
    assert answers[0].json() == answers[1].json()


def test_guessing_a_password_is_slowed_down(browser, monkeypatch):
    monkeypatch.setattr(accounts, "MAX_FAILED_LOGINS", 3)
    sign_up(browser, "guessed@example.com")

    def log_in(email, password):
        login = {"email": email, "password": password}
        return browser.post("/api/login", json=login).status_code

    assert [log_in("guessed@example.com", "wrong password") for _ in range(4)] == [401] * 3 + [429]
    # Even the right password has to wait, but not from another address or for another account.
    assert log_in("guessed@example.com", "correct horse") == 429
    browser.headers["X-Forwarded-For"] = "203.0.113.7"
    assert log_in("guessed@example.com", "correct horse") == 200
    del browser.headers["X-Forwarded-For"]
    sign_up(browser, "other@example.com")
    assert log_in("other@example.com", "correct horse") == 200


def test_an_email_can_only_sign_up_once(browser):
    assert sign_up(browser, "meera@example.com").status_code == 201
    assert sign_up(browser, "MEERA@example.com").status_code == 409


def test_logging_out_ends_the_session_everywhere(browser):
    sign_up(browser, "logout@example.com")
    token = browser.cookies["twiggy_session"]
    browser.post("/api/logout")
    headers = {"Authorization": f"Bearer {token}"}
    assert browser.get("/api/profile", headers=headers).status_code == 401


def test_secrets_are_stored_hashed(browser):
    sign_up(browser, "hashed@example.com")
    token = browser.post("/api/tokens").json()["token"]
    with db.pool().connection() as connection:
        user = connection.execute(
            "SELECT password_hash FROM users WHERE email = 'hashed@example.com'"
        ).fetchone()
        stored = connection.execute(
            "SELECT count(*) AS n FROM tokens WHERE token_hash = %s", (token,)
        ).fetchone()
    assert user["password_hash"].startswith("$argon2id$")
    assert stored["n"] == 0


def test_expired_tokens_stop_working(browser):
    token = browser.post("/api/eval/token", json=PROFILE).json()["token"]
    headers = {"Authorization": f"Bearer {token}"}
    assert browser.get("/api/profile", headers=headers).status_code == 200
    with db.pool().connection() as connection:
        connection.execute("UPDATE tokens SET expires_at = now()")
    assert browser.get("/api/profile", headers=headers).status_code == 401


def test_changing_the_profile(browser):
    sign_up(browser, "moving@example.com")
    changed = PROFILE | {"city": "Bombay", "diet": "jain", "address": "Bandra West"}
    profile = browser.put("/api/profile", json=changed).json()
    assert (profile["city"], profile["diet"], profile["address"]) == (
        "Mumbai",
        "jain",
        "Bandra West",
    )


def test_each_test_token_is_a_new_user(browser):
    ids = set()
    for _ in range(2):
        token = browser.post("/api/eval/token", json=PROFILE).json()["token"]
        headers = {"Authorization": f"Bearer {token}"}
        ids.add(browser.get("/api/profile", headers=headers).json()["id"])
    assert len(ids) == 2


@pytest.mark.parametrize(
    "changes",
    [{"diet": "keto"}, {"allergens": ["sesame"]}, {"city": "Atlantis"}, {"budget": 0}],
)
def test_bad_profiles_are_refused(browser, changes):
    assert browser.post("/api/eval/token", json=PROFILE | changes).status_code == 422


def test_an_address_must_be_in_its_city(browser):
    delhi = {"lat": 28.61, "lng": 77.2}
    assert browser.post("/api/eval/token", json=PROFILE | delhi).status_code == 422
