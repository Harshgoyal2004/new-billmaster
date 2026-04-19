"""
Backend tests for email/password auth, user creation with password, and set password.
Iteration 3 - New features testing
"""
import pytest
import requests
import os

BASE_URL = os.environ.get('REACT_APP_BACKEND_URL', '').rstrip('/')
SUPER_ADMIN_TOKEN = os.environ.get('TEST_SUPER_ADMIN_TOKEN', 'test_super_admin_session_123')
TEST_EMAIL = "TEST_loginuser@x.com"
TEST_PASSWORD = "Test1234"

HEADERS_SUPER = {"Authorization": f"Bearer {SUPER_ADMIN_TOKEN}"}

@pytest.fixture(scope="module")
def created_user_id():
    """Create a test user for login testing, yield user_id, cleanup after."""
    # Cleanup any leftover
    users_res = requests.get(f"{BASE_URL}/api/auth/users", headers=HEADERS_SUPER)
    if users_res.status_code == 200:
        for u in users_res.json():
            if u["email"] == TEST_EMAIL:
                requests.delete(f"{BASE_URL}/api/auth/users/{u['user_id']}", headers=HEADERS_SUPER)

    res = requests.post(f"{BASE_URL}/api/auth/users", json={
        "email": TEST_EMAIL,
        "name": "Test Login User",
        "role": "BROKER",
        "password": TEST_PASSWORD
    }, headers=HEADERS_SUPER)
    assert res.status_code == 201, f"Failed to create user: {res.text}"
    user_id = res.json()["user_id"]
    yield user_id

    # Cleanup
    requests.delete(f"{BASE_URL}/api/auth/users/{user_id}", headers=HEADERS_SUPER)


class TestEmailPasswordLogin:
    """Email + password login endpoint tests"""

    def test_login_valid_credentials(self, created_user_id):
        res = requests.post(f"{BASE_URL}/api/auth/login", json={"email": TEST_EMAIL, "password": TEST_PASSWORD})
        assert res.status_code == 200, f"Expected 200, got {res.status_code}: {res.text}"
        data = res.json()
        assert "session_token" in data
        assert "user" in data
        assert data["user"]["email"] == TEST_EMAIL.lower()
        assert "password_hash" not in data["user"]
        print("PASS: Valid email+password login returns session_token and user")

    def test_login_wrong_password(self, created_user_id):
        res = requests.post(f"{BASE_URL}/api/auth/login", json={"email": TEST_EMAIL, "password": "WrongPass!"})
        assert res.status_code == 400, f"Expected 400, got {res.status_code}"
        assert "Invalid email or password" in res.json().get("detail", "")
        print("PASS: Wrong password returns 400 with correct message")

    def test_login_nonexistent_user(self):
        res = requests.post(f"{BASE_URL}/api/auth/login", json={"email": "noone@x.com", "password": "pass123"})
        assert res.status_code == 400
        print("PASS: Nonexistent user returns 400")

    def test_login_google_only_user(self):
        """SUPER_ADMIN user was created via Google (no password_hash), should get 400 with Google message."""
        res = requests.post(f"{BASE_URL}/api/auth/login", json={"email": "superadmin@billmaster.test", "password": "anything"})
        assert res.status_code == 400
        detail = res.json().get("detail", "")
        assert "Google" in detail or "google" in detail.lower(), f"Expected Google message, got: {detail}"
        print("PASS: Google-only user gets 400 with Google sign-in message")


class TestCreateUserWithPassword:
    """Create user with password field"""

    def test_create_user_response_no_password_hash(self, created_user_id):
        """Response should not expose password_hash."""
        res = requests.get(f"{BASE_URL}/api/auth/users", headers=HEADERS_SUPER)
        assert res.status_code == 200
        users = res.json()
        test_user = next((u for u in users if u["email"] == TEST_EMAIL.lower()), None)
        assert test_user is not None
        assert "password_hash" not in test_user
        print("PASS: password_hash not exposed in users list")

    def test_create_duplicate_user_fails(self, created_user_id):
        res = requests.post(f"{BASE_URL}/api/auth/users", json={
            "email": TEST_EMAIL, "name": "Dup", "role": "BROKER"
        }, headers=HEADERS_SUPER)
        assert res.status_code == 400
        print("PASS: Duplicate user creation returns 400")

    def test_create_user_short_password_fails(self):
        res = requests.post(f"{BASE_URL}/api/auth/users", json={
            "email": "TEST_shortpw@x.com", "name": "Short", "role": "BROKER", "password": "12"
        }, headers=HEADERS_SUPER)
        assert res.status_code == 400
        # Cleanup just in case
        users_res = requests.get(f"{BASE_URL}/api/auth/users", headers=HEADERS_SUPER)
        if users_res.status_code == 200:
            for u in users_res.json():
                if u["email"] == "TEST_shortpw@x.com":
                    requests.delete(f"{BASE_URL}/api/auth/users/{u['user_id']}", headers=HEADERS_SUPER)
        print("PASS: Short password creation returns 400")


class TestSetPassword:
    """PATCH /auth/users/{id}/password"""

    def test_set_password_and_login(self, created_user_id):
        new_pass = "NewPass456"
        res = requests.patch(
            f"{BASE_URL}/api/auth/users/{created_user_id}/password",
            json={"password": new_pass},
            headers=HEADERS_SUPER
        )
        assert res.status_code == 200, f"Expected 200, got: {res.text}"
        data = res.json()
        assert data["password_set"] == True

        # Verify login with new password
        login_res = requests.post(f"{BASE_URL}/api/auth/login", json={"email": TEST_EMAIL, "password": new_pass})
        assert login_res.status_code == 200, f"Login with new password failed: {login_res.text}"
        print("PASS: Set password then login with new password")

    def test_set_password_too_short(self, created_user_id):
        res = requests.patch(
            f"{BASE_URL}/api/auth/users/{created_user_id}/password",
            json={"password": "ab"},
            headers=HEADERS_SUPER
        )
        assert res.status_code == 400
        print("PASS: Short password in set-password returns 400")

    def test_set_password_nonexistent_user(self):
        res = requests.patch(
            f"{BASE_URL}/api/auth/users/user_doesnotexist/password",
            json={"password": "validpass123"},
            headers=HEADERS_SUPER
        )
        assert res.status_code == 404
        print("PASS: Set password for nonexistent user returns 404")
